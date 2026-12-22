#!/usr/bin/env python3
"""T67–T70 sin red: el razonamiento dentro de ENTENDER y las comprobaciones del código sobre su plan.

- Acierta con tildes que faltan: la felicitación las señala (sin la grafía corregida), sin llamada aparte.
- Las tildes que propone ENTENDER pasan por la regla: las falsas no llegan al alumno.
- Las ayudas suben de nivel y PLUMA recibe las preguntas que ya hizo.
- Un aviso («No encontré errores de X») se da una vez.
- La diacrítica conserva la función que dijo el revisor.
"""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import comprobar_flujo_nuevo as F  # noqa: E402
import flujo  # noqa: E402
import responder_pluma as RP  # noqa: E402
import revision  # noqa: E402

EJ = "Completa: «Nosotros nos ___ (entretener) toda la tarde con el último capítulo»"
SUJETO = "¿Cuál es el sujeto de «Los niños juegan en el parque»?"


def ficha(quiere, **extra):
    base = F.ficha(quiere=quiere, sigue=quiere != "ejercicio", consultas=("tema",))
    base.update(extra)
    return base


class Secuencia(F.Doble):
    """Una ficha por turno; guarda cada pedido a PLUMA."""

    def __init__(self, fichas, pluma="¿Qué palabra nombra a quienes realizan la acción? [P1]"):
        super().__init__(fichas[0], pluma=pluma)
        self.fichas, self.pedidos = list(fichas), []

    def pedir(self, body, reintentos=None, url=RP.LLM_URL):
        if url == RP.FICHA_URL:
            self.llamadas_llm += 1
            return {"candidates": [{"content": {"parts": [{"text": json.dumps(self.fichas.pop(0))}]}}]}
        return super().pedir(body, reintentos, url)

    def pedir_flujo(self, body):
        self.pedidos.append(json.dumps(body, ensure_ascii=False))
        yield from super().pedir_flujo(body)


class Razonar(unittest.TestCase):
    # Los dobles y el arranque de comprobar_flujo_nuevo, sin repetir sus pruebas.
    setUp, tearDown, correr = F.FlujoNuevo.setUp, F.FlujoNuevo.tearDown, F.FlujoNuevo.correr

    def setUp(self):  # noqa: F811
        F.FlujoNuevo.setUp(self)
        corpus = dict(F.CORPUS)
        corpus["m:p12:0012"] = {**corpus["m:p12:0012"], "text": "REGLAS GENERALES DE ACENTUACIÓN: agudas, graves…"}
        RP.indice = lambda: {"corpus": corpus, "version_indice": "prueba"}

    def conversar(self, doble, mensajes_alumno):
        mensajes, prueba, fines = [], {}, []
        for texto in mensajes_alumno:
            mensajes.append({"role": "user", "content": texto})
            fin, _ = self.correr(doble, mensajes, prueba)
            mensajes.append({"role": "assistant", "content": fin["texto"]})
            prueba = fin.get("prueba") or prueba
            fines.append(fin)
        return fines

    def test_acierta_con_tildes_que_faltan_lo_felicita_y_las_senala(self):
        tildes = [{"palabra": "ultimo", "correcta": "último"}, {"palabra": "capitulo", "correcta": "capítulo"},
                  {"palabra": "tarde", "correcta": "tárde"}]  # la última es falsa: la regla la descarta
        doble = Secuencia([ficha("ejercicio"), ficha("intento", respuesta="correcta", motivo="entretuvimos es la forma",
                                                     tildes=tildes)])
        fines = self.conversar(doble, [EJ, "Nosotros nos entretuvimos toda la tarde con el ultimo capitulo"])
        texto = fines[-1]["texto"]
        self.assertEqual(fines[-1]["politica"], "felicitar")
        self.assertIn("revisa la tilde de «ultimo» y «capitulo»", texto)
        self.assertNotIn("tarde»", texto)
        self.assertNotIn("último", texto.split("revisa la tilde")[1])  # no da la grafía corregida
        self.assertIn("p. 12", texto)
        # Turno 1: ENTENDER + PLUMA. Turno 2 (felicitar): solo ENTENDER, sin llamada aparte de tildes ni PLUMA.
        self.assertEqual(doble.llamadas_llm, 3)

    def test_tildes_que_no_estan_en_su_mensaje_no_cuentan(self):
        self.assertEqual(revision.tildes_de_respuesta("Los niños", [{"palabra": "arbol", "correcta": "árbol"}]), [])
        self.assertEqual([t["clase"] for t in revision.tildes_de_respuesta("el ultimo", [{"palabra": "ultimo", "correcta": "último"}])],
                         ["esdrújula"])

    def test_intento_incorrecto_con_tildes_avisa_a_pluma(self):
        doble = Secuencia([ficha("ejercicio"), ficha("intento", respuesta="incorrecta", tildes=[{"palabra": "arbol", "correcta": "árbol"}])])
        self.conversar(doble, [SUJETO, "el arbol"])
        self.assertIn("Tildes comprobadas por el sistema en su respuesta", doble.pedidos[-1])
        self.assertIn("sin escribir la palabra ya corregida", doble.pedidos[-1])

    def test_las_ayudas_suben_de_nivel_y_no_repiten(self):
        doble = Secuencia([ficha("ejercicio"), ficha("pista"), ficha("pista"), ficha("pista")])
        self.conversar(doble, [SUJETO, "no capto", "sigo sin verlo", "ni idea"])
        primero, segundo, tercero, cuarto = doble.pedidos
        self.assertNotIn("Ayuda 2", primero)     # la respuesta al ejercicio es la ayuda 1
        self.assertIn("Ayuda 2", segundo)        # 1.ª vez que pide ayuda: otro ejemplo
        self.assertIn("Preguntas que ya le hiciste", segundo)
        self.assertIn("¿Qué palabra nombra a quienes realizan la acción?", segundo)
        self.assertIn("Ayuda 3", tercero)        # 2.ª vez: dos opciones
        self.assertIn(flujo.EXPLICAR, cuarto)    # 3.ª vez: explica y pide sus palabras o una analogía
        self.assertIn("explicar_solucion", cuarto)

    def test_pedir_la_respuesta_no_cuenta_como_vez(self):
        doble = Secuencia([ficha("ejercicio"), ficha("solucion"), ficha("solucion"), ficha("solucion"), ficha("solucion")])
        fines = self.conversar(doble, [SUJETO, "dame la respuesta", "dame la respuesta", "dame la respuesta", "ya dímela"])
        self.assertTrue(all(f["politica"] == "pista" for f in fines[1:]))
        self.assertTrue(all(flujo.EXPLICAR not in p for p in doble.pedidos))

    def test_tras_explicar_juzga_su_explicacion(self):
        fichas = [ficha("ejercicio"), ficha("pista"), ficha("pista"), ficha("pista"),
                  ficha("intento", respuesta="incorrecta"), ficha("intento", respuesta="parcial"),
                  ficha("intento", respuesta="correcta", motivo="explicó que los niños hacen la acción")]
        doble = Secuencia(fichas)
        fines = self.conversar(doble, [SUJETO, "no sé", "no entiendo", "ni idea", "porque sí",
                                       "es como el perro ladra", "como en «el perro ladra»: el perro hace la acción"])
        self.assertIn(flujo.EXPLICAR, doble.pedidos[3])
        self.assertIn(flujo.ANALOGIA["incorrecta"], doble.pedidos[4])   # no muestra que entendió: otra vez
        self.assertNotIn(flujo.EXPLICAR, doble.pedidos[4])              # sin repetir la solución
        self.assertIn(flujo.ANALOGIA["parcial"], doble.pedidos[5])      # sigue esperando su explicación: se acerca
        self.assertNotIn("Ayuda", doble.pedidos[5].split("Política de este turno")[-1])
        self.assertEqual(fines[-1]["politica"], "felicitar")

    def test_la_parcial_le_dice_a_pluma_lo_que_falta(self):
        doble = Secuencia([ficha("ejercicio"), ficha("intento", respuesta="parcial", motivo="dio la forma",
                                                     falta="falta explicar por qué")])
        self.conversar(doble, ["¿Cómo debe corregirse «media pelada»?", "medio pelada"])
        self.assertIn("pregunta solo por lo que falta (falta explicar por qué)", doble.pedidos[-1])

    def test_el_aviso_sin_errores_se_da_una_vez(self):
        estado = {"por_tema": True, "elegidos": ["acentuacion"], "errores": [], "detectados": ["acentuacion"]}
        primera = revision.nota_revision(estado, [], "pista", texto_explicito="x")
        segunda = revision.nota_revision(estado, [], "pista", texto_explicito="x")
        self.assertIn("Dile: «No encontré errores de acentuación", primera)
        self.assertNotIn("Dile:", segunda)
        self.assertIn("ya se lo dijiste", segunda)

    def test_diacritica_conserva_la_funcion_del_revisor(self):
        errores = revision.verificar("El examen fue mas dificil", [
            {"tema": "acentuacion", "caso": "más, adverbio de cantidad", "tipo": "tilde", "fragmento": "mas",
             "correccion": "más", "regla": "«Más» con tilde es adverbio de cantidad."}], por_tema=True)
        self.assertEqual(errores[0]["caso"], "más, adverbio de cantidad")
        self.assertIn("adverbio de cantidad", errores[0]["dato"])
        self.assertTrue(errores[0]["no_comprobado"])
        aguda = revision.verificar("con mi mama", [{"tema": "acentuacion", "caso": "x", "tipo": "tilde", "fragmento": "mama",
                                                   "correccion": "mamá", "regla": "x"}], por_tema=True)[0]
        self.assertEqual(aguda["caso"], "tilde en palabra aguda")  # lo comprobado lo pone el código

    def test_la_pista_no_escribe_la_tilde_que_falta(self):
        # PLUMA escribe «Árbol» en una pista: el código lo deja como lo escribió el alumno, en el stream y al cierre.
        doble = Secuencia([ficha("ejercicio"), ficha("pista")],
                          pluma="¿«Árbol» es «aguda» o «grave»? Piensa en «cárcel» y en él [P1].")
        fines = self.conversar(doble, ["¿Lleva tilde «arbol»?", "no entiendo"])
        self.assertIn("¿«Arbol» es «aguda» o «grave»?", fines[-1]["texto"])
        self.assertIn("«cárcel»", fines[-1]["texto"])  # otra palabra: se deja
        self.assertIn("en él", fines[-1]["texto"])     # diacrítica: se deja
        self.assertNotIn("Árbol", fines[-1]["texto"])

    def test_al_explicar_la_solucion_si_se_escribe_bien(self):
        doble = Secuencia([ficha("ejercicio"), ficha("pista"), ficha("pista"), ficha("pista")],
                          pluma="«Árbol» es grave y termina en l: lleva tilde [P1].")
        fines = self.conversar(doble, ["¿Lleva tilde «arbol»?", "no sé", "no entiendo", "ni idea"])
        self.assertIn("«Árbol» es grave", fines[-1]["texto"])

    def test_la_ficha_razona_primero(self):
        import entender
        self.assertEqual(list(entender.ESQUEMA["properties"])[0], "analisis")
        self.assertIn("es \"ejercicio\" aunque también pregunte el porqué", entender.sistema())


if __name__ == "__main__":
    unittest.main(verbosity=1, defaultTest="Razonar")

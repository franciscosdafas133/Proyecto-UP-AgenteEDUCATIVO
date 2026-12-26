#!/usr/bin/env python3
"""TASK-64 sin red: revisión de un texto por tema.

1. El alumno manda su texto: EDÜKA pregunta el tema al instante (sin llamar al modelo para revisar).
2. El alumno elige el tema: el modelo busca solo los errores de ese tema y se hace UNA búsqueda en el manual
   con el tema y los casos de sus errores.
3. Solo quedan los errores con teoría de su tema entre lo hallado (el modelo lo ve Y el manual lo respalda).
4. PLUMA guía el error actual con esas páginas; elegir el tema no cuenta como intento.

El modelo, la búsqueda y PLUMA son dobles.
"""

import json
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import calendario_curso  # noqa: E402
import config  # noqa: E402
import flujo  # noqa: E402
import responder_pluma as RP  # noqa: E402
import revision  # noqa: E402
import temas_manual  # noqa: E402

# Lo visto depende del calendario: la prueba no puede cambiar según el día en que se corre.
calendario_curso.hoy = lambda: date(2027, 2, 13)

CORPUS = {f"m:p{n}:{n:04d}": {"id": f"m:p{n}:{n:04d}", "page": n, "title": f"Página {n}", "text": f"texto de la página {n}"}
          for n in range(1, 170)}
TEXTO = ("Revisa mi texto: Ayer fui al cine con mi mama y despues comimos. "
         "La pelicula fue buena, pero el final no me gusto nada.")
# Lo que «ve» el modelo: tildes, una coma de más y un error que no está en el texto (se descarta).
DETECTADOS = [
    {"tema": "acentuacion", "caso": "tilde en palabra aguda", "tipo": "tilde", "fragmento": "mama", "correccion": "mamá",
     "regla": "Aguda terminada en vocal."},
    {"tema": "acentuacion", "caso": "tilde en palabra aguda", "tipo": "tilde", "fragmento": "despues",
     "correccion": "después", "regla": "Aguda terminada en s."},
    {"tema": "acentuacion", "caso": "tilde en palabra esdrújula", "tipo": "tilde", "fragmento": "pelicula",
     "correccion": "película", "regla": "Esdrújula."},
    {"tema": "acentuacion", "caso": "tilde en palabra aguda", "tipo": "tilde", "fragmento": "gusto",
     "correccion": "gustó", "regla": "Aguda terminada en vocal."},
    {"tema": "verbo", "caso": "haber impersonal", "tipo": "otro", "fragmento": "habían muchos", "correccion": "había muchos",
     "regla": "Haber impersonal va en singular."},
]
PLUMA = "¿Qué palabra de la primera oración es aguda y termina en vocal? Mira la regla de las agudas [P1]."


def pasajes(desde: int, k: int = 8, score: float = 0.6) -> list[dict]:
    return [{"passage_id": f"m:p{n}:{n:04d}", "page": n, "title": f"Página {n}", "text": f"texto {n}",
             "score": round(score - 0.01 * i, 3)} for i, n in enumerate(range(desde, desde + k))]


def ficha(quiere="revisar", temas=(), sigue=False, corrige=(), dice=None):
    return {"quiere": quiere, "sigue_tema": sigue, "tema": None, "seccion": None, "consultas": ["revisión de un texto"],
            "palabra": None, "respuesta": None, "motivo": None, "corrige": list(corrige), "revisar_temas": list(temas),
            "revisar_dice": dice, "analisis": "", "falta": None, "avanza": False, "tildes": []}


class Doble:
    def __init__(self, fichas, detectados=DETECTADOS, desde_tema=12, pluma=PLUMA):
        self.fichas, self.detectados, self.desde_tema, self.pluma = list(fichas), detectados, desde_tema, pluma
        self.consultas, self.detecciones, self.pedidos_pluma, self.sistemas = [], 0, [], []

    def pedir(self, body, reintentos=None, url=RP.LLM_URL):
        return {"candidates": [{"content": {"parts": [{"text": json.dumps(self.fichas.pop(0))}]}}]}

    def pedir_flujo(self, body):
        self.pedidos_pluma.append(body)
        yield {"text": self.pluma}
        yield {"fin": "STOP", "uso": {}}

    def recuperar(self, consulta, k=5):
        self.consultas.append(consulta)
        # La búsqueda del tema trae sus páginas (Acentuación 12-19); cualquier otra, el principio del manual.
        return pasajes(self.desde_tema if consulta.startswith("Acentuación") else 1, k=k)

    def generar_revision(self, sistema, usuario, esquema=None):
        assert revision.MARCA_POR_TEMA in sistema, "el flujo nuevo revisa por tema"
        self.detecciones += 1
        self.sistemas.append(sistema)
        # Como OpenAI con el esquema estricto: solo errores de los temas pedidos.
        return json.dumps({"errores": [e for e in self.detectados if f"{e['tema']} = " in sistema]}, ensure_ascii=False)


class RevisionPorTema(unittest.TestCase):
    def setUp(self):
        self.originales = {n: getattr(RP, n) for n in ("pedir", "pedir_flujo", "recuperar", "indice", "version_del_indice",
                                                      "generar_revision", "consulta_rae")}
        self.config = (config.FLUJO, config.PISO, config.K_PASAJES, config.JUEZ)
        # T88: el juez aparte se prueba en comprobar_contexto.py; aquí los dobles solo contestan la ficha.
        config.FLUJO, config.PISO, config.K_PASAJES, config.JUEZ = "nuevo", "0.40", 8, False
        RP.indice = lambda: {"corpus": CORPUS, "version_indice": "prueba"}
        RP.version_del_indice = lambda: "prueba"
        RP.consulta_rae = lambda palabra: ""
        RP._cache_busqueda.clear()

    def tearDown(self):
        for nombre, valor in self.originales.items():
            setattr(RP, nombre, valor)
        config.FLUJO, config.PISO, config.K_PASAJES, config.JUEZ = self.config

    def conversar(self, doble, mensajes_alumno):
        """Varios turnos como la app: el estado de la sesión pasa de un turno al siguiente."""
        RP.pedir, RP.pedir_flujo, RP.recuperar = doble.pedir, doble.pedir_flujo, doble.recuperar
        RP.generar_revision = doble.generar_revision
        mensajes, prueba, fines = [], {}, []
        for texto in mensajes_alumno:
            mensajes.append({"role": "user", "content": texto})
            fin = list(RP.fluir({"messages": mensajes, "prueba": prueba}))[-1]
            mensajes.append({"role": "assistant", "content": fin["texto"]})
            prueba = fin.get("prueba") or prueba
            fines.append(fin)
        return fines

    # ---------- Verificación ----------

    def test_verificar_guarda_tema_y_descarta_lo_que_no_esta(self):
        cuerpo = TEXTO.split(": ", 1)[1]
        errores = revision.verificar(cuerpo, DETECTADOS + [
            {"tema": "letras", "caso": "b/v", "tipo": "otro", "fragmento": "Ayer fui", "correccion": "Ayer fui", "regla": "x"},
            {"tema": "mayusculas", "caso": "mayúscula", "tipo": "otro", "fragmento": "cine", "correccion": "Cine", "regla": "x"},
        ], por_tema=True)
        fragmentos = [e["fragmento"] for e in errores]
        self.assertEqual(fragmentos, ["mama", "despues", "pelicula", "gusto"])  # «habían muchos» no está en el texto
        self.assertTrue(all(e["tema"] == "acentuacion" and e["caso"] for e in errores))

    def test_visibles_solo_los_temas_elegidos_y_con_respaldo(self):
        estado = {"por_tema": True, "elegidos": [], "errores": [
            {"tema": "acentuacion", "tipo": "tilde", "fragmento": "mama", "correccion": "mamá", "estado": "pendiente"},
            {"tema": "coma", "tipo": "puntuacion", "fragmento": "buena, pero", "correccion": "buena pero", "estado": "pendiente",
             "respaldo": "no"}]}
        self.assertEqual(revision.visibles(estado), [])
        estado["elegidos"] = ["acentuacion", "coma"]
        self.assertEqual([e["fragmento"] for e in revision.visibles(estado)], ["mama"])
        estado["elegidos"] = ["todos"]
        self.assertEqual(len(revision.visibles(estado)), 1)

    # ---------- Flujo ----------

    def test_primero_pregunta_el_tema_sin_pluma_ni_busqueda(self):
        doble = Doble([ficha()])
        fin, = self.conversar(doble, [TEXTO])
        self.assertEqual(fin["politica"], "pedir_tema")
        self.assertIn("¿Qué tipo de errores quieres que revisemos?", fin["texto"])
        # Sin tema todavía no se revisa: la pregunta sale al instante.
        self.assertEqual((doble.pedidos_pluma, doble.consultas, doble.detecciones), ([], [], 0))
        estado = fin["prueba"]["revision"]
        self.assertTrue(estado["por_tema"])
        self.assertEqual((estado["elegidos"], estado["errores"], estado["detectados"]), ([], [], []))

    def test_tras_dos_preguntas_de_tema_se_revisa_todo(self):
        # T93: S9 del 23/12: sin temas nombrados, EDÜKA repetía la pregunta sin salida.
        doble = Doble([ficha(), ficha("aclarar", sigue=True), ficha("pista", sigue=True)])
        fines = self.conversar(doble, [TEXTO, "no sé", "ni idea"])
        self.assertEqual([f["politica"] for f in fines[:2]], ["pedir_tema", "pedir_tema"])
        self.assertNotEqual(fines[2]["politica"], "pedir_tema")
        self.assertEqual(doble.detecciones, 1)              # se buscan los errores de verdad, una vez
        self.assertEqual(fines[2]["prueba"]["revision"]["elegidos"], ["todos"])
        self.assertIn("revisas todo lo que ya vieron en clase", json.dumps(doble.pedidos_pluma[-1], ensure_ascii=False))

    def test_con_el_tema_una_sola_busqueda_y_pluma_guia_el_error(self):
        doble = Doble([ficha(), ficha("intento", ["acentuacion"], sigue=True, dice="las tildes")])
        primero, segundo = self.conversar(doble, [TEXTO, "las tildes"])
        self.assertEqual(doble.detecciones, 1)  # el texto se revisa una sola vez, ya con el tema
        self.assertIn("acentuacion = Acentuación", doble.sistemas[0])
        self.assertNotIn("coma = ", doble.sistemas[0])  # solo el tema elegido
        self.assertEqual(len(doble.consultas), 1)
        self.assertEqual(doble.consultas[0], "Acentuación: tilde en palabra aguda; tilde en palabra esdrújula")
        self.assertEqual(segundo["politica"], "pista")  # elegir el tema no es un intento
        self.assertEqual(len(doble.pedidos_pluma), 1)
        pedido = json.dumps(doble.pedidos_pluma[0], ensure_ascii=False)
        self.assertIn("Error actual (trabaja solo este): Acentuación (tilde en palabra aguda)", pedido)
        self.assertIn("Regla: Las palabras agudas llevan tilde", pedido)
        self.assertIn("La palabra es aguda (su sílaba fuerte es la última) y termina en vocal.", pedido)
        self.assertIn("pagina=12", pedido)
        self.assertIn("texto 12", pedido)
        self.assertNotIn("Página 12", pedido)
        self.assertIn("p. 12", segundo["texto"])
        estado = segundo["prueba"]["revision"]
        self.assertEqual(estado["elegidos"], ["acentuacion"])
        self.assertTrue(all(e["respaldo"] == "si" and e["pagina"] == 12 for e in estado["errores"]))

    def test_tema_sin_errores_lo_dice_sin_pluma(self):
        doble = Doble([ficha(), ficha("intento", ["coma"], sigue=True, dice="las comas")])
        _, segundo = self.conversar(doble, [TEXTO, "las comas"])
        self.assertEqual(segundo["texto"].split("\n")[0],
                         "No encontré errores de puntuación: la coma en tu texto. ¿Quieres que revise otro tema?")
        self.assertEqual((doble.pedidos_pluma, doble.consultas), ([], []))

    def test_sin_respaldo_del_manual_el_error_no_se_muestra(self):
        # La búsqueda no trae la teoría de Acentuación: los errores no quedan respaldados (AND) y no se muestran.
        doble = Doble([ficha(), ficha("intento", ["acentuacion"], sigue=True, dice="las tildes")], desde_tema=60)
        _, segundo = self.conversar(doble, [TEXTO, "las tildes"])
        self.assertTrue(segundo["texto"].startswith("No encontré errores de acentuación en tu texto."))
        self.assertEqual(doble.pedidos_pluma, [])
        self.assertTrue(all(e["respaldo"] == "no" for e in segundo["prueba"]["revision"]["errores"]))

    def test_texto_y_tema_en_el_mismo_mensaje_va_directo(self):
        doble = Doble([ficha("revisar", ["acentuacion"], dice="las tildes")])
        fin, = self.conversar(doble, ["Revísame las tildes: " + TEXTO.split(": ", 1)[1]])
        self.assertEqual(fin["politica"], "pista")
        self.assertEqual(len(doble.consultas), 1)
        self.assertEqual(len(doble.pedidos_pluma), 1)

    def test_corregir_todo_felicita_y_guarda_la_revision(self):
        doble = Doble([ficha(), ficha("intento", ["acentuacion"], sigue=True, dice="las tildes"),
                       ficha("intento", sigue=True, corrige=[1, 2, 3, 4])])
        fines = self.conversar(doble, [TEXTO, "las tildes", "mamá, después, película, gustó"])
        ultimo = fines[-1]
        self.assertEqual(ultimo["politica"], "felicitar")
        self.assertIn("Ya no quedan errores de acentuación en tu texto.", ultimo["texto"])
        self.assertIn("revisar otro tema de tu texto", ultimo["texto"])
        self.assertTrue(all(e["estado"] == "resuelto" for e in ultimo["prueba"]["revision"]["errores"]))

    def test_el_tema_adivinado_no_vale(self):
        # El modelo puso un tema que el alumno no nombró: sus «palabras» no están en el mensaje → se pregunta.
        doble = Doble([ficha("revisar", ["acentuacion", "coma"], dice="las tildes")])
        fin, = self.conversar(doble, [TEXTO])
        self.assertEqual(fin["politica"], "pedir_tema")
        doble = Doble([ficha("revisar", ["acentuacion"], dice=None)])
        fin, = self.conversar(doble, [TEXTO])
        self.assertEqual(fin["politica"], "pedir_tema")

    def test_no_habla_de_un_tema_sin_errores_si_otro_si_tiene(self):
        estado = {"por_tema": True, "elegidos": ["coma", "punto-y-coma"], "detectados": ["coma", "punto-y-coma"], "errores": [
            {"tema": "coma", "tipo": "puntuacion", "fragmento": "estudiantes, deben", "correccion": "estudiantes deben",
             "estado": "pendiente", "caso": "coma entre sujeto y verbo", "regla": "x", "clase": "puntuacion"}]}
        nota = revision.nota_revision(estado, ["Los estudiantes, deben estudiar."], "pista", texto_explicito="Los estudiantes, deben estudiar.")
        self.assertNotIn("No encontré errores de puntuación: punto y coma", nota)
        self.assertIn("No nombres la palabra ni el fragmento del error", nota)
        estado["errores"] = []
        nota = revision.nota_revision(estado, [], "pista", texto_explicito="x")
        self.assertIn("No encontré errores de puntuación: la coma en tu texto", nota)

    def test_dato_de_la_tilde_dice_la_letra_final(self):
        self.assertEqual(revision.dato_tilde("aguda", "después"),
                         "La palabra es aguda (su sílaba fuerte es la última) y termina en «s».")
        self.assertIn("termina en vocal", revision.dato_tilde("aguda", "mamá"))
        self.assertIn("termina en «l»", revision.dato_tilde("llana", "árbol"))

    def test_otro_tema_despues_se_busca_una_vez_mas(self):
        doble = Doble([ficha(), ficha("intento", ["acentuacion"], sigue=True, dice="las tildes"),
                       ficha("revisar", ["coma"], dice="las comas"), ficha("revisar", ["acentuacion"], dice="las tildes")])
        self.conversar(doble, [TEXTO, "las tildes", "ahora las comas", "vuelve a las tildes"])
        self.assertEqual(doble.detecciones, 2)  # tildes y comas; volver a las tildes no revisa de nuevo

    def test_caso_de_la_tilde_lo_pone_el_codigo(self):
        errores = revision.verificar("con mi mama", [{"tema": "verbo", "caso": "tilde en palabra llana", "tipo": "tilde",
                                                    "fragmento": "mama", "correccion": "mamá", "regla": "x"}], por_tema=True)
        self.assertEqual((errores[0]["tema"], errores[0]["caso"]), ("acentuacion", "tilde en palabra aguda"))

    def test_si_pluma_no_halla_la_regla_el_error_no_se_marca(self):
        # PLUMA lee las páginas del tema y no encuentra la regla del error: el manual no lo respalda (Y).
        doble = Doble([ficha(), ficha("intento", ["acentuacion"], sigue=True, dice="las tildes")], pluma="[SIN_SOPORTE]")
        _, segundo = self.conversar(doble, [TEXTO, "las tildes"])
        self.assertTrue(segundo["texto"].startswith("Revisé acentuación en tu texto y encontré un punto que el manual"))
        self.assertNotIn("no está en el material", segundo["texto"])
        errores = segundo["prueba"]["revision"]["errores"]
        self.assertEqual([e.get("respaldo") for e in errores], ["no", "si", "si", "si"])

    def test_tras_corregir_uno_se_guia_el_siguiente(self):
        doble = Doble([ficha(), ficha("intento", ["acentuacion"], sigue=True, dice="las tildes"),
                       ficha("explicar", sigue=True, corrige=[1])])
        fines = self.conversar(doble, [TEXTO, "las tildes", "mamá"])
        self.assertEqual(fines[-1]["politica"], "pista")

    def test_esquema_de_la_ficha_lista_los_temas(self):
        import entender
        temas = entender.ESQUEMA["properties"]["revisar_temas"]["items"]["enum"]
        self.assertIn("acentuacion", temas)
        self.assertIn("todos", temas)
        self.assertNotIn("repaso", temas)
        self.assertNotIn("estructura", temas_manual.temas_detectables())


if __name__ == "__main__":
    unittest.main(verbosity=1)

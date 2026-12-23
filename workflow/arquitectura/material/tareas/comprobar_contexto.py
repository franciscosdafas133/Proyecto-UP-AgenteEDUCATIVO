#!/usr/bin/env python3
"""T74–T75 sin red: la capa de contexto.

- La tarea abierta viaja a PLUMA en cualquier política mientras siga sin resolver (no solo en la pista).
- Deja de viajar cuando la tarea se cierra, cuando EDÜKA ya explicó la solución o cuando el alumno abre otra.
- Una frase entre comillas con «(p. N)» que la página no trae pierde la cita, y la traza deja de contarla.
"""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import citas  # noqa: E402
import comprobar_flujo_nuevo as F  # noqa: E402
import comprobar_razonar as R  # noqa: E402
import flujo  # noqa: E402

EJ = "Completa la oración con el verbo entretener en pretérito indefinido: «Nosotros nos ___ toda la tarde con el último capítulo»"
AVISO = "El estudiante tiene un ejercicio sin resolver"
INVENTADA = "Nosotros nos entretuvimos toda la tarde con el último capítulo"
MANUAL = "El año pasado, hubo muchas novedades en el ámbito de la tecnología."


def ficha(quiere, **extra):
    return R.ficha(quiere, **extra)


class Contexto(unittest.TestCase):
    # El arranque y los dobles de comprobar_razonar, sin heredar (ni repetir) sus pruebas.
    setUp, tearDown, correr, conversar = R.Razonar.setUp, R.Razonar.tearDown, R.Razonar.correr, R.Razonar.conversar

    def test_teoria_a_mitad_del_ejercicio_lleva_la_tarea(self):
        doble = R.Secuencia([ficha("ejercicio"), ficha("explicar", sigue_tema=True)])
        self.conversar(doble, [EJ, "qué es un pretérito indefinido?"])
        self.assertIn(AVISO, doble.pedidos[-1])
        self.assertIn("el que planteó en su mensaje anterior", doble.pedidos[-1])
        self.assertIn("no escribas la respuesta de ese ejercicio", doble.pedidos[-1])
        # El texto del alumno no va dentro de las instrucciones del servidor.
        self.assertNotIn("toda la tarde", doble.pedidos[-1].split(AVISO)[1][:400])

    def test_sin_tarea_abierta_no_hay_aviso(self):
        doble = R.Secuencia([ficha("explicar"), ficha("explicar", sigue_tema=True)])
        self.conversar(doble, ["¿qué es un hiato?", "¿y la tilde diacrítica?"])
        self.assertNotIn(AVISO, doble.pedidos[-1])

    def test_la_pista_no_lo_duplica(self):
        doble = R.Secuencia([ficha("ejercicio"), ficha("pista")])
        self.conversar(doble, [EJ, "no capto"])
        self.assertNotIn(AVISO, doble.pedidos[-1])
        self.assertIn("ni des la respuesta del ejercicio", doble.pedidos[-1])

    def test_resuelto_el_ejercicio_ya_no_viaja(self):
        doble = R.Secuencia([ficha("ejercicio"), ficha("intento", respuesta="correcta", motivo="Es la forma de nosotros."),
                             ficha("explicar", sigue_tema=True)])
        self.conversar(doble, [EJ, "Nosotros nos entretuvimos toda la tarde con el último capítulo", "¿y el pretérito anterior?"])
        self.assertNotIn(AVISO, doble.pedidos[-1])

    def test_explicada_la_solucion_ya_no_viaja(self):
        doble = R.Secuencia([ficha("ejercicio"), ficha("pista"), ficha("pista"), ficha("pista"),
                             ficha("explicar", sigue_tema=True)])
        fines = self.conversar(doble, [R.SUJETO, "no capto", "sigo sin verlo", "ni idea", "¿qué es el predicado?"])
        self.assertEqual(fines[3]["politica"], "explicar_solucion")
        self.assertNotIn(AVISO, doble.pedidos[-1])

    def test_otro_ejercicio_reemplaza_al_anterior(self):
        doble = R.Secuencia([ficha("ejercicio"), ficha("ejercicio")])
        self.conversar(doble, [EJ, R.SUJETO])
        self.assertNotIn(AVISO, doble.pedidos[-1])

    def test_ejercicio_lejano_dice_donde_esta(self):
        doble = R.Secuencia([ficha("ejercicio")] + [ficha("explicar", sigue_tema=True)] * 4)
        self.conversar(doble, [EJ, "¿qué es un verbo?", "¿y el modo indicativo?", "¿y el pretérito?", "¿y el indefinido?"])
        self.assertIn("el que planteó hace 4 mensajes suyos", doble.pedidos[-1])

    # ---------- T75: citas comprobadas ----------

    def test_cita_inventada_pierde_la_pagina(self):
        usados = [{"page": 53, "text": "PRETÉRITO INDEFINIDO – yo temí – nosotros/nosotras temimos – ellos temieron"},
                  {"page": 60, "text": MANUAL}]
        cuerpo = (f"La forma es «nos entretuvimos»: «{INVENTADA}». (p. 53)\n\n"
                  "También en «hubo»: «El año pasado, hubo muchas novedades». (p. 60)")
        limpio, quitadas = citas.quitar_sin_respaldo(cuerpo, usados, [EJ])
        self.assertEqual(quitadas, [INVENTADA])
        self.assertNotIn("(p. 53)", limpio)
        self.assertIn(INVENTADA, limpio)                 # el texto queda; solo pierde el respaldo
        self.assertIn("novedades». (p. 60)", limpio)     # la del manual se mantiene

    def test_dos_citas_seguidas_no_dejan_la_frase_inventada_respaldada(self):
        usados = [{"page": 72, "text": "Me dijo de que vendría ✗ Me dijo que vendría ✓"}]
        cuerpo = ("La oración queda «Estamos convencidos de que todos piensan que es lo mejor» (p. 72). "
                  "El manual dice que «Me dijo que vendría» es lo correcto. (p. 72)")
        limpio, quitadas = citas.quitar_sin_respaldo(cuerpo, usados, [])
        self.assertEqual(quitadas, ["Estamos convencidos de que todos piensan que es lo mejor"])
        self.assertIn("es lo mejor». El manual", limpio)          # la frase inventada pierde su cita
        self.assertTrue(limpio.endswith("es lo correcto. (p. 72)"))  # la que sí está en el manual la conserva
        self.assertEqual(citas.frase_citada("Uno. Dos con «x». "), "Dos con «x»")
        self.assertEqual(citas.frase_citada("Va así: «Nos dijo que no iría».\n\n«Otra frase». "), "«Otra frase»")

    def test_cita_del_alumno_o_corta_se_mantiene(self):
        usados = [{"page": 65, "text": "Es incorrecto el gerundio de posterioridad."}]
        cuerpo = "En «Miguel de Unamuno nació en Bilbao muriendo en Salamanca» hay un «gerundio» mal usado. (p. 65)"
        limpio, quitadas = citas.quitar_sin_respaldo(cuerpo, usados, ["¿Está bien? «Miguel de Unamuno nació en Bilbao muriendo en Salamanca.»"])
        self.assertEqual((limpio, quitadas), (cuerpo, []))

    def test_pagina_equivocada_tambien_pierde_la_cita(self):
        usados = [{"page": 60, "text": MANUAL}, {"page": 53, "text": "yo temí"}]
        limpio, quitadas = citas.quitar_sin_respaldo("Ejemplo: «El año pasado, hubo muchas novedades». (p. 53)", usados, [])
        self.assertEqual(len(quitadas), 1)
        self.assertNotIn("(p. 53)", limpio)

    def test_el_cierre_quita_la_cita_y_la_traza_no_la_cuenta(self):
        doble = R.Secuencia([ficha("explicar")], pluma=f"Por ejemplo: «{INVENTADA}» [P1]. Y otra idea [P2].")
        fin = self.conversar(doble, ["¿qué es el pretérito indefinido?"])[-1]
        self.assertNotIn("(p. 1)", fin["texto"])
        self.assertIn("(p. 2)", fin["texto"])
        self.assertEqual([c["page"] for c in fin["traza_pasajes"]["citados"]], [2])
        self.assertEqual(fin["traza_pasajes"]["citas_quitadas"], 1)

    # ---------- T80–T82: método del ejercicio (decisiones del 23/12) ----------

    DOS = "Corrige esta oración: «Estamos convencidos que todos piensan de que es lo mejor»"

    def test_la_primera_ayuda_pide_el_fondo_no_la_regla(self):
        doble = R.Secuencia([ficha("ejercicio")])
        self.conversar(doble, [self.DOS])
        self.assertIn("Tampoco digas la regla que lo corrige", doble.pedidos[-1])
        self.assertIn("Nombra el fondo del problema", doble.pedidos[-1])

    def test_la_ayuda_2_es_otro_ejemplo(self):
        doble = R.Secuencia([ficha("ejercicio"), ficha("pista")])
        self.conversar(doble, [self.DOS, "no sé"])
        self.assertIn("Dale otro ejemplo parecido que no sea su caso", doble.pedidos[-1])

    def test_avance_felicita_y_el_conteo_empieza_de_nuevo(self):
        parcial = ficha("intento", respuesta="parcial", motivo="Corregiste «convencidos de que».",
                        falta="falta el otro error", avanza=True)
        doble = R.Secuencia([ficha("ejercicio"), parcial, ficha("pista"), ficha("pista"), ficha("pista")])
        fines = self.conversar(doble, [self.DOS, "estamos convencidos de que todos piensan de que es lo mejor",
                                       "no sé", "no entiendo", "ni idea"])
        self.assertIn("felicitándolo por eso", doble.pedidos[1])
        # Tras el avance hay otras 3 veces: guía en el 3.º y 4.º mensaje, explica en el 5.º (no en el 4.º).
        self.assertEqual([f["politica"] for f in fines[1:]], ["pista", "pista", "pista", "explicar_solucion"])

    def test_sin_avance_cuenta_como_un_intento_mas(self):
        parcial = ficha("intento", respuesta="parcial", motivo="Corregiste «convencidos de que».", avanza=False)
        doble = R.Secuencia([ficha("ejercicio"), parcial, ficha("pista"), ficha("pista")])
        fines = self.conversar(doble, [self.DOS, "estamos convencidos de que todos piensan de que es lo mejor",
                                       "no sé", "no entiendo"])
        self.assertEqual(fines[-1]["politica"], "explicar_solucion")

    def test_avanza_solo_vale_en_una_parcial(self):
        import entender
        self.assertFalse(entender.validar({"quiere": "intento", "respuesta": "incorrecta", "avanza": True}, "x")["avanza"])
        self.assertTrue(entender.validar({"quiere": "intento", "respuesta": "parcial", "avanza": True}, "x")["avanza"])
        self.assertIn("avanza", entender.ESQUEMA["properties"])

    # ---------- T86: tope de seguridad ----------

    def test_mensaje_casi_igual_no_avanza(self):
        parcial = ficha("intento", respuesta="parcial", motivo="Corregiste una parte.", avanza=True)
        doble = R.Secuencia([ficha("ejercicio"), parcial, parcial, ficha("pista"), ficha("pista")])
        fines = self.conversar(doble, [self.DOS, "estamos convencidos de que todos piensan de que es lo mejor",
                                       "estamos convencidos de que todos piensan de que es lo mejor.", "no sé", "ni idea"])
        # El 3.º mensaje repite el 2.º: no reinicia el conteo; el 5.º ya es la 3.ª vez y se explica.
        self.assertEqual(fines[-1]["politica"], "explicar_solucion")

    def test_tope_de_avances_por_ejercicio(self):
        parcial = ficha("intento", respuesta="parcial", motivo="Una parte más.", avanza=True)
        respuestas = ["convencidos de que", "piensan que", "es lo mejor", "todos piensan"]
        doble = R.Secuencia([ficha("ejercicio")] + [parcial] * 4 + [ficha("pista"), ficha("pista")])
        fines = self.conversar(doble, [self.DOS, *respuestas, "no sé", "ni idea"])
        # 3 avances reinician el conteo; el 4.º ya cuenta como intento, y con «no sé» y «ni idea» se explica.
        self.assertEqual(fines[-1]["politica"], "explicar_solucion")

    # ---------- T87: el juez lee el manual ----------

    def test_con_ejercicio_abierto_entender_lee_la_teoria(self):
        import entender
        doble = R.Secuencia([ficha("ejercicio"), ficha("intento", respuesta="incorrecta")])
        pedidos = []
        original = entender.pedido
        entender.pedido = lambda *a, **k: pedidos.append(original(*a, **k)) or pedidos[-1]
        try:
            self.conversar(doble, [self.DOS, "estamos convencidos que todos piensan que es lo mejor"])
        finally:
            entender.pedido = original
        self.assertNotIn("<<<MANUAL", pedidos[0])          # al abrir el ejercicio aún no hay páginas leídas
        self.assertIn("<<<MANUAL (teoría de este ejercicio)>>>", pedidos[1])
        self.assertIn("(p. ", pedidos[1])

    def test_sin_tarea_no_va_el_manual(self):
        import entender
        self.assertNotIn("<<<MANUAL", entender.pedido([{"role": "user", "content": "hola"}], None, "", ""))
        self.assertIn("el manual manda", entender.sistema())

    # ---------- T89: retos del banco ----------

    ITEMS = [{"id": "a1", "tema": "acentuacion", "formato": "texto", "enunciado": "Escribe la palabra con su tilde.",
              "texto": "arbol", "campos": [{"id": "0", "etiqueta": "Tu respuesta", "opciones": []}],
              "soluciones": [{"0": "árbol"}], "explicacion": "Es grave terminada en l: lleva tilde."},
             {"id": "a2", "tema": "acentuacion", "formato": "texto", "enunciado": "Escribe la palabra con su tilde.",
              "texto": "lapiz", "campos": [{"id": "0", "etiqueta": "Tu respuesta", "opciones": []}],
              "soluciones": [{"0": "lápiz"}], "explicacion": "Es grave terminada en z: lleva tilde."}]

    def banco(self, items=None, falla=False):
        import quiz_practico
        original = quiz_practico.banco_aprobado

        def falso(tema):
            if falla:
                raise OSError("sin red")
            return list(self.ITEMS if items is None else items) if tema == "acentuacion" else []
        quiz_practico.banco_aprobado = falso
        self.addCleanup(lambda: setattr(quiz_practico, "banco_aprobado", original))

    def test_practicar_saca_el_reto_del_banco_tal_cual(self):
        self.banco(items=self.ITEMS[:1])
        doble = R.Secuencia([ficha("quiz", seccion="acentuacion:reglas-generales-de-acentuacion")])
        fin = self.conversar(doble, ["quiero practicar tildes"])[-1]
        self.assertTrue(fin["texto"].startswith("Reto: Escribe la palabra con su tilde."), fin["texto"])
        self.assertIn("arbol", fin["texto"])
        self.assertNotIn("árbol", fin["texto"])                  # la clave no se muestra
        self.assertEqual(doble.llamadas_llm, 1)                   # solo ENTENDER: el reto no lo escribe PLUMA
        self.assertEqual(fin["prueba"]["flujo"]["reto"]["id"], "a1")

    def test_la_respuesta_al_reto_se_juzga_con_la_clave(self):
        import entender
        self.banco(items=self.ITEMS[:1])
        pedidos = []
        original = entender.pedido
        entender.pedido = lambda *a, **k: pedidos.append(original(*a, **k)) or pedidos[-1]
        self.addCleanup(lambda: setattr(entender, "pedido", original))
        doble = R.Secuencia([ficha("quiz", seccion="acentuacion:reglas-generales-de-acentuacion"),
                             ficha("intento", respuesta="incorrecta")])
        self.conversar(doble, ["quiero practicar tildes", "arbol"])
        self.assertIn("<<<CLAVE DEL RETO", pedidos[1])
        self.assertIn("árbol", pedidos[1])
        self.assertNotIn("árbol", doble.pedidos[-1])              # PLUMA no recibe la clave

    def test_no_repite_un_reto_ya_visto(self):
        self.banco()
        doble = R.Secuencia([ficha("quiz", seccion="acentuacion:reglas-generales-de-acentuacion")] * 2)
        fines = self.conversar(doble, ["quiero practicar tildes", "otro reto de tildes"])
        self.assertEqual({f["prueba"]["flujo"]["reto"]["id"] for f in fines}, {"a1", "a2"})

    def test_banco_caido_responde_como_antes(self):
        self.banco(falla=True)
        doble = R.Secuencia([ficha("quiz", seccion="acentuacion:reglas-generales-de-acentuacion")])
        fin = self.conversar(doble, ["quiero practicar tildes"])[-1]
        self.assertFalse(fin["texto"].startswith("Reto:"))
        self.assertEqual(doble.llamadas_llm, 2)                   # PLUMA responde, como antes de T89

    # ---------- T88: juez aparte ----------

    def con_juez(self, veredicto=None, falla=False):
        """Enciende el juez y lo contesta un doble: guarda su pedido y devuelve `veredicto`."""
        import config
        import juez
        viejo, original = config.JUEZ, juez.juzgar
        config.JUEZ = True
        pedidos = []

        def falso(tarea, respuestas, llamar, manual="", clave=""):
            pedidos.append({"tarea": tarea, "respuestas": respuestas, "manual": manual, "clave": clave})
            actual = veredicto.pop(0) if isinstance(veredicto, list) else veredicto
            return None if falla else juez.validar(actual)
        juez.juzgar = falso
        self.addCleanup(lambda: (setattr(config, "JUEZ", viejo), setattr(juez, "juzgar", original)))
        return pedidos

    def test_el_juez_decide_sobre_la_ficha(self):
        pedidos = self.con_juez({"respuesta": "incorrecta", "motivo": None, "falta": None, "avanza": False})
        # ENTENDER se equivoca («correcta»); el juez, que lee el ejercicio, dice «incorrecta»: no se felicita.
        doble = R.Secuencia([ficha("ejercicio"), ficha("intento", respuesta="correcta", motivo="Bien.")])
        fines = self.conversar(doble, [self.DOS, "estamos convencidos que todos piensan de que es lo mejor"])
        self.assertEqual(fines[-1]["politica"], "pista")
        self.assertEqual(len(pedidos), 1)
        self.assertIn("Estamos convencidos que", pedidos[0]["tarea"])
        self.assertEqual(pedidos[0]["respuestas"], ["estamos convencidos que todos piensan de que es lo mejor"])

    def test_el_juez_suma_las_respuestas_del_ejercicio(self):
        pedidos = self.con_juez([{"respuesta": "parcial", "motivo": "El primero.", "falta": "el otro", "avanza": True},
                                 {"respuesta": "correcta", "motivo": "Corregiste los dos.", "falta": None, "avanza": False}])
        doble = R.Secuencia([ficha("ejercicio"), ficha("intento", respuesta="parcial", avanza=True),
                             ficha("intento", respuesta="parcial")])
        fines = self.conversar(doble, [self.DOS, "convencidos de que", "y piensan que"])
        self.assertEqual(pedidos[-1]["respuestas"], ["convencidos de que", "y piensan que"])
        self.assertEqual(fines[-1]["politica"], "felicitar")

    def test_juez_caido_queda_entender(self):
        self.con_juez(falla=True)
        doble = R.Secuencia([ficha("ejercicio"), ficha("intento", respuesta="correcta", motivo="Bien hecho.")])
        fines = self.conversar(doble, [self.DOS, "estamos convencidos de que todos piensan que es lo mejor"])
        self.assertEqual(fines[-1]["politica"], "felicitar")

    def test_sin_ejercicio_no_hay_juez(self):
        pedidos = self.con_juez({"respuesta": "correcta", "motivo": "x", "falta": None, "avanza": False})
        doble = R.Secuencia([ficha("explicar"), ficha("explicar", sigue_tema=True)])
        self.conversar(doble, ["¿qué es un hiato?", "¿y un diptongo?"])
        self.assertEqual(pedidos, [])

    def test_el_juez_ve_que_pedir_la_solucion_no_es_un_intento(self):
        # S12 del 23/12: ENTENDER leyó «dame la respuesta» como intento y, con dos, se explicó antes de tiempo.
        self.con_juez([{"respuesta": "pide_solucion", "motivo": None, "falta": None, "avanza": False}] * 3)
        doble = R.Secuencia([ficha("ejercicio")] + [ficha("intento", respuesta="incorrecta")] * 3)
        fines = self.conversar(doble, [R.SUJETO, "dame la respuesta", "dame la respuesta", "dímela ya"])
        self.assertEqual([f["politica"] for f in fines[1:]], ["pista", "pista", "pista"])

    def test_validar_del_juez(self):
        import juez
        self.assertIsNone(juez.validar({"respuesta": "quizá"}))
        self.assertEqual(juez.validar({"respuesta": "incorrecta", "motivo": "x", "falta": "y", "avanza": True}),
                         {"respuesta": "incorrecta", "motivo": None, "falta": None, "avanza": False})
        self.assertIn("<<<CLAVE VERIFICADA", juez.pedido("t", ["a"], clave="árbol"))
        self.assertEqual(juez.validar({"respuesta": "pide_ayuda"})["quiere"], "pista")
        self.assertNotIn("<<<CLAVE", juez.pedido("t", ["a"]))

    # ---------- T92–T93 ----------

    def test_la_felicitacion_solo_cita_la_regla_de_la_tilde(self):
        tildes = [{"palabra": "ultimo", "correcta": "último"}]
        doble = R.Secuencia([ficha("ejercicio"), ficha("intento", respuesta="correcta", motivo="Es la forma de nosotros.",
                                                     tildes=tildes)])
        fin = self.conversar(doble, [R.EJ, "Nosotros nos entretuvimos toda la tarde con el ultimo capitulo"])[-1]
        antes, nota = fin["texto"].split("Un detalle de ortografía")
        self.assertNotIn("(p.", antes)                      # la felicitación no cita
        self.assertIn("(p. 12)", nota)                      # la regla de la tilde sí

    def test_dos_preguntas_de_tema_y_se_revisa_todo(self):
        preg = flujo.PREGUNTA_TEMA
        hilo = [{"role": "user", "content": "texto"}, {"role": "assistant", "content": preg},
                {"role": "user", "content": "no sé"}, {"role": "assistant", "content": preg},
                {"role": "user", "content": "ni idea"}]
        self.assertEqual(flujo.preguntas_de_tema(hilo), 2)
        self.assertEqual(flujo.preguntas_de_tema(hilo[:3]), 1)
        self.assertGreaterEqual(flujo.MAX_PREGUNTAS_TEMA, flujo.preguntas_de_tema(hilo))

    # ---------- E11 del 23/12: sin soporte dentro de un ejercicio ----------

    def test_en_un_ejercicio_no_se_dice_que_el_tema_no_esta(self):
        import responder_pluma as RP
        doble = R.Secuencia([ficha("ejercicio"), ficha("intento", respuesta="incorrecta")], pluma="[SIN_SOPORTE]")
        fines = self.conversar(doble, [self.DOS, "estamos convencidos que todos piensan de que es lo mejor"])
        self.assertIn("No uses [SIN_SOPORTE]", doble.pedidos[-1])
        self.assertNotIn(RP.FRASE_SIN_SOPORTE, fines[-1]["texto"])
        self.assertTrue(fines[-1]["texto"].startswith(RP.FRASE_SEGUIR_EJERCICIO))

    def test_fuera_de_un_ejercicio_sin_soporte_sigue_igual(self):
        import responder_pluma as RP
        doble = R.Secuencia([ficha("explicar")], pluma="[SIN_SOPORTE]")
        fin = self.conversar(doble, ["¿quién ganó el mundial?"])[-1]
        self.assertTrue(fin["texto"].startswith(RP.FRASE_SIN_SOPORTE))


if __name__ == "__main__":
    unittest.main()

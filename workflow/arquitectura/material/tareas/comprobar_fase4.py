"""Pruebas sin red de la Fase 4 «un cerebro, un plan, un vigilante» (documentacion/ia-decide/tareas.md, T33-T39).
No llaman a OpenAI.

Los casos son propios (no los del banco de pruebas, que es privado). Cada uno sale de una falla real de la ronda 3 del
banco (28/12/2026) o de la prueba con el programa real de esa noche.

T33. El respaldo de la pista de un texto no dice «no encontré errores» si hay errores pendientes.
T35. El mismo error propuesto por las dos pasadas del detector queda una sola vez.
T36. Si la IA lee que corrigió un error y no está escrito, lo encontró (se le pide escribirlo); no es un intento fallido.
T37. En una pista se tapan solo las palabras de errores pendientes, no todas las que escribió sin tilde.
T38. Una búsqueda cuya primera página es un ejercicio de un tema sin teoría (las letras) no tumba el turno.
"""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

os.environ["PLUMA_SIN_RED"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import agente  # noqa: E402
import flujo  # noqa: E402
import revision  # noqa: E402


def error(fragmento: str, correccion: str, tipo: str = "tilde", tema: str = "acentuacion", estado: str = "pendiente") -> dict:
    return {"fragmento": fragmento, "correccion": correccion, "tipo": tipo, "tema": tema, "estado": estado,
            "respaldo": "si", "caso": "tilde", "pagina": 12}


def revision_con(*errores: dict) -> dict:
    return {"por_tema": True, "elegidos": ["acentuacion", "coma"], "detectados": ["acentuacion", "coma"], "huella": "h",
            "fecha": "2027-02-13", "errores": [dict(e) for e in errores]}


class T33RespaldoConTemas(unittest.TestCase):
    def test_con_los_temas_del_error_no_dice_que_no_hay_errores(self):
        # Sin fecha, la de hoy (antes del curso) no tiene temas vistos: sin los temas, todo quedaba oculto.
        actual = error("despues", "después")
        texto = agente.pista_de_respaldo({"errores": [actual], "temas": ["acentuacion"]})
        self.assertNotIn("no encontré errores", texto)

    def test_la_guardia_de_un_texto_arma_el_respaldo_con_sus_temas(self):
        estado = revision_con(error("voley", "vóley"), error("Despues", "Después"))
        estado["texto"] = "Ayer jugamos voley. Despues comimos."
        guardia = flujo.guardia_de_revision(estado, ["revisa las tildes: Ayer jugamos voley. Despues comimos."], "después lleva tilde")
        self.assertNotIn("no encontré errores", guardia["respaldo"])


class T35SinRepetidos(unittest.TestCase):
    def test_la_misma_coma_con_otro_tema_o_correccion_queda_una_vez(self):
        a = error("grave, Las fábricas", "grave. Las fábricas", tipo="puntuacion", tema="punto")
        b = error("grave, Las", "grave; Las", tipo="puntuacion", tema="punto_y_coma")
        self.assertEqual(revision.sin_repetidos([a, b]), [a])

    def test_errores_distintos_siguen(self):
        a = error("dificil", "difícil")
        b = error("dificil y", "dificil, y", tipo="puntuacion", tema="coma")       # otro tipo en el mismo lugar
        c = error("examenes", "exámenes")
        self.assertEqual(revision.sin_repetidos([a, b, c]), [a, b, c])

    def test_las_dos_pasadas_del_detector_se_unen_sin_repetir(self):
        original, antes = revision.detectar, revision.config.DETECCIONES_TEXTO
        respuestas = iter([[error("grave, Las", "grave; Las", tipo="puntuacion", tema="punto_y_coma")],
                           [error("grave, Las fábricas", "grave. Las fábricas", tipo="puntuacion", tema="punto")]])
        revision.detectar = lambda *a, **k: next(respuestas)
        revision.config.DETECCIONES_TEXTO = 2
        try:
            self.assertEqual(len(revision.detectar_varias("texto", None)), 1)
        finally:
            revision.detectar, revision.config.DETECCIONES_TEXTO = original, antes


class T36EncontrarConSusPalabras(unittest.TestCase):
    def test_lo_dice_con_sus_palabras_y_no_lo_escribe(self):
        previo = revision_con(error("clase, el", "clase el", tipo="puntuacion", tema="coma"))
        lectura = {"accion": "responde_ejercicio", "texto_revision": [{"n": 1, "hizo": "corrige"}]}
        ficha = flujo.ficha_de_lectura(lectura, "la coma despues de clase no va", previo)
        self.assertEqual(ficha["respuesta"], "correcta")       # lo encontró: se le reconoce y se le pide escribirlo
        self.assertEqual(ficha["corrige"], [])                 # pero no queda corregido
        self.assertEqual(len(ficha["sin_confirmar"]), 1)

    def test_si_lo_escribe_queda_corregido(self):
        previo = revision_con(error("dificil", "difícil"))
        lectura = {"accion": "responde_ejercicio", "texto_revision": [{"n": 1, "hizo": "corrige"}]}
        ficha = flujo.ficha_de_lectura(lectura, "difícil", previo)
        self.assertEqual(ficha["corrige"], [1])


class T37TaparSoloPendientes(unittest.TestCase):
    def test_solo_las_palabras_de_errores_pendientes(self):
        textos = ["revisa mi parrafo porfa: la oracion dice que el examen es dificil"]
        formas = revision.formas_pendientes(textos, [error("dificil", "difícil"), error("oracion", "oración", estado="resuelto")])
        self.assertEqual(formas, {"dificil": "dificil"})
        self.assertEqual(revision.tapar_tildes("En tu párrafo, la oración con «difícil»…", formas),
                         "En tu párrafo, la oración con «dificil»…")

    def test_sin_errores_no_tapa_nada(self):
        self.assertEqual(revision.formas_pendientes(["mi parrafo"], []), {})
        self.assertIsNone(agente._tapar("pista", [{"role": "user", "content": "mi parrafo"}], None, None))


class T38TemaSinTeoria(unittest.TestCase):
    def test_un_ejercicio_sin_pagina_de_teoria_no_tumba_la_busqueda(self):
        import temas_manual
        original = temas_manual.paginas
        temas_manual.paginas = lambda: {127: {"tema": "letras", "tipo": "ejercicio"}, 12: {"tema": "acentuacion", "tipo": "teoria"}}
        try:
            ancho = [{"passage_id": "a", "page": 127, "title": "", "text": "b y v", "score": 0.7}]
            self.assertEqual([p["page"] for p in flujo.emparejar({"quiere": "explicar"}, ancho, 5)], [127])
        finally:
            temas_manual.paginas = original


if __name__ == "__main__":
    unittest.main()

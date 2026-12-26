#!/usr/bin/env python3
"""Comprueba el manejo de página impresa en el tutor, sin red y sin modelo."""

from __future__ import annotations

import json
import os
import re
import sys
import unittest
from pathlib import Path

os.environ["PLUMA_SIN_RED"] = "1"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import agente  # noqa: E402
import config  # noqa: E402
import entender  # noqa: E402
import flujo  # noqa: E402
import pagina_impresa as PI  # noqa: E402
import responder_pluma as RP  # noqa: E402

CORPUS_RUTA = ROOT / "extraido" / "corpus-grafo.jsonl"


def cargar_corpus() -> dict[str, dict]:
    return {
        fila["id"]: fila
        for ln in CORPUS_RUTA.read_text(encoding="utf-8").splitlines()
        if ln.strip()
        for fila in [json.loads(ln)]
    }


class TestPaginaImpresa(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.corpus = cargar_corpus()

    def setUp(self):
        self.orig_indice = RP.indice
        self.orig_recuperar = RP.recuperar
        self.orig_pedir_flujo = RP.pedir_flujo
        self.orig_config = (config.FLUJO, config.PISO, config.K_PASAJES)
        RP.indice = lambda: {"corpus": self.corpus, "version_indice": "prueba"}
        RP._cache_busqueda.clear()

    def tearDown(self):
        RP.indice = self.orig_indice
        RP.recuperar = self.orig_recuperar
        RP.pedir_flujo = self.orig_pedir_flujo
        config.FLUJO, config.PISO, config.K_PASAJES = self.orig_config
        RP._cache_busqueda.clear()

    def test_corpus_completo_y_testigos(self):
        self.assertEqual(len(self.corpus), 152)
        for fila in self.corpus.values():
            self.assertEqual(PI.a_impresa(fila["page"]), fila["page_impresa"])
            self.assertEqual(PI.a_pdf(fila["page_impresa"]), fila["page"])

        por_titulo = lambda trozo: next(f for f in self.corpus.values() if trozo in f["title"])
        self.assertEqual(PI.a_impresa(por_titulo("ESTRUCTURA DE PÁRRAFO ANALIZANTE")["page"]), 3)
        self.assertEqual(PI.a_impresa(por_titulo("TILDE DIACRÍTICA")["page"]), 10)
        self.assertEqual(PI.a_impresa(por_titulo("EJERCICIOS DE REPASO")["page"]), 141)

        for mala in (-1, 0, 1, 2, 3, 4, 157, 200, True):
            self.assertIsNone(PI.a_impresa(mala))
        for mala in (-1, 0, 153, 155, 200, False):
            self.assertIsNone(PI.a_pdf(mala))

    def test_pregunta_del_alumno_a_pdf_y_exclusiones(self):
        self.assertEqual(PI.pregunta_a_pdf("¿qué dice la página 11?"), "¿qué dice la página 15?")
        self.assertEqual(PI.pregunta_a_pdf("no entiendo la p. 11"), "no entiendo la p. 15")
        self.assertEqual(PI.pregunta_a_pdf("Explícame las pp. 8–10 del manual."), "Explícame las pp. 12–14 del manual.")
        self.assertEqual(PI.paginas_pedidas("¿qué dice la página 10?"), [14])
        self.assertEqual(PI.paginas_pedidas("Explícame las pp. 8–10 del manual."), [12, 13, 14])

        # Páginas fuera de rango impreso (153–156 no existen impresas): no se convierten ni se piden como PDF.
        for fuera in ("¿qué dice la página 0?", "¿qué dice la página 153?", "¿qué dice la página 155?", "¿qué dice la p. 200?"):
            self.assertEqual(PI.pregunta_a_pdf(fuera), fuera)
            self.assertEqual(PI.paginas_pedidas(fuera), [])

        # Citas de otros libros y referencias bibliográficas intactas.
        for ajena in (
            "¿Está bien la cita (Vargas Llosa, 2010, p. 45)?",
            "Según Vargas Llosa (2010), p. 45, la novela cambia.",
            "En (RAE, p. 45) aparece otra definición.",
            "¿Qué dice la página 11 del libro Don Quijote?",
            "No entiendo la página 11 de mi ensayo.",
            "Revisa la página 11 de la novela.",
        ):
            self.assertEqual(PI.pregunta_a_pdf(ajena), ajena)
            self.assertEqual(PI.paginas_pedidas(ajena), [])

        # Citas textuales del alumno intactas.
        con_cita = "Corrige esta oración: «En la página 11 se dice que no había problemas»."
        self.assertEqual(PI.pregunta_a_pdf(con_cita), con_cita)
        self.assertEqual(PI.paginas_pedidas(con_cita), [])

        # Párrafos del alumno intactos (3+ oraciones o >= 200 caracteres).
        parrafo = (
            "La lectura académica mejora la escritura universitaria. "
            "En la página 11 del informe se describe el avance del ciclo. "
            "Por eso conviene practicar todos los días."
        )
        self.assertEqual(PI.pregunta_a_pdf(parrafo), parrafo)
        self.assertEqual(PI.paginas_pedidas(parrafo), [])

        # Pedido de revisión con párrafo pegado: solo se traduce el pedido antes de «:», nunca el párrafo.
        con_pedido = "Revisa mi párrafo según la página 3: En la página 11 del texto hay comas mal puestas."
        self.assertEqual(
            PI.pregunta_a_pdf(con_pedido),
            "Revisa mi párrafo según la página 7: En la página 11 del texto hay comas mal puestas.",
        )

        # Texto adjunto intacto.
        con_adj = "¿Qué dice la página 10?\n\n<<<ARCHIVO ADJUNTO: ensayo.pdf>>>\nEn la página 11 del ensayo.\n<<<FIN ARCHIVO ADJUNTO>>>"
        self.assertEqual(
            PI.pregunta_a_pdf(con_adj),
            "¿Qué dice la página 14?\n\n<<<ARCHIVO ADJUNTO: ensayo.pdf>>>\nEn la página 11 del ensayo.\n<<<FIN ARCHIVO ADJUNTO>>>",
        )

    def test_entender_flujo_main_y_agente_sin_doble_conversion(self):
        mensajes = [
            {"role": "user", "content": "¿Qué dice la página 10?"},
            {"role": "assistant", "content": "La tilde diacrítica está en (p. 14)."},
            {"role": "user", "content": "No entiendo la p. 11"},
        ]
        # entender.pedido convierte preguntas del alumno, nunca turnos de EDÜKA.
        pedido = entender.pedido(mensajes, None)
        self.assertIn("¿Qué dice la página 14?", pedido)
        self.assertIn("No entiendo la p. 15", pedido)
        self.assertIn("EDÜKA: La tilde diacrítica está en (p. 14).", pedido)
        self.assertNotIn("página 18", pedido)
        self.assertEqual(entender.minima("¿Qué dice la página 10?")["consultas"], ["¿Qué dice la página 14?"])

        # responder_pluma.buscar y preparar: trae PDF 14 y no toca el adjunto.
        RP.recuperar = lambda consulta, k=5: [
            {"passage_id": "material-nivelacion-2027-0:p5:0001", "page": 5, "title": "Párrafo", "text": "x", "score": 0.4}
        ]
        hallados = RP.buscar("¿Qué dice la página 10?")
        self.assertEqual(hallados[0]["page"], 14)
        self.assertIn("TILDE DIACRÍTICA", hallados[0]["title"])

        prep = RP.preparar(
            [{"role": "user", "content": "¿Qué dice la página 10?"}],
            hallados,
            adjunto={"nombre": "ensayo.txt", "tipo": "texto", "texto": "En la página 11 de mi ensayo escribí esto."},
        )
        volcado = json.dumps(prep["contenidos"], ensure_ascii=False)
        self.assertIn("¿Qué dice la página 14?", volcado)
        self.assertIn("En la página 11 de mi ensayo escribí esto.", volcado)
        self.assertNotIn("página 18", volcado)

        # flujo.buscar_ancho y preparar: trae PDF 14 aunque consultas no diga el número, y no suma +4 dos veces.
        config.FLUJO, config.PISO, config.K_PASAJES = "nuevo", "0.40", 5
        ficha_sin_num = {"consultas": ["acentuación"], "seccion": None, "quiere": "explicar", "sigue_tema": False}
        pasajes_a, parecido_a, _ = flujo.buscar_ancho(ficha_sin_num, {"pasajes": []}, paginas_pedidas=PI.paginas_pedidas("¿Qué dice la página 10?"))
        self.assertEqual(pasajes_a[0]["page"], 14)
        self.assertEqual(parecido_a, 1.0)

        ficha_con_pdf = {"consultas": ["página 14 del manual"], "seccion": None, "quiere": "explicar", "sigue_tema": False}
        pasajes_b, _, _ = flujo.buscar_ancho(ficha_con_pdf, {"pasajes": []})
        self.assertEqual(pasajes_b[0]["page"], 14)
        self.assertNotEqual(pasajes_b[0]["page"], 18)

        prep_flujo = flujo.preparar(
            [{"role": "user", "content": "¿Qué dice la página 10?"}],
            ficha_con_pdf,
            pasajes_b,
            "explicar",
            True,
            "",
            None,
        )
        self.assertIn("¿Qué dice la página 14?", json.dumps(prep_flujo["contenidos"], ensure_ascii=False))

        # agente.fluir y agente.buscar: precarga PDF 14, envía página 14 y buscar_manual("página 14") no duplica.
        capturado = {}

        def falso_stream(body):
            capturado["contents"] = body["contents"]
            yield {"text": "En esa página se explica la tilde diacrítica [P1]."}
            yield {"fin": "STOP", "uso": {}}

        RP.pedir_flujo = falso_stream
        config.FLUJO = "agente"
        list(agente.fluir({"messages": [{"role": "user", "content": "¿Qué dice la página 10?"}], "prueba": {}}))
        texto_agente = json.dumps(capturado["contents"], ensure_ascii=False)
        self.assertIn("¿Qué dice la página 14?", texto_agente)
        self.assertIn("[P1] página 14", texto_agente)
        self.assertNotIn("página 18", texto_agente)

        usados = []
        bloque = agente.buscar("página 14", usados, False)
        self.assertIn("[P1] página 14", bloque)
        self.assertEqual(usados[0]["page"], 14)

    def test_modelo_no_ve_titulo_pagina_impresa_contradictorio(self):
        for fila in self.corpus.values():
            self.assertFalse(re.fullmatch(r"Página\s+\d+", RP.titulo_visible(fila["title"])))
            self.assertFalse(re.search(r"\bPágina\s+\d+\b", flujo.titulo_para_modelo(fila)))
        sin_enc = next(f for f in self.corpus.values() if f["page"] == 9)
        self.assertEqual(sin_enc["title"], "Página 5")
        bloque = agente._bloque([sin_enc], 1)
        self.assertIn("[P1] página 9", bloque)
        self.assertNotIn("Página 5", bloque)


if __name__ == "__main__":
    unittest.main()

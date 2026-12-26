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


def _texto_partes(msg: dict) -> str:
    return "".join(str(p.get("text") or "") for p in msg.get("parts") or [])


class TestPaginaImpresa(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.corpus = cargar_corpus()
        cls.id_por_pagina = {fila["page"]: pid for pid, fila in cls.corpus.items()}

    def setUp(self):
        self.orig_indice = RP.indice
        self.orig_pedir_flujo = RP.pedir_flujo
        self.orig_config = (config.FLUJO, config.PISO, config.K_PASAJES, config.JUEZ)
        RP.indice = lambda: {"corpus": self.corpus, "version_indice": "prueba"}
        RP._cache_busqueda.clear()
        config.FLUJO = "agente"
        config.JUEZ = False

    def tearDown(self):
        RP.indice = self.orig_indice
        RP.pedir_flujo = self.orig_pedir_flujo
        config.FLUJO, config.PISO, config.K_PASAJES, config.JUEZ = self.orig_config
        RP._cache_busqueda.clear()

    def _correr_agente(self, messages: list[dict], prueba: dict | None = None) -> tuple[list[dict], list[dict]]:
        capturado: list[dict] = []

        def falso_stream(body):
            capturado.append(body)
            yield {"text": "Respuesta de prueba [P1]."}
            yield {"fin": "STOP", "uso": {}}

        RP.pedir_flujo = falso_stream
        eventos = list(agente.fluir({"messages": messages, "prueba": prueba or {}}))
        return capturado[0]["contents"], eventos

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

    def test_paginas_en_texto_patron_amplio_y_adjunto(self):
        casos = [
            ("p. 11", [11]),
            ("p.11", [11]),
            ("pp. 10–12", [10, 11, 12]),
            ("pag 11", [11]),
            ("pág 11", [11]),
            ("págs 10 y 11", [10, 11]),
            ("pg 11", [11]),
            ("página 11", [11]),
            ("páginas 10 a 12", [10, 11, 12]),
            ("hoja 11", [11]),
            ("página número 11", [11]),
            ("página n.º 11", [11]),
            ("página: 11", [11]),
            ("Hola. No entiendo la página 11. ¿Me ayudas?", [11]),
            ("la página 11 del libro", [11]),
            ("página 10 y 11", [10, 11]),
            ("¿qué dice la página 153?", [153]),
        ]
        for texto, esperado in casos:
            with self.subTest(texto=texto):
                self.assertEqual(PI.paginas_en_texto(texto), esperado)

        con_adjunto = (
            "¿Qué dice la página 10?\n\n"
            "<<<ARCHIVO ADJUNTO: ensayo.pdf>>>\nEn la página 11 del ensayo.\n<<<FIN ARCHIVO ADJUNTO>>>"
        )
        self.assertEqual(PI.paginas_en_texto(con_adjunto), [10])
        solo_adjunto = "Revisa mi ensayo\n\n<<<ARCHIVO ADJUNTO: ensayo.pdf>>>\nEn la página 11.\n<<<FIN ARCHIVO ADJUNTO>>>"
        self.assertEqual(PI.paginas_en_texto(solo_adjunto), [])

    def test_agente_cada_forma_del_informe_con_modelo_simulado(self):
        casos = [
            ("pag 11", [11], [15]),
            ("pág 11", [11], [15]),
            ("Hola. No entiendo la página 11. ¿Me ayudas?", [11], [15]),
            ("¿Qué dice la página 11 del libro?", [11], [15]),
            ("No entiendo la página número 11", [11], [15]),
            ("No entiendo la hoja 11", [11], [15]),
            ("Explícame la página 10 y 11", [10, 11], [14, 15]),
            ("¿Qué dice la p. 11?", [11], [15]),
            ("Explícame las pp. 10–12", [10, 11, 12], [14, 15]),
            ("No entiendo la pg 11", [11], [15]),
            ("Mira págs 10 y 11", [10, 11], [14, 15]),
            ("No entiendo la página n.º 11", [11], [15]),
            ("Mira página: 11", [11], [15]),
            ("Lee de la página 10 a 12", [10, 11, 12], [14, 15]),
        ]
        for mensaje, impresas, pdfs_cargadas in casos:
            with self.subTest(mensaje=mensaje):
                contents, _ = self._correr_agente([{"role": "user", "content": mensaje}])
                texto_usuario = _texto_partes(contents[0])
                nota = _texto_partes(contents[-1])

                # El mensaje del alumno llega intacto (idéntico a RP.contenidos_api sin reescritura).
                esperado = RP.contenidos_api([{"role": "user", "content": mensaje}], [], "")[0]["parts"][0]["text"]
                esperado = esperado.split("<<</MATERIAL>>>", 1)[-1].lstrip()
                self.assertEqual(texto_usuario, esperado)

                # La nota explica la correspondencia y las páginas cargadas.
                self.assertIn("El estudiante nombró páginas:", nota)
                self.assertIn("las páginas de tus notas llevan esa numeración y así se citan", nota)
                primera = impresas[0]
                self.assertIn(f"página {PI.a_pdf(primera)}", nota)
                for idx, pdf in enumerate(pdfs_cargadas, start=1):
                    self.assertIn(f"[P{idx}] página {pdf}", nota)
                self.assertNotIn("[P3]", nota)

    def test_agente_pagina_inexistente_153(self):
        mensaje = "¿Qué dice la página 153?"
        contents, _ = self._correr_agente([{"role": "user", "content": mensaje}])
        self.assertIn(mensaje, _texto_partes(contents[0]))
        nota = _texto_partes(contents[-1])
        self.assertIn("no existe en el manual", nota)
        self.assertIn("1 a la 152", nota)
        self.assertIn("153", nota)
        self.assertNotIn("[P1]", nota)

    def test_agente_con_ejercicio_abierto_solo_linea_sin_cargar(self):
        abierto = "Corrige esta oración: «El examen fue facil»."
        pregunta = "¿Qué dice la página 10?"
        prueba = {
            "agente": {
                "ejercicio": agente.nuevo_ejercicio(entender.huella(abierto)),
                "pasajes": [self.id_por_pagina[12]],
            }
        }
        messages = [
            {"role": "user", "content": abierto},
            {"role": "assistant", "content": "¿Qué palabra necesita tilde?"},
            {"role": "user", "content": pregunta},
        ]
        contents, _ = self._correr_agente(messages, prueba=prueba)
        nota = _texto_partes(contents[-1])

        self.assertIn(pregunta, _texto_partes(contents[-2]))
        self.assertIn("la página impresa 10 es la que recibes marcada como página 14", nota)
        # Con ejercicio abierto no se precarga la página 14; se conserva la 12 que ya estaba.
        self.assertIn("[P1] página 12", nota)
        self.assertNotIn("[P1] página 14", nota)
        self.assertNotIn("[P2] página 14", nota)

    def test_agente_lista_de_30_carga_maximo_dos_y_conserva_previas(self):
        lista = "Revisa las páginas " + ", ".join(str(i) for i in range(1, 31))
        previas = [self.id_por_pagina[80], self.id_por_pagina[81]]
        contents, _ = self._correr_agente(
            [{"role": "user", "content": lista}],
            prueba={"agente": {"pasajes": previas}},
        )
        nota = _texto_partes(contents[-1])

        self.assertIn(lista, _texto_partes(contents[0]))
        self.assertIn("El estudiante nombró páginas:", nota)
        # Máximo 2 páginas nuevas (PDF 5 y 6) y se conservan las 2 previas (PDF 80 y 81).
        self.assertIn("[P1] página 5", nota)
        self.assertIn("[P2] página 6", nota)
        self.assertIn("[P3] página 80", nota)
        self.assertIn("[P4] página 81", nota)
        self.assertNotIn("[P5]", nota)

    def test_agente_sin_paginas_identico_a_produccion(self):
        messages = [{"role": "user", "content": "¿Qué es una palabra aguda?"}]
        contents, _ = self._correr_agente(messages)

        esperado_usuario = RP.contenidos_api(messages, [], "")
        esperado_usuario[-1]["parts"][0]["text"] = (
            esperado_usuario[-1]["parts"][0]["text"].split("<<</MATERIAL>>>", 1)[-1].lstrip()
        )
        self.assertEqual(contents[:-1], esperado_usuario)

        nota = _texto_partes(contents[-1])
        self.assertNotIn("nombró páginas", nota)
        self.assertNotIn("[P1]", nota)
        nota_base = agente._nota_inicial(
            messages,
            {"ejercicio": None, "pendientes": [], "aclaro": False, "archivo": False, "aparte": False},
            [],
        )
        self.assertEqual(nota, nota_base)

    def test_agente_no_altera_oracion_del_alumno(self):
        mensaje = "Corrige esta oración: «En la página 11 se dice que no había problemas»."
        contents, _ = self._correr_agente([{"role": "user", "content": mensaje}])
        texto_usuario = _texto_partes(contents[0])
        self.assertIn("«En la página 11 se dice que no había problemas»", texto_usuario)
        self.assertNotIn("«En la página 15", texto_usuario)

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

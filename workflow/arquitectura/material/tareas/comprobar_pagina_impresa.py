#!/usr/bin/env python3
"""Comprueba el manejo de página impresa en el tutor, sin red y sin modelo."""

from __future__ import annotations

import json
import os
import re
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ["PLUMA_SIN_RED"] = "1"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import agente  # noqa: E402
import config  # noqa: E402
import entender  # noqa: E402
import flujo  # noqa: E402
import medir_pagina_impresa as MEDIR  # noqa: E402
import pagina_impresa as PI  # noqa: E402
import responder_pluma as RP  # noqa: E402

BIEN = {"revela": False, "que": "", "metodo_ok": True, "falla": ""}      # el revisor deja pasar la respuesta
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

    def _correr_agente(self, messages: list[dict], prueba: dict | None = None,
                       respuesta: str = "Respuesta de prueba [P1].") -> tuple[list[dict], list[dict]]:
        capturado: list[dict] = []

        def falso_stream(body):
            capturado.append(body)
            yield {"text": respuesta}
            yield {"fin": "STOP", "uso": {}}

        RP.pedir_flujo = falso_stream
        eventos = list(agente.fluir({"messages": messages, "prueba": prueba or {}}))
        return capturado[0]["contents"], eventos

    def test_corpus_completo_y_testigos(self):
        self.assertEqual(len(self.corpus), 152)
        for fila in self.corpus.values():
            self.assertEqual(PI.a_pdf(fila["page_impresa"]), fila["page"])

        por_titulo = lambda trozo: next(f for f in self.corpus.values() if trozo in f["title"])
        self.assertEqual(PI.a_pdf(3), por_titulo("ESTRUCTURA DE PÁRRAFO ANALIZANTE")["page"])
        self.assertEqual(PI.a_pdf(10), por_titulo("TILDE DIACRÍTICA")["page"])
        self.assertEqual(PI.a_pdf(141), por_titulo("EJERCICIOS DE REPASO")["page"])

        for mala in (-1, 0, 153, 155, 200):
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
            # Pegado, entre paréntesis, con errores de tipeo.
            ("no entiendo la pag11", [11]),
            ("pág11", [11]),
            ("página11", [11]),
            ("hoja11", [11]),
            ("el grupo11", []),
            ("página (11)", [11]),
            ("pagina n 11", [11]),
            ("pajina 11", [11]),
            ("pág. **11**", [11]),
            ("PA\u0301GINA 11", [11]),
            ("página " + "9" * 5000, [999999]),
            # Rangos y listas.
            ("páginas de la 10 a la 12", [10, 11, 12]),
            ("páginas del 10 al 12", [10, 11, 12]),
            ("página 10 o 11", [10, 11]),
            ("página 10/11", [10, 11]),
            ("en las páginas 10 y 11 tienes razón", [10, 11]),
            # Números que cuentan otra cosa.
            ("página 11 y 3 ejercicios", [11]),
            ("2 páginas 10 ejercicios", []),
            ("ejercicio 3 página 12", [12]),
            ("una página de 3 párrafos", []),
            # Páginas de otro texto.
            ("la página 3 de mi ensayo", []),
            ("la página (3) de mi ensayo", []),
            ("En mi ensayo, en la página 3, escribí algo", []),
            ("la página 200 de mi libro de física", []),
            ("la página 7 de tu informe", []),
            ("la página 7 del libro de historia", []),
            ("la página 7 de la novela", []),
            ("la página 2 de la foto", []),
            ("la página 3 del archivo que subí", []),
            ("página 10 y página 3 de mi ensayo", [10]),
            ("la página 11 del manual", [11]),
            ("la página 11 de mi libro", [11]),
            ("la página 11 del libro del curso", [11]),
            ("la página 11. De mi ensayo hablo luego", [11]),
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

    def test_texto_largo_no_tarda(self):
        inicio = time.process_time()      # una pausa del equipo no cuenta
        for texto in ("página " + " " * 200_000 + "x", "p. 1 " * 40_000, "página 1" + ", 1" * 60_000, "página 5 de " * 20_000,
                      "en la " * 40_000 + "página 3"):
            PI.paginas_en_texto(texto)
        self.assertLess(time.process_time() - inicio, 3)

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
                self.assertIn("El estudiante nombró páginas.", nota)
                self.assertIn("No escribas nunca el número impreso", nota)
                self.assertIn("Páginas que el alumno pidió:", nota)
                self.assertNotIn("venían trabajando", nota)
                for n in impresas:
                    self.assertIn(f"{n} → {PI.a_pdf(n)}", nota)
                for idx, pdf in enumerate(pdfs_cargadas, start=1):
                    self.assertIn(f"[P{idx}] página {pdf}", nota)
                self.assertNotIn("[P3]", nota)

    def test_agente_pagina_inexistente_153(self):
        mensaje = "¿Qué dice la página 153?"
        contents, _ = self._correr_agente([{"role": "user", "content": mensaje}])
        self.assertIn(mensaje, _texto_partes(contents[0]))
        nota = _texto_partes(contents[-1])
        self.assertIn("no existe en el manual", nota)
        self.assertIn("tiene 152 páginas", nota)
        self.assertNotIn("153", nota)
        self.assertNotIn("Si se refiere al manual", nota)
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
        self.assertIn("10 → 14", nota)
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
        self.assertIn("El estudiante nombró páginas.", nota)
        # Primero las 2 previas (PDF 80 y 81); luego 2 pedidas como máximo (PDF 5 y 6), con su título.
        previo, pedidas = nota.split("Páginas que el alumno pidió:")
        self.assertIn("[P1] página 80", previo)
        self.assertIn("[P2] página 81", previo)
        self.assertIn("[P3] página 5", pedidas)
        self.assertIn("[P4] página 6", pedidas)
        self.assertNotIn("[P5]", nota)
        # La que ya tenía no se repite.
        nota = _texto_partes(self._correr_agente([{"role": "user", "content": "¿Y la página 76?"}], prueba={"agente": {"pasajes": previas}})[0][-1])
        self.assertNotIn("Páginas que el alumno pidió", nota)

    def _correr_con_busqueda(self, mensaje: str, halladas: list[int], respuesta: str, accion="abre_ejercicio", previas=()):
        """Turno que registra la acción, busca y escribe `respuesta`. Devuelve el evento final."""
        ejercicio = "nuevo" if accion == "abre_ejercicio" else "ninguno"
        rondas = [
            [{"functionCall": {"name": "registrar_turno", "id": "1", "args": {"lectura": "", "accion": accion, "ejercicio": ejercicio, "juicio": "no_aplica"}}},
             {"functionCall": {"name": "buscar_manual", "id": "2", "args": {"consulta": "tilde"}}}],
            [{"text": respuesta}],
        ]
        RP.pedir_flujo = lambda body: iter([*rondas.pop(0), {"fin": "STOP", "uso": {}}])
        pasajes = [{**agente._pasaje_por_id(self.id_por_pagina[n]), "score": 0.9} for n in halladas]
        with patch.object(flujo, "buscar_ancho", lambda *a: ([dict(p) for p in pasajes], 0.9, [])), \
                patch.object(agente, "errores_del_caso", lambda caso: []), \
                patch.object(agente, "revisar", lambda *a, **k: dict(BIEN)):
            prueba = {"agente": {"pasajes": [self.id_por_pagina[n] for n in previas]}}
            return list(agente.fluir({"messages": [{"role": "user", "content": mensaje}], "prueba": prueba}))[-1]

    def _paginas_guardadas(self, fin: dict) -> list[int]:
        return [self.corpus[pid]["page"] for pid in fin["prueba"]["agente"]["pasajes"]]

    def test_pagina_pedida_no_es_la_regla_de_otra_pista(self):
        caso = "¿Está bien escrito «El examen fue facil»?"
        pista = "Mira la sílaba tónica de cada palabra. ¿Cuál lleva tilde?"
        base = self._correr_con_busqueda(caso, [14, 13], pista)
        for nombrada, halladas in (("página 3", [14, 13]), ("página 3", [14, 13, 7]), ("página 10", [14, 13]), ("página 9", [14, 13])):
            with self.subTest(nombrada=nombrada, halladas=halladas):
                fin = self._correr_con_busqueda(f"Lo leí en la {nombrada}. {caso}", halladas, pista)
                self.assertEqual(fin["politica"], "pista")
                self.assertEqual(fin["texto"], base["texto"])       # la misma cita que sin nombrar la página
                self.assertIn("(p. 14)", fin["texto"])
                self.assertEqual(self._paginas_guardadas(fin)[:2], [14, 13])
        # Si ninguna búsqueda trajo teoría, tampoco se ofrece la pedida como la regla.
        self.assertNotIn("p. 7", self._correr_con_busqueda(f"Lo leí en la página 3. {caso}", [16], pista)["texto"])

    def test_pista_que_cita_conserva_la_pagina_de_cada_marca(self):
        caso = "Lo leí en la página 3. ¿Está bien escrito «El examen fue facil»?"
        self.assertIn("(p. 13)", self._correr_con_busqueda(caso, [14, 13], "Mira la regla [P3].")["texto"])
        fin = self._correr_con_busqueda(caso, [14, 13], "Mira la regla [P2] y el párrafo [P1].")
        self.assertIn("regla (p. 14) y el párrafo (p. 7)", fin["texto"])
        self.assertEqual(self._paginas_guardadas(fin), [14, 13, 7])

    def test_la_teoria_de_un_ejercicio_no_es_la_pagina_pedida(self):
        # Se pidió la 9 (13 del PDF) y la respuesta cita un ejercicio (18): va la teoría que trajo la búsqueda (15).
        fin = self._correr_con_busqueda("Leí la página 9. ¿Qué es una tilde?", [15, 18], "Lo ves en [P3].", "pregunta_teoria")
        self.assertIn("(p. 15)", fin["texto"])

    def test_paginas_pedidas_no_quitan_espacio_a_la_busqueda(self):
        previas, halladas = list(range(80, 88)), [14, 13, 12, 15]
        fin = self._correr_con_busqueda("¿Qué dicen las páginas 1 y 2?", halladas, "Lo explica [P9].", "pregunta_teoria", previas)
        self.assertEqual([p["page"] for p in fin["pasajes"]], [*previas, 5, 6, *halladas])
        # Quedan en la memoria para el seguimiento, después de las demás.
        self.assertEqual(self._paginas_guardadas(fin), [*previas[:6], 5, 6])

    def test_pagina_de_ejercicios_pedida_se_cita(self):
        pregunta = [{"role": "user", "content": "¿Qué hay en la página 12?"}]
        self.assertIn("(p. 16)", self._correr_agente(pregunta, respuesta="Trae ejercicios [P1].")[1][-1]["texto"])
        self.assertEqual(agente.citar_teoria("(p. 16)", [{"page": 15}, {"page": 16}]), ("(p. 15)", True))
        self.assertEqual(agente.citar_teoria("(p. 16) (p. 17)", [{"page": 15}], {16}), ("(p. 16) (p. 15)", True))

    def test_de_la_pregunta_a_lo_que_lee_el_alumno(self):
        """Lo que escribiría el modelo con la nota pasa por el cierre y por la función de la web."""
        casos = [
            ("¿Qué dice la página 153?", "Esa página no está en el manual, que tiene 152 páginas.", "Esa página no está en el manual, que tiene 152 páginas."),
            ("¿Qué dice la página 200?", "La que buscas no está: el manual tiene 152 páginas. 14 son de tildes.",
             "La que buscas no está: el manual tiene 152 páginas. 14 son de tildes."),
            ("¿Qué dice la página 11?", "Esa página trata las tildes [P1].", "Esa página trata las tildes (p. 11).\n\nFuente: material del curso (p. 11)."),
            ("¿Qué dice la página 11?", "La página 15 del manual trata las tildes.", "La página 11 del manual trata las tildes."),
            ("¿Qué hay en la página 12?", "Trae ejercicios [P1].", "Trae ejercicios (p. 12).\n\nFuente: material del curso (p. 12)."),
            ("En la página 20 de mi ensayo puse «Ana corre».", "La página 20 de tu ensayo está bien.", "La página 20 de tu ensayo está bien."),
        ]
        with patch.object(agente, "errores_del_caso", lambda caso: []), patch.object(agente, "revisar", lambda *a, **k: dict(BIEN)):
            crudas = [self._correr_agente([{"role": "user", "content": p}], respuesta=dice)[1][-1]["texto"] for p, dice, _ in casos]
        for (pregunta, _, lee), web in zip(casos, MEDIR.a_la_web(crudas)):
            with self.subTest(pregunta=pregunta):
                self.assertTrue(web.startswith(lee), web)

    def _pedidos_al_revisor(self, messages: list[dict], prueba: dict, respuesta: str) -> list[str]:
        """Lo que leen los revisores (de teoría y del ejercicio) en un turno."""
        pedidos = []

        def pedir(body, url=None):
            pedidos.append(_texto_partes(body["contents"][0]))
            return {"candidates": [{"content": {"parts": [{"text": json.dumps({**BIEN, "ok": True})}]}}]}

        with patch.object(RP, "pedir", pedir), patch.object(agente, "errores_del_caso", lambda caso: []):
            self._correr_agente(messages, prueba=prueba, respuesta=respuesta)
        return [p for p in pedidos if "<<<MENSAJE DE EDÜKA>>>" in p]

    def test_el_revisor_sabe_que_es_la_misma_pagina(self):
        # Con seis páginas de antes, la pedida va séptima: igual la lee el revisor, y sabe que la 11 es la 15.
        previas = [self.id_por_pagina[n] for n in range(80, 86)]
        for guardadas in (previas, [*previas, self.id_por_pagina[15]]):
            [pedido] = self._pedidos_al_revisor([{"role": "user", "content": "¿Qué dice la página 11?"}],
                                                {"agente": {"pasajes": guardadas}}, "Esa página trata las tildes [P7].")
            self.assertIn("(p. 15) ", pedido.split("<<<PREGUNTA")[0])
            self.assertIn("(p. 83) ", pedido)
            self.assertNotIn("(p. 84) ", pedido)
            self.assertIn("(11 → 15): es la misma", pedido)
        # Sin nombrar una página, el revisor lee lo de siempre.
        [pedido] = self._pedidos_al_revisor([{"role": "user", "content": "¿Qué es una tilde?"}],
                                            {"agente": {"pasajes": previas}}, "Es un signo [P1].")
        self.assertNotIn("NUMERACIÓN", pedido)
        self.assertNotIn("(p. 84) ", pedido)
        # Una que no existe.
        [pedido] = self._pedidos_al_revisor([{"role": "user", "content": "¿Qué dice la página 153?"}],
                                            {"agente": {"pasajes": previas}}, "Esa página no está en el manual.")
        self.assertIn("una página que el manual no tiene", pedido)

    def test_el_revisor_del_ejercicio_sabe_que_es_la_misma_pagina(self):
        abierto = "Corrige esta oración: «El examen fue facil»."
        [pedido] = self._pedidos_al_revisor(
            [{"role": "user", "content": abierto}, {"role": "assistant", "content": "¿Qué palabra necesita tilde?"},
             {"role": "user", "content": "¿Qué dice la página 10?"}],
            {"agente": {"ejercicio": agente.nuevo_ejercicio(entender.huella(abierto)), "pasajes": [self.id_por_pagina[14]]}},
            "Esa página trata la tilde diacrítica [P1]. ¿Qué cambiarías en tu oración?")
        self.assertIn("(10 → 14): es la misma", pedido)

    def test_pagina_de_otro_texto_no_se_menciona_ni_se_carga(self):
        for mensaje in ("¿La página 3 de mi ensayo está bien?", "la página 200 de mi libro de física"):
            nota = _texto_partes(self._correr_agente([{"role": "user", "content": mensaje}])[0][-1])
            self.assertNotIn("nombró", nota)
            self.assertNotIn("[P1]", nota)

    def test_medidor_marca_un_numero_equivocado(self):
        self.assertEqual(MEDIR.equivocadas("La página 7 trata las tildes.", {11}, {7, 15}), ["falta la 11", "dice la 7"])
        self.assertEqual(MEDIR.equivocadas("Lo dice la (p. 11).", {11}, {7, 15}), [])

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

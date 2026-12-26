"""Las redacciones del quiz se corrigen a la vez sin cambiar pedidos ni notas. Sin red.

1. Tres redacciones corren en paralelo (con barrera, no midiendo segundos) y dentro de cada una
   salen primero las tildes y luego la rúbrica.
2. Si terminan en orden inverso, cada resultado conserva su posición, su nota y sus puntos;
   las respuestas cerradas y la revisión final de abiertas siguen en su lugar.
3. Si una redacción falla (también SystemExit), solo esa queda pendiente; las demás no.
4. Una redacción en blanco o ya finalizada no llama al modelo.
5. La cantidad de llamadas y lo que recibe el modelo en cada una son iguales a corregirlas de una en una.
6. 40 entregas simultáneas con 5 redacciones terminan todas sin bloquearse.
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import threading
import unittest
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

os.environ.pop("PLUMA_CUPO_PRACTICA", None)
os.environ["PLUMA_SIN_RED"] = "1"
MATERIAL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MATERIAL))

import config  # noqa: E402
import ejercicios as e  # noqa: E402
import error_proveedor  # noqa: E402
import quiz_practico  # noqa: E402
import revision  # noqa: E402
import socratico  # noqa: E402

ESPERA_S = 10
CORPUS = {
    "p7": {"page": 7, "title": "Párrafo analizante", "text": "El párrafo analizante abre con la oración temática."},
    "p20": {"page": 20, "title": "Correo formal", "text": "El correo formal incluye asunto, saludo, cuerpo y despedida."},
    "p30": {"page": 30, "title": "Oración", "text": "Las locuciones conjuntivas enlazan proposiciones."},
}


def item_redaccion(ident: str, tema: str = "correo", enunciado: str = "") -> dict:
    item = e.preparar({
        "formato": "redaccion",
        "enunciado": enunciado or f"Redacta la respuesta {ident}.",
        "texto": "",
    }, tema)
    assert item is not None
    return {**item, "id": ident}


def nota_json(p1: float, p2: float, p3: float, etiqueta: str) -> str:
    return json.dumps({
        "motivo": "",
        "fuera_de_tema": False,
        "criterios": [
            {"puntaje": p1, "observacion": f"{etiqueta}-c1"},
            {"puntaje": p2, "observacion": f"{etiqueta}-c2"},
            {"puntaje": p3, "observacion": f"{etiqueta}-c3"},
        ]
    })


def extraer_marca(sistema: str, pedido: str) -> str:
    if sistema == revision.SISTEMA_TILDES:
        return pedido
    return json.loads(pedido)["respuesta"]


class RedaccionesParalelo(unittest.TestCase):
    def test_grupo_propio_con_hilos_practica(self):
        self.assertIsInstance(quiz_practico._hilos, ThreadPoolExecutor)
        self.assertIsNot(quiz_practico._hilos, socratico._hilos)
        self.assertEqual(quiz_practico._hilos._max_workers, config.HILOS_PRACTICA)

    def test_tres_redacciones_en_curso_a_la_vez_y_tildes_antes_de_rubrica(self):
        items = [item_redaccion(f"r{i}") for i in (1, 2, 3)]
        secciones = [{"titulo": "Correo", "puntos": 6, "items": items}]
        respuestas = {f"r{i}": {"respuesta": f"Asunto: consulta {i}. Estimado profesor, escribo el texto {i}."} for i in (1, 2, 3)}

        barrera = threading.Barrier(3)
        candado = threading.Lock()
        pasos: dict[str, list[str]] = {f"texto {i}": [] for i in (1, 2, 3)}
        hilos_tildes: set[int] = set()

        def generar(sistema: str, pedido: str, esquema=None) -> str:
            del esquema
            marca = next(k for k in pasos if k in extraer_marca(sistema, pedido))
            if sistema == revision.SISTEMA_TILDES:
                with candado:
                    pasos[marca].append("tildes")
                    hilos_tildes.add(threading.get_ident())
                # Solo se abre si las tres redacciones están corriendo al mismo tiempo.
                barrera.wait(timeout=ESPERA_S)
                return json.dumps({"errores": []})
            with candado:
                pasos[marca].append("rubrica")
            return nota_json(1, 1, 1, marca)

        resultados = quiz_practico.corregir(secciones, respuestas, generar, lambda: CORPUS)
        self.assertEqual([r["id"] for r in resultados], ["r1", "r2", "r3"])
        self.assertEqual(len(hilos_tildes), 3)
        for marca, orden in pasos.items():
            self.assertEqual(orden, ["tildes", "rubrica"], f"orden alterado en {marca}")

    def test_orden_inverso_no_cambia_lugar_ni_nota_y_abiertas_al_final(self):
        cerrada = e.preparar({
            "formato": "texto", "enunciado": "Escribe el plural.", "texto": "examen",
            "campos": [{"etiqueta": "Plural"}], "soluciones": [{"0": "exámenes"}],
        }, "sustantivo")
        abierta = e.preparar({
            "formato": "texto", "enunciado": "Clasifique la locución.", "texto": "no obstante",
            "campos": [{"etiqueta": "Clasificación"}], "soluciones": [{"0": "conjuntiva"}],
        }, "oracion")
        r1 = item_redaccion("r1", "estructura")
        r2 = item_redaccion("r2", "correo")
        r3 = item_redaccion("r3", "correo")

        secciones = [
            {"titulo": "Mixta", "puntos": 4, "items": [cerrada, r1]},
            {"titulo": "Redacciones", "puntos": 6, "items": [r2, r3]},
            {"titulo": "Abierta", "puntos": 2, "items": [abierta]},
        ]
        respuestas = {
            cerrada["id"]: {"0": "exámenes"},
            "r1": {"respuesta": "Texto alfa del primer parrafo."},
            "r2": {"respuesta": "Texto beta del segundo correo."},
            "r3": {"respuesta": "Texto gamma del tercer correo."},
            abierta["id"]: {"0": "locución conjuntiva"},
        }

        fin_r3 = threading.Event()
        fin_r2 = threading.Event()
        candado = threading.Lock()
        terminadas: list[str] = []
        llamadas_abiertas = 0
        terminadas_al_revisar_abiertas: list[str] = []

        notas = {
            "alfa": (0.5, 0.5, 0),   # 1/3
            "beta": (1, 1, 0),       # 2/3
            "gamma": (1, 1, 1),      # 3/3
        }

        def generar(sistema: str, pedido: str, esquema=None) -> str:
            nonlocal llamadas_abiertas
            if esquema and esquema[0] == "abiertas":
                with candado:
                    llamadas_abiertas += 1
                    terminadas_al_revisar_abiertas.extend(terminadas)
                casos = json.loads(pedido)["casos"]
                return json.dumps({"casos": [{"id": c["id"], "correcta": True, "motivo": "Válida."} for c in casos]})
            if sistema == revision.SISTEMA_TILDES:
                return json.dumps({"errores": []})
            marca = next(k for k in notas if k in json.loads(pedido)["respuesta"])
            if marca == "beta":
                self.assertTrue(fin_r3.wait(timeout=ESPERA_S))
            elif marca == "alfa":
                self.assertTrue(fin_r2.wait(timeout=ESPERA_S))
            with candado:
                terminadas.append(marca)
            if marca == "gamma":
                fin_r3.set()
            elif marca == "beta":
                fin_r2.set()
            return nota_json(*notas[marca], marca)

        resultados = quiz_practico.corregir(secciones, respuestas, generar, lambda: CORPUS)
        self.assertEqual(terminadas, ["gamma", "beta", "alfa"])
        self.assertEqual([r["id"] for r in resultados], [cerrada["id"], "r1", "r2", "r3", abierta["id"]])
        self.assertEqual(resultados[0]["puntos"], 2.0)
        self.assertAlmostEqual(resultados[1]["fraccion"], 1 / 3)
        self.assertAlmostEqual(resultados[1]["puntos"], 2 * (1 / 3))
        self.assertIn("alfa-c1", resultados[1]["explicacion"])
        self.assertAlmostEqual(resultados[2]["fraccion"], 2 / 3)
        self.assertAlmostEqual(resultados[2]["puntos"], 3 * (2 / 3))
        self.assertIn("beta-c1", resultados[2]["explicacion"])
        self.assertAlmostEqual(resultados[3]["fraccion"], 1.0)
        self.assertAlmostEqual(resultados[3]["puntos"], 3.0)
        self.assertIn("gamma-c1", resultados[3]["explicacion"])
        self.assertEqual(resultados[4]["puntos"], 2.0)
        self.assertEqual(llamadas_abiertas, 1)
        self.assertEqual(terminadas_al_revisar_abiertas, ["gamma", "beta", "alfa"])

    def test_una_falla_queda_pendiente_y_las_otras_dos_no(self):
        items = [item_redaccion("r1"), item_redaccion("r2"), item_redaccion("r3")]
        secciones = [{"titulo": "Correo", "puntos": 9, "items": items}]
        respuestas = {
            "r1": {"respuesta": "Correo uno sin fallos."},
            "r2": {"respuesta": "Correo dos que falla."},
            "r3": {"respuesta": "Correo tres sin fallos."},
        }
        errores = [
            error_proveedor.ErrorProveedor("HTTP 429"),
            SystemExit("HTTP 500"),
            ValueError("salida rota"),
            TimeoutError("plazo vencido"),
            KeyError("falta"),
            IndexError("indice"),
            AttributeError("atributo"),
        ]
        for exc in errores:
            with self.subTest(error=type(exc).__name__):
                def generar(sistema: str, pedido: str, esquema=None) -> str:
                    del esquema
                    if "dos" in extraer_marca(sistema, pedido):
                        raise exc
                    if sistema == revision.SISTEMA_TILDES:
                        return json.dumps({"errores": []})
                    return nota_json(1, 0.5, 1, "ok")

                with contextlib.redirect_stderr(io.StringIO()):
                    resultados = quiz_practico.corregir(secciones, respuestas, generar, lambda: CORPUS)
                self.assertEqual([r["id"] for r in resultados], ["r1", "r2", "r3"])
                self.assertNotIn("pendiente", resultados[0])
                self.assertAlmostEqual(resultados[0]["fraccion"], 2.5 / 3)
                self.assertEqual(resultados[1].get("pendiente"), "redaccion")
                self.assertEqual(resultados[1]["puntos"], 0)
                self.assertEqual(resultados[1]["fraccion"], 0)
                self.assertNotIn("pendiente", resultados[2])
                self.assertAlmostEqual(resultados[2]["fraccion"], 2.5 / 3)

    def test_blanca_y_finalizada_no_llaman_al_modelo(self):
        items = [item_redaccion("r1"), item_redaccion("r2"), item_redaccion("r3")]
        secciones = [{"titulo": "Correo", "puntos": 6, "items": items}]
        respuestas = {
            "r1": {"respuesta": "Ya fue corregida antes."},
            "r2": {"respuesta": "   "},
            "r3": {"respuesta": "Esta redacción sí se corrige."},
        }
        previo = {
            "id": "r1", "tema": "correo", "formato": "redaccion",
            "puntos": 2.0, "maximo": 2.0, "tipoError": "redaccion",
            "fraccion": 1.0, "mal": [], "faltas": [], "explicacion": "Nota previa.",
        }
        llamadas: list[tuple[str, str]] = []
        candado = threading.Lock()

        def generar(sistema: str, pedido: str, esquema=None) -> str:
            del esquema
            with candado:
                llamadas.append((sistema, pedido))
            if sistema == revision.SISTEMA_TILDES:
                return json.dumps({"errores": []})
            return nota_json(1, 1, 0.5, "r3")

        resultados = quiz_practico.corregir(secciones, respuestas, generar, lambda: CORPUS, finalizados=[previo])
        self.assertEqual(resultados[0], previo)
        self.assertEqual(resultados[1]["fraccion"], 0)
        self.assertEqual(resultados[1]["explicacion"], "La respuesta está en blanco.")
        self.assertNotIn("pendiente", resultados[1])
        self.assertAlmostEqual(resultados[2]["fraccion"], 2.5 / 3)
        self.assertEqual(len(llamadas), 2)
        for _sistema, pedido in llamadas:
            self.assertIn("sí se corrige", pedido)
            self.assertNotIn("corregida antes", pedido)

    def test_mismas_llamadas_y_resultados_que_de_una_en_una(self):
        abierta = e.preparar({
            "formato": "texto", "enunciado": "Clasifique la locución.", "texto": "no obstante",
            "campos": [{"etiqueta": "Clasificación"}], "soluciones": [{"0": "conjuntiva"}],
        }, "oracion")
        r1 = item_redaccion("r1", "estructura", "Redacta un párrafo analizante.")
        r2 = item_redaccion("r2", "correo", "Redacta un correo formal.")
        r3 = item_redaccion("r3", "correo", "Redacta un segundo correo.")
        secciones = [
            {"titulo": "Bloque 1", "puntos": 4, "items": [r1, r2]},
            {"titulo": "Bloque 2", "puntos": 4, "items": [r3, abierta]},
        ]
        respuestas = {
            "r1": {"respuesta": "El ultimo capitulo explica el tema."},
            "r2": {"respuesta": "Estimado profesor: le escribo por la evaluacion."},
            "r3": {"respuesta": "Asunto: consulta. Cordialmente, Ana."},
            abierta["id"]: {"0": "locución conjuntiva"},
        }

        def correr():
            registro: list[tuple[str, str, str | None]] = []
            candado = threading.Lock()

            def generar(sistema: str, pedido: str, esquema=None) -> str:
                nombre_esquema = esquema[0] if esquema else None
                with candado:
                    registro.append((sistema, pedido, nombre_esquema))
                if nombre_esquema == "abiertas":
                    casos = json.loads(pedido)["casos"]
                    return json.dumps({"casos": [{"id": c["id"], "correcta": True, "motivo": "Sí."} for c in casos]})
                if sistema == revision.SISTEMA_TILDES:
                    if "ultimo" in pedido:
                        return json.dumps({"errores": [
                            {"tipo": "tilde", "fragmento": "ultimo", "correccion": "último", "regla": "esdrújula"},
                        ]})
                    return json.dumps({"errores": []})
                texto = json.loads(pedido)["respuesta"]
                if "ultimo" in texto:
                    return nota_json(1, 0.5, 1, "r1")
                if "evaluacion" in texto:
                    return nota_json(0.5, 1, 0.5, "r2")
                return nota_json(1, 1, 1, "r3")

            resultados = quiz_practico.corregir(secciones, respuestas, generar, lambda: CORPUS)
            return resultados, registro

        paralelo, llamadas_paralelo = correr()
        with ThreadPoolExecutor(max_workers=1) as secuencial_pool:
            with mock.patch.object(quiz_practico, "_hilos", secuencial_pool):
                secuencial, llamadas_secuencial = correr()

        self.assertEqual(paralelo, secuencial)
        self.assertEqual(len(llamadas_paralelo), len(llamadas_secuencial))
        self.assertEqual(len(llamadas_paralelo), 7)  # 3 * (tildes + rúbrica) + 1 abiertas
        self.assertEqual(Counter(llamadas_paralelo), Counter(llamadas_secuencial))
        # La revisión de abiertas sigue saliendo al final en un solo pedido.
        self.assertEqual(llamadas_paralelo[-1][2], "abiertas")
        self.assertEqual(llamadas_secuencial[-1][2], "abiertas")

    def test_cuarenta_entregas_simultaneas_con_cinco_redacciones(self):
        entregas = 40
        por_entrega = 5
        inicio = threading.Barrier(entregas)
        meta_paralela = min(config.HILOS_PRACTICA, entregas * por_entrega)
        saturacion = threading.Barrier(meta_paralela)
        candado = threading.Lock()
        entrados = 0
        total_llamadas = 0

        def generar(sistema: str, pedido: str, esquema=None) -> str:
            nonlocal entrados, total_llamadas
            del esquema
            esperar = False
            with candado:
                total_llamadas += 1
                if sistema == revision.SISTEMA_TILDES and entrados < meta_paralela:
                    entrados += 1
                    esperar = True
            if esperar:
                saturacion.wait(timeout=ESPERA_S)
            if sistema == revision.SISTEMA_TILDES:
                return json.dumps({"errores": []})
            ident = json.loads(pedido)["ejercicio"]["id"]
            return nota_json(1, 1, 1, ident)

        def entregar(alumno: int) -> list[dict]:
            items = [item_redaccion(f"a{alumno}-r{k}") for k in range(por_entrega)]
            secciones = [{"titulo": "Correo", "puntos": 10, "items": items}]
            respuestas = {it["id"]: {"respuesta": f"Entrega {alumno}, redacción {it['id']}."} for it in items}
            inicio.wait(timeout=ESPERA_S)
            return quiz_practico.corregir(secciones, respuestas, generar, lambda: CORPUS)

        with ThreadPoolExecutor(max_workers=entregas) as clientes:
            futuros = [clientes.submit(entregar, i) for i in range(entregas)]
            todas = [f.result(timeout=ESPERA_S * 2) for f in futuros]

        self.assertEqual(len(todas), entregas)
        self.assertEqual(entrados, meta_paralela)
        self.assertEqual(total_llamadas, entregas * por_entrega * 2)
        for alumno, resultados in enumerate(todas):
            self.assertEqual([r["id"] for r in resultados], [f"a{alumno}-r{k}" for k in range(por_entrega)])
            for r in resultados:
                self.assertEqual(r["puntos"], 2.0)
                self.assertNotIn("pendiente", r)
                self.assertIn(f"{r['id']}-c1", r["explicacion"])


if __name__ == "__main__":
    unittest.main(verbosity=1)

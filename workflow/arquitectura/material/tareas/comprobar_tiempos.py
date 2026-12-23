#!/usr/bin/env python3
"""T18, T19 y T22 sin red. Correr con PLUMA_SIN_RED=1.

T22: un servidor falso en 127.0.0.1 que (a) acepta y nunca responde, (b) manda las cabeceras y se queda
callado a mitad del cuerpo o del stream. Cada cliente (OpenAI completo y en stream, RAE, banco del quiz) tiene
que rendirse dentro de su plazo (+1 s) con el error controlado, sin colgarse. También el tope del turno.
T18: el aviso de modelo sin fecha sale para un alias y no para una instantánea con fecha, y una sola vez.
T19: los topes de config.TOPES viajan en los pedidos (se arman sin enviarlos).
"""

import base64
import io
import json
import os
import socket
import sys
import threading
import time
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config  # noqa: E402
import entender  # noqa: E402
import error_proveedor  # noqa: E402
import foto  # noqa: E402
import proveedor_openai as PO  # noqa: E402
import quiz_practico  # noqa: E402
import responder_pluma as rp  # noqa: E402
import socratico  # noqa: E402

PLAZO = 1.0  # plazos cortos para que la prueba dure poco
HOLGURA = 1.0


class ServidorFalso:
    """Servidor TCP mínimo. modo: «mudo» (nunca responde), «cuerpo» (cabeceras y medio cuerpo) o
    «stream» (cabeceras SSE y un trozo). Después se queda callado con la conexión abierta."""

    def __init__(self, modo: str):
        self.modo = modo
        self.oyente = socket.socket()
        self.oyente.bind(("127.0.0.1", 0))
        self.oyente.listen(8)
        self.url = f"http://127.0.0.1:{self.oyente.getsockname()[1]}"
        self.abiertas: list[socket.socket] = []
        self.pedidos: list[dict] = []
        self.listo = threading.Event()
        threading.Thread(target=self._atender, daemon=True).start()

    def _atender(self):
        while not self.listo.is_set():
            try:
                con, _ = self.oyente.accept()
            except OSError:
                return
            self.abiertas.append(con)
            threading.Thread(target=self._responder, args=(con,), daemon=True).start()

    def _responder(self, con: socket.socket):
        try:
            con.settimeout(5)
            datos = b""
            while b"\r\n\r\n" not in datos:
                trozo = con.recv(65536)
                if not trozo:
                    return
                datos += trozo
            if self.modo == "bien":
                self._bien(con, datos)
                return
            if self.modo == "error":
                texto = b'{"error": {"message": "clave sk-abcdefghijklmnop mala"}}'
                con.sendall(b"HTTP/1.1 400 Bad Request\r\nContent-Type: application/json\r\nContent-Length: "
                            + str(len(texto)).encode() + b"\r\n\r\n" + texto)
                con.close()
                return
            if self.modo == "cuerpo":
                con.sendall(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: 1000\r\n\r\n"
                            b'{"output": [')
            elif self.modo == "stream":
                evento = json.dumps({"type": "response.output_text.delta", "delta": "Hola"})
                con.sendall(b"HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\n\r\n"
                            + f"data: {evento}\n\n".encode())
        except OSError:
            pass
        # Y se queda callado: la conexión sigue abierta hasta cerrar el servidor.

    def _bien(self, con: socket.socket, datos: bytes):
        """Respuesta normal de /v1/responses: JSON completo o SSE según el pedido."""
        cabeza, _, cuerpo = datos.partition(b"\r\n\r\n")
        largo = int(next(l.split(b":")[1] for l in cabeza.split(b"\r\n") if l.lower().startswith(b"content-length")))
        while len(cuerpo) < largo:
            cuerpo += con.recv(65536)
        pedido = json.loads(cuerpo)
        self.pedidos.append(pedido)
        final = {"status": "completed", "usage": {"input_tokens": 3, "output_tokens": 2},
                 "output": [{"type": "message", "content": [{"type": "output_text", "text": "Hola"}]}]}
        if pedido.get("stream"):
            eventos = [{"type": "response.output_text.delta", "delta": "Ho"},
                       {"type": "response.output_text.delta", "delta": "la"},
                       {"type": "response.completed", "response": final}]
            texto = "".join(f"data: {json.dumps(e)}\n\n" for e in eventos).encode()
            con.sendall(b"HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nConnection: close\r\n\r\n" + texto)
        else:
            texto = json.dumps(final).encode()
            con.sendall(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: "
                        + str(len(texto)).encode() + b"\r\n\r\n" + texto)
        con.close()

    def cerrar(self):
        self.listo.set()
        self.oyente.close()
        for con in self.abiertas:
            con.close()


class PlazosExternos(unittest.TestCase):
    def setUp(self):
        self.parches = [
            mock.patch.object(config, "PLAZO_CONEXION_S", PLAZO),
            mock.patch.object(config, "PLAZO_LECTURA_S", PLAZO),
            mock.patch.object(config, "PLAZO_STREAM_S", PLAZO),
            mock.patch.object(config, "PLAZO_EMBED_S", PLAZO),
            mock.patch.object(config, "PLAZO_RAE_S", PLAZO),
            mock.patch.object(config, "PLAZO_BANCO_S", PLAZO),
            mock.patch.object(PO, "cargar_clave", lambda: "sk-prueba-falsa"),
        ]
        for parche in self.parches:
            parche.start()
        self.servidores: list[ServidorFalso] = []

    def tearDown(self):
        for parche in self.parches:
            parche.stop()
        for servidor in self.servidores:
            servidor.cerrar()

    def servidor(self, modo: str) -> ServidorFalso:
        servidor = ServidorFalso(modo)
        self.servidores.append(servidor)
        return servidor

    def _en(self, servidor: ServidorFalso):
        return mock.patch.multiple(PO, URL_RESPUESTAS=f"{servidor.url}/v1/responses",
                                   URL_EMBED=f"{servidor.url}/v1/embeddings")

    def _cuerpo(self) -> dict:
        return {"contents": [{"role": "user", "parts": [{"text": "hola"}]}],
                "generationConfig": rp.config_chat(0.3)}

    def _rinde(self, segundos: float, plazo: float = PLAZO):
        self.assertLess(segundos, plazo + HOLGURA, f"tardó {segundos:.1f} s")

    # ---------- OpenAI ----------
    def test_openai_completo_mudo(self):
        for modo in ("mudo", "cuerpo"):
            with self.subTest(modo=modo), self._en(self.servidor(modo)):
                inicio = time.monotonic()
                with self.assertRaises(error_proveedor.ErrorProveedor):
                    PO.completar(self._cuerpo(), "gpt-5.6-luna")
                self._rinde(time.monotonic() - inicio)

    def test_openai_stream_mudo_y_a_medias(self):
        for modo, trozos_esperados in (("mudo", []), ("cuerpo", []), ("stream", [{"text": "Hola"}])):
            with self.subTest(modo=modo), self._en(self.servidor(modo)):
                recibidos = []
                inicio = time.monotonic()
                with self.assertRaises(error_proveedor.ErrorProveedor):
                    for parte in PO.stream(self._cuerpo(), "gpt-5.6-luna"):
                        recibidos.append(parte)
                self._rinde(time.monotonic() - inicio)
                self.assertEqual(recibidos, trozos_esperados)

    def test_openai_respuesta_normal(self):
        """El camino sin fallas sigue igual: JSON completo y stream con plazos puestos."""
        servidor = self.servidor("bien")
        with self._en(servidor):
            completo = PO.completar(self._cuerpo(), "gpt-5.6-luna")
            partes = list(PO.stream(self._cuerpo(), "gpt-5.6-luna"))
        self.assertEqual(completo["candidates"][0]["content"]["parts"], [{"text": "Hola"}])
        self.assertEqual(completo["candidates"][0]["finishReason"], "STOP")
        self.assertEqual([p["text"] for p in partes if "text" in p], ["Ho", "la"])
        self.assertEqual(partes[-1]["fin"], "STOP")
        self.assertEqual([p["max_output_tokens"] for p in servidor.pedidos], [config.TOPES["chat"]] * 2)

    def test_openai_error_http(self):
        with self._en(self.servidor("error")):
            with self.assertRaises(error_proveedor.ErrorProveedor) as caso:
                PO.completar(self._cuerpo(), "gpt-5.6-luna")
        self.assertIn("HTTP 400", str(caso.exception))
        self.assertNotIn("sk-abcdefghijklmnop", str(caso.exception))

    def test_openai_embeddings_mudo(self):
        with self._en(self.servidor("mudo")):
            inicio = time.monotonic()
            with self.assertRaises(error_proveedor.ErrorProveedor):
                PO.embedir(["hola"], "text-embedding-3-large", 3072)
            self._rinde(time.monotonic() - inicio)

    def test_openai_plazos_separados(self):
        """La conexión usa PLAZO_CONEXION_S y la lectura PLAZO_LECTURA_S (se miran en el socket)."""
        servidor = self.servidor("mudo")
        vistos = {}
        original = PO.http.client.HTTPConnection

        class Espia(original):
            def __init__(self, *args, timeout=None, **kwargs):
                vistos["conexion"] = timeout
                super().__init__(*args, timeout=timeout, **kwargs)

            def request(self, *args, **kwargs):
                vistos["lectura"] = self.sock.gettimeout()
                return super().request(*args, **kwargs)

        with mock.patch.object(config, "PLAZO_CONEXION_S", 0.7), mock.patch.object(PO.http.client, "HTTPConnection", Espia), \
                self._en(servidor), self.assertRaises(error_proveedor.ErrorProveedor):
            PO.completar(self._cuerpo(), "gpt-5.6-luna")
        self.assertEqual(vistos, {"conexion": 0.7, "lectura": PLAZO})

    # ---------- Flujo del chat ----------
    def test_hablar_flujo_corta_a_medias(self):
        prep = {"contenidos": [{"role": "user", "parts": [{"text": "hola"}]}], "usados": [], "instrucciones_turno": ""}
        with self._en(self.servidor("stream")), mock.patch.object(config, "PROVEEDOR", "openai"):
            inicio = time.monotonic()
            with self.assertRaises(error_proveedor.ErrorProveedor):
                list(rp.hablar_flujo(prep, 0.3))
            self._rinde(time.monotonic() - inicio)

    def test_tope_del_turno(self):
        """Pasado PLAZO_TURNO_S, responder_turno corta con ErrorProveedor y fluir cierra con «error»."""

        def lento(_prep, _temperatura):
            yield {"trozo": "La oración simple tiene un solo verbo conjugado. " * 6}
            time.sleep(1.2)
            yield {"trozo": "Y sigue."}
            yield {"crudo": "", "motivo": "STOP", "uso": {}}

        prep = {"ultimo": "¿qué es una oración simple?", "politica": "explicar", "usados": []}

        def turno(_data):
            yield from rp.responder_turno(prep, {}, [], [], None, 0.0, "explicar")

        import flujo

        with mock.patch.object(config, "PLAZO_TURNO_S", 1.0), mock.patch.object(rp, "hablar_flujo", lento), \
                mock.patch.object(rp, "sin_flujo", lambda _p: False), mock.patch.object(rp, "_fluir", turno), \
                mock.patch.object(flujo, "usa_flujo_nuevo", lambda _d: False), \
                mock.patch.object(sys, "stderr", io.StringIO()) as err:
            inicio = time.monotonic()
            eventos = list(rp.fluir({"messages": []}))
            self._rinde(time.monotonic() - inicio, 1.2)
        self.assertTrue(any(e.get("tipo") == "trozo" for e in eventos))
        self.assertEqual(eventos[-1], {"tipo": "fin", "estado": "error"})
        self.assertIn("plazo del turno vencido", err.getvalue())

    def test_tope_del_turno_sin_texto_relanza(self):
        def colgado(_prep, _temperatura):
            yield {"trozo": "ab"}  # lo retiene la guardia: no sale nada antes del plazo
            time.sleep(1.2)
            yield {"trozo": "cd"}

        prep = {"ultimo": "x", "politica": "explicar", "usados": []}
        with mock.patch.object(config, "PLAZO_TURNO_S", 1.0), mock.patch.object(rp, "hablar_flujo", colgado), \
                mock.patch.object(rp, "sin_flujo", lambda _p: False), mock.patch.object(sys, "stderr", io.StringIO()):
            with self.assertRaises(error_proveedor.ErrorProveedor):
                list(rp.responder_turno(prep, {}, [], [], None, time.perf_counter(), "explicar"))

    # ---------- RAE ----------
    def test_rae_mudo_y_a_medias(self):
        abrir = urllib.request.urlopen
        for modo in ("mudo", "cuerpo"):
            servidor = self.servidor(modo)

            def desviar(req, timeout=None, _url=servidor.url):
                self.assertEqual(timeout, PLAZO)
                ruta = req.full_url.split("rae-api.com", 1)[1]
                return abrir(urllib.request.Request(_url + ruta, headers=dict(req.header_items())), timeout=timeout)

            with self.subTest(modo=modo), mock.patch.object(rp.urllib.request, "urlopen", desviar):
                inicio = time.monotonic()
                self.assertIsNone(rp._ficha_rae("clave-falsa", "reservar"))
                self._rinde(time.monotonic() - inicio)

    # ---------- Banco del quiz (Supabase) ----------
    def test_banco_mudo_y_a_medias(self):
        for modo in ("mudo", "cuerpo"):
            servidor = self.servidor(modo)
            entorno = {"SUPABASE_URL": servidor.url, "SUPABASE_SECRET_KEY": "clave-falsa", "NO_PROXY": "127.0.0.1"}
            with self.subTest(modo=modo), mock.patch.dict(os.environ, entorno), \
                    mock.patch.object(sys, "stderr", io.StringIO()) as err:
                inicio = time.monotonic()
                self.assertIsNone(quiz_practico._descargar_banco())
                self._rinde(time.monotonic() - inicio)
                self.assertIn("banco quiz: no se pudo descargar", err.getvalue())


class AvisoModelo(unittest.TestCase):
    def setUp(self):
        self.parche = mock.patch.object(config, "_avisado", False)
        self.parche.start()

    def tearDown(self):
        self.parche.stop()

    def test_alias_avisa_una_vez(self):
        salida = io.StringIO()
        modelos = {"PLUMA_MODELO_LLM": "gpt-5.6-luna", "PLUMA_MODELO_FICHA": "gpt-5.6-luna-2026-11-01"}
        self.assertTrue(config.avisar_modelos_sin_fecha(modelos, salida))
        self.assertFalse(config.avisar_modelos_sin_fecha(modelos, salida))
        texto = salida.getvalue()
        self.assertEqual(texto.count("\n"), 1)
        self.assertIn("PLUMA_MODELO_LLM=gpt-5.6-luna", texto)
        self.assertNotIn("PLUMA_MODELO_FICHA", texto)

    def test_con_fecha_no_avisa(self):
        salida = io.StringIO()
        modelos = {"PLUMA_MODELO_LLM": "gpt-5.6-luna-2026-11-01", "PLUMA_MODELO_FICHA": "gpt-4o-mini-2024-07-18"}
        self.assertEqual(config.modelos_sin_fecha(modelos), [])
        self.assertFalse(config.avisar_modelos_sin_fecha(modelos, salida))
        self.assertEqual(salida.getvalue(), "")

    def test_fecha_a_medias_es_alias(self):
        self.assertEqual(config.modelos_sin_fecha({"A": "gpt-5.6-2026", "B": "gpt-5.6-luna-20261101"}), ["A", "B"])


class TopesEnPedidos(unittest.TestCase):
    """Cada uso arma su pedido con su tope de config.TOPES; se captura el cuerpo sin enviarlo."""

    def _capturar_generar(self, llamada) -> dict:
        cuerpos = []

        def pedir(body, reintentos=None, url=rp.LLM_URL):
            cuerpos.append(body)
            return {"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": "{}"}]}}]}

        with mock.patch.object(rp, "pedir", pedir):
            llamada()
        self.assertEqual(len(cuerpos), 1)
        return cuerpos[0]

    def _tope_openai(self, body: dict) -> int:
        return PO.armar_pedido(body, "gpt-5.6-luna", stream=False)["max_output_tokens"]

    def test_chat(self):
        self.assertEqual(rp.config_chat(0.3)["maxOutputTokens"], config.TOPES["chat"])
        self.assertEqual(self._tope_openai({"generationConfig": rp.config_chat(0.3)}), config.TOPES["chat"])

    def test_revision_y_ficha(self):
        for llamada, uso in ((lambda: rp.generar_revision("s", "u"), "revision"),
                             (lambda: rp.generar_ficha("s", "u"), "ficha"),
                             (lambda: socratico.generar_corto("s", "u"), "corto")):
            with self.subTest(uso=uso):
                self.assertEqual(self._tope_openai(self._capturar_generar(llamada)), config.TOPES[uso])

    def test_banco_socratico(self):
        capturado = {}

        def atender(_data, generar_json, _pasajes):
            capturado["cuerpo"] = self._capturar_generar(lambda: generar_json(socratico.SISTEMA_BANCO, "u"))
            return {}

        with mock.patch.object(socratico, "atender", atender):
            socratico.servicio({})
        self.assertEqual(self._tope_openai(capturado["cuerpo"]), config.TOPES["banco"])

    def test_foto(self):
        cuerpos = []

        def pedir(body):
            cuerpos.append(body)
            return {"candidates": [{"finishReason": "STOP",
                                    "content": {"parts": [{"text": '{"legible": true, "texto": "hola"}'}]}}]}

        imagen = base64.b64encode(b"\xff\xd8\xff" + b"0" * 20).decode()
        self.assertTrue(foto.transcribir(imagen, pedir)["ok"])
        self.assertEqual(self._tope_openai(cuerpos[0]), config.TOPES["foto"])

    def test_entender(self):
        cuerpos = []

        def llamar(body):
            cuerpos.append(body)
            return {"candidates": [{"content": {"parts": [{"text": "{}"}]}}]}

        with mock.patch.object(sys, "stderr", io.StringIO()):
            entender.entender([{"role": "user", "content": "¿qué es una oración simple?"}], llamar, {})
        self.assertEqual(self._tope_openai(cuerpos[0]), config.TOPES["entender"])

    def test_valores_y_entorno(self):
        self.assertEqual(config.TOPES, {"chat": 8192, "revision": 8192, "banco": 11520, "foto": 3584,
                                        "corto": 256, "ficha": 256, "juez": 1500, "entender": 500})
        with mock.patch.dict(os.environ, {"PLUMA_TOPE_BANCO": "16384", "PLUMA_TOPE_FOTO": "no-numero"}):
            self.assertEqual(config._tope("banco"), 16384)
            self.assertEqual(config._tope("foto"), 3584)


if __name__ == "__main__":
    if os.environ.get("PLUMA_SIN_RED") != "1":
        sys.exit("Correr con PLUMA_SIN_RED=1")
    unittest.main(verbosity=2)

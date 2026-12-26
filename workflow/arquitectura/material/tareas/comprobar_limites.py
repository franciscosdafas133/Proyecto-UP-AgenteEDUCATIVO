#!/usr/bin/env python3
"""Ficha limites-openai: un límite o una sobrecarga de OpenAI se reintenta una vez y todo fallo final deja una línea.

Sin red: un servidor local (PLUMA_OPENAI_URL) contesta lo que dice el guion de cada caso. La espera del reintento
se sustituye; solo se anota cuánto habría durado.
"""

import email.utils
import io
import json
import os
import sys
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

GUION: list = []      # lo que contesta cada llamada: (estado, cabeceras, cuerpo) o «mudo» / «corta»
LLAMADAS: list = []   # pedidos recibidos
SOLTAR = threading.Event()
PRIVADO = "mi oración privada alumno@correo.pe sk-abcdefghijklmnop"


class Simulado(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_POST(self):
        LLAMADAS.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
        paso = GUION.pop(0)
        if paso == "mudo":
            SOLTAR.wait(5)
            return
        if paso == "corta":
            return
        estado, cabeceras, cuerpo = paso
        self.send_response(estado)
        for nombre, valor in cabeceras.items():
            self.send_header(nombre, valor)
        self.end_headers()
        self.wfile.write(cuerpo.encode())


SERVIDOR = ThreadingHTTPServer(("127.0.0.1", 0), Simulado)
threading.Thread(target=SERVIDOR.serve_forever, daemon=True).start()
os.environ["PLUMA_OPENAI_URL"] = f"http://127.0.0.1:{SERVIDOR.server_address[1]}"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config  # noqa: E402
import error_proveedor  # noqa: E402
import proveedor_openai as PO  # noqa: E402

MODELO = "gpt-5.6-luna"
CUERPO = {"contents": [{"role": "user", "parts": [{"text": PRIVADO}]}]}
FINAL = {"status": "completed", "output": [{"type": "message", "content": [{"type": "output_text", "text": "Hola"}]}]}
BIEN = (200, {}, json.dumps(FINAL))
EMBED = (200, {}, json.dumps({"data": [{"index": 0, "embedding": [1.0]}]}))
DELTA = {"type": "response.output_text.delta", "delta": "Ho"}


def falla(estado: int, codigo: str = "x", **cabeceras):
    return (estado, {n.replace("_", "-"): v for n, v in cabeceras.items()},
            json.dumps({"error": {"message": PRIVADO, "type": codigo, "code": codigo}}))


def sse(*eventos):
    return (200, {"Content-Type": "text/event-stream"}, "".join(f"data: {json.dumps(e)}\n\n" for e in eventos))


SSE_BIEN = sse(DELTA, {"type": "response.completed", "response": FINAL})


class Limites(unittest.TestCase):
    def setUp(self):
        GUION.clear()
        LLAMADAS.clear()
        SOLTAR.clear()
        self.esperas: list[float] = []
        self.err = io.StringIO()
        for parche in (mock.patch.object(PO, "cargar_clave", lambda: "sk-prueba-falsa"),
                       mock.patch.object(PO.time, "sleep", self.esperas.append),
                       mock.patch.object(sys, "stderr", self.err)):
            parche.start()
            self.addCleanup(parche.stop)
        self.addCleanup(SOLTAR.set)

    def completar(self, *guion, **extra):
        GUION[:] = guion
        return PO.completar(CUERPO, MODELO, **extra)

    def cae(self, tipo: str, reintento: str, llamadas: int, funcion, *args, **extra):
        """Falla con ese tipo, con esas llamadas y con una sola línea que no lleva nada privado."""
        with self.assertRaises(error_proveedor.ErrorProveedor) as caso:
            funcion(*args, **extra)
        self.assertEqual(caso.exception.tipo, tipo)
        self.assertEqual(len(LLAMADAS), llamadas)
        self.assertEqual(self.err.getvalue(), f"openai: fallo modelo={MODELO} tipo={tipo} reintento={reintento}\n")
        return caso.exception

    def test_normal_una_llamada_sin_espera_ni_registro(self):
        self.completar(BIEN)
        GUION[:] = [SSE_BIEN]
        self.assertEqual([p.get("text") for p in PO.stream(CUERPO, MODELO)], ["Ho", None])
        self.assertEqual((len(LLAMADAS), self.esperas, self.err.getvalue()), (2, [], ""))

    def test_un_reintento_que_sale_bien_se_cuenta(self):
        for estado, tipo in ((429, "limite"), (500, "sobrecarga"), (502, "sobrecarga"), (503, "sobrecarga"),
                             (504, "sobrecarga")):
            with self.subTest(estado=estado):
                self.setUp()
                salida = self.completar(falla(estado), BIEN)
                self.assertEqual(salida["candidates"][0]["content"]["parts"], [{"text": "Hola"}])
                self.assertEqual(len(LLAMADAS), 2)
                self.assertEqual(LLAMADAS[0], LLAMADAS[1])
                self.assertEqual(len(self.esperas), 1)
                self.assertTrue(0.5 <= self.esperas[0] <= 1.5)
                self.assertEqual(self.err.getvalue(), f"openai: recuperado modelo={MODELO} tipo={tipo} reintento=si\n")

    def test_segundo_fallo_es_final(self):
        GUION[:] = [falla(429), falla(429)]
        exc = self.cae("limite", "si", 2, PO.completar, CUERPO, MODELO)
        self.assertIn("HTTP 429", str(exc))
        self.assertNotIn("sk-abcdefghijklmnop", str(exc))

    def test_cuerpo_que_no_es_de_openai(self):
        for cuerpo in ("<html>Bad gateway</html>", "[]", '{"error": "caído"}', '{"error": null}', ""):
            with self.subTest(cuerpo=cuerpo):
                self.setUp()
                GUION[:] = [(502, {}, cuerpo)] * 2
                self.cae("sobrecarga", "si", 2, PO.completar, CUERPO, MODELO)

    def test_sin_saldo_no_se_reintenta(self):
        GUION[:] = [falla(429, "insufficient_quota")]
        self.cae("saldo", "no", 1, PO.completar, CUERPO, MODELO)
        self.setUp()
        GUION[:] = [falla(429, "insufficient_quota")]
        self.cae("saldo", "no", 1, PO.completar, CUERPO, MODELO, reintentos=2)

    def test_pedido_malo_no_se_reintenta(self):
        GUION[:] = [falla(400)]
        self.cae("otro", "no", 1, PO.completar, CUERPO, MODELO)

    def test_plazo_y_corte_no_se_reintentan(self):
        GUION[:] = ["mudo"]
        self.cae("plazo", "no", 1, PO.completar, CUERPO, MODELO, plazo=0.3)
        self.setUp()
        GUION[:] = ["corta"]
        self.cae("red", "no", 1, PO.completar, CUERPO, MODELO)

    def test_retry_after(self):
        def fecha(segundos):
            return email.utils.formatdate(time.time() + segundos, usegmt=True)

        for valor, minimo, maximo in (("2", 2, 2), ("0", .5, 1.5), ("mañana".encode().decode("latin-1"), .5, 1.5),
                                      ("-5", .5, 1.5), ("nan", .5, 1.5), (fecha(2.9), .5, 3), (fecha(-60), .5, 1.5),
                                      ("Mon, 99 Foo 2026 99:99:99 GMT", .5, 1.5)):
            with self.subTest(valor=valor):
                self.setUp()
                self.completar(falla(429, Retry_After=valor), BIEN)
                self.assertTrue(minimo <= self.esperas[0] <= maximo, self.esperas)
        for valor in ("4", "3600", "9" * 400, fecha(60)):
            with self.subTest(valor=valor[:30]):
                self.setUp()
                GUION[:] = [falla(429, Retry_After=valor)]
                self.cae("limite", "no", 1, PO.completar, CUERPO, MODELO)
                self.assertEqual(self.esperas, [])

    def test_el_reintento_cabe_en_el_plazo(self):
        """Un error que tardó no se repite, y el segundo intento solo tiene el tiempo que queda."""
        reloj = [0.0]
        plazos = []
        abrir = PO._abrir

        def lento(url, datos, cabeceras, conexion, lectura):
            plazos.append(lectura)
            reloj[0] += self.tarda
            return abrir(url, datos, cabeceras, conexion, 5)

        def dormir(segundos):
            self.esperas.append(segundos)
            reloj[0] += segundos

        with mock.patch.object(PO, "_abrir", lento), mock.patch.object(PO.time, "monotonic", lambda: reloj[0]), \
                mock.patch.object(PO.time, "sleep", dormir):
            self.tarda = 1.0
            self.completar(falla(503), BIEN)
            self.assertEqual(plazos[0], config.PLAZO_LECTURA_S)
            self.assertAlmostEqual(plazos[1], config.PLAZO_LECTURA_S - 1.0 - self.esperas[0])
            for tarda, plazo in ((3.0, None), (0.5, 1.0)):   # tardó mucho; llamada demasiado corta
                self.setUp()
                self.tarda = tarda
                GUION[:] = [falla(503)]
                self.cae("sobrecarga", "no", 1, PO.completar, CUERPO, MODELO, plazo=plazo)

    def test_quien_pide_mas_reintentos_los_conserva(self):
        self.completar(falla(429), falla(503), BIEN, reintentos=2)
        self.assertEqual((len(LLAMADAS), self.esperas), (3, [4, 8]))
        self.setUp()
        GUION[:] = [falla(429), falla(500), EMBED]
        self.assertEqual(PO.embedir(["hola"], MODELO, 0), [[1.0]])
        self.assertEqual((len(LLAMADAS), self.esperas), (3, [4, 8]))

    def test_retry_after_no_quita_un_intento_que_cabia(self):
        for primera, segunda, esperas in (("5", "5", [5, 7]), ("5", None, [5, 7]), ("10", None, [10, 2])):
            with self.subTest(primera=primera, segunda=segunda):
                self.setUp()
                otra = falla(429, Retry_After=segunda) if segunda else falla(429)
                GUION[:] = [falla(429, Retry_After=primera), otra, EMBED]
                self.assertEqual(PO.embedir(["hola"], MODELO, 0), [[1.0]])
                self.assertEqual((len(LLAMADAS), self.esperas), (3, esperas))
        self.setUp()
        GUION[:] = [falla(429, Retry_After="10")] * 2   # dos de 10 s no caben en los 12 de siempre
        self.cae("limite", "si", 2, PO.embedir, ["hola"], MODELO, 0)

    def test_la_espera_es_al_azar(self):
        with mock.patch.object(PO.random, "uniform", return_value=0.77) as azar:
            self.completar(falla(429), BIEN)
        azar.assert_called_once_with(0.5, 1.5)
        self.assertEqual(self.esperas, [0.77])

    def test_fallo_al_leer_despues_de_un_reintento(self):
        GUION[:] = [falla(429), (200, {}, "no es json")]
        with self.assertRaises(error_proveedor.ErrorProveedor):
            PO.completar(CUERPO, MODELO)
        self.assertEqual(self.err.getvalue().splitlines()[-1], f"openai: fallo modelo={MODELO} tipo=otro reintento=si")

    def test_json_roto_en_el_stream_y_embeddings_incompletos(self):
        GUION[:] = [(200, {}, "data: {roto\n\n")]
        self.cae("otro", "no", 1, lambda: list(PO.stream(CUERPO, MODELO)))
        self.setUp()
        GUION[:] = [(200, {}, json.dumps({"data": []}))]
        self.cae("otro", "no", 1, PO.embedir, ["hola"], MODELO, 0)

    def test_stream_reintenta_antes_del_texto(self):
        GUION[:] = [falla(429), SSE_BIEN]
        self.assertEqual([p.get("text") for p in PO.stream(CUERPO, MODELO)], ["Ho", None])
        self.assertEqual(len(LLAMADAS), 2)

    def test_stream_empezado_no_se_repite(self):
        for evento, tipo in (({"type": "error", "code": "rate_limit_exceeded", "message": PRIVADO}, "limite"),
                             ({"type": "response.failed", "response": {"error": {"code": "server_error",
                                                                                "message": PRIVADO}}}, "sobrecarga")):
            with self.subTest(tipo=tipo):
                self.setUp()
                GUION[:] = [sse(DELTA, evento)]
                recibido = []

                def leer():
                    for parte in PO.stream(CUERPO, MODELO):
                        recibido.append(parte)

                self.cae(tipo, "no", 1, leer)
                self.assertEqual(recibido, [{"text": "Ho"}])

    def test_fallos_con_http_200_tambien_se_cuentan(self):
        self.completar((200, {}, json.dumps({"status": "failed", "error": {"code": "server_error", "message": PRIVADO}})))
        self.assertEqual(self.err.getvalue(), f"openai: fallo modelo={MODELO} tipo=sobrecarga reintento=no\n")
        self.setUp()
        GUION[:] = [sse(DELTA)]  # se corta sin cierre: el turno sigue recibiendo su «fin» vacío
        self.assertEqual(list(PO.stream(CUERPO, MODELO))[-1], {"fin": "", "uso": {}})
        self.assertEqual(self.err.getvalue(), f"openai: fallo modelo={MODELO} tipo=red reintento=no\n")
        self.setUp()
        GUION[:] = [(200, {}, "no es json")]
        self.cae("otro", "no", 1, PO.completar, CUERPO, MODELO)


if __name__ == "__main__":
    unittest.main()

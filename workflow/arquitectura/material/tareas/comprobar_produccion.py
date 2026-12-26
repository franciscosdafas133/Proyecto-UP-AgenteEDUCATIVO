#!/usr/bin/env python3
"""Prueba de humo del camino de producción, sin gastar: un servidor local imita a OpenAI.

Corre los mismos procesos que la app en Render:
  - responder_pluma.py por stdin (la app sin PLUMA_SERVIDOR);
  - servidor_pluma.py (PLUMA_SERVIDOR=1): /health, /v1/flujo (NDJSON, streaming) y /v1/responder.
El índice es el real (text-embedding-3-large). La clave es falsa y la URL es local: no sale nada a internet.
"""

import json
import re
import os
import subprocess
import sys
import threading
import unittest
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

MATERIAL = Path(__file__).resolve().parent.parent
PASAJE = "material-nivelacion-2026-1:p5:0001"
VECTOR = json.loads((MATERIAL / "extraido" / "embeddings.json").read_text(encoding="utf-8"))["passage"][PASAJE]
PEDIDOS: list[dict] = []


def ficha(mensaje: str) -> dict:
    # La ficha completa: el esquema es estricto y una ficha con campos de menos cae a la mínima.
    base = {"analisis": "", "sigue_tema": False, "tema": None, "seccion": None, "consultas": [], "palabra": None,
            "respuesta": None, "motivo": None, "corrige": [], "revisar_temas": [], "revisar_dice": None,
            "revisar_fuera": None, "falta": None, "avanza": False, "tildes": []}
    # El mensaje del alumno llega entre <entrada_estudiante> (T11): se compara sin las etiquetas.
    if re.sub(r"</?entrada_estudiante>", "", mensaje).strip() == "hola":
        return {**base, "quiere": "social"}
    return {**base, "quiere": "explicar", "tema": "oración simple", "consultas": ["definición de oración simple"]}


class FalsoOpenAI(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _json(self, cuerpo: dict) -> None:
        datos = json.dumps(cuerpo).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(datos)))
        self.end_headers()
        self.wfile.write(datos)

    def do_POST(self):
        pedido = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        PEDIDOS.append({"ruta": self.path, "clave": self.headers.get("Authorization"), **pedido})
        uso = {"input_tokens": 10, "output_tokens": 5, "input_tokens_details": {"cached_tokens": 0}}
        if self.path == "/v1/embeddings":
            self._json({"data": [{"index": i, "embedding": VECTOR} for i, _ in enumerate(pedido["input"])],
                        "usage": {"total_tokens": 3}})
            return
        if pedido.get("stream"):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            for trozo in ["Una oración simple tiene ", "un solo verbo conjugado [P1]. ", "¿Ves cuál es en tu ejemplo?"]:
                self.wfile.write(f"data: {json.dumps({'type': 'response.output_text.delta', 'delta': trozo})}\n\n".encode())
            final = {"type": "response.completed", "response": {"status": "completed", "usage": uso}}
            self.wfile.write(f"data: {json.dumps(final)}\n\n".encode())
            return
        texto = pedido["input"][-1]["content"][0]["text"]
        salida = json.dumps(ficha(texto.split("<<<MENSAJE>>>")[-1])) if "<<<MENSAJE>>>" in texto else "{}"
        self._json({"status": "completed", "usage": uso,
                    "output": [{"type": "message", "content": [{"type": "output_text", "text": salida}]}]})


class Produccion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.falso = ThreadingHTTPServer(("127.0.0.1", 0), FalsoOpenAI)
        threading.Thread(target=cls.falso.serve_forever, daemon=True).start()
        cls.entorno = {**os.environ, "PLUMA_OPENAI_URL": f"http://127.0.0.1:{cls.falso.server_address[1]}",
                       "OPENAI_API_KEY": "clave-de-prueba", "PLUMA_PROVEEDOR": "openai", "PLUMA_FLUJO": "nuevo"}
        cls.entorno.pop("PLUMA_SIN_RED", None)

    @classmethod
    def tearDownClass(cls):
        cls.falso.shutdown()

    def setUp(self):
        PEDIDOS.clear()

    def test_stdin_como_la_app_sin_servidor(self):
        entrada = json.dumps({"messages": [{"role": "user", "content": "q es oracion simple"}], "prueba": {}})
        proc = subprocess.run([sys.executable, str(MATERIAL / "responder_pluma.py")], input=entrada, text=True,
                              capture_output=True, env=self.entorno, cwd=MATERIAL, timeout=120)
        self.assertEqual(proc.returncode, 0, proc.stderr[-800:])
        salida = json.loads(proc.stdout)
        self.assertEqual(salida["politica"], "explicar")
        self.assertIn("Fuente: material del curso (p. 5).", salida["texto"])
        self.assertIn("flujo", salida["prueba"])
        self._revisar_pedidos()

    def test_servidor_persistente_como_en_render(self):
        proc = subprocess.Popen([sys.executable, str(MATERIAL / "servidor_pluma.py")], stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True, env=self.entorno, cwd=MATERIAL)
        try:
            linea = proc.stdout.readline()
            self.assertTrue(linea.startswith("PUERTO "), proc.stderr.read()[-800:] if not linea else linea)
            base = f"http://127.0.0.1:{int(linea.split()[1])}"
            with urllib.request.urlopen(base + "/health", timeout=10) as r:
                self.assertTrue(json.loads(r.read())["ok"])

            def post(ruta, mensaje):
                cuerpo = json.dumps({"messages": [{"role": "user", "content": mensaje}], "prueba": {}}).encode()
                req = urllib.request.Request(base + ruta, data=cuerpo, headers={"Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=120) as r:
                    return r.read().decode()

            eventos = [json.loads(l) for l in post("/v1/flujo", "¿Qué es una oración simple?").splitlines() if l.strip()]
            self.assertTrue(any(e.get("tipo") == "trozo" for e in eventos))
            fin = eventos[-1]
            self.assertEqual((fin["tipo"], fin["estado"], fin["politica"]), ("fin", "ok", "explicar"))
            self.assertIn("Fuente: material del curso (p. 5).", fin["texto"])
            self._revisar_pedidos()

            saludo = json.loads(post("/v1/responder", "hola"))
            self.assertEqual(saludo["politica"], "social")
            self.assertTrue(saludo["texto"])
        finally:
            proc.terminate()
            proc.wait(timeout=10)

    def _revisar_pedidos(self):
        rutas = [p["ruta"] for p in PEDIDOS]
        self.assertIn("/v1/embeddings", rutas)
        self.assertTrue(all(p["clave"] == "Bearer clave-de-prueba" for p in PEDIDOS))
        ficha_pedido = next(p for p in PEDIDOS if p["ruta"] == "/v1/responses" and not p.get("stream"))
        self.assertEqual(ficha_pedido["model"], "gpt-5.6-luna")
        self.assertEqual(ficha_pedido["text"]["format"]["type"], "json_schema")
        pluma = next(p for p in PEDIDOS if p.get("stream"))
        self.assertEqual((pluma["model"], pluma["reasoning"]["effort"]), ("gpt-5.6-luna", "low"))
        self.assertIn("hacer_quiz", [h["name"] for h in pluma["tools"]])
        texto_pluma = json.dumps(pluma["input"], ensure_ascii=False)
        self.assertIn("Teoría · ", texto_pluma)
        embebidos = [t for p in PEDIDOS if p["ruta"] == "/v1/embeddings" for t in p["input"]]
        self.assertFalse(any(t.startswith("Instruct:") for t in embebidos))
        self.assertEqual(next(p for p in PEDIDOS if p["ruta"] == "/v1/embeddings")["model"], "text-embedding-3-large")


if __name__ == "__main__":
    unittest.main(verbosity=1)

#!/usr/bin/env python3
"""Un OpenAI de mentira para la prueba de carga: responde con la forma y la demora del real, sin red ni saldo.

Corre en su propio proceso, así lo que se mide del tutor (memoria, CPU) es solo del tutor. Todo lo demás es real:
chat-ia/lib/pruebas/carga.test.ts lanza servidor_pluma.py con PLUMA_OPENAI_URL apuntando aquí.

Contesta según lo que le piden, como un modelo: encuentra las palabras sin tilde del texto que recibe, llama a
registrar_turno y, al redactar, nombra el caso del alumno y la nota de tildes solo si el tutor se la mandó.
"""

from __future__ import annotations

import json
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

# Segundos por llamada. Un turno del chat queda algo más lento que el promedio real (7,5 s, documentacion/ia-decide).
DEMORA = {"embeddings": 0.3, "clasificar": 2.5, "veredicto": 4.0, "detectar": 4.0, "revisor": 1.5, "redaccion": 4.0}
PRIMER_TROZO_S = 1.2
ENTRE_TROZOS_S = 0.05

# La búsqueda siempre cae en esta página: la teoría de la acentuación, el tema de los errores que «ve» el detector.
PASAJE = "material-nivelacion-2027-0:p12:0008"
VECTOR = json.loads((Path(__file__).resolve().parent / "extraido" / "embeddings.json").read_text(encoding="utf-8"))["passage"][PASAJE]
SIN_TILDE = {"arbol": "árbol", "tambien": "también", "pondria": "pondría"}


def _texto(pedido: dict, desde: int = 0) -> str:
    return "\n".join(b.get("text") or "" for m in pedido["input"][desde:] for b in m.get("content") or [])


def _sin_tilde(texto: str) -> list[dict]:
    return [{"tipo": "tilde", "fragmento": mal, "correccion": bien, "regla": "Regla general de la tilde."}
            for mal, bien in SIN_TILDE.items() if re.search(rf"\b{mal}\b", texto)]


def en_json(nombre: str, pedido: dict) -> dict:
    propiedades = pedido["text"]["format"]["schema"]["properties"]
    if nombre == "detectar":
        texto = _texto(pedido).split("<<<TEXTO>>>", 1)[-1]
        por_tema = "tema" in propiedades["errores"]["items"]["properties"]
        return {"errores": [{**e, "tema": "acentuacion", "caso": "tilde"} if por_tema else e for e in _sin_tilde(texto)]}
    if nombre == "veredicto":
        return {"analisis": "Ubicó la palabra; falta la regla.", "respuesta": "parcial", "motivo": "ubicó la palabra",
                "falta": "la regla que la explica", "avanza": True}
    if nombre == "revisor":
        return {"revela": False, "que": None}
    if nombre == "clasificar":
        # Solo el porqué (en el tema de la prueba, la segunda parte): el ejercicio sigue abierto y la respuesta
        # siguiente también pasa por el juez.
        return {"partes": [i > 0 for i in range(propiedades["partes"]["minItems"])], "veredicto": "incompleta", "error": None}
    if nombre == "redaccion":
        return {"motivo": "", "fuera_de_tema": False, "criterios": [{"puntaje": p, "observacion": "Revisa este punto."} for p in (1, 0.5, 1)]}
    raise ValueError(f"esquema sin respuesta simulada: {nombre}")


def en_turno(pedido: dict) -> tuple[dict | None, str]:
    """(llamada a herramienta, texto) de una ronda del agente."""
    resultados = "\n".join(m["output"] for m in pedido["input"] if m.get("type") == "function_call_output")
    alumno = [_texto({"input": [m]}) for m in pedido["input"] if m.get("role") == "user"][-1]
    if not resultados:
        abierto = "No hay un ejercicio abierto" not in _texto(pedido, -1)
        # Por su cuenta diría «incorrecta»: si el turno sale como un avance, lo decidió el juez.
        return {"lectura": "Trabaja un caso suyo.", "accion": "responde_ejercicio" if abierto else "abre_ejercicio",
                "ejercicio": "abierto" if abierto else "ninguno", "juicio": "incorrecta" if abierto else None, "tildes": []}, ""
    caso = re.search(r"caso \d+", alumno)
    texto = (f"Vamos paso a paso con tu {caso.group(0) if caso else 'caso'}. Lee la palabra en voz alta y separa sus "
             "sílabas: una suena más fuerte que las demás, y de ella depende la regla general [P1]. ")
    if "detalle de tildes" in resultados:
        texto += "Tu respuesta también tiene un detalle de tildes. "
    return None, texto + "¿Qué sílaba suena más fuerte y qué dice la regla de esa clase de palabra?"


class OpenAI(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _json(self, cuerpo: dict) -> None:
        datos = json.dumps(cuerpo).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(datos)))
        self.end_headers()
        self.wfile.write(datos)

    def _evento(self, dato: dict) -> None:
        self.wfile.write(f"data: {json.dumps(dato)}\n\n".encode())
        self.wfile.flush()

    def do_POST(self):
        pedido = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        uso = {"input_tokens": 10, "output_tokens": 5, "input_tokens_details": {"cached_tokens": 0}}
        if self.path == "/v1/embeddings":
            time.sleep(DEMORA["embeddings"])
            self._json({"data": [{"index": i, "embedding": VECTOR} for i, _ in enumerate(pedido["input"])],
                        "usage": {"total_tokens": 3}})
        elif pedido.get("stream"):
            llamada, texto = en_turno(pedido)
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            time.sleep(PRIMER_TROZO_S)
            if llamada:
                self._evento({"type": "response.output_item.done", "item": {
                    "type": "function_call", "call_id": "llamada-1", "name": "registrar_turno", "arguments": json.dumps(llamada)}})
            for trozo in re.findall(r"\S+\s*", texto):
                self._evento({"type": "response.output_text.delta", "delta": trozo})
                time.sleep(ENTRE_TROZOS_S)
            self._evento({"type": "response.completed", "response": {"status": "completed", "usage": uso}})
        else:
            nombre = pedido["text"]["format"]["name"]
            salida = json.dumps(en_json(nombre, pedido), ensure_ascii=False)
            time.sleep(DEMORA[nombre])
            self._json({"status": "completed", "usage": uso,
                        "output": [{"type": "message", "content": [{"type": "output_text", "text": salida}]}]})


class Servidor(ThreadingHTTPServer):
    request_queue_size = 256
    daemon_threads = True


if __name__ == "__main__":
    servidor = Servidor(("127.0.0.1", 0), OpenAI)
    print(f"PUERTO {servidor.server_address[1]}", flush=True)
    # Quien lo lanzó le deja la entrada abierta: cuando se cierra (terminó o murió), el simulador también termina.
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    sys.stdin.read()

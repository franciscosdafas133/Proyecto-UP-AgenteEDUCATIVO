#!/usr/bin/env python3
"""Proceso persistente: el índice se carga una vez y Next habla por HTTP local.

No usa FastAPI: la biblioteca estándar evita rehacer el lock con hashes de pip.
El contrato es el mismo: índice en memoria, timeout en el cliente, health y reinicio.
"""

from __future__ import annotations

import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import error_proveedor
import responder_pluma
import socratico
import quiz_practico
import foto


def rss_propio() -> int:
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        class Contadores(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        acceso = 0x0400 | 0x0010
        nucleo = ctypes.windll.kernel32
        proceso = nucleo.OpenProcess(acceso, False, os.getpid())
        contadores = Contadores()
        contadores.cb = ctypes.sizeof(contadores)
        ctypes.windll.psapi.GetProcessMemoryInfo(proceso, ctypes.byref(contadores), contadores.cb)
        nucleo.CloseHandle(proceso)
        return int(contadores.WorkingSetSize)
    with open("/proc/self/status", encoding="utf-8") as estado:
        for linea in estado:
            if linea.startswith("VmRSS:"):
                return int(linea.split()[1]) * 1024
    return 0


def volcar_ndjson(escribir, generador) -> None:
    """Escribe el flujo. Si falla después del primer evento, cierra con un error NDJSON y no relanza."""

    emitidos = 0
    vio_fin = False
    try:
        for evento in generador:
            escribir(evento)
            emitidos += 1
            if isinstance(evento, dict) and evento.get("tipo") == "fin":
                vio_fin = True
    except (Exception, SystemExit):
        if emitidos == 0:
            raise
        sys.stderr.write("servidor error en flujo\n")
        if not vio_fin:
            escribir({"tipo": "fin", "estado": "error"})


MAX_CUERPO = 5_000_000


def leer_cuerpo(crudo: bytes) -> dict | None:
    """El cuerpo del pedido como objeto JSON, o None si no lo es (bytes inválidos, JSON roto o muy anidado)."""
    try:
        data = json.loads(crudo.decode() or "{}")
    except (ValueError, UnicodeDecodeError, RecursionError):
        return None
    return data if isinstance(data, dict) else None


class Servidor(ThreadingHTTPServer):
    # Conexiones que esperan mientras se crea el hilo de otra. Por defecto son 5: una clase que envía a la vez las
    # pasa y el sistema descarta o demora las demás.
    request_queue_size = 256


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    # Plazo de cada lectura o escritura del socket: un cliente que no termina de enviar no ocupa el hilo.
    timeout = 30

    def log_message(self, fmt: str, *args) -> None:
        del fmt, args

    def _json(self, codigo: int, cuerpo: dict) -> None:
        datos = json.dumps(cuerpo, ensure_ascii=False).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(datos)))
        self.end_headers()
        self.wfile.write(datos)

    def do_GET(self) -> None:
        if self.path.split("?", 1)[0] != "/health":
            self._json(404, {"ok": False})
            return
        self._json(200, {"ok": True, "rss": rss_propio()})

    def do_POST(self) -> None:
        camino = self.path.split("?", 1)[0]
        try:
            largo = int(self.headers.get("Content-Length") or "0")
        except ValueError:
            self._json(400, {"ok": False})
            return
        if largo < 0 or largo > MAX_CUERPO:
            self._json(413, {"ok": False})
            return
        try:
            crudo = self.rfile.read(largo)
        except OSError:  # incluye el plazo vencido: el cliente dejó de enviar
            self.close_connection = True
            return
        data = leer_cuerpo(crudo)
        if data is None:
            self._json(400, {"ok": False})
            return
        motores = {"/v1/socratico": socratico.servicio, "/v1/quiz": quiz_practico.servicio, "/v1/foto": foto.servicio}
        if camino in motores:
            try:
                self._json(200, motores[camino](data))
            except (error_proveedor.ErrorProveedor, SystemExit, KeyError, TypeError, ValueError, IndexError, OSError):
                sys.stderr.write(f"servidor {camino} error\n")
                self._json(400, {"ok": False})
            return
        if camino == "/v1/flujo":
            self._flujo(data)
            return
        try:
            if camino == "/v1/responder":
                eventos = list(responder_pluma.fluir(data))
                fin = next(evento for evento in eventos if evento.get("tipo") == "fin")
                self._json(200, fin)
                return
        except (error_proveedor.ErrorProveedor, SystemExit, KeyError, TypeError, ValueError, OSError, RuntimeError, StopIteration):
            sys.stderr.write("servidor error\n")
            self._json(500, {"ok": False})
            return
        self._json(404, {"ok": False})

    def _flujo(self, data: dict) -> None:
        generador = responder_pluma.fluir(data)
        abierto = False

        def escribir(evento: dict) -> None:
            nonlocal abierto
            if not abierto:
                self.send_response(200)
                self.send_header("Content-Type", "application/x-ndjson; charset=utf-8")
                self.send_header("Connection", "close")
                self.end_headers()
                self.close_connection = True
                abierto = True
            self.wfile.write((json.dumps(evento, ensure_ascii=False) + "\n").encode())
            self.wfile.flush()

        try:
            volcar_ndjson(escribir, generador)
        except (error_proveedor.ErrorProveedor, SystemExit, KeyError, TypeError, ValueError, OSError,
                json.JSONDecodeError, RuntimeError, StopIteration):
            if abierto:
                return
            sys.stderr.write("servidor error\n")
            self._json(500, {"ok": False})
            return
        if not abierto:
            self._json(500, {"ok": False})


def main() -> None:
    responder_pluma.indice()
    sys.stderr.write("indice cargado\n")
    puerto = int(os.environ.get("PLUMA_PUERTO") or "0")
    servidor = Servidor(("127.0.0.1", puerto), Handler)
    asignado = int(servidor.server_address[1])
    sys.stdout.write(f"PUERTO {asignado}\n")
    sys.stdout.flush()
    servidor.serve_forever()


if __name__ == "__main__":
    main()

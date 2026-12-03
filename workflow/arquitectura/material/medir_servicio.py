#!/usr/bin/env python3
"""Mide arranque, RSS y latencia del proceso por pregunta y del servidor persistente.

Vertex va en mock (PLUMA_MOCK=1): la diferencia que importa es cargar el índice.
Escribe el JSON en stdout y en workflow/ejecucion/medicion-3.1.json.
"""

from __future__ import annotations

import json
import os
import statistics
import subprocess
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[2]
SALIDA = REPO / "workflow" / "ejecucion" / "medicion-3.1.json"
PEDIDO = json.dumps({"messages": [{"role": "user", "content": "qué es un adverbio"}]}, ensure_ascii=False)
PYTHON = os.environ.get("PLUMA_PYTHON") or ("python" if os.name == "nt" else "python3")


def rss_de(pid: int) -> int:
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

        nucleo = ctypes.windll.kernel32
        proceso = nucleo.OpenProcess(0x0400 | 0x0010, False, pid)
        if not proceso:
            return 0
        contadores = Contadores()
        contadores.cb = ctypes.sizeof(contadores)
        ok = ctypes.windll.psapi.GetProcessMemoryInfo(proceso, ctypes.byref(contadores), contadores.cb)
        nucleo.CloseHandle(proceso)
        return int(contadores.WorkingSetSize) if ok else 0
    try:
        with open(f"/proc/{pid}/status", encoding="utf-8") as estado:
            for linea in estado:
                if linea.startswith("VmRSS:"):
                    return int(linea.split()[1]) * 1024
    except OSError:
        return 0
    return 0


def percentil(valores: list[float], p: float) -> float:
    if not valores:
        return 0.0
    orden = sorted(valores)
    indice = min(len(orden) - 1, max(0, round((len(orden) - 1) * p)))
    return orden[indice]


def resumen(latencias: list[float], rss: list[int], arranque_s: float) -> dict:
    return {
        "arranque_s": round(arranque_s, 3),
        "latencia_p50_s": round(percentil(latencias, 0.50), 3),
        "latencia_p95_s": round(percentil(latencias, 0.95), 3),
        "latencia_mediana_s": round(statistics.median(latencias), 3),
        "rss_min": min(rss) if rss else 0,
        "rss_max": max(rss) if rss else 0,
        "rss_muestras": len(rss),
        "peticiones": len(latencias),
    }


def una_proceso() -> float:
    entorno = os.environ.copy()
    entorno["PLUMA_MOCK"] = "1"
    inicio = time.perf_counter()
    proc = subprocess.run(
        [PYTHON, str(ROOT / "responder_pluma.py")],
        input=PEDIDO.encode(),
        capture_output=True,
        env=entorno,
        check=False,
    )
    if proc.returncode != 0 or not proc.stdout.strip():
        raise SystemExit(proc.stderr.decode()[:400] or "proceso sin salida")
    return time.perf_counter() - inicio


def medir_proceso() -> dict:
    entorno = os.environ.copy()
    entorno["PLUMA_MOCK"] = "1"
    inicio = time.perf_counter()
    proc = subprocess.Popen(
        [PYTHON, str(ROOT / "responder_pluma.py")],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=entorno,
    )
    assert proc.stdin and proc.stdout
    proc.stdin.write(PEDIDO.encode())
    proc.stdin.close()
    proc.stdout.read(1)
    arranque = time.perf_counter() - inicio
    proc.wait(timeout=180)
    una_proceso()
    rss: list[int] = []
    latencias: list[float] = []

    def tanda() -> float:
        marca = time.perf_counter()
        hijo = subprocess.Popen(
            [PYTHON, str(ROOT / "responder_pluma.py")],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=entorno,
        )
        assert hijo.stdin and hijo.stdout
        hijo.stdin.write(PEDIDO.encode())
        hijo.stdin.close()
        while hijo.poll() is None:
            rss.append(rss_de(hijo.pid))
            time.sleep(0.05)
        hijo.stdout.read()
        if hijo.returncode != 0:
            raise SystemExit("proceso concurrente fallo")
        return time.perf_counter() - marca

    with ThreadPoolExecutor(max_workers=10) as pool:
        latencias = list(pool.map(lambda _: tanda(), range(10)))
    return resumen(latencias, [n for n in rss if n > 0], arranque)


def medir_servidor() -> dict:
    entorno = os.environ.copy()
    entorno["PLUMA_MOCK"] = "1"
    entorno["PLUMA_PUERTO"] = "0"
    inicio = time.perf_counter()
    proc = subprocess.Popen(
        [PYTHON, str(ROOT / "servidor_pluma.py")],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=entorno,
    )
    assert proc.stdout
    linea = proc.stdout.readline().decode()
    if not linea.startswith("PUERTO "):
        err = proc.stderr.read().decode()[:400] if proc.stderr else ""
        proc.kill()
        raise SystemExit(err or "el servidor no publico el puerto")
    puerto = int(linea.split()[1])
    url = f"http://127.0.0.1:{puerto}"
    with urllib.request.urlopen(url + "/health", timeout=30) as resp:
        if resp.status != 200:
            raise SystemExit("health")
    arranque = time.perf_counter() - inicio

    def pedir() -> float:
        marca = time.perf_counter()
        req = urllib.request.Request(url + "/v1/flujo", data=PEDIDO.encode(), method="POST")
        with urllib.request.urlopen(req, timeout=180) as resp:
            resp.read()
        return time.perf_counter() - marca

    pedir()
    rss = [rss_de(proc.pid)]
    with ThreadPoolExecutor(max_workers=10) as pool:
        latencias = list(pool.map(lambda _: pedir(), range(10)))
    rss.append(rss_de(proc.pid))
    proc.kill()
    proc.wait(timeout=20)
    return resumen(latencias, rss, arranque)


def main() -> None:
    proceso = medir_proceso()
    servidor = medir_servidor()
    informe = {
        "fecha": "2026-12-02",
        "mock": "PLUMA_MOCK=1",
        "concurrencia": 10,
        "proceso": proceso,
        "servidor": servidor,
        "mediana_baja": servidor["latencia_mediana_s"] < proceso["latencia_mediana_s"],
        "memoria_estable": servidor["rss_max"] > 0 and servidor["rss_max"] <= int(servidor["rss_min"] * 1.25) + 32_000_000,
    }
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    SALIDA.write_text(json.dumps(informe, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    json.dump(informe, sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")
    if not informe["mediana_baja"]:
        raise SystemExit("la mediana del servidor no bajo")


if __name__ == "__main__":
    main()

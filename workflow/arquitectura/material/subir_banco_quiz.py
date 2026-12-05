#!/usr/bin/env python3
"""Sube el banco del quiz (sacado de los solucionarios) a un bucket privado de Supabase.

Los solucionarios no pueden ir al repositorio, que es público. El servidor lee el banco de
Supabase al arrancar (quiz_practico.banco_remoto).

    python importar_solucionarios.py      # genera Solucionarios/_quiz/_banco/<tema>.json
    python subir_banco_quiz.py            # valida y sube; crea el bucket privado si falta
    python subir_banco_quiz.py --probar   # solo valida y cuenta, sin subir

Credenciales: SUPABASE_URL (o NEXT_PUBLIC_SUPABASE_URL) y SUPABASE_SECRET_KEY, del entorno o del
archivo --env (por defecto .env.produccion en la raíz del repositorio).
"""

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

import ejercicios as e
from quiz_practico import OBJETO_BANCO


def credenciales(ruta_env: Path) -> tuple[str, str]:
    valores = {}
    if ruta_env.is_file():
        for linea in ruta_env.read_text(encoding="utf-8").splitlines():
            if "=" in linea and not linea.lstrip().startswith("#"):
                clave, valor = linea.split("=", 1)
                valores[clave.strip()] = valor.strip().strip('"').strip("'")
    leer = lambda nombre: os.environ.get(nombre, "").strip() or valores.get(nombre, "")
    url = (leer("SUPABASE_URL") or leer("NEXT_PUBLIC_SUPABASE_URL")).rstrip("/")
    clave = leer("SUPABASE_SECRET_KEY")
    if not url or not clave:
        raise SystemExit("Faltan SUPABASE_URL y SUPABASE_SECRET_KEY")
    return url, clave


def pedir(metodo: str, url: str, clave: str, cuerpo: bytes | None = None, extra: dict | None = None):
    cabeceras = {"apikey": clave, "Authorization": f"Bearer {clave}", **(extra or {})}
    req = urllib.request.Request(url, data=cuerpo, headers=cabeceras, method=metodo)
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode() or "null")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--local", type=Path, default=e.ROOT.parents[2] / "Solucionarios" / "_quiz" / "_banco")
    parser.add_argument("--env", type=Path, default=e.ROOT.parents[2] / ".env.produccion")
    parser.add_argument("--probar", action="store_true")
    args = parser.parse_args()

    temas = {}
    for ruta in sorted(args.local.glob("*.json")):
        banco = json.loads(ruta.read_text(encoding="utf-8"))
        tema = banco.get("tema")
        if tema not in e.TEMAS or banco.get("estado") != "aprobado":
            raise SystemExit(f"{ruta.name}: tema o estado no válido")
        validos = [i for i in banco["ejercicios"] if e.preparar(i, tema)]
        if len(validos) != len(banco["ejercicios"]):
            raise SystemExit(f"{ruta.name}: {len(banco['ejercicios']) - len(validos)} ejercicios no pasan preparar()")
        temas[tema] = banco
        print(f"{tema:15} {len(validos):4}")
    total = sum(len(b["ejercicios"]) for b in temas.values())
    print(f"total {total} ejercicios en {len(temas)} temas")
    if args.probar:
        return 0

    url, clave = credenciales(args.env)
    bucket, objeto = OBJETO_BANCO.split("/", 1)
    existentes = {b["id"]: b for b in pedir("GET", f"{url}/storage/v1/bucket", clave)}
    if bucket not in existentes:
        pedir("POST", f"{url}/storage/v1/bucket", clave,
              json.dumps({"id": bucket, "name": bucket, "public": False}).encode(), {"Content-Type": "application/json"})
        print(f"bucket «{bucket}» creado (privado)")
    elif existentes[bucket].get("public"):
        raise SystemExit(f"El bucket «{bucket}» es público: no subo el banco ahí")
    cuerpo = json.dumps({"generado": date.today().isoformat(), "total": total, "temas": temas},
                        ensure_ascii=False).encode()
    pedir("POST", f"{url}/storage/v1/object/{OBJETO_BANCO}", clave, cuerpo,
          {"Content-Type": "application/json", "x-upsert": "true"})
    print(f"subido {OBJETO_BANCO} ({len(cuerpo) // 1024} KB)")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except urllib.error.HTTPError as exc:
        raise SystemExit(f"Supabase respondió {exc.code}: {exc.read().decode()[:200]}") from exc

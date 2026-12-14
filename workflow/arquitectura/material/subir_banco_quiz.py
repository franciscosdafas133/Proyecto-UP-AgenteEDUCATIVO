#!/usr/bin/env python3
"""Sube el banco del quiz (sacado de los solucionarios) a un bucket privado de Supabase.

Los solucionarios no pueden ir al repositorio, que es público. El servidor lee el banco de
Supabase al arrancar (quiz_practico.banco_remoto).

    python importar_solucionarios.py      # genera una edición nueva en Solucionarios/_quiz/_ediciones/<fecha>/
    python subir_banco_quiz.py --probar   # valida la última edición sin subir; la cobertura solo si se pasó --anterior
    python subir_banco_quiz.py            # valida y sube; crea el bucket privado si falta

Solo se publican los archivos que enumera el manifiesto de la edición (con su hash y su conteo): un
archivo viejo que quedó en la carpeta no viaja. Antes de subir se compara la cobertura con el banco
publicado; si un tema sale o pierde ejercicios, no se sube sin --aceptar-caida.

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

import auditar_banco_quiz as auditor
import ediciones_banco as ed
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


def publicado(url: str, clave: str) -> dict | None:
    """Banco que está hoy en el bucket, o None si todavía no hay ninguno."""
    try:
        return pedir("GET", f"{url}/storage/v1/object/{OBJETO_BANCO}", clave)
    except urllib.error.HTTPError as exc:
        if exc.code in (400, 404):
            return None
        raise


def cargar(carpeta: Path) -> tuple[dict, dict]:
    """Manifiesto y bancos de la edición, validados con preparar()."""
    try:
        manifiesto, bancos, sobrantes = ed.leer_edicion(carpeta)
    except ed.EdicionInvalida as exc:
        raise SystemExit(str(exc)) from exc
    for nombre in sobrantes:
        print(f"aviso: {nombre} no está en el manifiesto; no se publica")
    for tema, banco in sorted(bancos.items()):
        if tema not in e.TEMAS or banco.get("estado") != "aprobado":
            raise SystemExit(f"{tema}: tema o estado no válido")
        validos = [i for i in banco["ejercicios"] if e.preparar(i, tema)]
        if len(validos) != len(banco["ejercicios"]):
            raise SystemExit(f"{tema}: {len(banco['ejercicios']) - len(validos)} ejercicios no pasan preparar()")
        print(f"{tema:15} {len(validos):4}")
    resumen = auditor.auditar_banco(bancos)
    if resumen["errores"] > 0:
        reglas = ", ".join(f"{r}={n}" for r, n in resumen["por_regla"].items())
        raise SystemExit(
            f"La edición tiene {resumen['errores']} hallazgos de calidad ({reglas}). "
            f"Revisa con auditar_banco_quiz.py --dir {carpeta}"
        )
    return manifiesto, bancos


def revisar_caida(previa: dict[str, int], nueva: dict[str, int], origen: str, aceptar: bool) -> None:
    caidas = ed.caidas(previa, nueva)
    if not caidas:
        print(f"cobertura respecto a {origen}: sin caídas")
        return
    print(f"caída de cobertura respecto a {origen}:\n  " + "\n  ".join(caidas))
    if not aceptar:
        raise SystemExit("No subo: revisa la caída y repite con --aceptar-caida si es deliberada")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--local", type=Path, default=None,
                        help="carpeta de la edición (por defecto la última de Solucionarios/_quiz/_ediciones)")
    parser.add_argument("--anterior", type=Path, default=None, help="edición local con la que comparar en --probar")
    parser.add_argument("--env", type=Path, default=e.ROOT.parents[2] / ".env.produccion")
    parser.add_argument("--probar", action="store_true")
    parser.add_argument("--aceptar-caida", action="store_true")
    args = parser.parse_args()

    carpeta = args.local or ed.ultima_edicion(e.ROOT.parents[2] / "Solucionarios" / "_quiz" / "_ediciones")
    if carpeta is None:
        raise SystemExit("No hay ediciones: corre antes importar_solucionarios.py")
    manifiesto, temas = cargar(carpeta)
    nueva = {tema: len(b["ejercicios"]) for tema, b in temas.items()}
    total = sum(nueva.values())
    print(f"edición {manifiesto.get('edicion')}: total {total} ejercicios en {len(temas)} temas")
    if args.probar:
        if args.anterior:
            revisar_caida(ed.conteos(args.anterior), nueva, str(args.anterior), aceptar=True)
        else:
            print("no se comparó la cobertura: no se pasó --anterior")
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
    else:
        actual = publicado(url, clave)
        if isinstance(actual, dict) and isinstance(actual.get("temas"), dict):
            previa = {t: len(b.get("ejercicios") or []) for t, b in actual["temas"].items()}
            revisar_caida(previa, nueva, f"lo publicado ({actual.get('edicion') or actual.get('generado')})",
                          args.aceptar_caida)
    cuerpo = json.dumps({"generado": date.today().isoformat(), "edicion": manifiesto.get("edicion"),
                         "manifiesto": {t: {k: v for k, v in m.items() if k != "archivo"}
                                        for t, m in manifiesto["temas"].items()},
                         "total": total, "temas": temas}, ensure_ascii=False).encode()
    pedir("POST", f"{url}/storage/v1/object/{OBJETO_BANCO}", clave, cuerpo,
          {"Content-Type": "application/json", "x-upsert": "true"})
    print(f"subido {OBJETO_BANCO} ({len(cuerpo) // 1024} KB)")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except urllib.error.HTTPError as exc:
        raise SystemExit(f"Supabase respondió {exc.code}: {exc.read().decode()[:200]}") from exc

#!/usr/bin/env python3
"""Comprueba una tarea de TAREAS.md y escribe su comprobante. No se edita: su sello sale en cada comprobante.

  python3 revisar.py T1                                          mientras trabajas
  python3 revisar.py T1 --pr NÚMERO --auditoria informe-T1.md            para cerrar la tarea
  python3 revisar.py T3 --con-modelo                             mide las redacciones: gasta saldo

Las pruebas generales (tipos, estilo, página, Python, base de datos) las corre GitHub en el PR; con --pr se exige que
todas estén en verde. El comprobante queda en la carpeta privada. Sale con 0 solo si no falla nada.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

AQUI = Path(__file__).resolve().parent
PRUEBAS = AQUI / "pruebas"
# Banco y respuestas: no están en el repositorio, que es público. Se cambia con --privado.
PRIVADO = Path(os.environ.get("EDUKA_PRIVADO") or Path.home() / "eduka-privado")
PRODUCCION = "origin/produccion-enero"
MATERIAL = "workflow/arquitectura/material"
# Los usa la revisión de párrafos y la página impresa, que están en curso en otra computadora.
VEDADOS = [f"{MATERIAL}/{x}.py" for x in ("agente", "flujo", "revision", "comprension", "respaldo", "pagina_impresa")]
CONTROLES = re.compile(r"^\.github/|^supabase/|^AGENTS\.md$|^\.claude/|^\.gitleaks\.toml$|^scripts/|^workflow/entrega/")
PRUEBA = re.compile(r"\.test\.tsx?$|/tareas/comprobar_[^/]*\.py$|/prueba_[^/]*\.py$|^supabase/tests/")
PRIVADOS = re.compile(r"(^|/)(\.env(\.(?!example$)[^/]*)?$|Solucionarios/|material-verano/|eduka-privado/)|\.pem$|entrega-t\d")
SECRETOS = re.compile(r"sk-[\w-]{24,}|sb_secret_[\w-]{10,}|AIza[\w-]{35}|PRIVATE KEY-----|ghp_\w{36}|eyJ[\w-]{20,}\.eyJ[\w-]{20,}\.[\w-]{20,}")
# Pruebas que ya existen y que la tarea obliga a cambiar. Agregar archivos de prueba nuevos siempre se puede.
PUEDE_CAMBIAR = {
    "T1": {"chat-ia/components/quiz-practico.test.ts"},
    "T2": {"chat-ia/components/quiz-practico.test.ts", f"{MATERIAL}/tareas/comprobar_simulacros.py"},
    "T3": {f"{MATERIAL}/tareas/comprobar_revision_manual.py", f"{MATERIAL}/tareas/comprobar_banco_importador.py"},
}
REVISIONES = {"compilar", "auditoria", "base-de-datos", "semgrep", "CodeQL"}


def correr(comando, carpeta, env=None, plazo=900):
    comando = [shutil.which(str(comando[0])) or str(comando[0]), *map(str, comando[1:])]
    try:
        p = subprocess.run(comando, cwd=carpeta, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=plazo,
                           env={**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1", **(env or {})})
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 1, str(exc), ""
    return p.returncode, p.stdout.strip(), p.stderr.strip()


def git(repo, *args):
    codigo, salida, error = correr(["git", "-c", "core.quotePath=false", *args], repo)
    if codigo:
        raise SystemExit(f"git {args[0]}: {error or salida}")
    return salida


def sello():
    h = hashlib.sha256(Path(__file__).read_bytes())
    for p in sorted([*PRUEBAS.iterdir(), *PRIVADO.rglob("*.json")]):
        if p.is_file() and p.name != "medicion-redacciones.json":
            h.update(p.name.encode() + p.read_bytes())
    return h.hexdigest()[:16]


def codigo_propio(repo, tarea):
    """Reglas del cambio: al día, guardado, sin tocar lo ajeno ni las pruebas que lo controlan."""
    filas = [("todo está guardado en un commit", not git(repo, "status", "--porcelain", "--untracked-files=no"), "")]
    base = git(repo, "merge-base", "HEAD", PRODUCCION)
    filas.append(("parte de lo último publicado", base == git(repo, "rev-parse", PRODUCCION), "trae origin/produccion-enero a tu rama"))
    estados = [x.split("\t") for x in git(repo, "diff", "--name-status", "--no-renames", base, "HEAD").splitlines()]
    filas.append(("la rama trae cambios", bool(estados), ""))
    rutas = [r for _, r in estados]
    ajenos = [r for r in rutas if r in VEDADOS or CONTROLES.search(r)]
    filas.append(("no toca archivos ajenos ni controles", not ajenos, ", ".join(ajenos)))
    pruebas = [r for e, r in estados if e != "A" and PRUEBA.search(r) and r not in PUEDE_CAMBIAR[tarea]]
    filas.append(("no cambia pruebas que ya existían", not pruebas, ", ".join(pruebas)))
    malos = [r for r in rutas if PRIVADOS.search(r) or ((p := repo / r).is_file() and SECRETOS.search(p.read_text(encoding="utf-8", errors="ignore")))]
    filas.append(("no sube claves ni material privado", not malos, ", ".join(malos)))
    return filas


def pantalla(repo, nombre):
    destino = repo / "chat-ia/components" / f"entrega-{nombre}"
    with tempfile.TemporaryDirectory() as tmp:
        informe = Path(tmp) / "informe.json"
        try:
            shutil.copyfile(PRUEBAS / nombre, destino)
            _, salida, error = correr(["npx", "--no-install", "vitest", "run", f"components/{destino.name}",
                                       "--reporter=json", f"--outputFile={informe}"], repo / "chat-ia")
        finally:
            destino.unlink(missing_ok=True)
        casos = [t for a in json.loads(informe.read_text(encoding="utf-8"))["testResults"] for t in a["assertionResults"]] if informe.is_file() else []
    if not casos:
        return [(f"{nombre} corre", False, (error or salida)[-600:] + " · ¿corriste «npm ci» en chat-ia?")]
    limpio = lambda t: re.sub(r"\x1b\[[0-9;]*m", "", (t.get("failureMessages") or [""])[0]).split("\n")[0][:200]  # noqa: E731
    return [(t["title"], t["status"] == "passed", limpio(t)) for t in casos]


def python(repo, *args, env=None, plazo=900):
    codigo, salida, error = correr([sys.executable, *args], repo, env, plazo)
    filas = [(x[6:], x.startswith("bien"), "") for x in salida.splitlines() if x.startswith(("bien  ", "FALLA "))]
    if not filas or (codigo and all(bien for _, bien, _ in filas)):
        filas.append((f"{Path(args[0]).name} termina", False, error[-600:]))
    return filas + [(x, True, "") for x in salida.splitlines() if x.startswith("Gasto:")]


def del_pr(repo, numero, cabeza):
    codigo, salida, error = correr(["gh", "pr", "view", numero, "--json", "headRefOid,baseRefName,statusCheckRollup"], repo)
    if codigo:
        return [("el PR se puede leer", False, error)]
    pr = json.loads(salida)
    estados = {c.get("name") or c.get("context"): c.get("conclusion") or c.get("state") for c in pr["statusCheckRollup"]}
    malas = [f"{k}: {v or 'sin terminar'}" for k, v in estados.items() if v not in ("SUCCESS", "NEUTRAL", "SKIPPED")]
    faltan = REVISIONES - set(estados)
    return [("el PR va hacia produccion-enero", pr["baseRefName"] == "produccion-enero", pr["baseRefName"]),
            ("el PR tiene este mismo commit", pr["headRefOid"] == cabeza, "sube tu último commit"),
            ("todas las revisiones de GitHub están en verde", not malas and not faltan, "; ".join([*malas, *(f"falta {x}" for x in sorted(faltan))]))]


def de_la_auditoria(ruta, cabeza):
    texto = ruta.read_text(encoding="utf-8") if ruta.is_file() else ""
    return [("la auditoría leyó este mismo commit", f"COMMIT: {cabeza}" in texto, "si cambiaste algo, pide otra vuelta"),
            ("la auditoría aprobó", bool(re.search(r"^VEREDICTO: APROBADO\s*$", texto, re.M)), str(ruta))]


def main():
    global PRIVADO
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("tarea", choices=sorted(PUEDE_CAMBIAR))
    p.add_argument("--repo", type=Path, default=AQUI.parents[1])
    p.add_argument("--pr")
    p.add_argument("--auditoria", type=Path)
    p.add_argument("--con-modelo", action="store_true")
    p.add_argument("--privado", type=Path, default=PRIVADO, help="carpeta privada (por defecto, ~/eduka-privado)")
    a = p.parse_args()
    PRIVADO = a.privado.expanduser().resolve()
    if not (PRIVADO / "banco-publicado").is_dir():
        raise SystemExit(f"No encuentro la carpeta privada en {PRIVADO}. Pídesela a Johao y pásala con --privado.")
    os.environ["EDUKA_PRIVADO"] = str(PRIVADO)
    repo = a.repo.resolve()
    git(repo, "fetch", "-q", "origin", "produccion-enero")
    cabeza = git(repo, "rev-parse", "HEAD")
    publicado, nuevo = PRIVADO / "banco-publicado", PRIVADO / "banco-con-redacciones"
    subir = repo / MATERIAL / "subir_banco_quiz.py"

    def subible():
        codigo, _, error = correr([sys.executable, subir, "--probar", "--local", nuevo, "--anterior", publicado], repo)
        return [("el programa de subida acepta el banco", codigo == 0, error[-400:])]

    trabajos = {
        "T1": [lambda: pantalla(repo, "t1.test.ts")],
        "T2": [lambda: pantalla(repo, "t2.test.ts"), lambda: python(repo, PRUEBAS / "t2.py", repo, publicado)],
        "T3": [lambda: python(repo, PRUEBAS / "t3.py", "codigo", repo),
               lambda: python(repo, PRUEBAS / "t3.py", "banco", repo, publicado, nuevo), subible],
    }[a.tarea]
    if a.con_modelo and a.tarea == "T3":
        if not os.environ.get("OPENAI_API_KEY"):
            raise SystemExit("Falta OPENAI_API_KEY en el entorno. No la escribas en ningún archivo del proyecto.")
        trabajos.append(lambda: python(repo, PRUEBAS / "t3.py", "modelo", repo, nuevo, "3", plazo=3600))
    trabajos.append(lambda: codigo_propio(repo, a.tarea))
    if a.pr:
        trabajos.append(lambda: del_pr(repo, a.pr, cabeza))
    if a.auditoria:
        trabajos.append(lambda: de_la_auditoria(a.auditoria, cabeza))
    with ThreadPoolExecutor(4) as grupo:
        filas = [f for t in [grupo.submit(t) for t in trabajos] for f in t.result()]

    falta = [n for n, esta in (("--pr", a.pr), ("--auditoria", a.auditoria), ("--con-modelo", a.con_modelo or a.tarea != "T3")) if not esta]
    mal = [f for f in filas if not f[1]]
    veredicto = "FALLA" if mal else f"INCOMPLETO (falta {', '.join(falta)})" if falta else "PASA"
    lineas = [f"# Comprobante {a.tarea}: {veredicto}", "", f"- Commit: `{cabeza}`", f"- PR: {a.pr or '—'}",
              f"- Fecha: {dt.datetime.now().astimezone():%d/%m/%Y %H:%M %z}", f"- Sello del comprobador: `{sello()}`", "",
              "| | Comprobación | Detalle |", "|---|---|---|"]
    celda = lambda x: re.sub(r"\s+", " ", x).replace("|", "/")  # noqa: E731
    lineas += [f"| {'✅' if bien else '❌'} | {celda(que)} | {'' if bien else celda(por)} |" for que, bien, por in filas]
    texto = "\n".join(lineas) + "\n"
    (PRIVADO / f"comprobante-{a.tarea}.md").write_text(texto, encoding="utf-8")
    print(texto)
    return bool(mal or falta)


if __name__ == "__main__":
    sys.exit(main())

"""Prueba sellada de T2: 40 simulacros de cada evaluación. Uso: t2.py <repositorio> <banco>"""
import datetime as dt
import json
import os
import random
import sys
from pathlib import Path

repo, banco = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
os.environ["PLUMA_BANCO_QUIZ"] = str(banco)
sys.path.insert(0, str(repo / "workflow/arquitectura/material"))
import quiz_practico as q  # noqa: E402

q.banco_remoto = lambda: {}  # solo el banco de esta carpeta: nada sale a internet
CAL = json.loads((Path(__file__).parent / "calendario-2027-0.json").read_text(encoding="utf-8"))
CON_SINTAXIS, VECES = {"practica-3", "final"}, 40
partes = {}
for c in CAL["contenidos"]:
    partes.setdefault(c["tema"], set()).add(c["subtema"])
leidos = {}
leer = lambda tema: leidos.setdefault(tema, q.banco_aprobado(tema))  # noqa: E731
mal = False
for ev in CAL["evaluaciones"]:
    random.seed(ev["id"])
    dia = dt.date.fromisoformat(ev["fecha"])
    entra = {(c["tema"], c["subtema"]) for c in CAL["contenidos"] if dt.date.fromisoformat(max(c["clases"])) < dia}
    fallos, con = set(), 0
    for _ in range(VECES):
        r = q.armar(ev["id"], [], [], banco=leer)
        if not r.get("ok"):
            fallos.add(f"no se arma: {r.get('error')}")
            continue
        items = [i for s in r["secciones"] for i in s["items"]]
        con += any(i["formato"] == "sintaxis" for i in items)
        if any(i["formato"] == "redaccion" for i in items):
            fallos.add("trae una redacción")
        if len({i["id"] for i in items}) != len(items):
            fallos.add("repite una pregunta")
        if sum(s["puntos"] for s in r["secciones"]) != 20:
            fallos.add("no suma 20 puntos")
        for i in items:
            for uso in i.get("usa") or [i["tema"]]:
                tema, _, sub = uso.partition(":")
                if not ({(tema, sub)} if sub else {(tema, s) for s in partes.get(tema, {"?"})}) <= entra:
                    fallos.add(f"trae «{uso}», que no entra")
            if i["formato"] == "sintaxis" and q.e.comparar(i, i["soluciones"][0])["fraccion"] != 1:
                fallos.add(f"la clave de {i['id']} no da la nota completa")
    if ev["id"] in CON_SINTAXIS and con < VECES:
        fallos.add(f"solo {con} de {VECES} traen análisis sintáctico")
    mal |= bool(fallos)
    print(f"{'FALLA' if fallos else 'bien '} {ev['id']}: " + ("; ".join(sorted(fallos)) or f"{VECES} simulacros, {con} con análisis sintáctico"))
sys.exit(mal)

#!/usr/bin/env python3
"""Genera borradores por tema a partir de los bancos guiados y los solucionarios locales."""

import argparse
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import ejercicios as e
from ejemplos_quiz import candidatos as ejemplos_originales, redacciones
import responder_pluma as pluma
import socratico

NUMEROS = {
    tema: [numero] for numero, tema in enumerate(e.TEMAS, 1)
    if tema not in ("letras", "correo", "repaso")
} | {"letras": [19, 20], "correo": [21], "repaso": [23]}


def ejemplos_locales(tema: str, local: Path) -> dict:
    base = socratico.banco_archivo(e.CURSO["id"], tema)
    guiados = []
    if base:
        for caso in base["casos"]:
            guiados.extend({"consigna": i["pregunta"], "respuesta": i["idea"]}
                           for i in (caso["principal"], caso["comprobacion"]))
        guiados.append({"consigna": base["cierre"]["pregunta"], "respuesta": base["cierre"]["idea"]})
    muestra = []
    sintaxis = []
    for numero in NUMEROS[tema]:
        for ruta in sorted((local / "_texto").glob(f"{numero}.*.txt")):
            lineas = ruta.read_text(encoding="utf-8").splitlines()
            consignas = [s.strip() for s in lineas if re.match(r"^(?:[IVX]+[.)]|\d+[.)])\s+\D", s.strip()) and "⟦" not in s]
            claves = [s.strip() for s in lineas if "⟦c" in s or "⟦x" in s or "⟦h" in s]
            muestra.append({"consignas": consignas[:18], "respuestas_marcadas": claves[:14]})
        for ruta in sorted((local / "_siglas").glob(f"{numero}.*.json")):
            datos = json.loads(ruta.read_text(encoding="utf-8"))
            sintaxis.extend(i for pagina in datos.values() for i in pagina)
    return {"guiados": guiados, "solucionarios": muestra, "alineaciones": sintaxis[:5]}


def gemini(sistema: str, pedido: str) -> str:
    return pluma.generar("", sistema, pedido, json_mode=True, max_tokens=8192, pensamiento="minimal")


def generar(tema: str, local: Path, total: int, con_ejemplos: bool = False, con_redaccion: bool = False) -> tuple[str, int]:
    destino = local / "_borrador" / f"{tema}.json"
    rango = e.TEMAS[tema]
    corpus = pluma._corpus_y_pasajes()[0]
    fuentes = socratico.pasajes_tema(corpus, rango["desde"], rango["hasta"])
    ejemplos = ejemplos_locales(tema, local)
    if not ejemplos["guiados"] or not ejemplos["solucionarios"]:
        raise ValueError(f"Faltan ejemplos guiados o solucionario para {tema}")
    banco = json.loads(destino.read_text(encoding="utf-8")) if destino.exists() else {"estado": "borrador", "tema": tema, "ejercicios": []}
    items = {item["id"]: item for item in banco["ejercicios"]}
    if con_redaccion:
        propuestas = [i for i in redacciones(tema) if i and i["id"] not in items]
        faltan = max(0, 2 - sum(i["formato"] == "redaccion" for i in items.values()))
        for item in propuestas:
            if not faltan:
                break
            if not e.verificado(item, fuentes, gemini):
                continue
            if len(items) >= total:
                conteo = {f: sum(i["formato"] == f for i in items.values()) for f in e.FORMATOS[tema]}
                reemplazo = max((i for i in items.values() if i["formato"] != "redaccion"),
                                key=lambda i: conteo[i["formato"]])
                del items[reemplazo["id"]]
            items[item["id"]] = item
            faltan -= 1
        guardar(destino, banco, items, total)
        print(f"{tema}: {sum(i['formato'] == 'redaccion' for i in items.values())} redacciones", flush=True)
    if con_ejemplos and len(items) < total:
        propios = [i for i in ejemplos_originales(tema) if i and i["id"] not in items]
        for inicio in range(0, len(propios), 3):
            lote = propios[inicio:inicio + 3]
            for item in e.verificar_lote(lote, fuentes, gemini):
                if len(items) < total:
                    items[item["id"]] = item
            if len(items) >= total:
                break
        guardar(destino, banco, items, total)
        print(f"{tema}: {len(banco['ejercicios'])}/{total} tras comprobar ejemplos", flush=True)
    for intento in range(3 if con_ejemplos else 14):
        if len(items) >= total:
            break
        formatos = list(e.FORMATOS[tema])
        necesarios = [f for f in formatos if sum(i["formato"] == f for i in items.values()) < 2]
        preferidos = necesarios if necesarios and intento % 2 == 0 else formatos
        lote = e.generar_ejercicios(tema, preferidos, fuentes, gemini,
                                   ejemplos, min(8, max(3, total - len(items))),
                                   (f"{i['enunciado']} {i['texto']}" for i in items.values()),
                                   variante=intento)
        candidatos = [i for i in lote if i["id"] not in items]
        for item in candidatos:
            items[item["id"]] = item
        guardar(destino, banco, items, total)
        print(f"{tema}: {len(banco['ejercicios'])}/{total} (ronda {intento + 1}, {len(candidatos)} nuevos)", flush=True)
    return tema, len(banco["ejercicios"])


def guardar(destino, banco, items, total):
    banco["ejercicios"] = list(items.values())[:total]
    temporal = destino.with_suffix(".tmp")
    temporal.write_text(json.dumps(banco, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporal.replace(destino)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tema", choices=list(e.TEMAS), action="append")
    parser.add_argument("--local", type=Path, default=e.ROOT.parents[2] / "Solucionarios")
    parser.add_argument("--total", type=int, default=15)
    parser.add_argument("--paralelo", type=int, default=3)
    parser.add_argument("--completar-con-ejemplos", action="store_true")
    parser.add_argument("--asegurar-redaccion", action="store_true")
    args = parser.parse_args()
    args.local.joinpath("_borrador").mkdir(exist_ok=True)
    pluma._corpus_y_pasajes()
    temas = list(dict.fromkeys(args.tema or e.TEMAS))
    faltantes = []
    with ThreadPoolExecutor(max_workers=args.paralelo) as pool:
        futuros = {pool.submit(generar, tema, args.local, args.total,
                               args.completar_con_ejemplos, args.asegurar_redaccion): tema for tema in temas}
        for futuro in as_completed(futuros):
            tema = futuros[futuro]
            try:
                _, cantidad = futuro.result()
            except (Exception, SystemExit) as exc:
                print(f"{tema}: {type(exc).__name__}", file=sys.stderr, flush=True)
                cantidad = 0
            if cantidad < args.total:
                faltantes.append(tema)
    if faltantes:
        print(f"Borradores incompletos: {', '.join(sorted(faltantes))}", file=sys.stderr)
    return bool(faltantes)


if __name__ == "__main__":
    raise SystemExit(main())

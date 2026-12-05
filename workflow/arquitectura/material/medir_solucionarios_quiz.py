#!/usr/bin/env python3
"""Compara las soluciones de Gemini con marcas recuperables de los solucionarios locales."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from difflib import SequenceMatcher
import json
from pathlib import Path
import re

import ejercicios as e
from generar_banco_quiz import NUMEROS, gemini
import responder_pluma as pluma
import socratico

MARCA = re.compile(r"⟦([chux]+):([^⟧]+)⟧")
EJERCICIOS = re.compile(r"^EJERCICIOS(?:\s+DE\s+REPASO)?$", re.I)
CONSIGNA = re.compile(r"^[IVX]+[.)]\s+|^(?:[a-z\d]+[.)])?\s*(?:[A-Z][^.!?]{0,65}\.\s*)?"
                      r"(?:coloque|coloca|complete|completa|clasifique|identifique|corrija|corrige|"
                      r"marque|escriba|separe|encierre|tild[eé]|conjugue|subraye|señale|"
                      r"reconozca|indique|reescriba|transforme|añada|emplee|analice|distinga|redacte|"
                      r"determine|formule|consigne|encuentre|lea)\b", re.I)


def sin_marca(texto: str) -> str:
    return MARCA.sub(lambda m: m[2], texto).strip()


def candidatos(ruta: Path, tema: str) -> list[dict]:
    resultado = []
    activado = tema == "letras"
    consigna = ""
    lineas = ruta.read_text(encoding="utf-8").splitlines()
    for numero, linea in enumerate(lineas, 1):
        plano = sin_marca(linea)
        if EJERCICIOS.fullmatch(plano):
            activado = True
            continue
        if not activado or not plano:
            continue
        if CONSIGNA.match(plano):
            consigna = plano
            continue
        if not consigna or plano.startswith("[caja:") or len(plano) > 650:
            continue
        trozos = list(MARCA.finditer(linea))
        if any("x" in m[1] for m in trozos):
            siguientes = [l.strip() for l in lineas[numero:numero + 2] if l.strip()]
            correccion = sin_marca(siguientes[0]) if siguientes else ""
            if not correccion or SequenceMatcher(None, plano, correccion).ratio() < .62:
                continue
            clave = [correccion]
            consulta = "Reescribe la oración corrigiendo el error señalado en la consigna. " + plano
            tipo = "correccion"
        else:
            elegidas = [m for m in trozos if "c" in m[1] and "h" not in m[1]]
            if (not elegidas or len(elegidas) > 18 or any(len(m[2]) > 44 for m in elegidas)
                or len(plano) - sum(len(m[2]) for m in elegidas) < 3):
                continue
            if any(re.fullmatch(r"(?:[A-Z.]{1,7}|[SP]/[SP]|ST/P|OU\s*[–-]\s*P)", m[2].strip()) for m in elegidas):
                continue
            if not any(c.isalpha() for c in plano):
                continue
            cambios = {m.start(): i for i, m in enumerate(elegidas, 1)}
            consulta = MARCA.sub(lambda m: f"[{cambios[m.start()]}]" if m.start() in cambios else m[2], linea).strip()
            clave = [m[2].strip() for m in elegidas]
            tipo = "huecos"
        resultado.append({"id": f"{ruta.name.split('.')[0]}-{numero}", "tema": tema, "tipo": tipo,
                          "consigna": consigna, "consulta": consulta, "clave": clave})
    return resultado


def equivalencia(clave: str, respuesta: str) -> bool:
    if clave == "[,]":
        return not respuesta or respuesta.strip() == ","
    if e.normalizar(respuesta) == e.normalizar(clave):
        return True
    return "/" in clave and any(e.normalizar(respuesta) == e.normalizar(c) for c in clave.split("/"))


def medir(lote: list[dict], fuentes: list[dict]) -> list[dict]:
    sistema = (
        'Responde solo con {"respuestas":[{"id":"…","valores":["…"]}]}. No tienes la clave. '
        "Usa la consigna, el enunciado y el manual. En huecos, valores contiene solo "
        "el texto exacto para cada marcador, en orden. Un signo facultativo puede dejarse vacío. "
        "En corrección, devuelve la oración completa corregida como único valor."
    )
    pedido = json.dumps({"ejercicios": [{k: v for k, v in i.items() if k != "clave"} for i in lote],
                         "manual": fuentes}, ensure_ascii=False)
    respuestas = e.lista_json(gemini(sistema, pedido), "respuestas")
    por_id = {r["id"]: r.get("valores") for r in respuestas
              if isinstance(r, dict) and isinstance(r.get("id"), str)}
    salida = []
    for fila in lote:
        respuesta = por_id.get(fila["id"])
        clave = fila["clave"]
        acierto = isinstance(respuesta, list) and len(respuesta) == len(clave) and all(
            isinstance(r, str) and equivalencia(c, r) for c, r in zip(clave, respuesta)
        )
        salida.append({"id": fila["id"], "tema": fila["tema"], "tipo": fila["tipo"],
                       "acierto": acierto, "respuesta": respuesta})
    return salida


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", type=Path, default=e.ROOT.parents[2] / "Solucionarios")
    parser.add_argument("--solo-contar", action="store_true")
    parser.add_argument("--reutilizar", action="store_true", help="Recalcula los totales de las respuestas locales")
    parser.add_argument("--paralelo", type=int, default=5)
    args = parser.parse_args()
    grupos = {tema: [fila for numero in numeros for ruta in (args.local / "_texto").glob(f"{numero}.*.txt")
                     for fila in candidatos(ruta, tema)] for tema, numeros in NUMEROS.items()}
    print({k: len(v) for k, v in grupos.items()}, flush=True)
    print("Total de casos con clave recuperable:", sum(map(len, grupos.values())), flush=True)
    if args.solo_contar:
        return
    carpetas = args.local / "_validacion"
    carpetas.mkdir(exist_ok=True)
    ruta = carpetas / "solucionarios.json"
    enunciados = {f["id"]: f for filas in grupos.values() for f in filas}
    if args.reutilizar:
        resultados = json.loads(ruta.read_text(encoding="utf-8"))["resultados"]
        if {r["id"] for r in resultados} != enunciados.keys():
            parser.error("Las consignas recuperadas ya no coinciden con la corrida guardada")
    else:
        corpus = pluma._corpus_y_pasajes()[0]
        fuentes = {id: socratico.pasajes_tema(corpus, t["desde"], t["hasta"], 6500) for id, t in e.TEMAS.items()}
        resultados = []
        with ThreadPoolExecutor(max_workers=args.paralelo) as pool:
            pendientes = [pool.submit(medir, filas[i:i + 16], fuentes[tema])
                          for tema, filas in grupos.items() for i in range(0, len(filas), 16)]
            for tarea in pendientes:
                resultados += tarea.result()
    conteo = Counter(r["tema"] for r in resultados)
    aciertos = Counter(r["tema"] for r in resultados if r["acierto"])
    marcas = Counter()
    aciertos_marca = Counter()
    for resultado in resultados:
        clave = enunciados[resultado["id"]]["clave"]
        marcas[resultado["tema"]] += len(clave)
        respuesta = resultado["respuesta"]
        if isinstance(respuesta, list) and len(respuesta) == len(clave):
            aciertos_marca[resultado["tema"]] += sum(isinstance(r, str) and equivalencia(c, r)
                                                     for c, r in zip(clave, respuesta))
    resumen = {t: {"casos": n, "aciertos": aciertos[t], "marcas": marcas[t], "aciertos_marca": aciertos_marca[t]}
               for t, n in conteo.items()}
    ruta.write_text(json.dumps({"resumen": resumen, "resultados": resultados}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(resumen)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""TASK-67: deja las tres pistas de cada ítem sin regalar la respuesta, con un revisor además de las reglas.

1. El revisor (modelo) lee la pregunta, la respuesta y las pistas como lo haría el alumno: ¿después de
   leer la pista todavía tiene que tomar la decisión que pide la pregunta, o ya se la dieron?
2. Lo que falta o no pasa (reglas de socratico + revisor) se pide de nuevo, con el motivo del revisor.
3. Una pista nueva se guarda solo si pasa las reglas y el revisor. Hasta --intentos rondas por tema.

Uso: python3 pulir_pistas.py [--tema sujeto] [--seco] [--intentos 4]
Escribe el informe en extraido/eval/pistas-revisor.json.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

import socratico as s
from agregar_mini import CARPETA, items, valida as mini_valida
from rehacer_huecos import prohibidas, valido as hueco_valido

INFORME = Path(__file__).resolve().parent / "extraido" / "eval" / "pistas-revisor.json"

REVISOR = """Revisas las pistas de una práctica guiada (método socrático) de un curso universitario de lenguaje. No le hablas al estudiante.
Para cada ítem tienes la pregunta, la respuesta correcta y hasta tres pistas, que se abren en orden: cada una ayuda más que la anterior.
Pistas 1 y 2 (preguntas): delatan si dicen la respuesta, el veredicto o la categoría que se pregunta, o si traen la respuesta dentro de la propia pregunta.
Pista 3 (frase para completar): es la última ayuda antes de ver la respuesta. PUEDE dar la regla y la prueba; está bien que, al aplicarlas, la respuesta salga fácil: eso es lo que debe pasar. Delata SOLO si:
- ya escribe la respuesta, el veredicto («es correcto», «resulta adecuada», «no es un adjetivo») o la categoría que se pregunta;
- deja la respuesta casi entera a la vista: el fragmento de la oración ya escrito con unas letras faltantes («Negocios sin lic___», «la mont___»), las iniciales de cada palabra («la o___ del v___ p___»);
- muestra la tilde, letra o signo por el que se pregunta («carác___», «reú___»).
No delata: «viej___» (elegir entre vieja, viejo, viejos, viejas), «car___ter», «Si cambias «visitan» a singular, lo que también cambia es el sujeto: ___.», «La palabra «doceava» en esta oración ___ es correcta».
Marca también la pista que NO AYUDA (motivo que empiece con «no ayuda:»): solo si repite la pregunta con un espacio sin ninguna regla ni prueba, o habla de otra cosa que no lleva a la respuesta.
Sé coherente: si una pista cumple estas reglas, no la marques. Ante la duda, no la marques.
Responde solo JSON: {"items":[{"id":"...","pistas":{"1":"motivo breve o null","2":"...","3":"..."}}]} con null en las que están bien."""

GENERADOR = """Escribes pistas para una práctica guiada por el método socrático, en un curso universitario de lenguaje. No le hablas al estudiante todavía: devuelves datos.
Para cada ítem escribe solo lo que se pide en "falta":
- "mini": dos pistas, cada una una pregunta (o dos preguntas cortas), tuteando. Como Sócrates: no explicas, preguntas. La primera es indirecta, con un ejemplo cotidiano distinto del ejercicio donde se vea la misma regla. La segunda es más directa, sobre la frase del ejercicio. Ninguna dice la respuesta, la forma correcta ni el nombre técnico de lo que se pregunta, ni trae su propia respuesta, ni ofrece dos formas para elegir.
- "hueco": una frase para completar. El ___ va justo en lo que responde la pregunta (la forma, el fragmento, el sí o el no, la categoría). Puede dejar la primera letra o sílaba de una palabra que el estudiante tenga que escribir («viej___»), pero si la respuesta es un fragmento de la oración de la pregunta, el fragmento entero va en el espacio («___»). Si se pregunta por una tilde o una letra, el espacio tapa esa sílaba o letra («car___ter»). Si la respuesta es un veredicto (correcto o no, sí o no), el espacio va en el veredicto. Además, la frase da más ayuda que la pregunta: la regla o la prueba que lleva a la respuesta (por ejemplo: «Si cambias «visitan» a singular, lo que también tiene que cambiar es el sujeto: ___.»); nunca repite solo la pregunta con un espacio.
"no_escribas": palabras o raíces que no pueden aparecer. "motivo": por qué se rechazó la versión anterior; corrígelo.
Responde solo JSON: {"items":[{"id":"...","mini":["...","..."],"hueco":"..."}]} (solo las claves pedidas en "falta")."""


def revisar(tema: str, lista: list[tuple[str, dict]], generar_json) -> dict[str, dict[str, str]]:
    """{id: {"1": motivo, ...}} solo con las pistas que delatan."""
    entrada = [{"id": clave, "pregunta": it["pregunta"], "respuesta": it["idea"],
                "pistas": {str(n): p for n, p in enumerate([*(it.get("mini") or [None, None])[:2], it.get("hueco")], 1) if p}}
               for clave, it in lista]
    data = s._json(generar_json(REVISOR, f"Tema: {tema}\n\n" + json.dumps({"items": entrada}, ensure_ascii=False, indent=1)))
    salida: dict[str, dict[str, str]] = {}
    for x in data.get("items") or []:
        if not isinstance(x, dict) or not isinstance(x.get("pistas"), dict):
            continue
        malas = {n: str(m) for n, m in x["pistas"].items() if m not in (None, "", "null", False)}
        if malas:
            salida[str(x.get("id"))] = malas
    return salida


def problemas_reglas(item: dict) -> dict[str, str]:
    malas = {}
    if not mini_valida(item.get("mini"), item):
        malas["mini"] = "falta o trae la respuesta"
    if not hueco_valido(item.get("hueco"), item):
        malas["hueco"] = "trae la respuesta o no tiene ___"
    return malas


def pulir(ruta: Path, generar_json, seco: bool, intentos: int) -> dict:
    banco = json.loads(ruta.read_text(encoding="utf-8"))
    tema = banco["tema"]["nombre"]
    todos = list(items(banco))
    por_id = dict(todos)
    cambios = 0
    pendientes: dict[str, dict[str, str]] = {}
    for ronda in range(max(1, intentos) + 1):
        # Revisión de lo que hay (la primera vez, todo; después, solo lo recién cambiado).
        revisar_ids = [c for c, _ in todos] if ronda == 0 else list(pendientes)
        pendientes = {}
        for clave in revisar_ids:
            reglas = problemas_reglas(por_id[clave])
            if reglas:
                pendientes[clave] = reglas
        juicio = revisar(tema, [(c, por_id[c]) for c in revisar_ids if c not in pendientes], generar_json)
        for clave, malas in juicio.items():
            if clave in por_id:
                motivo = "; ".join(f"pista {n}: {m}" for n, m in malas.items())
                quiere = {}
                if "1" in malas or "2" in malas:
                    quiere["mini"] = motivo
                if "3" in malas:
                    quiere["hueco"] = motivo
                pendientes[clave] = quiere
        if not pendientes or ronda == intentos:
            break
        pedido = [{"id": c, "pregunta": por_id[c]["pregunta"], "respuesta": por_id[c]["idea"],
                   "lo_que_responde": por_id[c]["partes"][0]["texto"], "falta": sorted(q),
                   "motivo": "; ".join(sorted(set(q.values()))), "no_escribas": prohibidas(por_id[c])}
                  for c, q in pendientes.items()]
        data = s._json(generar_json(GENERADOR, f"Tema: {tema}\n\n" + json.dumps({"items": pedido}, ensure_ascii=False, indent=1)))
        for x in data.get("items") or []:
            clave = str(x.get("id")) if isinstance(x, dict) else ""
            if clave not in pendientes:
                continue
            item = por_id[clave]
            if "mini" in pendientes[clave] and (mini := mini_valida(x.get("mini"), item)):
                item["mini"] = mini
                cambios += 1
            if "hueco" in pendientes[clave] and (hueco := hueco_valido(x.get("hueco"), item)):
                item["hueco"] = hueco
                cambios += 1
    con_mini = sum(1 for _, it in todos if it.get("mini"))
    banco["mini"] = {"fecha": date.today().isoformat(), "revisadas": False, "con_mini": con_mini, "items": len(todos),
                     "revisor": "pulir_pistas.py"}
    if not seco and cambios:
        ruta.write_text(json.dumps(banco, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"tema": ruta.stem, "items": len(todos), "cambios": cambios, "quedan": pendientes}


def main() -> None:
    args = argparse.ArgumentParser()
    args.add_argument("--tema")
    args.add_argument("--seco", action="store_true", help="no escribe los archivos")
    args.add_argument("--intentos", type=int, default=4)
    opciones = args.parse_args()
    from responder_pluma import generar

    def generar_json(sistema: str, usuario: str) -> str:
        return generar("", sistema, usuario, json_mode=True, max_tokens=16384, pensamiento="low")

    informe = []
    for ruta in sorted(CARPETA.glob(f"{opciones.tema or '*'}.json")):
        try:
            r = pulir(ruta, generar_json, opciones.seco, opciones.intentos)
        except Exception as exc:  # noqa: BLE001 — un tema caído no frena los demás
            r = {"tema": ruta.stem, "error": type(exc).__name__}
        informe.append(r)
        quedan = r.get("quedan") or {}
        estado = r.get("error") or f"{r['cambios']} pistas nuevas · quedan {len(quedan)}"
        print(f"{ruta.stem}: {estado}", flush=True)
        for clave, q in quedan.items():
            print(f"   {clave}: {q}")
    if not opciones.seco:
        INFORME.parent.mkdir(parents=True, exist_ok=True)
        INFORME.write_text(json.dumps(informe, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"QUEDAN: {sum(len(r.get('quedan') or {}) for r in informe)} ítems · ERRORES: {sum(1 for r in informe if 'error' in r)}")


if __name__ == "__main__":
    main()

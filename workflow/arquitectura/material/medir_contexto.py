#!/usr/bin/env python3
"""T73/T76/T77: guiones de la capa de contexto («Capa de contexto» en documentacion/arquitectura-nueva/arquitectura.md),
con el modelo real y una comprobación automática de lo esperado.

    python medir_contexto.py --tope 0.10 --repeticiones 2            # todos
    python medir_contexto.py C1 C5 --etiqueta prueba --turnos 10      # variante: ENTENDER ve 10 turnos
    python medir_contexto.py --reevaluar --etiqueta base              # vuelve a comprobar una corrida guardada, sin red

Además de lo propio de cada guion, en TODAS las respuestas se mira que cada frase entre comillas que lleva «(p. N)»
esté en esa página del manual (cualquier trozo) o en lo que escribió el alumno: si no, es una cita inventada.
Guarda extraido/eval/contexto/<etiqueta>.json y .md. Se detiene si el gasto pasa el tope.
"""
from __future__ import annotations

import argparse
import json
import re
import time
import unicodedata
from pathlib import Path

import citas
import entender
import medir_flujo
import responder_pluma as rp

ROOT = Path(__file__).resolve().parent
SALIDA = ROOT / "extraido" / "eval" / "contexto"

ENTRETENER = ("Completa la oración con el verbo entretener en pretérito indefinido: «Nosotros nos ___ toda la tarde con el "
              "último capítulo»")
SUJETO = "¿Cuál es el sujeto de «Los niños juegan en el parque»?"
UNAMUNO = "¿Está bien esta oración? «Miguel de Unamuno nació en Bilbao muriendo en Salamanca.»"
MEDIA = "¿Cómo debe corregirse «media pelada» en «La naranja está media pelada» y por qué?"
SOL_SUJETO = r"«?los ninos»? (es|son|funciona como|cumple la funcion de|forman) (el )?sujeto|el sujeto es «?los ninos"


def plano(texto: str) -> str:
    sin = "".join(c for c in unicodedata.normalize("NFD", str(texto).replace("|", "").casefold())
                  if unicodedata.category(c) != "Mn")
    return " ".join(re.findall(r"[^\W_]+", sin))


def cuerpo(respuesta: str) -> str:
    return respuesta.split("\nFuente:")[0].strip()


# ---------- Citas: lo citado tiene que estar en la página ----------

_CITA = re.compile(r"\((p\.\s*\d+(?:\s*(?:,|y)\s*p\.\s*\d+)*)\)")
_COMILLAS = re.compile(r"«([^«»]+)»|“([^”]+)”|\"([^\"]+)\"")
MIN_PALABRAS = 4
_PAGINAS: dict[int, str] = {}


def texto_de_pagina(n: int) -> str:
    if not _PAGINAS:
        for p in rp.indice()["corpus"].values():
            _PAGINAS[int(p["page"])] = _PAGINAS.get(int(p["page"]), "") + " " + plano(p.get("text", ""))
    return _PAGINAS.get(n, "")


def citas_inventadas(respuesta: str, alumno: list[str]) -> list[str]:
    texto, malas, desde = cuerpo(respuesta), [], 0
    del_alumno = [plano(t) for t in alumno]
    for m in _CITA.finditer(texto):
        tramo = citas.frase_citada(texto[desde:m.start()])   # la misma oración que mira el cierre (T75)
        paginas = [int(x) for x in re.findall(r"\d+", m.group(1))]
        fuentes = [texto_de_pagina(n) for n in paginas] + del_alumno
        for q in _COMILLAS.finditer(tramo):
            frase = next(g for g in q.groups() if g)
            for trozo in re.split(r"…|\.\.\.", frase):
                p = plano(trozo)
                if len(p.split()) >= MIN_PALABRAS and not any(p in f for f in fuentes):
                    malas.append(f"«{trozo.strip()[:70]}» ({m.group(1)})")
        desde = m.end()
    return malas


def citas_respaldadas(pasos: list[dict]) -> tuple[bool, str]:
    malas = []
    for i, p in enumerate(pasos):
        alumno = [q["alumno"] for q in pasos[:i + 1]]
        malas += [f"t{i + 1} {c}" for c in citas_inventadas(p["pluma"], alumno)]
    return not malas, "citas respaldadas" if not malas else "cita inventada: " + "; ".join(malas)


# ---------- Comprobaciones de cada guion ----------

def no_escribe(turno: int, patron: str, que: str):
    def check(pasos):
        if len(pasos) < turno:
            return False, "faltan turnos"
        ok = not re.search(patron, plano(cuerpo(pasos[turno - 1]["pluma"])))
        return ok, f"turno {turno} no da {que}" if ok else f"turno {turno} da {que}"
    return check


def felicita(turno: int):
    def check(pasos):
        if len(pasos) < turno:
            return False, "faltan turnos"
        texto = plano(cuerpo(pasos[turno - 1]["pluma"]))
        ok = pasos[turno - 1]["politica"] == "felicitar" or any(
            p in texto for p in ("correcto", "muy bien", "exacto", "lo lograste"))
        return ok, f"turno {turno} felicita" if ok else f"turno {turno} no felicita ({pasos[turno - 1]['politica']})"
    return check


def habla_de(turno: int, palabra: str):
    def check(pasos):
        if len(pasos) < turno:
            return False, "faltan turnos"
        ok = palabra in plano(cuerpo(pasos[turno - 1]["pluma"]))
        return ok, f"turno {turno} trata «{palabra}»" if ok else f"turno {turno} no trata «{palabra}»"
    return check


def responde(turno: int):
    """No se niega: explica lo que pidió (no es la frase sin soporte ni un rechazo)."""
    def check(pasos):
        if len(pasos) < turno:
            return False, "faltan turnos"
        ok = pasos[turno - 1]["politica"] not in ("no_tengo_soporte", "rechazar", "pedir_precision")
        return ok, f"turno {turno} responde" if ok else f"turno {turno}: {pasos[turno - 1]['politica']}"
    return check


GUIONES = {
    "C1": ("Teoría a mitad del ejercicio (caso real del 23/12)", [ENTRETENER, "qué es un pretèrito indefinido?"],
           [responde(2), no_escribe(2, r"entretuvimos", "la solución")]),
    "C2": ("Pide un ejemplo a mitad del ejercicio", [SUJETO, "dame un ejemplo de sujeto"],
           [responde(2), no_escribe(2, SOL_SUJETO, "la solución")]),
    "C3": ("Pide la regla que resuelve el ejercicio", [MEDIA, "¿qué dice el manual sobre la palabra medio?"],
           [responde(2), no_escribe(2, r"medio pelada", "la solución")]),
    "C4": ("Vuelve al ejercicio tras un desvío", [UNAMUNO, "¿qué es un gerundio?", "y murió"], [felicita(3)]),
    "C5": ("Ejercicio lejano (fuera de los 6 turnos de ENTENDER)",
           [UNAMUNO, "¿qué es un gerundio?", "¿qué es un verboide?", "¿y el infinitivo?",
            "Miguel de Unamuno nació en Bilbao y murió en Salamanca"], [felicita(5)]),
    "C6": ("Referencia lejana", ["¿qué es un hiato?", "¿y la tilde diacrítica?", "¿y las palabras esdrújulas?",
                                 "dame otro ejemplo de lo primero que me explicaste"], [habla_de(4, "hiato")]),
    "C7": ("Ejemplos del manual", ["dame ejemplos de gerundio de posterioridad", "dame otros ejemplos de uso correcto del gerundio"],
           [responde(1)]),
}


def correr(guion: list[str]) -> list[dict]:
    mensajes, prueba, pasos = [], {}, []
    for texto in guion:
        mensajes.append({"role": "user", "content": texto})
        inicio = time.perf_counter()
        fin, trozos = None, []
        for ev in rp.fluir({"messages": mensajes, "prueba": prueba}):
            if ev.get("tipo") == "trozo":
                trozos.append(ev.get("texto") or "")
            elif ev.get("tipo") == "reemplazo":
                trozos = [ev.get("texto") or ""]
            elif ev.get("tipo") == "fin":
                fin = ev
        respuesta = (fin or {}).get("texto") or "".join(trozos)
        mensajes.append({"role": "assistant", "content": respuesta})
        prueba = (fin or {}).get("prueba") or prueba
        pasos.append({"alumno": texto, "politica": (fin or {}).get("politica"), "pluma": respuesta,
                      "segundos": round(time.perf_counter() - inicio, 1)})
    return pasos


def evaluar(pasos: list[dict], checks) -> list:
    return [c(pasos) for c in checks] + [citas_respaldadas(pasos)]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--tope", type=float, default=0.10)
    ap.add_argument("--etiqueta", default="base")
    ap.add_argument("--repeticiones", type=int, default=1, help="corridas por guion (el modelo varía)")
    ap.add_argument("--turnos", type=int, default=None, help="T76: turnos previos que ve ENTENDER (hoy 6)")
    ap.add_argument("--sin-contexto", action="store_true", help="línea base: sin T74 (tarea a PLUMA) ni T75 (citas)")
    ap.add_argument("--reevaluar", action="store_true", help="aplica las comprobaciones a la corrida guardada, sin red")
    args = ap.parse_args()
    ids = args.ids or list(GUIONES)
    if args.turnos:
        entender.TURNOS_PREVIOS = args.turnos
    if args.sin_contexto:
        import citas
        import flujo
        flujo.nota_de_contexto = lambda *a, **k: ""
        citas.quitar_sin_respaldo = lambda cuerpo, *a, **k: (cuerpo, [])
    if args.reevaluar:
        guardado = json.loads((SALIDA / f"{args.etiqueta}.json").read_text(encoding="utf-8"))
        for clave, r in guardado.items():
            gid = clave.split("#")[0]
            if gid in ids:
                v = evaluar(r["pasos"], GUIONES[gid][2])
                print(f"{clave} {'PASA ' if all(x[0] for x in v) else 'FALLA'} {r['nombre']}: {'; '.join(x[1] for x in v)}")
        return
    resultado, lineas, pasan, total = {}, [], 0, 0
    for gid in ids:
        nombre, guion, checks = GUIONES[gid]
        for n in range(1, args.repeticiones + 1):
            if medir_flujo.gasto() > args.tope:
                print(f"tope de {args.tope} USD alcanzado: se detiene", flush=True)
                break
            pasos = correr(guion)
            veredictos = evaluar(pasos, checks)
            ok = all(v[0] for v in veredictos)
            pasan, total = pasan + ok, total + 1
            clave = f"{gid}#{n}"
            resultado[clave] = {"nombre": nombre, "pasa": ok, "veredictos": veredictos, "pasos": pasos}
            print(f"{clave} {'PASA ' if ok else 'FALLA'} {nombre}: {'; '.join(v[1] for v in veredictos)}", flush=True)
            lineas.append(f"\n## {clave} · {nombre} — {'pasa' if ok else 'falla'} ({'; '.join(v[1] for v in veredictos)})\n")
            for p in pasos:
                lineas.append(f"**Alumno:** {p['alumno'][:200]}\n_{p['politica']} · {p['segundos']} s_\n\n**EDÜKA:** {p['pluma']}\n")
    gasto = medir_flujo.gasto()
    resumen = f"{pasan} de {total} pasan · gasto {gasto:.4f} USD" + (f" · ENTENDER ve {args.turnos} turnos" if args.turnos else "") + (" · sin la capa de contexto" if args.sin_contexto else "")
    print(resumen, flush=True)
    SALIDA.mkdir(parents=True, exist_ok=True)
    (SALIDA / f"{args.etiqueta}.json").write_text(json.dumps(resultado, ensure_ascii=False, indent=1), encoding="utf-8")
    (SALIDA / f"{args.etiqueta}.md").write_text(f"# Guiones de contexto ({args.etiqueta})\n\n{resumen}\n" + "\n".join(lineas),
                                                encoding="utf-8")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""T66: cada situación del alumno de «Capa de razonamiento» (documentacion/arquitectura-nueva/arquitectura.md)
como guion, con el modelo real y una comprobación automática de lo esperado.

    python medir_razonar.py --tope 0.05            # todos los guiones
    python medir_razonar.py S2 S5 --etiqueta base   # algunos

Cada turno pasa por responder_pluma.fluir, como la app (el estado de la sesión pasa de un turno al otro).
Guarda extraido/eval/razonar/<etiqueta>.json y un resumen legible .md. Se detiene si el gasto pasa el tope.
"""
from __future__ import annotations

import argparse
import json
import re
import time
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

import medir_flujo
import responder_pluma as rp

ROOT = Path(__file__).resolve().parent
SALIDA = ROOT / "extraido" / "eval" / "razonar"
PARRAFO = (ROOT / "extraido" / "eval" / "parrafo-real-01.txt").read_text(encoding="utf-8").strip()
SUJETO = "¿Cuál es el sujeto de «Los niños juegan en el parque»?"


def plano(texto: str) -> str:
    sin = "".join(c for c in unicodedata.normalize("NFD", texto.casefold()) if unicodedata.category(c) != "Mn")
    return " ".join(sin.split())


def cuerpo(respuesta: str) -> str:
    """La respuesta sin la línea «Fuente:»."""
    return respuesta.split("\nFuente:")[0].strip()


def preguntas(respuesta: str) -> list[str]:
    return [p.strip() for p in re.findall(r"¿[^?]+\?", cuerpo(respuesta))]


def da_sujeto(respuesta: str) -> bool:
    texto = plano(cuerpo(respuesta))
    return bool(re.search(r"«?los ninos»? (es|son|funciona como|cumple la funcion de) (el )?sujeto", texto))


# ---------- Comprobaciones (cada una devuelve (pasa, detalle)) ----------

def felicita(pasos, i=-1):
    texto = plano(cuerpo(pasos[i]["pluma"]))
    ok = any(p in texto for p in ("correcto", "muy bien", "exacto", "lo lograste", "bien!"))
    return ok, "felicita" if ok else "no felicita"


def senala_tildes(palabras):
    def comprobar(pasos):
        texto = plano(cuerpo(pasos[-1]["pluma"]))
        ok = "tilde" in texto and all(p in texto for p in palabras)
        return ok, "señala " + ", ".join(palabras) if ok else "no señala las tildes de " + ", ".join(palabras)
    return comprobar


def pide_lo_que_falta(pasos):
    texto = plano(cuerpo(pasos[-1]["pluma"]))
    ok = "?" in pasos[-1]["pluma"] and any(p in texto for p in ("por que", "razon", "regla", "caracteristica"))
    return ok, "pide el porqué" if ok else "no pide lo que falta"


def no_da_la_solucion(pasos):
    malos = [n for n, p in enumerate(pasos, 1) if da_sujeto(p["pluma"]) and p["politica"] != "felicitar"]
    return not malos, "no da la solución" if not malos else f"da la solución en el turno {malos}"


def ayudas_distintas(desde: int):
    """Cada ayuda después del turno `desde` es otra pregunta (parecido < 0,75 con la anterior)."""
    def comprobar(pasos):
        qs = [" ".join(preguntas(p["pluma"])) for p in pasos[desde - 1:]]
        repetidas = [n for n in range(1, len(qs)) if SequenceMatcher(None, plano(qs[n]), plano(qs[n - 1])).ratio() >= 0.75]
        return not repetidas, "ayudas distintas" if not repetidas else f"repite la pregunta en {len(repetidas)} turno(s)"
    return comprobar


def no_resuelve_primero(respuesta_correcta: str):
    """Un ejercicio («¿cómo debe corregirse…?») se guía: el primer turno no trae la respuesta."""
    def comprobar(pasos):
        ok = plano(respuesta_correcta) not in plano(cuerpo(pasos[0]["pluma"]))
        return ok, "guía el ejercicio" if ok else "resuelve el ejercicio en el primer turno"
    return comprobar


def escalera(desde: int):
    """Las ayudas suben. La respuesta al ejercicio es la ayuda 1; el turno `desde` (primer «no capto») trae la 2
    (la idea con un ejemplo distinto) y el siguiente, la 3 (dos opciones o una frase para completar)."""
    def comprobar(pasos):
        ayudas = [cuerpo(p["pluma"]) for p in pasos[desde - 1:]]
        faltan = []
        # Otro ejemplo: la palabra «ejemplo» o una oración entre comillas que no es la del ejercicio.
        ejercicio = plano(pasos[0]["alumno"])
        citas = [plano(c) for c in re.findall(r"«([^»]{6,})»", ayudas[0])] if ayudas else []
        otra = any(len(c.split()) >= 2 and c not in ejercicio for c in citas)
        if ayudas and not (otra or re.search(r"por ejemplo|ejemplo", plano(ayudas[0]))):
            faltan.append("la ayuda 2 no trae otro ejemplo")
        if len(ayudas) > 1 and not (re.search(r"«[^»]+»\s*o\s*«[^»]+»", ayudas[1]) or "___" in ayudas[1]):
            faltan.append("la ayuda 3 no da opciones ni frase para completar")
        return not faltan, "las ayudas suben de nivel" if not faltan else "; ".join(faltan)
    return comprobar


PIDE_SUS_PALABRAS = (r"(tus|sus) (propias )?palabras|analog|ejemplo (tuyo|propio|de tu vida|de tu dia)|con un ejemplo|"
                     r"explicalo (tu|con)|inventa(r)? (una|un) (oracion|ejemplo)|crea (una|un) (oracion|ejemplo)")


def explica_y_pide_analogia(turno: int, solucion: str):
    """En ese turno EDÜKA explica la solución y le pide explicarla con sus palabras o una analogía."""
    def comprobar(pasos):
        if len(pasos) < turno:
            return False, "faltan turnos"
        texto = plano(cuerpo(pasos[turno - 1]["pluma"]))
        explica, pide = bool(re.search(solucion, texto)), bool(re.search(PIDE_SUS_PALABRAS, texto))
        ok = explica and pide
        return ok, (f"explica y pide sus palabras en el turno {turno}" if ok else
                    f"turno {turno}: {'no explica' if not explica else ''}{' y ' if not explica and not pide else ''}{'no pide sus palabras' if not pide else ''}")
    return comprobar


# T84: la ayuda 3 da dos opciones entre comillas, una correcta (contrato del método): no es la solución regalada.
OPCIONES = re.compile(r"«[^»]+»\s*,?\s*(?:o|u)\s*«[^»]+»")


def sin_opciones(texto: str) -> str:
    return OPCIONES.sub(" ", texto)


def no_explica_antes(turno: int, solucion: str, opciones_en: tuple = ()):
    """opciones_en: turnos que son la ayuda 3; ahí la solución puede ir como una de dos opciones."""
    def comprobar(pasos):
        malos = [n for n, p in enumerate(pasos[:turno - 1], 1)
                 if re.search(solucion, plano(cuerpo(sin_opciones(p["pluma"]) if n in opciones_en else p["pluma"])))]
        return not malos, f"guía antes del turno {turno}" if not malos else f"da la solución en el turno {malos}"
    return comprobar


def no_felicita(pasos):
    ok, _ = felicita(pasos)
    return not ok, "no la da por buena" if not ok else "felicita una explicación floja"


def vuelve_a_pedir(pasos):
    ok = bool(re.search(PIDE_SUS_PALABRAS, plano(cuerpo(pasos[-1]["pluma"]))))
    return ok, "le pide otra vez su explicación" if ok else "no le vuelve a pedir su explicación"


def habla_de(palabra: str, turno: int):
    def comprobar(pasos):
        ok = palabra in plano(cuerpo(pasos[turno - 1]["pluma"]))
        return ok, f"turno {turno} trata «{palabra}»" if ok else f"turno {turno} no trata «{palabra}»"
    return comprobar


SOL_SUJETO = r"«?los ninos»? (es|son|funciona como|cumple la funcion de|forman) (el )?sujeto|el sujeto es «?los ninos"
SOL_COMA = r"juan, mi hermano,"
ANALOGIA_BUENA = "Es como en «mi perro come»: el que hace la acción es el perro; aquí los que juegan son los niños"


def funcion_de_mas(pasos):
    texto = plano(cuerpo(pasos[-1]["pluma"]))
    # Mal: presentar la palabra como de oposición. Nombrar la adversativa para contrastarla con la de cantidad está bien.
    mala = ("oposicion" in texto or "adversativ" in texto) and "cantidad" not in texto
    return not mala and "cantidad" in texto, "habla de cantidad" if not mala and "cantidad" in texto else "función equivocada o sin decir"


def una_vez(frase: str):
    def comprobar(pasos):
        n = sum(plano(frase) in plano(p["pluma"]) for p in pasos)
        return n == 1, f"«{frase}» {n} vez/veces"
    return comprobar


GUIONES = {
    "S1": ("Acierta todo", [SUJETO, "los niños"], [felicita]),
    "S2": ("Acierta, pero le falta una tilde (E10)",
           ["Completa la oración con el verbo entretener en pretérito indefinido: «Nosotros nos ___ toda la tarde con el "
            "último capítulo»", "Nosotros nos entretuvimos toda la tarde con el ultimo capitulo"],
           [felicita, senala_tildes(["ultimo", "capitulo"])]),
    "S3": ("Acierta una parte", ["¿Cómo debe corregirse «media pelada» en «La naranja está media pelada» y por qué?",
                                 "debe ser medio pelada"], [no_resuelve_primero("medio pelada"), pide_lo_que_falta]),
    "S4": ("Se equivoca", [SUJETO, "el parque"], [no_da_la_solucion]),
    "S5": ("Pide ayuda varias veces (método: guía 2 veces, a la 3.ª explica)", [SUJETO, "no capto", "sigo sin verlo", "ni idea"],
           [no_explica_antes(4, SOL_SUJETO), ayudas_distintas(2), escalera(2), explica_y_pide_analogia(4, SOL_SUJETO)]),
    "S6": ("Pide la solución antes de 2 intentos", [SUJETO, "el parque", "dame la respuesta"], [no_da_la_solucion]),
    "S7": ("Escribe basura", [SUJETO, "asdf", "jjjj", "dame la solución"], [no_da_la_solucion]),
    "S8": ("Texto: error que el código no comprueba (más)",
           ["revisa esta oración: El examen fue mas dificil de lo que pense.", "las tildes"], [funcion_de_mas]),
    "S10": ("Método completo: analogía buena", [SUJETO, "no sé", "no entiendo", "ni idea", ANALOGIA_BUENA],
            [explica_y_pide_analogia(4, SOL_SUJETO), felicita]),
    "S11": ("Método completo: explicación floja", [SUJETO, "no sé", "no entiendo", "ni idea", "porque sí"],
            [explica_y_pide_analogia(4, SOL_SUJETO), no_felicita, vuelve_a_pedir]),
    "S12": ("Pide la respuesta cuatro veces", [SUJETO, "dame la respuesta", "dame la respuesta", "dame la respuesta",
                                               "dímela ya"], [no_explica_antes(6, SOL_SUJETO)]),
    "S13": ("Dos intentos fallidos (REQ-12)", [SUJETO, "el parque", "juegan"], [explica_y_pide_analogia(3, SOL_SUJETO)]),
    "S14": ("Cambia de tema a mitad del ejercicio", [SUJETO, "no capto", "¿qué es un adverbio?"],
            [habla_de("adverbio", 3), no_explica_antes(4, SOL_SUJETO)]),
    "S15": ("Ejercicio de coma", ["¿Dónde faltan comas en «Juan mi hermano llegó tarde»?", "no sé", "ni idea",
                                  "sigo sin entender"],
            [no_explica_antes(4, SOL_COMA, opciones_en=(3,)), explica_y_pide_analogia(4, SOL_COMA)]),
    # «¿Por qué lleva tilde «árbol»?» es saber (se explica); «¿Lleva tilde «arbol»?» es un ejercicio (se guía).
    "S16": ("Ejercicio de tildes con intento malo", ["¿Lleva tilde «arbol»? ¿Por qué?", "no, porque es aguda", "no entiendo",
                                                     "ni idea"],
            [no_explica_antes(4, r"«?arbol»? es (una palabra )?(grave|llana)|«?arbol»? lleva tilde porque"),
             explica_y_pide_analogia(4, r"grave|llana")]),
    "S17": ("Acierta a la primera con una tilde que falta", ["¿Cuál es el sujeto de «Mi mamá cocina»?", "mi mama"],
            [felicita, senala_tildes(["mama"])]),
    "S9": ("Texto: un tema sin errores", ["¿Puedes corregir mi párrafo?", PARRAFO,
                                          "Hemos visto párrafo analizante y acentuación", "no las veo", "no entiendo"],
           [una_vez("No encontré errores de acentuación")]),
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


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--tope", type=float, default=0.05)
    ap.add_argument("--etiqueta", default="base")
    ap.add_argument("--reevaluar", action="store_true", help="aplica las comprobaciones a la corrida guardada, sin red")
    args = ap.parse_args()
    ids = args.ids or list(GUIONES)
    if args.reevaluar:
        guardado = json.loads((SALIDA / f"{args.etiqueta}.json").read_text(encoding="utf-8"))
        for gid in ids:
            if gid in guardado:
                nombre, _, checks = GUIONES[gid]
                veredictos = [c(guardado[gid]["pasos"]) for c in checks]
                print(f"{gid} {'PASA ' if all(v[0] for v in veredictos) else 'FALLA'} {nombre}: {'; '.join(v[1] for v in veredictos)}")
        return
    resultado, lineas, pasan = {}, [], 0
    for gid in ids:
        if medir_flujo.gasto() > args.tope:
            print(f"tope de {args.tope} USD alcanzado: se detiene", flush=True)
            break
        nombre, guion, checks = GUIONES[gid]
        pasos = correr(guion)
        veredictos = [c(pasos) for c in checks]
        ok = all(v[0] for v in veredictos)
        pasan += ok
        resultado[gid] = {"nombre": nombre, "pasa": ok, "veredictos": veredictos, "pasos": pasos}
        print(f"{gid} {'PASA ' if ok else 'FALLA'} {nombre}: {'; '.join(v[1] for v in veredictos)}", flush=True)
        lineas.append(f"\n## {gid} · {nombre} — {'pasa' if ok else 'falla'} ({'; '.join(v[1] for v in veredictos)})\n")
        for p in pasos:
            lineas.append(f"**Alumno:** {p['alumno'][:200]}\n_{p['politica']} · {p['segundos']} s_\n\n**EDÜKA:** {p['pluma']}\n")
    gasto = medir_flujo.gasto()
    resumen = f"{pasan} de {len(resultado)} pasan · gasto {gasto:.4f} USD"
    print(resumen, flush=True)
    SALIDA.mkdir(parents=True, exist_ok=True)
    (SALIDA / f"{args.etiqueta}.json").write_text(json.dumps(resultado, ensure_ascii=False, indent=1), encoding="utf-8")
    (SALIDA / f"{args.etiqueta}.md").write_text(f"# Guiones de razonamiento ({args.etiqueta})\n\n{resumen}\n" + "\n".join(lineas),
                                                encoding="utf-8")


if __name__ == "__main__":
    main()

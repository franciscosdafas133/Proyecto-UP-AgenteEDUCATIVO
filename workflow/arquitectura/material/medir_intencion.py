#!/usr/bin/env python3
"""Medición pequeña de la intención contra Vertex real. Pensada para gastar muy poco.

  python medir_intencion.py --calibrar         ~120 embeddings una sola vez (guarda intencion-vectores.json)
                                               y prueba cada ejemplo contra los demás: sugiere el margen.
  python medir_intencion.py --casos            ~30 embeddings de casos raros que no están en los ejemplos.
  python medir_intencion.py --casos --modelo 10   además, hasta 10 llamadas al modelo para los dudosos.

No guarda texto de alumnos: los casos son inventados.
"""

from __future__ import annotations

import argparse
import json
import time

import config
import intencion as it

# Casos raros: faltas, jerga, dos pedidos, mensajes de una palabra. Ninguno está en los ejemplos.
CASOS = [
    ("oe porfa revisame esto q escribi", "revision"),
    ("¿Le echas un ojo a mi párrafo antes de que lo entregue?", "revision"),
    ("tengo que entregar este texto mañana, ¿me dices si está bien?", "revision"),
    ("Necesito saber si mi introducción está bien redactada", "revision"),
    ("Hoy en día los celulares son indispensables para estudiar, sin embargo muchos alumnos se distraen con las redes y bajan sus notas.", "texto"),
    ("Le escribo para pedirle información sobre el horario de tutorías del curso de lenguaje, ya que no pude asistir a la primera clase.", "texto"),
    ("¿«Por qué» va junto o separado en «No sé porque llegó tarde»?", "ejercicio"),
    ("en «Los alumnos estaban medios cansados», ¿está bien «medios»?", "ejercicio"),
    ("¿Qué sujeto tiene «Se venden casas»?", "ejercicio"),
    ("¿Me explicas para qué sirven los dos puntos?", "concepto"),
    ("quiero repasar la acentuación de los hiatos", "concepto"),
    ("¿Qué categoría gramatical es «rápidamente»?", "concepto"),
    ("Mándame unos ejercicios de concordancia", "concepto"),
    ("medios no, medio", "intento"),
    ("sería la c creo", "intento"),
    ("porque el sujeto es tácito", "intento"),
    ("¿es aguda?", "intento"),
    ("ahhh no entiendo nada", "ayuda"),
    ("gracias pero igual no lo veo", "ayuda"),
    ("me perdí", "ayuda"),
    ("no sé cuál es, dime", "ayuda"),
    ("¿y cuál sería entonces?", "ayuda"),
    ("solo hemos llevado tildes", "temas"),
    ("acentuación y párrafo", "temas"),
    ("graciaaas", "social"),
    ("buenas tardes Pluma", "social"),
    ("ya entendí, gracias!!", "social"),
    ("👍", "social"),
    ("¿Cuál es el mejor celular para estudiar?", "otro"),
    ("hazme mi monografía de historia", "otro"),
]


def embed(textos: list[str]) -> list[list[float]]:
    from probar_flash import token
    from vectores_pregunta import embed_query

    return embed_query(token(), textos, it.TAREA_EMBED)[1]


def calibrar() -> None:
    tabla = it.vectores(None, config.MODELO_EMBED)
    if tabla is None:
        print("calculando vectores de los ejemplos (una sola vez)…")
        tabla = it.calcular_vectores(embed, config.MODELO_EMBED)
    datos = tabla["tabla"]
    filas = []
    for intencion, vecs in datos.items():
        for i, vec in enumerate(vecs):
            sin_el = {k: [v for j, v in enumerate(vs) if not (k == intencion and j == i)] for k, vs in datos.items()}
            pred, margen, parecido = it.por_parecido(vec, sin_el)
            filas.append((intencion, pred, margen, parecido))
    total = len(filas)
    print(f"ejemplos: {total} · acierto sin umbral (cada uno contra los demás): {sum(a == p for a, p, _, _ in filas) / total:.0%}")
    print("margen  resuelto_en_paso_1  acierto_de_esos")
    for umbral in (0.0, 0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.08, 0.10):
        dentro = [(a, p) for a, p, m, _ in filas if m >= umbral]
        acierto = sum(a == p for a, p in dentro) / len(dentro) if dentro else 0.0
        print(f"{umbral:5.2f}   {len(dentro) / total:17.0%}  {acierto:14.0%}")
    print("Elige el margen más bajo con acierto ≥ 97 % y ponlo en PLUMA_INTENCION_MARGEN (hoy", it.MARGEN, ").")


def casos(max_modelo: int) -> None:
    tabla = it.vectores(None, config.MODELO_EMBED)
    if tabla is None:
        raise SystemExit("primero: python medir_intencion.py --calibrar")
    vecs = []
    for i in range(0, len(CASOS), 8):
        vecs.extend(embed([t for t, _ in CASOS[i : i + 8]]))
    usados = 0
    filas = []
    for (texto, esperado), vec in zip(CASOS, vecs):
        pred, margen, parecido = it.por_parecido(vec, tabla["tabla"])
        fuente = "ejemplos"
        if margen < it.MARGEN:
            fuente = "dudoso"
            if usados < max_modelo:
                from responder_pluma import generar_intencion

                usados += 1
                inicio = time.perf_counter()
                pred = it.por_modelo(texto, "", generar_intencion) or "reglas"
                fuente = f"modelo {int((time.perf_counter() - inicio) * 1000)} ms"
        filas.append({"texto": texto, "esperado": esperado, "obtenido": pred, "fuente": fuente, "margen": round(margen, 3)})
    for f in filas:
        marca = "ok " if f["esperado"] == f["obtenido"] else "MAL"
        print(f"{marca} {f['esperado']:9} → {f['obtenido']:9} [{f['fuente']}, margen {f['margen']}] {f['texto'][:60]}")
    paso1 = [f for f in filas if f["fuente"] == "ejemplos"]
    modelo = [f for f in filas if f["fuente"].startswith("modelo")]
    print(json.dumps({
        "casos": len(filas),
        "resueltos_en_paso_1": len(paso1),
        "acierto_paso_1": round(sum(f["esperado"] == f["obtenido"] for f in paso1) / max(1, len(paso1)), 3),
        "al_modelo": len(modelo),
        "acierto_modelo": round(sum(f["esperado"] == f["obtenido"] for f in modelo) / max(1, len(modelo)), 3),
        "dudosos_sin_modelo": sum(f["fuente"] == "dudoso" for f in filas),
        "costo": f"{len(filas)} embeddings + {usados} llamadas cortas al modelo",
    }, ensure_ascii=False, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--calibrar", action="store_true")
    parser.add_argument("--casos", action="store_true")
    parser.add_argument("--modelo", type=int, default=0, help="máximo de llamadas al modelo (por defecto 0)")
    args = parser.parse_args()
    if args.calibrar:
        calibrar()
    if args.casos:
        casos(args.modelo)
    if not (args.calibrar or args.casos):
        parser.print_help()


if __name__ == "__main__":
    main()

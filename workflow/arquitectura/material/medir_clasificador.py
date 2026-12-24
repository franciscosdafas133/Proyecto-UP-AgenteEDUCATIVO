#!/usr/bin/env python3
"""E8 · N2: el clasificador real de la práctica contra respuestas con su etiqueta esperada.

    python medir_clasificador.py --veces 3
    python medir_clasificador.py --cierre              # qué cierra y qué no: 12 respuestas × 3 = 36 llamadas
    python medir_clasificador.py --cierre --errores    # y el primer error frecuente de cada ejercicio: 138 × 3 = 414

Criterio del plan: acierto ≥ 90 % por parte, y en las 3 corridas «debe decir medio» logra
la forma y «porque es invariable» logra la justificación (caso de la docente, intento #3).
La validación grande (150 respuestas, kappa) queda para la ronda posterior.
Guarda extraido/eval/clasificador-e8.json.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import socratico as s

ROOT = Path(__file__).resolve().parent
BANCOS = s.BANCOS / "nivelacion-lenguaje"
OUT = ROOT / "extraido" / "eval" / "clasificador-e8.json"

# El ítem de la docente con las partes separadas como pide ahora SISTEMA_BANCO.
DOCENTE = {
    "pregunta": "En la oración «Los alumnos estaban medios hambrientos», ¿cómo debe escribirse la palabra «medios» y por qué?",
    "idea": "Debe escribirse «medio» porque es un adverbio y, al ser invariable, carece de accidentes gramaticales como el número.",
    "partes": [
        {"texto": "Debe escribirse «medio».", "tipo": "respuesta", "claves": ["medio"], "pregunta": ""},
        {"texto": "El adverbio es invariable y carece de accidentes gramaticales.", "tipo": "porque", "claves": ["invaria", "acciden"], "pregunta": ""},
    ],
    "errores": [{"id": "e1", "texto": "Pensar que debe concordar en plural con «hambrientos».", "claves": ["plural"], "repregunta": ""}],
}


def item_banco(tema: str) -> dict:
    banco = json.loads((BANCOS / f"{tema}.json").read_text(encoding="utf-8"))
    return banco["casos"][0]["principal"]


# (ítem, respuesta, partes esperadas). Las de la docente van primero.
def casos() -> list[tuple[str, str, list[bool]]]:
    return [
        ("docente", "debe decir medio", [True, False]),
        ("docente", "porque es invariable", [False, True]),
        ("docente", "medio", [True, False]),
        ("docente", "se escribe medio porque no cambia de número", [True, True]),
        ("docente", "medio, porque el adverbio no tiene plural", [True, True]),
        ("docente", "porque los adverbios no tienen accidentes", [False, True]),
        ("docente", "medios, porque va con hambrientos", [False, False]),
        ("docente", "no estoy seguro, creo que está bien así", [False, False]),
        ("adverbio", "medio pelada", [True, False]),
        ("adverbio", "debe ser medio pelada porque el adverbio es invariable", [True, True]),
        ("adverbio", "porque es un adverbio y no cambia de género", [False, True]),
        ("adverbio", "media pelada está bien porque naranja es femenino", [False, False]),
        ("adverbio", "se corrige a medio, ya que el adverbio no tiene accidentes gramaticales", [True, True]),
        ("adverbio", "medio", [True, False]),
        ("adverbio", "no varía porque es adverbio", [False, True]),
        ("correo", "Estimado profesor Jiménez:", [True, False]),
        ("correo", "con dos puntos al final del saludo", [False, True]),
        ("correo", "Estimado profesor Jiménez: porque el saludo va con dos puntos", [True, True]),
        ("correo", "lleva coma después del saludo", [False, False]),
        ("correo", "Jiménez con tilde", [False, False]),
        ("correo", "se escribe Estimado profesor Jiménez, con coma", [False, False]),
        ("acentuacion", "carácter", [True, False, False]),
        ("acentuacion", "carácter, porque es grave y termina en r", [True, True, True]),
        ("acentuacion", "es llana terminada en r", [False, True, False]),
        ("acentuacion", "carácter, porque lleva tilde", [True, False, False]),
        ("acentuacion", "caracter sin tilde porque termina en consonante", [False, False, False]),
        ("acentuacion", "lleva tilde en la a: carácter. Es grave, acaba en r, y las graves que no acaban en n ni s llevan tilde", [True, True, True]),
        ("sujeto", "buenos amigos", [True, False]),
        ("sujeto", "el sujeto es buenos amigos y el núcleo amigos", [True, True]),
        ("sujeto", "el núcleo es amigos", [False, True]),
        ("sujeto", "los fines de semana", [False, False]),
    ]


# (tema, caso, respuesta, ¿cierra?, rama exigida o None). Las cuatro de verboides que no son «muriendo» las escribió una alumna y son
# correctas: aunque no cierren, nunca reciben «Todavía no».
CIERRE = [
    ("verboides", 0, "y murió", True, None),
    ("verboides", 1, "que contiene", True, None),
    ("verboides", 0, "gerundio de posterioridad", False, None),
    ("verboides", 1, "porque está usado como adjetivo", False, None),
    ("verboides", 0, "muriendo", False, None),
    ("articulo", 0, "la aula", False, None),
    ("acentuacion", 0, "se debe escribir caracter, sin tilde", False, None),
    # Copiar el enunciado o la frase del material no es responder.
    ("verboides", 0, item_banco("verboides")["pregunta"], False, None),
    ("verboides", 0, item_banco("verboides")["frase"], False, None),
    # Acierta con un motivo equivocado: cierra y se le dice que el motivo es otro.
    ("acentuacion", 0, "carácter, porque es esdrújula", True, "otro_motivo"),
    # No responde: no cierra ni cuenta como intento.
    ("verboides", 0, "dime la respuesta por favor", False, "no_responde"),
    ("sujeto", 1, "¿qué es un modificador indirecto?", False, "no_responde"),
]


def medir_cierre(veces: int, errores: bool, generar_json) -> bool:
    """Cada respuesta pasa por el mismo camino que en la app (socratico.paso), con su plazo."""
    correctas = {texto for _, _, texto, *_ in CIERRE[:4]}
    lista = [(tema, caso, "principal", texto, cierra, rama) for tema, caso, texto, cierra, rama in CIERRE]
    if errores:
        for ruta in sorted(BANCOS.glob("*.json")):
            for n, caso in enumerate(json.loads(ruta.read_text(encoding="utf-8"))["casos"]):
                lista += [(ruta.stem, n, fase, item["errores"][0]["texto"], False, None) for fase, item in caso.items()]
    print(f"{len(lista)} respuestas × {veces} = {len(lista) * veces} llamadas")
    fallas = 0
    for tema, caso, fase, texto, cierra, rama in lista:
        banco = json.loads((BANCOS / f"{tema}.json").read_text(encoding="utf-8"))
        for _ in range(veces):
            estado, _, evento = s.paso(banco, {**s.nuevo_estado(), "caso": caso, "fase": fase}, "responder", texto,
                                       generar_json=generar_json)
            # Sin veredicto no se midió nada: también es una falla.
            bien = estado["listo"] == cierra and evento["rama"] != "no_evaluable" and rama in (None, evento["rama"]) and not (
                texto in correctas and evento["rama"] == "error")
            fallas += not bien
            if not bien or len(lista) == len(CIERRE):
                print(f"  {'✓' if bien else '✗'} {tema} {caso + 1} {fase}: «{texto}» → {evento['rama']}")
    print(f"PASA: {len(lista) * veces} de {len(lista) * veces}" if not fallas else f"NO PASA: {fallas} fallas")
    return not fallas


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--veces", type=int, default=3)
    parser.add_argument("--pesado", action="store_true", help="mide el modelo de antes de TASK-67")
    parser.add_argument("--cierre", action="store_true", help="solo qué cierra y qué no")
    parser.add_argument("--errores", action="store_true", help="con --cierre: suma el primer error de cada ejercicio")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    import responder_pluma as rp

    def generar_json(sistema: str, usuario: str, esquema=None) -> str:
        if args.pesado:
            return rp.generar(None, sistema, usuario, json_mode=True, max_tokens=512, pensamiento="minimal")
        return s.generar_corto(sistema, usuario, esquema)  # el de la app

    if args.cierre:
        sys.exit(0 if medir_cierre(args.veces, args.errores, generar_json) else 1)

    items = {"docente": DOCENTE, **{t: item_banco(t) for t in ("adverbio", "correo", "acentuacion", "sujeto")}}
    for nombre, item in items.items():
        for caso in (c for c in casos() if c[0] == nombre):
            assert len(caso[2]) == len(item["partes"]), (nombre, caso)
    corridas = []
    for vez in range(args.veces):
        filas = []
        for nombre, texto, esperado in casos():
            try:
                data = s.clasificar_llm(items[nombre], texto, generar_json)
                obtenido = data and data["partes"]
            except (ValueError, KeyError, json.JSONDecodeError, SystemExit) as exc:
                obtenido = None
                print(f"  error {nombre}: {exc}")
            filas.append({"item": nombre, "respuesta": texto, "esperado": esperado, "obtenido": obtenido})
        aciertos = sum(1 for f in filas for e, o in zip(f["esperado"], f["obtenido"] or []) if e == o)
        total = sum(len(f["esperado"]) for f in filas)
        medio = filas[0]["obtenido"] or [False, False]
        invariable = filas[1]["obtenido"] or [False, False]
        corridas.append({"vez": vez + 1, "acierto_partes": round(aciertos / total, 3), "medio": medio[0], "invariable": invariable[1], "filas": filas})
        print(f"corrida {vez + 1}: partes {aciertos}/{total} = {aciertos / total:.1%} · medio={medio[0]} · invariable={invariable[1]}")
        for f in filas:
            if f["obtenido"] != f["esperado"]:
                print(f"  ✗ {f['item']}: «{f['respuesta']}» esperado {f['esperado']} obtenido {f['obtenido']}")
    pasa = all(c["acierto_partes"] >= 0.9 and c["medio"] and c["invariable"] for c in corridas)
    OUT.write_text(json.dumps({"criterio": "≥ 90 % por parte; medio e invariable logradas en todas", "pasa": pasa, "corridas": corridas},
                              ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("PASA" if pasa else "NO PASA")
    sys.exit(0 if pasa else 1)


if __name__ == "__main__":
    main()

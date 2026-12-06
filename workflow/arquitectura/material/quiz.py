#!/usr/bin/env python3
"""Prueba que el agente pide con una función.

La clave de cada ítem queda en disco. El estudiante solo ve la pregunta
y, después de contestar, si acertó.
"""

import json
import re
import threading
from pathlib import Path
from urllib.parse import urlencode

# quiz.pide_quiz: el servidor abre el quiz por intención, con el mismo criterio que el navegador.
from intencion import pide_quiz  # noqa: F401

ROOT = Path(__file__).resolve().parent
ESTADO = ROOT / "extraido" / "quiz-activo.json"

# Palabra de quiz tolerante a erratas: «quizz», «quis», «kiz», «cuestonario», «exámen», «prueva»…
# Es una mención, no un pedido: para abrir el quiz se usa pide_quiz (intencion.py).
PALABRA_QUIZ = re.compile(
    r"\b(?:(?:qu|k)[iy][sz]{1,2}(?:es)?|[cq]u?e?st?[iy]?on[aá]rios?|ex[aá]m[eé]n(?:es)?|prue[bv]as?)\b",
    re.I,
)

DECLARACIONES = [
    {
        "name": "hacer_quiz",
        "description": (
            "Abre el quiz práctico con el tema o simulacro que pidió el estudiante."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "tema": {
                    "type": "STRING",
                    "description": "Tema del curso que el estudiante quiere practicar.",
                },
            },
            "required": ["tema"],
        },
    },
    {
        "name": "calificar_respuesta",
        "description": (
            "Califica la respuesta del estudiante en la prueba en curso "
            "y devuelve el resultado y la siguiente pregunta, o el puntaje final."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "respuesta": {
                    "type": "STRING",
                    "description": "Lo que contestó el estudiante, por ejemplo B o la segunda.",
                }
            },
            "required": ["respuesta"],
        },
    },
]


# servidor_pluma atiende cada petición en su propio hilo (ThreadingHTTPServer) y
# fluir() se consume entero en ese hilo. Con una variable global, dos alumnos
# simultáneos podían leer o guardar la prueba del otro.
_hilo = threading.local()


def _memoria_actual():
    return getattr(_hilo, "estado", False)


def fijar_estado(estado: dict | None) -> None:
    """Si se fija, la prueba vive en memoria (de este hilo) y no en el archivo local."""
    _hilo.estado = estado


def estado_memoria():
    return _memoria_actual()


def cargar() -> dict | None:
    _memoria = _memoria_actual()
    if _memoria is not False:
        if not isinstance(_memoria, dict) or not _memoria.get("preguntas"):
            return None
        return _memoria
    if not ESTADO.is_file():
        return None
    try:
        data = json.loads(ESTADO.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None
    if not data.get("preguntas"):
        return None
    return data


def guardar(estado: dict) -> None:
    if _memoria_actual() is not False:
        _hilo.estado = estado
        return
    ESTADO.parent.mkdir(parents=True, exist_ok=True)
    ESTADO.write_text(json.dumps(estado, ensure_ascii=False, indent=2), encoding="utf-8")


def en_curso() -> bool:
    estado = cargar()
    return bool(estado) and not estado.get("terminado") and estado["indice"] < len(estado["preguntas"])


def aviso() -> str:
    estado = cargar()
    if not estado or estado.get("terminado") or estado["indice"] >= len(estado["preguntas"]):
        return ""
    actual = estado["indice"] + 1
    total = len(estado["preguntas"])
    return (
        f"Hay una prueba en curso sobre {estado['tema']}, pregunta {actual} de {total}. "
        "Si el estudiante contesta esa pregunta, llama a calificar_respuesta. "
        "Si pide otra cosa, no la llames."
    )


def _letra(respuesta: str, pregunta: dict) -> str | None:
    texto = respuesta.strip()
    palabra = {
        "a": "A",
        "b": "B",
        "c": "C",
        "1": "A",
        "2": "B",
        "3": "C",
        "primera": "A",
        "primero": "A",
        "segunda": "B",
        "segundo": "B",
        "tercera": "C",
        "tercero": "C",
    }
    bajo = texto.casefold()
    if bajo in palabra:
        return palabra[bajo]
    hallado = re.match(
        r"^(?:la\s+|el\s+|opci[oó]n\s+)?(a|b|c|primera|primero|segunda|segundo|tercera|tercero)\b",
        bajo,
    )
    if hallado and len(texto) < 24:
        return palabra[hallado.group(1)]
    for clave, opcion in pregunta["opciones"].items():
        if opcion.casefold() in bajo:
            return clave
    return None


def parece_respuesta(texto: str) -> bool:
    estado = cargar()
    if not estado or estado.get("terminado") or estado["indice"] >= len(estado["preguntas"]):
        return False
    return _letra(texto, estado["preguntas"][estado["indice"]]) is not None


def _mostrar(estado: dict) -> str:
    item = estado["preguntas"][estado["indice"]]
    total = len(estado["preguntas"])
    numero = estado["indice"] + 1
    return (
        f"Pregunta {numero} de {total}.\n\n"
        f"{item['enunciado']}\n\n"
        f"A) {item['opciones']['A']}\n"
        f"B) {item['opciones']['B']}\n"
        f"C) {item['opciones']['C']}"
    )


def hacer(pasajes: list[dict], tema: str, cantidad: int, generar_json) -> str:
    del pasajes, cantidad, generar_json
    consulta = urlencode({"pedir": tema.strip()[:300]}) if tema.strip() else ""
    enlace = f"/quiz?{consulta}" if consulta else "/quiz"
    return f"[Abre el quiz práctico]({enlace}) para elegir el tiempo y empezar."


def calificar(respuesta: str) -> str:
    estado = cargar()
    if not estado or estado.get("terminado") or estado["indice"] >= len(estado["preguntas"]):
        return "No hay una prueba en curso."
    item = estado["preguntas"][estado["indice"]]
    letra = _letra(respuesta, item)
    if letra is None:
        return "No distingo la opción. Responde A, B o C.\n\n" + _mostrar(estado)
    # La sala docente cuenta los errores por opción elegida.
    item["elegida"] = letra
    if letra == item["correcta"]:
        estado["aciertos"] += 1
        juicio = "Correcto."
    else:
        juicio = f"No. Según el material, la opción es {item['correcta']}."
    if item.get("por_que"):
        juicio += " " + item["por_que"]
    estado["indice"] += 1
    if estado["indice"] >= len(estado["preguntas"]):
        estado["terminado"] = True
        total = len(estado["preguntas"])
        juicio += f"\n\nPrueba terminada: {estado['aciertos']} de {total}."
    else:
        juicio += "\n\n" + _mostrar(estado)
    guardar(estado)
    return juicio


def ejecutar(nombre: str, args: dict, pasajes: list[dict], generar_json) -> str:
    if nombre == "hacer_quiz":
        return hacer(pasajes, str(args.get("tema") or ""), args.get("cantidad") or 5, generar_json)
    if nombre == "calificar_respuesta":
        return calificar(str(args.get("respuesta") or ""))
    return "No conozco esa función."

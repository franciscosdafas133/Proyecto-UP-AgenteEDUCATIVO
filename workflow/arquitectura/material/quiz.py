#!/usr/bin/env python3
"""Prueba que el agente pide con una función.

La clave de cada ítem queda en disco. El estudiante solo ve la pregunta
y, después de contestar, si acertó.
"""

import json
import re
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ESTADO = ROOT / "extraido" / "quiz-activo.json"

DECLARACIONES = [
    {
        "name": "hacer_quiz",
        "description": (
            "Arma una prueba de opción múltiple con los pasajes del manual "
            "y devuelve solo la primera pregunta, sin la respuesta."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "tema": {
                    "type": "STRING",
                    "description": "Tema del curso que el estudiante quiere practicar.",
                },
                "cantidad": {
                    "type": "INTEGER",
                    "description": "Número de preguntas, entre 1 y 10. Si no lo dice, 5.",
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


def _parse(raw: str) -> dict:
    texto = raw.strip()
    if texto.startswith("```"):
        texto = re.sub(r"^```(?:json)?", "", texto).strip()
        texto = re.sub(r"```$", "", texto).strip()
    try:
        return json.loads(texto)
    except json.JSONDecodeError:
        inicio = texto.find("[")
        if inicio == -1:
            raise
        decodificador = json.JSONDecoder()
        items = []
        i = inicio + 1
        while i < len(texto):
            while i < len(texto) and texto[i] in " \n\r\t,":
                i += 1
            if i >= len(texto) or texto[i] == "]":
                break
            try:
                obj, fin = decodificador.raw_decode(texto, i)
            except json.JSONDecodeError:
                break
            if isinstance(obj, dict):
                items.append(obj)
            i = fin
        if not items:
            raise
        return {"preguntas": items}


def _opciones(raw) -> dict[str, str] | None:
    """Normaliza A/B/C aunque el modelo mande minúsculas o una lista."""
    if isinstance(raw, dict):
        mapa = {}
        for clave, valor in raw.items():
            letra = str(clave).strip().upper()[:1]
            if letra in "ABC":
                mapa[letra] = str(valor or "").strip()
        if all(mapa.get(letra) for letra in "ABC"):
            return {letra: mapa[letra] for letra in "ABC"}
        return None
    if isinstance(raw, list) and len(raw) >= 3:
        textos = [str(item or "").strip() for item in raw[:3]]
        if all(textos):
            return {"A": textos[0], "B": textos[1], "C": textos[2]}
    return None


def _preguntas_validas(data: dict, cantidad: int) -> list[dict]:
    preguntas = []
    for item in data.get("preguntas") or []:
        if not isinstance(item, dict):
            continue
        opciones = _opciones(item.get("opciones"))
        correcta = str(item.get("correcta") or "").strip().upper()[:1]
        enunciado = str(item.get("enunciado") or "").strip()
        if not opciones or correcta not in "ABC" or not enunciado:
            continue
        preguntas.append(
            {
                "enunciado": enunciado,
                "opciones": opciones,
                "correcta": correcta,
                "por_que": str(item.get("por_que") or "").strip(),
            }
        )
        if len(preguntas) >= cantidad:
            break
    return preguntas


MAX_ANTERIORES = 10


def _anteriores(previo: dict | None) -> list[dict]:
    """Una prueba nueva no borra las de antes: la sala docente las necesita."""
    if not isinstance(previo, dict):
        return []
    lista = [p for p in previo.get("anteriores") or [] if isinstance(p, dict)]
    if previo.get("preguntas") and previo.get("indice", 0) > 0:
        lista.append({clave: valor for clave, valor in previo.items() if clave != "anteriores"})
    return lista[-MAX_ANTERIORES:]


def hacer(pasajes: list[dict], tema: str, cantidad: int, generar_json) -> str:
    tema = (tema or "el material del curso").strip()
    try:
        cantidad = int(cantidad)
    except (TypeError, ValueError):
        cantidad = 5
    cantidad = min(10, max(1, cantidad))
    if not pasajes:
        return "No pude armar la prueba con el material de ese tema. Prueba con otro tema del curso."
    bloques = []
    for src in pasajes:
        bloques.append(f"{src['title']}\n{str(src['text'])[:1500]}")
    sistema = (
        "Armas una prueba de opción múltiple solo con los pasajes del manual. "
        "No inventes reglas que esos pasajes no digan. "
        "Cada ítem tiene un enunciado, tres opciones y una sola correcta. "
        "No menciones páginas. No copies la barra con la que el manual separa sílabas: escribe la palabra entera. "
        'Responde solo JSON {"preguntas":[{"enunciado":"","opciones":{"A":"","B":"","C":""},"correcta":"A","por_que":""}]}.'
    )
    usuario = f"Tema: {tema}\nCantidad: {cantidad}\n\nPasajes:\n\n" + "\n\n".join(bloques)
    preguntas: list[dict] = []
    for intento in range(2):
        try:
            data = _parse(generar_json(sistema, usuario))
        except (json.JSONDecodeError, SystemExit, TypeError, ValueError):
            continue
        if not isinstance(data, dict):
            continue
        preguntas = _preguntas_validas(data, cantidad)
        if preguntas:
            break
    if not preguntas:
        return "No pude armar la prueba con el material de ese tema. Prueba con otro tema del curso."
    estado = {
        "tema": tema,
        "preguntas": preguntas,
        "indice": 0,
        "aciertos": 0,
        "terminado": False,
        "anteriores": _anteriores(cargar()),
    }
    guardar(estado)
    return f"Prueba sobre {tema}. Una pregunta por turno.\n\n" + _mostrar(estado)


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

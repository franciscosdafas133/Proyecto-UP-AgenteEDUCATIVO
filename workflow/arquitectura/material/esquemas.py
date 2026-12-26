"""Esquemas JSON de los correctores y clasificadores (T16).

Cada salida del modelo que decide una nota, si una respuesta es correcta, el avance o una política
tiene aquí su esquema: campos exactos, tipos, enumeraciones, largos máximos y sin campos extra.

- Con OpenAI, el esquema viaja en el pedido como Structured Outputs (text.format json_schema, strict).
- Al volver, `leer` valida localmente. Lo que no cumple se descarta: el corrector toma el resultado
  más seguro (nota 0, no correcta, sin avance o sin calificar) y se registra en stderr una línea
  JSON sin texto del estudiante.

El validador cubre solo el subconjunto que usan estos esquemas (type, enum, anyOf, properties,
required, additionalProperties: false, items, minItems/maxItems, maxLength).
"""

from __future__ import annotations

import copy
import inspect
import json
import re

import registro_seguridad

# Claves que se validan aquí pero que Structured Outputs no acepta en modo estricto.
_SOLO_LOCAL = ("maxLength", "minLength")
_CERCA = re.compile(r"```(?:json)?[ \t]*\n?(.*?)\n?[ \t]*```", re.S)


# ---------- Esquemas ----------

def _texto(maximo: int) -> dict:
    return {"type": "string", "maxLength": maximo}


def _objeto(propiedades: dict) -> dict:
    return {"type": "object", "additionalProperties": False, "properties": propiedades,
            "required": list(propiedades)}


def _uno_de(valores, nulo: bool = False) -> dict:
    valores = list(valores)
    if not valores:
        return {"type": "null"}
    opcion = {"type": "string", "enum": valores}
    return {"anyOf": [opcion, {"type": "null"}]} if nulo else opcion


def clasificar(partes: int, errores: list[str]) -> dict:
    """socratico.clasificar_llm: una casilla por parte, el veredicto y el id del error frecuente (o null)."""
    return _objeto({
        "partes": {"type": "array", "items": {"type": "boolean"}, "minItems": partes, "maxItems": partes},
        "veredicto": {"type": "string", "enum": ["correcta", "incompleta", "incorrecta", "no_evaluable"]},
        "error": _uno_de(errores, nulo=True),
    })


ANALOGIA = _objeto({
    "veredicto": {"type": "string", "enum": ["entendio", "cerca", "no"]},
    "detalle": _texto(600),
})

REDACCION = _objeto({
    # El motivo va primero: el modelo dice de qué trata el texto antes de decidir si es de otro tema.
    "motivo": _texto(1500),
    "fuera_de_tema": {"type": "boolean"},
    "criterios": {
        "type": "array", "minItems": 3, "maxItems": 3,
        "items": _objeto({"puntaje": {"type": "number", "enum": [0, 0.5, 1]}, "observacion": _texto(1500)}),
    },
})


def abiertas(casos: int) -> dict:
    """ejercicios.revisar_abiertas: un veredicto por respuesta escrita dudosa."""
    return _objeto({
        "casos": {
            "type": "array", "maxItems": max(1, casos),
            "items": _objeto({"id": _texto(200), "correcta": {"type": "boolean"}, "motivo": _texto(500)}),
        },
    })


DETECTAR = _objeto({
    "errores": {
        "type": "array", "maxItems": 30,
        "items": _objeto({
            "tipo": {"type": "string", "enum": ["tilde", "puntuacion", "concordancia"]},
            "fragmento": _texto(300),
            "correccion": _texto(300),
            "regla": _texto(400),
        }),
    },
})


def detectar_tema(temas) -> dict:
    """revision.detectar (TASK-64): todos los errores del texto, cada uno con su tema del manual."""
    return _objeto({
        "errores": {
            "type": "array", "maxItems": 30,
            "items": _objeto({
                "tema": {"type": "string", "enum": sorted(temas)},
                "caso": _texto(120),
                "tipo": {"type": "string", "enum": ["tilde", "puntuacion", "concordancia", "otro"]},
                "fragmento": _texto(300),
                "correccion": _texto(300),
                "regla": _texto(400),
            }),
        },
    })


def respaldo(pasajes) -> dict:
    """respaldo.citar (T11): por cada error, el pasaje del manual y la oración que dice su regla (o null)."""
    return _objeto({
        "reglas": {
            "type": "array", "maxItems": 30,
            "items": _objeto({
                "n": {"type": "integer"},
                "pasaje": _uno_de(list(pasajes), nulo=True),
                "cita": {"type": ["string", "null"], "maxLength": 600},
            }),
        },
    })


def foto_temas(temas) -> dict:
    """foto.revisar: hasta tres ids de tema del curso."""
    return _objeto({"temas": {"type": "array", "maxItems": 3, "items": {"type": "string", "enum": sorted(temas)}}})


def foto_revision(criterios) -> dict:
    """foto.revisar: observaciones con fragmento literal, pregunta guía, criterio, página y tema."""
    return _objeto({
        "cumple": {"type": "boolean"},
        "observaciones": {
            "type": "array", "maxItems": 20,
            "items": _objeto({
                "fragmento": _texto(600),
                "pregunta": _texto(400),
                "criterio": {"type": "string", "enum": sorted(criterios)},
                "pagina": {"type": "integer"},
                "tema": _texto(40),
            }),
        },
    })


def comprension(intenciones) -> dict:
    """comprension.pedir: la ficha de main (quiere, sigue_tema, palabra)."""
    return _objeto({
        "quiere": {"type": "string", "enum": list(intenciones)},
        "sigue_tema": {"type": "boolean"},
        "palabra": {"type": ["string", "null"], "maxLength": 60},
    })


MAX_REVISAR_TEMAS = 10


def ficha(quiere, secciones, temas_revision=("todos",)) -> dict:
    """entender.entender: la ficha del flujo nuevo."""
    return _objeto({
        # Razonamiento (capa de razonamiento dentro de ENTENDER): va primero, el modelo lo escribe antes de decidir.
        "analisis": _texto(600),
        "quiere": {"type": "string", "enum": list(quiere)},
        "sigue_tema": {"type": "boolean"},
        "tema": {"type": ["string", "null"], "maxLength": 300},
        "seccion": _uno_de(sorted(secciones), nulo=True),
        "consultas": {"type": "array", "maxItems": 2, "items": _texto(600)},
        "palabra": {"type": ["string", "null"], "maxLength": 60},
        "respuesta": {"type": ["string", "null"], "enum": ["correcta", "parcial", "incorrecta", None]},
        "motivo": {"type": ["string", "null"], "maxLength": 300},
        "corrige": {"type": "array", "maxItems": 20, "items": {"type": "integer"}},
        "revisar_temas": {"type": "array", "maxItems": MAX_REVISAR_TEMAS, "items": {"type": "string", "enum": sorted(temas_revision)}},
        "revisar_dice": {"type": ["string", "null"], "maxLength": 120},
        # T11: lo que el alumno pide revisar y no es un tema del manual (no se cambia por el tema más parecido).
        "revisar_fuera": {"type": ["string", "null"], "maxLength": 120},
        "falta": {"type": ["string", "null"], "maxLength": 300},
        "avanza": {"type": "boolean"},
        "tildes": {"type": "array", "maxItems": 6,
                   "items": _objeto({"palabra": _texto(40), "correcta": _texto(40)})},
    })


# ---------- Pedido ----------

def para_openai(esquema):
    """Copia del esquema sin las claves que Structured Outputs estricto no admite."""
    if isinstance(esquema, dict):
        return {k: para_openai(v) for k, v in esquema.items() if k not in _SOLO_LOCAL}
    if isinstance(esquema, list):
        return [para_openai(v) for v in esquema]
    return copy.deepcopy(esquema)


def llamar(generar, sistema: str, usuario: str, nombre: str, esquema: dict) -> str:
    """Llama al enchufe del modelo. Si acepta `esquema`, se lo pasa (los dobles de prueba no lo necesitan)."""
    try:
        acepta = "esquema" in inspect.signature(generar).parameters
    except (TypeError, ValueError):
        acepta = False
    if acepta:
        return generar(sistema, usuario, esquema=(nombre, esquema))
    return generar(sistema, usuario)


# ---------- Validación ----------

def _tipo_ok(dato, tipo: str) -> bool:
    if tipo == "object":
        return isinstance(dato, dict)
    if tipo == "array":
        return isinstance(dato, list)
    if tipo == "string":
        return isinstance(dato, str)
    if tipo == "boolean":
        return isinstance(dato, bool)
    if tipo == "integer":
        return isinstance(dato, int) and not isinstance(dato, bool)
    if tipo == "number":
        return isinstance(dato, (int, float)) and not isinstance(dato, bool)
    if tipo == "null":
        return dato is None
    return False


def _igual(a, b) -> bool:
    """En enum, 1 no es True ni "1": mismo tipo (los números se comparan como números)."""
    numero = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool)  # noqa: E731
    if numero(a) and numero(b):
        return a == b
    return type(a) is type(b) and a == b


def motivo(dato, esquema: dict, ruta: str = "$") -> str | None:
    """None si `dato` cumple el esquema; si no, una pista corta (solo nombres del esquema)."""
    if "anyOf" in esquema:
        if not any(motivo(dato, opcion, ruta) is None for opcion in esquema["anyOf"]):
            return f"{ruta}: ninguna opción"
        return None
    tipos = esquema.get("type")
    if tipos is not None:
        tipos = tipos if isinstance(tipos, list) else [tipos]
        if not any(_tipo_ok(dato, t) for t in tipos):
            return f"{ruta}: tipo"
    if "enum" in esquema and not any(_igual(dato, v) for v in esquema["enum"]):
        return f"{ruta}: fuera de enum"
    if isinstance(dato, str) and "maxLength" in esquema and len(dato) > esquema["maxLength"]:
        return f"{ruta}: muy largo"
    if isinstance(dato, list):
        if len(dato) > esquema.get("maxItems", len(dato)):
            return f"{ruta}: demasiados elementos"
        if len(dato) < esquema.get("minItems", 0):
            return f"{ruta}: faltan elementos"
        if "items" in esquema:
            for i, elemento in enumerate(dato):
                falla = motivo(elemento, esquema["items"], f"{ruta}[{i}]")
                if falla:
                    return falla
    if isinstance(dato, dict):
        propiedades = esquema.get("properties", {})
        if esquema.get("additionalProperties") is False and any(k not in propiedades for k in dato):
            return f"{ruta}: campo extra"  # sin el nombre: lo escribió el modelo
        for clave in esquema.get("required", []):
            if clave not in dato:
                return f"{ruta}.{clave}: falta"
        for clave, sub in propiedades.items():
            if clave in dato:
                falla = motivo(dato[clave], sub, f"{ruta}.{clave}")
                if falla:
                    return falla
    return None


def _sin_repetidas(pares):
    salida = {}
    for clave, valor in pares:
        if clave in salida:
            raise ValueError("clave repetida")
        salida[clave] = valor
    return salida


def _constante(_valor):
    raise ValueError("NaN o Infinity")


def leer(crudo, esquema: dict, corrector: str, cercas: bool = False) -> dict | None:
    """JSON estricto que cumple el esquema, o None (y una línea en stderr).

    Solo un objeto JSON, sin prosa antes ni después. `cercas`: se quita un bloque ```json … ``` que
    envuelva TODO el texto (donde el código de siempre ya lo hacía); después se valida igual de estricto.
    """
    texto = str(crudo or "").strip()
    if cercas:
        cerca = _CERCA.fullmatch(texto)
        if cerca:
            texto = cerca.group(1).strip()
    try:
        dato = json.loads(texto, object_pairs_hook=_sin_repetidas, parse_constant=_constante)
    except (ValueError, TypeError, RecursionError):
        registro_seguridad.registrar("salida_invalida", corrector=corrector, motivo="no es JSON estricto",
                                     largo=len(texto))
        return None
    falla = "$: tipo" if not isinstance(dato, dict) else motivo(dato, esquema)
    if falla:
        registro_seguridad.registrar("salida_invalida", corrector=corrector, motivo=falla, largo=len(texto))
        return None
    return dato

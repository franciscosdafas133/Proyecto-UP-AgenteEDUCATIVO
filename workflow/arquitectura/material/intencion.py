"""Qué actividad pide el alumno: quiz, revisión de una foto o práctica guiada.

Las reglas están en chat-ia/lib/intencion.json, el mismo archivo que usa el
navegador (chat-ia/lib/intencion.ts): un solo criterio para los dos niveles.
Ambos se prueban con los mismos casos (chat-ia/lib/intencion-casos.json) en
tareas/comprobar_intencion.py y en Vitest.

Una mención no basta: «final», «examen», «foto» o «paso a paso» solos, o dentro
de una pregunta explicativa, no abren nada.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
# En la imagen Docker el JSON se copia junto al motor; en el repo está en chat-ia/lib.
RUTA = ROOT / "intencion.json"
if not RUTA.is_file():
    RUTA = ROOT.parents[2] / "chat-ia" / "lib" / "intencion.json"
DATOS = json.loads(RUTA.read_text(encoding="utf-8"))
PIEZAS: dict[str, str] = DATOS["piezas"]
ORDEN = ("guiada", "foto", "quiz")  # El mismo orden que Chat.tsx.


def normalizar(texto: str) -> str:
    """Igual que normalizar() de chat-ia/lib/temas.ts: minúsculas, sin tildes, espacios simples."""
    import unicodedata

    plano = unicodedata.normalize("NFD", texto.lower())
    plano = re.sub("[̀-ͯ]", "", plano)
    return re.sub(r"\s+", " ", plano).strip()


def expandir(patron: str) -> str:
    """Reemplaza {NOMBRE} por la pieza de ese nombre; una pieza puede usar otra."""
    salida = patron
    for _ in range(5):
        nuevo = re.sub(r"\{([A-Z_]+)\}", lambda m: PIEZAS.get(m.group(1), m.group(0)), salida)
        if nuevo == salida:
            break
        salida = nuevo
    return salida


# re.ASCII imita el \b de JavaScript sin la bandera u.
REGLAS = {
    canal: {
        "max_caracteres": regla["max_caracteres"],
        "si": [re.compile(expandir(p), re.ASCII) for p in regla["si"]],
        "no": [re.compile(expandir(p), re.ASCII) for p in regla["no"]],
    }
    for canal, regla in DATOS["reglas"].items()
}


def pide(canal: str, texto: str) -> bool:
    limpio = normalizar(texto)
    regla = REGLAS[canal]
    if not limpio or len(limpio) > regla["max_caracteres"]:
        return False
    return any(r.search(limpio) for r in regla["si"]) and not any(r.search(limpio) for r in regla["no"])


def pide_quiz(texto: str) -> bool:
    return pide("quiz", texto)


def pide_foto(texto: str) -> bool:
    return pide("foto", texto)


def pide_practica_guiada(texto: str) -> bool:
    return pide("guiada", texto)


def canal_pedido(texto: str) -> str | None:
    """Práctica guiada, foto o quiz, en ese orden. None = la pregunta va al tutor."""
    return next((canal for canal in ORDEN if pide(canal, texto)), None)

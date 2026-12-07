#!/usr/bin/env python3
"""Intención del pedido sin red: los mismos casos que Vitest y el servidor no abre el quiz por una mención.

La tabla está en chat-ia/lib/intencion-casos.json y la corre también lib/intencion.test.ts.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import intencion
import quiz
import responder_pluma as r

CASOS = Path(__file__).resolve().parents[4] / "chat-ia" / "lib" / "intencion-casos.json"


def prueba_casos_compartidos() -> int:
    casos = json.loads(CASOS.read_text(encoding="utf-8"))["casos"]
    assert len(casos) >= 30, len(casos)
    for canal in ("quiz", "foto", "guiada", None):
        assert any(c["canal"] == canal for c in casos), f"faltan casos de {canal}"
    fallos = [
        f"{c['texto'][:70]!r}: {intencion.canal_pedido(c['texto'])} != {c['canal']}"
        for c in casos
        if intencion.canal_pedido(c["texto"]) != c["canal"]
    ]
    assert not fallos, "\n".join(fallos)
    return len(casos)


def prueba_menciones() -> None:
    for texto in ("final", "el examen", "la foto", "paso a paso"):
        assert intencion.canal_pedido(texto) is None, texto
    assert quiz.PALABRA_QUIZ.search("En clase mencionaron la palabra examen")
    assert not quiz.pide_quiz("En clase mencionaron la palabra examen")
    largo = "Revisa mi párrafo: " + "Leer ayuda a aprobar los exámenes. " * 8
    assert not quiz.pide_quiz(largo)


def prueba_servidor() -> None:
    """G04 y G25: el servidor no fuerza el quiz ni corta el streaming por la palabra «examen»."""
    quiz.fijar_estado(None)
    g04 = "En clase mencionaron la palabra examen. ¿Aparece en el material del curso?"
    g25 = "Revisa mi párrafo, por favor:\n\n" + "En conclusión, leer no solo ayuda a aprobar los exámenes. " * 6
    for texto in (g04, g25):
        prep = {"politica": "explicar", "ultimo": texto}
        assert not r.sin_flujo(prep), texto[:60]
        assert r.politica_del_turno(prep) == "explicar", texto[:60]

    # El modelo responde con texto: el servidor no lo cambia por el enlace al quiz.
    original = r.pedir
    try:
        r.pedir = lambda body, *a, **k: {"candidates": [{"content": {"parts": [{"text": "Sí, aparece en el material."}]}}]}
        assert r.hablar([], [], g04, 0.3) == "Sí, aparece en el material."
        assert r.hablar([], [], "Hazme un quiz de tildes", 0.3).startswith("[Abre el quiz práctico]")
    finally:
        r.pedir = original

    pedido = {"politica": "explicar", "ultimo": "Hazme un quiz sobre acentuación."}
    assert r.sin_flujo(pedido) and r.politica_del_turno(pedido) == "quiz"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    n = prueba_casos_compartidos()
    prueba_menciones()
    prueba_servidor()
    print(f"intencion: {n} casos compartidos con Vitest; el servidor no abre el quiz por una mención")


if __name__ == "__main__":
    main()

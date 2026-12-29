#!/usr/bin/env python3
"""Tarea 11 de la versión nueva (tutor): 2.000 secuencias al azar de la escalera de ayudas, sin red.

Ninguna ayuda del 1 al 3 lleva la corrección (ni sus formas, ni en NFD) ni el campo `tema`. La regla de la ayuda 2 sí
puede nombrar el subtipo: es la cita del manual, y la tabla del método la permite.
"""
import random
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from comprobar_tutor_metodo import avanzar, metodo, punto, trabajo  # noqa: E402

PALABRAS = [("casa", "casas", "plural", "concordancia"), ("baul", "baúl", "hiato", "tilde"),
            ("arbol", "árbol", "grave", "tilde"), ("dijo, que", "dijo que", "coma", "signo"),
            ("camion", "camión", "aguda", "tilde"), ("Leia", "Leía", "hiato", "tilde"),
            ("pais", "país", "hiato", "tilde")]
CITAS = ["Se escribe {c} con tilde.", "{C} es la forma correcta en plural.", "Regla general de número.",
         "Ejemplos: {c}, otro.", "Plural: {c}es, {C}ES y {c}s."]


def _punto_al_azar(r: random.Random, n: int, texto: str) -> dict:
    fragmento, correccion, tema, tipo = r.choice(PALABRAS)
    cita = r.choice(CITAS).format(c=correccion, C=correccion.upper())
    cita = unicodedata.normalize(r.choice(["NFC", "NFD"]), cita)
    inicio = texto.find(fragmento)
    return punto(n, tipo=tipo, tema=tema, fragmento=fragmento, correccion=correccion, cita=cita,
                 inicio=max(inicio, 0), fin=max(inicio, 0) + len(fragmento), por_que=f"porque {tema}")


def _textos(ayuda: dict) -> str:
    return unicodedata.normalize("NFC", " ".join(str(v) for v in ayuda.values())).lower()


def _tiene(texto: str, palabra: str) -> bool:
    """La corrección o una palabra que empieza por ella («país» → «países»)."""
    return re.search(rf"(?<!\w){re.escape(unicodedata.normalize('NFC', palabra).lower())}", texto) is not None


def prueba_2000_secuencias_no_revelan() -> None:
    r = random.Random(11)
    sucesos = list(metodo.SUCESOS)
    vistas = 0
    for _ in range(2000):
        texto = "Tengo dos casa. El baul y el arbol. Leia, dijo, que el camion vino. Mi pais es lindo."
        t = trabajo([_punto_al_azar(r, i, texto) for i in range(1, r.randint(1, 4))], texto=texto)
        for suceso in ["abre"] + [r.choice(sucesos) for _ in range(r.randint(1, 10))]:
            actual = next((p for p in t["puntos"] if p["estado"] in ("pendiente", "encontrado")), None)
            t, ayuda = avanzar(t, suceso)
            if ayuda == "terminado" or ayuda["nivel"] == "solucion":
                continue
            p = next(p for p in t["puntos"] if p["estado"] in ("pendiente", "encontrado"))
            assert actual is None or p["n"] >= actual["n"]
            todo = _textos(ayuda)
            assert not _tiene(todo, p["correccion"]), (suceso, ayuda, p)
            assert "tema" not in ayuda and "correccion" not in ayuda and "por_que" not in ayuda, ayuda
            assert p["tema"] not in _textos({k: v for k, v in ayuda.items() if k != "regla"}), (ayuda, p)
            assert 0 <= p["ayudas"] <= 3 and 0 <= p["fallos"] <= 2, p
            vistas += 1
    assert vistas > 4000, vistas


if __name__ == "__main__":
    prueba_2000_secuencias_no_revelan()
    print("ok prueba_2000_secuencias_no_revelan")
    print("1 prueba de la tarea 11 (al azar)")

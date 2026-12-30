"""Juntar los cambios seguros en puntos y, en signos y concordancia, dos lecturas que coinciden en el lugar (arreglo
de fondo).

Va aparte de seguros.py para que ningún archivo pase de 300 líneas; seguros.py lo usa al comprobar lo leído.

Dos lecturas que marcan el mismo lugar de una oración (el mismo hueco o tramo de piezas, tras alinear) con correcciones
distintas («;» y «.»; «jugaron» y «juegan») están de acuerdo en DÓNDE está el error, no en cómo se corrige. Por el
principio 5 el error es seguro: las dos lo ven. Queda una corrección, la otra vale como alternativa al comprobar la
respuesta del alumno:
- la que tiene su cita en una página enviada;
- si las dos la tienen, en un signo, la que nombra su propio signo en la regla que cita (la regla del manual que lo
  enseña);
- si empatan, la de la primera lectura.
En los signos solo cuenta si las dos son de tipo signo y ponen solo signos; con el signo puede ir la mayúscula de la
palabra que sigue («. Luego»). Una que agrega palabras («, y luego») o quita el signo sin poner otro sigue siendo una
duda. En la concordancia, las dos deben ser de tipo concordancia y cambiar exactamente los mismos tramos (29/12: en vivo
una lectura dijo «jugaron» y la otra «juegan», y quedaba dudoso); si los lugares no coinciden, sigue siendo duda. Las
tildes no cambian: dos tildes distintas en el mismo lugar se contradicen.
"""
from __future__ import annotations

import re

import citas

LECTURAS = 2
# Cómo nombra el manual cada signo (sin tildes ni mayúsculas, como citas.plano).
NOMBRES = {".": r"\bpunto\b(?! y coma)", ";": r"\bpunto y coma\b", ":": r"\bdos puntos\b",
           ",": r"(?<!punto y )\bcoma\b"}


def grupos(claves: set, propuestas: list[tuple[dict, list]], juntas: list[list] = ()) -> list[list]:
    """Las claves juntas por propuesta (salvo los signos: cada uno va solo, con lo que diga `juntas`), en orden."""
    padre = {k: k for k in claves}

    def raiz(k):
        while padre[k] != k:
            k = padre[k]
        return k

    listas = [[k for k in suyas if k in claves] for error, suyas in propuestas if error.get("tipo") != "signo"]
    for dentro in listas + [[k for k in junta if k in claves] for junta in juntas]:
        for k in dentro[1:]:
            padre[raiz(k)] = raiz(dentro[0])
    unidas: dict = {}
    for k in sorted(claves):
        unidas.setdefault(raiz(k), []).append(k)
    return list(unidas.values())


def _solo_signos(cambio: dict) -> bool:
    nuevas = cambio["clave"][3]
    return cambio["error"].get("tipo") == "signo" and bool(nuevas) and not any(p[:1].isalnum() for p in nuevas)


def _mayuscula(cambio: dict) -> bool:
    palabras = cambio["palabras"]
    return bool(palabras) and palabras[0] != palabras[1] and palabras[0].lower() == palabras[1].lower()


def _lado(vista: dict, cambio: dict) -> list[dict]:
    """El cambio del signo y, de la misma propuesta, la mayúscula de la palabra que sigue."""
    n, _, hasta, _ = cambio["clave"]
    return [cambio] + [c for k, c in vista.items() if c["error"] is cambio["error"] and k[0] == n and k[1] == hasta
                       and _mayuscula(c)]


def _nombra(cita: str, signos: tuple) -> bool:
    plana = citas.plano(cita)
    return bool(plana) and all(re.search(NOMBRES[s], plana) for s in signos if s in NOMBRES) \
        and any(s in NOMBRES for s in signos)


def _preferido(lados: list[list[dict]], paginas: dict, cita) -> int:
    def puntaje(i: int) -> tuple:
        texto, _ = cita(lados[i][0]["error"], paginas)
        return bool(texto), bool(texto) and _nombra(texto, lados[i][0]["clave"][3]), -i
    return max(range(len(lados)), key=puntaje)


def _concordancia(vista: dict, error: dict) -> list[dict]:
    """Los cambios de una propuesta de concordancia, en orden."""
    return sorted((c for c in vista.values() if c["error"] is error), key=lambda c: c["clave"])


def _lugares(lado: list[dict]) -> list[tuple]:
    return [c["clave"][:3] for c in lado]


def _parejas(una: dict, otra: dict) -> list[list[list[dict]]]:
    """[lado de una, lado de otra]: lo mismo cambiado, distinto en cómo (signos sueltos; concordancias enteras)."""
    pares, vistas = [], []
    for clave, cambio in una.items():
        if clave in otra:
            continue
        if _solo_signos(cambio):
            parejas = [[c] for k, c in otra.items() if k[:3] == clave[:3] and k not in una and _solo_signos(c)]
            lado = _lado(una, cambio)
            parejas = [_lado(otra, p[0]) for p in parejas]
        elif cambio["error"].get("tipo") == "concordancia" and not any(cambio["error"] is e for e in vistas):
            vistas.append(cambio["error"])
            lado = _concordancia(una, cambio["error"])
            errores = {id(c["error"]): c["error"] for c in otra.values() if c["error"].get("tipo") == "concordancia"}
            parejas = [p for p in (_concordancia(otra, e) for e in errores.values())
                       if _lugares(p) == _lugares(lado) and any(c["clave"] not in una for c in p)]
        else:
            continue
        if len(parejas) == 1:
            pares.append([lado, parejas[0]])
    return pares


def mismo_lugar(vistos: list[dict], paginas: dict, cita) -> list[dict]:
    """Signos o concordancias distintos de las dos lecturas en el mismo lugar: [{"elegidos": [cambios], "alternos":
    [[cambios]], "claves": todas las de los dos lados}]. `cita(error, paginas)` -> (cita, página), la de seguros.py."""
    if len(vistos) < LECTURAS:
        return []
    salida = []
    for lados in _parejas(vistos[0], vistos[1]):
        elegido = _preferido(lados, paginas, cita)
        salida.append({"elegidos": lados[elegido], "alternos": [lados[1 - elegido]],
                       "claves": {c["clave"] for lado in lados for c in lado}})
    return salida

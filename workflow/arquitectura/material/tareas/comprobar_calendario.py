#!/usr/bin/env python3
"""Calendario del curso, sin red: qué se ha visto cada día, la fecha en Lima y la próxima evaluación."""

import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

MATERIAL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(MATERIAL))

import calendario_curso as cc  # noqa: E402

LIB = MATERIAL.parents[2] / "chat-ia" / "lib"
UN_DIA = timedelta(days=1)


def prueba_copias() -> None:
    nombre = "calendario-2027-0.json"
    assert (MATERIAL / nombre).read_bytes() == (LIB / nombre).read_bytes(), "el calendario del tutor y el de la página difieren"
    temas = {t["id"] for t in json.loads((LIB / "curso.json").read_text(encoding="utf-8"))["temas"]}
    sueltos = {c["tema"] for c in cc.CALENDARIO["contenidos"]} - temas
    assert not sueltos, f"temas que no están en curso.json: {sueltos}"


def prueba_vistos() -> None:
    assert cc.vistos(date(2027, 1, 4)) == set()
    assert cc.vistos(date(2027, 1, 5)) == {("estructura", "estructura textual")}
    # El pronombre se da el 14 y el 18: recién cuenta el 19.
    pronombre = ("pronombres", "pronombre")
    assert pronombre not in cc.vistos(date(2027, 1, 15))
    assert pronombre not in cc.vistos(date(2027, 1, 18))
    assert pronombre in cc.vistos(date(2027, 1, 19))
    # Un tema con dos subtemas no se da por visto entero.
    assert {s for t, s in cc.vistos(date(2027, 2, 9)) if t == "predicativos"} == {"predicativo subjetivo"}

    dia, antes = date(2026, 12, 28), set()
    while dia <= date(2027, 2, 20):
        ahora = cc.vistos(dia)
        ayer = (dia - UN_DIA).isoformat()
        nuevos = {(c["tema"], c["subtema"]) for c in cc.CALENDARIO["contenidos"] if sorted(c["clases"])[-1] == ayer}
        assert ahora == antes | nuevos, dia
        dia, antes = dia + UN_DIA, ahora
    assert len(antes) == len(cc.CALENDARIO["contenidos"])


def prueba_hoy() -> None:
    # En UTC: 04:59 son las 23:59 de Lima y 05:00 ya es medianoche.
    assert cc.hoy(datetime(2027, 1, 7, 4, 59, 59, tzinfo=timezone.utc)) == date(2027, 1, 6)
    assert cc.hoy(datetime(2027, 1, 7, 5, 0, tzinfo=timezone.utc)) == date(2027, 1, 7)
    assert cc.hoy(datetime(2027, 1, 5, 0, 30, tzinfo=timezone.utc)) == date(2027, 1, 4)
    assert isinstance(cc.hoy(), date)
    try:
        cc.hoy(datetime(2027, 1, 7, 4, 59))
    except ValueError:
        pass
    else:
        raise AssertionError("aceptó una hora sin zona")


def prueba_proxima_evaluacion() -> None:
    primera = cc.proxima_evaluacion(date(2026, 12, 28))
    assert (primera["id"], primera["fecha"]) == ("practica-1", date(2027, 1, 13))
    assert ("adverbio", "adverbio") in primera["entra"]
    assert ("pronombres", "pronombre") not in primera["entra"]
    assert cc.proxima_evaluacion(date(2027, 1, 13))["id"] == "practica-1"
    assert cc.proxima_evaluacion(date(2027, 1, 14))["id"] == "parcial"
    assert cc.proxima_evaluacion(date(2027, 2, 17))["id"] == "final"
    assert cc.proxima_evaluacion(date(2027, 2, 18)) is None


def main() -> None:
    prueba_copias()
    prueba_vistos()
    prueba_hoy()
    prueba_proxima_evaluacion()
    print("calendario ok")


if __name__ == "__main__":
    main()

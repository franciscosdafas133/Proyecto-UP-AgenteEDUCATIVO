"""Qué se ha visto en clase según el calendario del curso. La página usa la misma regla en chat-ia/lib/calendario.ts."""

from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

CALENDARIO = json.loads((Path(__file__).resolve().parent / "calendario-2027-0.json").read_text(encoding="utf-8"))
ZONA = ZoneInfo(CALENDARIO["zona_horaria"])
DESDE_PRUEBA = date(2027, 1, 4)
HASTA_PRUEBA = date(2027, 2, 18)
_FECHA_ISO = re.compile(r"\d{4}-\d{2}-\d{2}", re.ASCII)


def hoy(ahora: datetime | None = None) -> date:
    """La fecha en Lima. El servidor corre en UTC: desde las 7 p. m. de Lima ya cree que es mañana."""
    ahora = ahora or datetime.now(timezone.utc)
    if ahora.tzinfo is None:
        raise ValueError("«ahora» tiene que traer su zona horaria")
    return ahora.astimezone(ZONA).date()


def vistos(fecha: date) -> set[tuple[str, str]]:
    """Pares (tema, subtema) vistos en esa fecha. Cada uno cuenta desde el día siguiente a su última clase."""
    return {
        (c["tema"], c["subtema"])
        for c in CALENDARIO["contenidos"]
        if max(date.fromisoformat(clase) for clase in c["clases"]) < fecha
    }


def proxima_evaluacion(fecha: date) -> dict | None:
    """La primera evaluación desde esa fecha, incluida la de ese mismo día, y lo que entra. None si ya no queda."""
    quedan = [e for e in CALENDARIO["evaluaciones"] if date.fromisoformat(e["fecha"]) >= fecha]
    if not quedan:
        return None
    proxima = min(quedan, key=lambda e: e["fecha"])
    dia = date.fromisoformat(proxima["fecha"])
    return {"id": proxima["id"], "fecha": dia, "entra": vistos(dia)}


def corregibles(fecha: date) -> set[tuple[str, str]]:
    """Lo que el tutor corrige ese día: lo visto y, la víspera de una evaluación, también lo que entra en ella."""
    manana = fecha + timedelta(days=1)
    proxima = proxima_evaluacion(manana)
    return vistos(fecha) | (proxima["entra"] if proxima and proxima["fecha"] == manana else set())


def fecha_del_turno(data: dict) -> date:
    """Hoy en Lima. Solo una cuenta de prueba usa fecha_prueba (AAAA-MM-DD, del 4/1 al 18/2/2027).

    «cuenta_prueba» y «fecha_prueba» las fija el servidor web desde la base y su cookie, nunca el navegador.
    """
    if isinstance(data, dict) and data.get("cuenta_prueba") is True:
        valor = data.get("fecha_prueba")
        if isinstance(valor, str) and _FECHA_ISO.fullmatch(valor):
            try:
                dia = date.fromisoformat(valor)
            except ValueError:
                dia = None
            if dia is not None and DESDE_PRUEBA <= dia <= HASTA_PRUEBA:
                return dia
    return hoy()

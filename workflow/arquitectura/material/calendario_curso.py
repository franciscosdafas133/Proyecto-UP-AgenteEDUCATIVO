"""Qué se ha visto en clase según el calendario del curso. La página usa la misma regla en chat-ia/lib/calendario.ts."""

from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

CALENDARIO = json.loads((Path(__file__).resolve().parent / "calendario-2027-0.json").read_text(encoding="utf-8"))
ZONA = ZoneInfo(CALENDARIO["zona_horaria"])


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

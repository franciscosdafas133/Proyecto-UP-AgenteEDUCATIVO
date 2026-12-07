"""Ediciones del banco del quiz: cada importación escribe un directorio nuevo con su manifiesto.

El manifiesto enumera los archivos de la edición con su conteo de ejercicios y su SHA-256. La
publicación (subir_banco_quiz.py) toma solo lo que enumera el manifiesto: un archivo viejo que quedó
en la carpeta no viaja. Ver ING-02 en workflow/ejecucion/auditoria-integral/04-ingesta-y-recuperacion.md.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path

MANIFIESTO = "manifiesto.json"


class EdicionInvalida(Exception):
    pass


def sha256(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


def nueva_carpeta(ediciones: Path, ahora: datetime | None = None) -> Path:
    """Directorio nuevo para una edición. Nunca reutiliza uno existente."""
    nombre = (ahora or datetime.now()).strftime("%Y%m%d-%H%M%S")
    carpeta = ediciones / nombre
    sufijo = 1
    while carpeta.exists():
        sufijo += 1
        carpeta = ediciones / f"{nombre}-{sufijo}"
    carpeta.mkdir(parents=True)
    return carpeta


def escribir_edicion(carpeta: Path, bancos: dict[str, dict], extra: dict | None = None) -> dict:
    """Escribe un archivo por tema y, al final, el manifiesto. La carpeta debe estar vacía."""
    if any(carpeta.iterdir()):
        raise EdicionInvalida(f"{carpeta} no está vacía: cada edición va en un directorio nuevo")
    temas = {}
    for tema in sorted(bancos):
        banco = bancos[tema]
        datos = (json.dumps(banco, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        archivo = f"{tema}.json"
        (carpeta / archivo).write_bytes(datos)
        temas[tema] = {"archivo": archivo, "ejercicios": len(banco["ejercicios"]), "sha256": sha256(datos)}
    manifiesto = {
        "edicion": carpeta.name,
        "generado": datetime.now().isoformat(timespec="seconds"),
        "total": sum(t["ejercicios"] for t in temas.values()),
        "temas": temas,
        **(extra or {}),
    }
    (carpeta / MANIFIESTO).write_text(json.dumps(manifiesto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifiesto


def leer_edicion(carpeta: Path) -> tuple[dict, dict[str, dict], list[str]]:
    """Manifiesto, bancos por tema y archivos JSON de la carpeta que el manifiesto no enumera (se ignoran)."""
    ruta = carpeta / MANIFIESTO
    if not ruta.is_file():
        raise EdicionInvalida(f"{carpeta} no tiene {MANIFIESTO}: genera la edición con importar_solucionarios.py")
    manifiesto = json.loads(ruta.read_text(encoding="utf-8"))
    temas = manifiesto.get("temas")
    if not isinstance(temas, dict) or not temas:
        raise EdicionInvalida(f"{MANIFIESTO} sin temas")
    bancos = {}
    for tema, entrada in temas.items():
        archivo = carpeta / str(entrada.get("archivo") or "")
        if archivo.parent != carpeta or not archivo.is_file():
            raise EdicionInvalida(f"{tema}: falta {entrada.get('archivo')}")
        datos = archivo.read_bytes()
        if sha256(datos) != entrada.get("sha256"):
            raise EdicionInvalida(f"{tema}: el hash de {archivo.name} no coincide con el manifiesto")
        banco = json.loads(datos.decode("utf-8"))
        if banco.get("tema") != tema:
            raise EdicionInvalida(f"{archivo.name}: el tema no coincide con el manifiesto")
        if len(banco.get("ejercicios") or []) != entrada.get("ejercicios"):
            raise EdicionInvalida(f"{tema}: el conteo de ejercicios no coincide con el manifiesto")
        bancos[tema] = banco
    listados = {str(e.get("archivo")) for e in temas.values()}
    sobrantes = sorted(r.name for r in carpeta.glob("*.json") if r.name != MANIFIESTO and r.name not in listados)
    return manifiesto, bancos, sobrantes


def conteos(carpeta: Path) -> dict[str, int]:
    """Ejercicios por tema de una edición (por su manifiesto) o de una carpeta antigua sin manifiesto."""
    if (carpeta / MANIFIESTO).is_file():
        _, bancos, _ = leer_edicion(carpeta)
        return {tema: len(b["ejercicios"]) for tema, b in bancos.items()}
    salida = {}
    for ruta in sorted(carpeta.glob("*.json")):
        banco = json.loads(ruta.read_text(encoding="utf-8"))
        if isinstance(banco, dict) and banco.get("tema") and isinstance(banco.get("ejercicios"), list):
            salida[banco["tema"]] = len(banco["ejercicios"])
    return salida


def ultima_edicion(ediciones: Path, excepto: Path | None = None) -> Path | None:
    """La edición completa (con manifiesto) más reciente por nombre."""
    if not ediciones.is_dir():
        return None
    candidatas = sorted(c for c in ediciones.iterdir()
                        if c.is_dir() and (c / MANIFIESTO).is_file() and (excepto is None or c.resolve() != excepto.resolve()))
    return candidatas[-1] if candidatas else None


def caidas(anterior: dict[str, int], nueva: dict[str, int]) -> list[str]:
    """Temas que desaparecen o pierden ejercicios respecto a la edición anterior."""
    lineas = []
    for tema in sorted(anterior):
        antes, ahora = anterior[tema], nueva.get(tema, 0)
        if tema not in nueva:
            lineas.append(f"{tema}: sale del banco ({antes} → 0)")
        elif ahora < antes:
            lineas.append(f"{tema}: {antes} → {ahora} (−{antes - ahora})")
    return lineas


def comparacion(anterior: dict[str, int], nueva: dict[str, int]) -> list[str]:
    """Tabla markdown por tema: anterior, nueva y diferencia."""
    lineas = ["| Tema | anterior | nueva | diferencia |", "|---|---|---|---|"]
    for tema in sorted(set(anterior) | set(nueva)):
        antes, ahora = anterior.get(tema, 0), nueva.get(tema, 0)
        lineas.append(f"| {tema} | {antes} | {ahora} | {ahora - antes:+d} |")
    total_antes, total_ahora = sum(anterior.values()), sum(nueva.values())
    lineas.append(f"| **total** | **{total_antes}** | **{total_ahora}** | **{total_ahora - total_antes:+d}** |")
    return lineas

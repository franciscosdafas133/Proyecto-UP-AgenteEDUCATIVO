"""El informe de `medir_errores`: tabla por grupo, veredicto y fallos. Trae las soluciones: nunca va al repositorio."""
from __future__ import annotations

import os
import statistics
from pathlib import Path


def _por_ciento(parte: int, total: int) -> str:
    return f"{round(100 * parte / total)} %" if total else "—"


def _tabla(medida: dict) -> list[str]:
    filas = ["| Grupo | Encontrados | % | Inventados | Dudosos | No se pudo | s (mediana) | s (máx) | USD |",
             "|---|---|---|---|---|---|---|---|---|"]
    for nombre, g in medida["grupos"].items():
        segundos = g["segundos"] or [0.0]
        usd = f"{g['costo']:.4f}" + (f" (+{g['sin_precio']} sin precio)" if g["sin_precio"] else "")
        filas.append(f"| {nombre} | {g['encontrados']}/{g['esperados']} | {_por_ciento(g['encontrados'], g['esperados'])}"
                     f" | {g['inventados']} | {g['dudosos']} | {g['no_se_pudo']} | {statistics.median(segundos):.1f}"
                     f" | {max(segundos):.1f} | {usd} |")
    return filas


def veredicto(resultado: dict) -> str:
    from tutor.medir_errores import UMBRAL
    reglas = "; ".join(f"{g}: ≤{maximo} inventados y ≥{round(minimo * 100)} % encontrados"
                       for g, (maximo, minimo) in UMBRAL.items())
    lineas = [f"Umbrales: {reglas}."]
    for modelo, medida in resultado["modelos"].items():
        lineas.append(f"- {modelo}: " + ("cumple" if not medida["faltas"] else "no cumple — " + "; ".join(medida["faltas"]))
                      + f" (USD {medida['costo']:.4f})")
    if resultado["cortado"]:
        lineas.append(f"Se cortó por el tope de USD {resultado['tope']}: la medición quedó incompleta.")
    if resultado["elegido"]:
        lineas.append(f"**Elegido: {resultado['elegido']}** (el más barato que cumple).")
    else:
        lineas.append("**Ninguno cumple: hay que detenerse y mostrar los fallos.**")
    return "\n".join(lineas)


def informe(resultado: dict) -> str:
    partes = [f"# Medición del detector (tarea 10)\n\nFecha del curso {resultado['fecha']}, {resultado['veces']} "
              "vueltas por oración, razonamiento alto. Dudosos: puntos que el detector no mostró por no estar seguro "
              "(ni encontrados ni inventados). No se pudo: vueltas en que el detector falló.",
              "## Veredicto\n\n" + veredicto(resultado)]
    for modelo, medida in resultado["modelos"].items():
        estado = "" if medida["completo"] else " (incompleto: tope)"
        partes.append(f"## {modelo}{estado}\n\n" + "\n".join(_tabla(medida)))
    fallos = ["## Fallos"]
    for modelo, medida in resultado["modelos"].items():
        fallos.append(f"\n### {modelo}\n")
        fallos.extend(f"- {f['id']} ({f['grupo']}, vuelta {f['vuelta']}) **{f['clase']}**: {f['detalle']} — «{f['texto']}»"
                      for f in medida["fallos"])
        if not medida["fallos"]:
            fallos.append("Ninguno.")
    partes.append("\n".join(fallos))
    return "\n\n".join(partes) + "\n"


def guardar(texto: str, ruta) -> Path:
    """Escribe el informe fuera del repositorio (trae soluciones del curso); dentro, se niega."""
    from tutor.medir_errores import RAIZ
    destino = Path(ruta).expanduser().resolve()
    if destino == RAIZ or RAIZ in destino.parents:
        raise ValueError(f"El informe trae soluciones del curso: no se escribe dentro del repositorio ({destino}).")
    destino.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(destino, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(texto)
    return destino

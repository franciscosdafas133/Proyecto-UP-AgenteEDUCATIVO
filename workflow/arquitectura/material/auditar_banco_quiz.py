#!/usr/bin/env python3
"""Audita la calidad de un banco de ejercicios del Quiz Práctico.

Revisa cada ejercicio sin llamar a ningún modelo y reporta problemas que rompen la experiencia
en el quiz:
  - estructura_invalida: no pasa ejercicios.preparar()
  - etiquetas_repetidas: dos o más campos con la misma etiqueta (p. ej. varios «Identificación»)
  - etiqueta_generica: etiqueta cruda «Identificación», «Respuesta» o «Respuesta N»
  - referencia_visual_rota: el enunciado menciona elementos del Word que no existen en el quiz
    («sopa de letras», «siguiente tabla», «palabra resaltada», «en rojo», «imagen», etc.)
  - marcar_en_texto: consigna de papel («Subraye», «Encierre en un círculo») en un campo de texto
  - alternativas_en_barra: soluciones con alternativas separadas por «/» empaquetadas en una cadena
    (excluyendo cortes sintácticos S/P, P/S, ST/P)
  - notacion_cruda: marcas editoriales del Word o solucionario (⟦, ⟧, ||, [h], [d], etc.)
  - consigna_plural_singular (advertencia): «las siguientes oraciones» con una sola oración
  - oracion_repetida: el texto muestra dos veces la misma oración (un caso por error en vez de agrupar)

Uso:
  python auditar_banco_quiz.py
  python auditar_banco_quiz.py --dir Solucionarios/_quiz/_banco --estricto
  python auditar_banco_quiz.py --markdown reporte.md --json reporte.json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import ediciones_banco as ed
import ejercicios as e

FORMATOS_CAMPOS = ("texto", "normativa", "conjunciones", "eleccion")

IMAGEN_CITADA = re.compile(r"imagen|gr[aá]fico|figura", re.I)

ETIQUETA_GENERICA = re.compile(r"^(?:identificaci[oó]n|respuesta(?:\s+\d+)?)$", re.I)

REFERENCIA_VISUAL = re.compile(
    r"\b(?:"
    r"sopa de letras"
    r"|siguiente tabla|tabla previa|siguiente cuadro|cuadro previo"
    r"|(?:de|en|a)\s+la\s+tabla|(?:del|en\s+el)\s+cuadro"
    r"|resaltad[ao]s?|subrayad[ao]s?"
    r"|en negrita|en cursiva|en rojo|en azul|en color"
    r"|(?:siguiente|la siguiente|esta)\s+imagen|imagen(?:es)?\s+(?:siguiente|previa|adjunta|anterior)|(?:observe|observa|en)\s+la\s+imagen"
    r"|siguiente\s+(?:gr[aá]fico|figura)"
    r"|(?:gr[aá]fico|figura)\s+(?:siguiente|previo|previa|adjunt[oa]|anterior)"
    r")\b",
    re.I,
)

ACCION_PAPEL = re.compile(
    r"\b(?:encierre\s+(?:en|con)\s+un\s+c[ií]rculo|subraye|tache)\b",
    re.I,
)

MARCA_CRUDA = re.compile(
    r"⟦|⟧|\|\||\[\s*(?:h|d|un/yo|él|ella|yo|tú|nosotros)\s*\]|\[[^\]]+/[^\]]+\]",
    re.I,
)

def _hallazgo(regla: str, detalle: str, severidad: str = "error") -> dict:
    return {"regla": regla, "severidad": severidad, "detalle": detalle}


def _tiene_barra_alternativa(valor: str) -> bool:
    if "/" not in valor:
        return False
    sin_limites = e._LIMITE_SINTAXIS.sub("", valor)
    sin_unidades = e._FRACCION_O_UNIDAD.sub("", sin_limites)
    return "/" in sin_unidades


def auditar_item(item: dict, tema: str) -> list[dict]:
    """Devuelve la lista de hallazgos de calidad de un ejercicio del banco."""
    hallazgos: list[dict] = []
    if not isinstance(item, dict):
        return [_hallazgo("estructura_invalida", "el ejercicio no es un objeto JSON")]

    preparado = e.preparar(item, tema)
    if preparado is None:
        motivo = (
            f"formato «{item.get('formato')}» no permitido en {tema}"
            if item.get("formato") not in e.FORMATOS.get(tema, ())
            else "no pasa ejercicios.preparar()"
        )
        hallazgos.append(_hallazgo("estructura_invalida", motivo))

    formato = str(item.get("formato") or "")
    enunciado = str(item.get("enunciado") or "")
    texto = str(item.get("texto") or "")
    campos = item.get("campos") if isinstance(item.get("campos"), list) else []

    if formato in FORMATOS_CAMPOS:
        etiquetas = [str(c.get("etiqueta") or "").strip() for c in campos if isinstance(c, dict)]
        conteo = Counter(et.casefold() for et in etiquetas if et)
        repetidas = sorted(et for et, n in conteo.items() if n > 1)
        if repetidas:
            hallazgos.append(_hallazgo(
                "etiquetas_repetidas",
                f"etiquetas repetidas: {', '.join(f'«{et}» (×{conteo[et]})' for et in repetidas)}",
            ))
        genericas = sorted({et for et in etiquetas if ETIQUETA_GENERICA.fullmatch(et)})
        if genericas:
            hallazgos.append(_hallazgo(
                "etiqueta_generica",
                f"etiqueta genérica poco clara: {', '.join(f'«{et}»' for et in genericas)}",
            ))

    if (formato != "redaccion" and len([l for l in texto.split("\n") if l.strip()]) == 1
            and re.search(r"\blas siguientes oraciones\b|\blas oraciones siguientes\b", enunciado, re.I)
            and not re.search(r"[.!?…]\s+[¿¡«]?[A-ZÁÉÍÓÚÑ]", texto)):
        hallazgos.append(_hallazgo(
            "consigna_plural_singular",
            "la consigna habla de «las siguientes oraciones» y el ítem muestra una sola",
            severidad="advertencia",
        ))

    lineas = [re.sub(r"^\d+\.\s*", "", l).strip().casefold() for l in texto.split("\n") if l.strip()]
    repetidas_txt = sorted({l for l, n in Counter(lineas).items() if n > 1})
    if repetidas_txt:
        hallazgos.append(_hallazgo(
            "oracion_repetida",
            f"el texto repite la misma oración: «{repetidas_txt[0][:80]}»",
        ))

    if formato not in ("sintaxis", "puntuacion", "proposiciones", "marcar", "adjetivos", "adverbios", "sopa"):
        m_vis = REFERENCIA_VISUAL.search(enunciado)
        # Con «imagen» en el ítem, la imagen o el gráfico que cita el enunciado sí se muestra.
        if m_vis and item.get("imagen") and IMAGEN_CITADA.search(m_vis.group(0)):
            m_vis = None
        if m_vis:
            hallazgos.append(_hallazgo(
                "referencia_visual_rota",
                f"el enunciado menciona «{m_vis.group(0)}» sin soporte visual en el quiz",
            ))

    if formato in FORMATOS_CAMPOS:
        m_papel = ACCION_PAPEL.search(enunciado)
        if m_papel:
            hallazgos.append(_hallazgo(
                "marcar_en_texto",
                f"la consigna pide «{m_papel.group(0)}» en formato «{formato}»",
            ))

    for origen, cadena in (("enunciado", enunciado), ("texto", texto)):
        m_cruda = MARCA_CRUDA.search(cadena)
        if m_cruda:
            hallazgos.append(_hallazgo(
                "notacion_cruda",
                f"notación editorial «{m_cruda.group(0)}» en {origen}",
            ))

    for c in campos:
        if isinstance(c, dict):
            et = str(c.get("etiqueta") or "")
            m_cruda = MARCA_CRUDA.search(et)
            if m_cruda:
                hallazgos.append(_hallazgo(
                    "notacion_cruda",
                    f"notación editorial «{m_cruda.group(0)}» en etiqueta «{et}»",
                ))

    soluciones = item.get("soluciones") if isinstance(item.get("soluciones"), list) else []
    vistos_barra: set[str] = set()
    vistos_cruda: set[str] = set()
    for solucion in soluciones:
        if not isinstance(solucion, dict):
            continue
        for clave_campo, valor in solucion.items():
            if not isinstance(valor, str):
                continue
            m_cruda = MARCA_CRUDA.search(valor)
            if m_cruda and valor not in vistos_cruda:
                vistos_cruda.add(valor)
                hallazgos.append(_hallazgo(
                    "notacion_cruda",
                    f"notación editorial «{m_cruda.group(0)}» en solución[{clave_campo}]=«{valor[:80]}»",
                ))
            elif formato in FORMATOS_CAMPOS and _tiene_barra_alternativa(valor) and valor not in vistos_barra:
                vistos_barra.add(valor)
                hallazgos.append(_hallazgo(
                    "alternativas_en_barra",
                    f"alternativas con «/» sin separar en solución[{clave_campo}]=«{valor[:80]}»",
                ))

    return hallazgos


def auditar_banco(bancos: dict[str, dict]) -> dict:
    """Audita un diccionario {tema: banco} y devuelve métricas y hallazgos detallados."""
    por_tema: dict[str, dict] = {}
    por_regla: Counter[str] = Counter()
    detalles: list[dict] = []
    total_items = 0
    items_con_error = 0

    for tema in sorted(bancos):
        banco = bancos[tema]
        ejercicios = banco.get("ejercicios") if isinstance(banco, dict) else []
        if not isinstance(ejercicios, list):
            ejercicios = []
        reglas_tema: Counter[str] = Counter()
        con_error_tema = 0
        for indice, item in enumerate(ejercicios):
            total_items += 1
            hallazgos = auditar_item(item, tema)
            if not hallazgos:
                continue
            if any(h["severidad"] == "error" for h in hallazgos):
                con_error_tema += 1
                items_con_error += 1
            for h in hallazgos:
                por_regla[h["regla"]] += 1
                reglas_tema[h["regla"]] += 1
                detalles.append({
                    "tema": tema,
                    "indice": indice,
                    "id": item.get("id") if isinstance(item, dict) else None,
                    "fuente": item.get("fuente") if isinstance(item, dict) else None,
                    "formato": item.get("formato") if isinstance(item, dict) else None,
                    **h,
                })
        por_tema[tema] = {
            "total": len(ejercicios),
            "con_error": con_error_tema,
            "hallazgos": sum(reglas_tema.values()),
            "por_regla": dict(sorted(reglas_tema.items())),
        }

    return {
        "total_temas": len(bancos),
        "total_ejercicios": total_items,
        "ejercicios_con_error": items_con_error,
        "total_hallazgos": len(detalles),
        "errores": sum(1 for d in detalles if d["severidad"] == "error"),
        "avisos": sum(1 for d in detalles if d["severidad"] != "error"),
        "por_regla": dict(sorted(por_regla.items())),
        "por_tema": por_tema,
        "hallazgos": detalles,
    }


def _ruta_por_defecto() -> Path:
    raiz = e.ROOT.parents[2] / "Solucionarios" / "_quiz"
    ultima = ed.ultima_edicion(raiz / "_ediciones")
    if ultima is not None:
        return ultima
    return raiz / "_banco"


def cargar_ruta(ruta: Path) -> tuple[dict[str, dict], str]:
    """Carga un banco desde una edición con manifiesto, una carpeta de temas o un archivo JSON."""
    if ruta.is_file():
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        if isinstance(datos, dict) and isinstance(datos.get("temas"), dict):
            return datos["temas"], str(ruta)
        if isinstance(datos, dict) and datos.get("tema") and isinstance(datos.get("ejercicios"), list):
            return {datos["tema"]: datos}, str(ruta)
        raise SystemExit(f"{ruta}: formato de banco JSON no reconocido")
    if not ruta.is_dir():
        raise SystemExit(f"No existe la ruta: {ruta}")
    if (ruta / ed.MANIFIESTO).is_file():
        _, bancos, _ = ed.leer_edicion(ruta)
        return bancos, str(ruta)
    bancos: dict[str, dict] = {}
    for archivo in sorted(ruta.glob("*.json")):
        if archivo.name == ed.MANIFIESTO:
            continue
        datos = json.loads(archivo.read_text(encoding="utf-8"))
        if isinstance(datos, dict) and datos.get("tema") and isinstance(datos.get("ejercicios"), list):
            bancos[datos["tema"]] = datos
    if not bancos:
        raise SystemExit(f"No se encontraron archivos de banco en {ruta}")
    return bancos, str(ruta)


def render_markdown(resultado: dict, origen: str) -> str:
    lineas = [
        "# Auditoría del banco del Quiz Práctico",
        "",
        f"- **Origen:** `{origen}`",
        f"- **Temas:** {resultado['total_temas']}",
        f"- **Ejercicios auditados:** {resultado['total_ejercicios']}",
        f"- **Ejercicios con errores:** {resultado['ejercicios_con_error']}",
        f"- **Hallazgos totales:** {resultado['total_hallazgos']} "
        f"({resultado['errores']} errores, {resultado['avisos']} avisos)",
        "",
        "## Resumen por regla",
        "",
    ]
    if resultado["por_regla"]:
        lineas += ["| Regla | Cantidad |", "|---|---|"]
        for regla, cantidad in resultado["por_regla"].items():
            lineas.append(f"| `{regla}` | {cantidad} |")
    else:
        lineas.append("Sin hallazgos.")
    lineas += [
        "",
        "## Resumen por tema",
        "",
        "| Tema | Ejercicios | Con error | Hallazgos | Reglas |",
        "|---|---|---|---|---|",
    ]
    for tema, info in resultado["por_tema"].items():
        reglas = ", ".join(f"{r} ({n})" for r, n in info["por_regla"].items()) or "—"
        lineas.append(
            f"| {tema} | {info['total']} | {info['con_error']} | {info['hallazgos']} | {reglas} |"
        )
    lineas += ["", "## Detalle de hallazgos", ""]
    if not resultado["hallazgos"]:
        lineas.append("No se encontraron problemas.")
    else:
        agrupado: dict[str, list[dict]] = defaultdict(list)
        for h in resultado["hallazgos"]:
            agrupado[h["tema"]].append(h)
        for tema in sorted(agrupado):
            lineas.append(f"### {tema}")
            for h in agrupado[tema]:
                ref = h.get("fuente") or f"#{h['indice']}"
                lineas.append(f"- `{h['regla']}` ({ref}, {h.get('formato') or '?'}): {h['detalle']}")
            lineas.append("")
    return "\n".join(lineas).rstrip() + "\n"


def render_texto(resultado: dict, origen: str) -> str:
    lineas = [
        f"Auditoría del banco: {origen}",
        f"Temas: {resultado['total_temas']} · Ejercicios: {resultado['total_ejercicios']} · "
        f"Con error: {resultado['ejercicios_con_error']} · Hallazgos: {resultado['total_hallazgos']} "
        f"({resultado['errores']} errores, {resultado['avisos']} avisos)",
        "",
    ]
    if resultado["por_regla"]:
        lineas.append("Por regla:")
        for regla, cantidad in resultado["por_regla"].items():
            lineas.append(f"  {regla:24} {cantidad:4}")
        lineas.append("")
    lineas.append(f"{'Tema':16} {'Total':>5} {'Error':>5} {'Hall.':>5}  Reglas")
    lineas.append("-" * 72)
    for tema, info in resultado["por_tema"].items():
        reglas = ", ".join(f"{r}={n}" for r, n in info["por_regla"].items()) or "ok"
        lineas.append(f"{tema:16} {info['total']:5d} {info['con_error']:5d} {info['hallazgos']:5d}  {reglas}")
    return "\n".join(lineas)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dir", type=Path, default=None,
                        help="carpeta de edición o banco a auditar (por defecto última edición o _banco)")
    parser.add_argument("--archivo", type=Path, default=None,
                        help="archivo JSON individual de banco o paquete completo")
    parser.add_argument("--markdown", type=Path, default=None, help="escribe el reporte en Markdown")
    parser.add_argument("--json", type=Path, default=None, help="escribe el reporte en JSON")
    parser.add_argument("--estricto", action="store_true", help="termina con código 1 si hay errores")
    args = parser.parse_args()

    ruta = args.archivo or args.dir or _ruta_por_defecto()
    bancos, origen = cargar_ruta(ruta)
    resultado = auditar_banco(bancos)
    print(render_texto(resultado, origen))
    if args.markdown:
        args.markdown.parent.mkdir(parents=True, exist_ok=True)
        args.markdown.write_text(render_markdown(resultado, origen), encoding="utf-8")
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps({"origen": origen, **resultado}, ensure_ascii=False, indent=2) + "\n",
                             encoding="utf-8")
    if args.estricto and resultado["errores"] > 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

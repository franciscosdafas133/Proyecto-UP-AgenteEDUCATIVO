#!/usr/bin/env python3
"""Índice del manual 2027-0: texto por página, fragmentos y embeddings. Todo queda en extraido/2027-0/.

Pasos (cada uno se puede repetir solo; el formato está en workflow/formato-indice.md):
    python3 construir_indice.py extraer "ruta/al/manual.pdf"   # paginas.jsonl y fuente.json (pide pypdf)
    python3 construir_indice.py partir                         # corpus-grafo.jsonl y paginas-descartadas.json
    python3 construir_indice.py estimar                        # llamadas, tokens y costo; no llama a la API
    python3 construir_indice.py calcular                       # embeddings; pide OPENAI_API_KEY

No toca extraido/, que es lo que usa el tutor. Si «calcular» se corta, al repetirlo sigue donde quedó.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import calcular_embeddings as CE
import config
import error_proveedor
import indice_meta
import proveedor_openai as PO
import segmentar_pasajes as SP

CARPETA = Path(__file__).resolve().parent / "extraido" / "2027-0"
DOC = "material-nivelacion-2027-0"
VERSION = "2027-0-openai"
PYPDF = "7.4.2"
DESFASE = 4  # página impresa = página del PDF − 4


# ---------- archivos ----------

def escribir(ruta: Path, texto: str) -> None:
    """Escribe en un temporal y lo pone en su sitio: un corte no deja el archivo a medias."""
    temporal = ruta.with_name(ruta.name + ".tmp")
    temporal.write_text(texto, encoding="utf-8")
    temporal.replace(ruta)


def escribir_json(ruta: Path, datos) -> None:
    escribir(ruta, json.dumps(datos, ensure_ascii=False, indent=1) + "\n")


def escribir_filas(ruta: Path, filas: list[dict]) -> None:
    escribir(ruta, "".join(json.dumps(fila, ensure_ascii=False) + "\n" for fila in filas))


def leer_filas(ruta: Path) -> list[dict]:
    return [json.loads(ln) for ln in ruta.read_text(encoding="utf-8").split("\n") if ln.strip()]


# ---------- 1. extraer ----------

def impresa(fila: dict) -> int | None:
    """Número impreso al pie. Las primeras páginas (portada, créditos, contenido) no lo llevan."""
    if fila["page"] <= DESFASE:
        return None
    pie = fila["text"].strip().split("\n")[-1].strip()
    if pie != str(fila["page"] - DESFASE):
        raise SystemExit(f"página {fila['page']} del PDF: esperaba el número impreso {fila['page'] - DESFASE} al pie")
    return fila["page"] - DESFASE


def extraer(pdf: Path, carpeta: Path = CARPETA) -> None:
    try:
        import pypdf
    except ImportError:
        raise SystemExit(f"Falta pypdf. Instálalo en un entorno aparte: pip install pypdf=={PYPDF}") from None
    filas = []
    for n, pagina in enumerate(pypdf.PdfReader(str(pdf)).pages, start=1):
        texto = (pagina.extract_text() or "").replace("\x00", "").strip()
        filas.append({"page": n, "chars": len(texto), "text": texto})
    for fila in filas:
        impresa(fila)
    carpeta.mkdir(parents=True, exist_ok=True)
    escribir_filas(carpeta / "paginas.jsonl", filas)
    escribir_json(carpeta / "fuente.json", {"ruta": pdf.name, "sha256": indice_meta.sha256_archivo(pdf),
                                            "bytes": pdf.stat().st_size, "pypdf": pypdf.__version__})
    print(f"{len(filas)} páginas (pypdf {pypdf.__version__})")


# ---------- 2. partir ----------

def _es_encabezado(linea: str, siguiente: str) -> bool:
    sin_num = re.sub(r"^(?:[IVXLC]+|\d+)\.\s+", "", linea)
    palabras = SP.words(linea)
    sig = siguiente.lstrip("«“‘\"'(")
    return bool(
        (len(linea) >= 6 or linea.isupper())
        and 4 <= len(linea) <= 85
        and len(palabras) <= 12
        and sin_num and sin_num[0].isupper()
        and linea[-1] not in ".,;:?!✗✓"
        and ". " not in sin_num
        and not any(c in linea for c in "+_=•*")
        and not (len(palabras) >= 6 and sum(len(w) == 1 for w in palabras) > len(palabras) // 2)
        and not (sig and sig[0].islower() and not re.match(r"^[a-z]\)\s", siguiente))
    )


def titulo(texto: str, pagina: int) -> str:
    """Encabezado real de la página, o «Página N» (impresa). Prioriza secciones en mayúsculas y quita notas al pie."""
    lineas = [re.sub(r"(?<=[A-Za-zÁÉÍÓÚÑÜáéíóúñü\)])\d+\b", "", ln.strip()) for ln in texto.split("\n") if ln.strip()]
    if not lineas:
        return f"Página {pagina}"
    i = 1 if len(lineas) > 1 and re.fullmatch(r"[A-ZÁÉÍÓÚÑ]+ \d+", lineas[0]) else 0
    linea, siguiente = lineas[i], lineas[i + 1] if i + 1 < len(lineas) else ""
    if linea.isupper() and _es_encabezado(linea, siguiente):
        return linea
    for k, ln in enumerate(lineas):
        sig_sec = lineas[k + 1] if k + 1 < len(lineas) else ""
        if (
            re.fullmatch(r"[IVXLC]+\.\s+[A-ZÁÉÍÓÚÑÜ][A-ZÁÉÍÓÚÑÜ0-9 ,:/()\-–]+", ln)
            and len(ln) <= 85
            and ln[-1] not in ".,;:?!"
            and sig_sec and not sig_sec.isdigit() and not re.match(r"^\d+\s+", sig_sec)
        ):
            return ln
    if _es_encabezado(linea, siguiente):
        return linea
    return f"Página {pagina}"


def limpiar(texto: str) -> str:
    return SP.clean("\n".join(ln.strip() for ln in texto.splitlines()))


def fragmentos(paginas: list[dict]) -> tuple[list[dict], list[dict]]:
    """(corpus, páginas descartadas). Cada página con número impreso es un solo fragmento, sin partirla."""
    corpus, descartadas = [], []
    for fila in paginas:
        pagina, numero, texto = fila["page"], impresa(fila), limpiar(fila["text"])
        if numero is None:
            descartadas.append({"page": pagina, "motivo": "sin_numero_impreso" if texto else "vacia",
                                "palabras": len(SP.words(texto))})
            continue
        corpus.append({"id": f"{DOC}:p{pagina}:{len(corpus) + 1:04d}", "title": titulo(texto, numero),
                       "text": texto, "page": pagina, "page_impresa": numero, "words": len(SP.words(texto)),
                       "source_id": f"{DOC}#p{pagina}"})
    return corpus, descartadas


def partir(carpeta: Path = CARPETA) -> None:
    corpus, descartadas = fragmentos(leer_filas(carpeta / "paginas.jsonl"))
    escribir_filas(carpeta / "corpus-grafo.jsonl", corpus)
    escribir_json(carpeta / "paginas-descartadas.json", {
        "ocr": "no",
        "motivo_ocr": "Hay capa de texto o la página está vacía. No son lecciones en imagen.",
        "paginas": descartadas,
    })
    print(f"{len(corpus)} fragmentos, {sum(f['words'] for f in corpus)} palabras; "
          f"páginas fuera: {[d['page'] for d in descartadas]}")


# ---------- 3. calcular ----------

def exigir_config() -> None:
    """Se niega antes de gastar si una variable de entorno cambió el modelo de las preguntas del alumno."""
    actual = (config.PROVEEDOR, config.MODELO_EMBED, config.DIMENSIONES, config.PREFIJO_EMBED)
    if actual != ("openai", "text-embedding-3-large", 3072, False):
        raise SystemExit(f"config.py da {actual} (proveedor, modelo, dimensiones, prefijo). El índice 2027-0 usa "
                         "openai, text-embedding-3-large, 3072 y sin prefijo: quita las variables PLUMA_* que lo cambian.")


def trabajos_de(corpus: dict) -> list[tuple[str, str, str]]:
    return [("passage", pid, indice_meta.texto_pasaje(fila)) for pid, fila in corpus.items()]


def pendientes(carpeta: Path) -> tuple[dict, list, dict, list]:
    """(corpus, trabajos, vectores que ya sirven, trabajos por calcular)."""
    corpus = indice_meta.leer_corpus(carpeta / "corpus-grafo.jsonl")
    trabajos = trabajos_de(corpus)
    parcial = carpeta / "embeddings-parcial.jsonl"
    if parcial.is_file():
        # Un corte puede dejar la última línea a medias: se quita y ese fragmento se recalcula.
        with parcial.open("r+b") as fh:
            fh.truncate(fh.read().rfind(b"\n") + 1)
    hechos = CE.reutilizables(parcial, trabajos)
    return corpus, trabajos, hechos, [t for t in trabajos if (t[0], t[1]) not in hechos]


def mostrar_estimado(textos: list[str], llamadas: int) -> None:
    import medir_flujo

    # shortcut: 3 caracteres por token es un tope para español; el número real sale al terminar.
    tokens = sum(len(t) for t in textos) // 3
    costo = tokens * medir_flujo.PRECIO["text-embedding-3-large"][0] / 1e6
    print(f"{len(textos)} textos en {llamadas} llamadas; unos {tokens} tokens; hasta {costo:.4f} USD")


def mostrar_gasto() -> None:
    import medir_flujo

    print(f"gastado: {len(PO.USO)} llamadas, {sum(u['entrada'] for u in PO.USO)} tokens, {medir_flujo.gasto():.4f} USD")


def estimar(carpeta: Path = CARPETA) -> None:
    exigir_config()
    _, _, hechos, faltan = pendientes(carpeta)
    print(f"ya calculados: {len(hechos)}")
    mostrar_estimado([texto for _, _, texto in faltan], -(-len(faltan) // CE.BATCH))


def calcular(carpeta: Path = CARPETA) -> None:
    exigir_config()
    corpus, trabajos, hechos, faltan = pendientes(carpeta)
    print(f"reutilizo {len(hechos)} vectores; calculo {len(faltan)}", flush=True)
    for i in range(0, len(faltan), CE.BATCH):
        lote = faltan[i:i + CE.BATCH]
        vectores = PO.embedir([texto for _, _, texto in lote], config.MODELO_EMBED, config.DIMENSIONES)
        with (carpeta / "embeddings-parcial.jsonl").open("a", encoding="utf-8") as fh:
            for (tipo, clave, texto), vector in zip(lote, vectores, strict=True):
                hechos[(tipo, clave)] = vector
                fh.write(json.dumps({"kind": tipo, "key": clave, **CE.firma(texto), "values": vector}) + "\n")
        print(f"embeddings {len(hechos)} de {len(trabajos)}", flush=True)
    emb = CE.armar(trabajos, hechos)
    ruta = carpeta / "embeddings.json"
    escribir(ruta, json.dumps(emb))
    sha = indice_meta.sha256_archivo(ruta)
    meta, ruta_meta = indice_meta.describir(corpus, emb, sha), carpeta / indice_meta.META
    previo = json.loads(ruta_meta.read_text(encoding="utf-8")) if ruta_meta.is_file() else {}
    # Mismos vectores: el piso ya medido sigue valiendo. Si cambiaron, hay que volver a medirlo.
    escribir_json(ruta_meta, {**previo, **meta} if previo.get("embeddings_sha256") == sha else meta)
    fuente = json.loads((carpeta / "fuente.json").read_text(encoding="utf-8"))
    escribir_json(carpeta / "manifiesto-indice.json", {
        "version": VERSION,
        "nota": f"Índice del manual 2027-0: {config.MODELO_EMBED} ({config.DIMENSIONES} dims, {len(corpus)} fragmentos). "
                "embeddings.json y el PDF no van en git.",
        "archivos": [
            {"ruta": ruta.name, "sha256": sha, "bytes": ruta.stat().st_size, "obligatorio": True},
            {"ruta": fuente["ruta"], "sha256": fuente["sha256"], "bytes": fuente["bytes"], "obligatorio": False},
        ],
    })
    indice_meta.comprobar(corpus, emb, ruta)
    print(f"índice válido: {len(corpus)} fragmentos. Falta medir: python3 medir_indice.py")
    mostrar_gasto()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    pasos = parser.add_subparsers(dest="paso", required=True)
    pasos.add_parser("extraer").add_argument("pdf", type=Path)
    for nombre in ("partir", "estimar", "calcular"):
        pasos.add_parser(nombre)
    args = parser.parse_args()
    if args.paso == "extraer":
        extraer(args.pdf)
    else:
        {"partir": partir, "estimar": estimar, "calcular": calcular}[args.paso]()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        main()
    except error_proveedor.ErrorProveedor as exc:
        raise SystemExit(f"OpenAI: {exc}") from exc

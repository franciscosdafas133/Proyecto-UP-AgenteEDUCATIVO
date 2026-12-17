#!/usr/bin/env python3
"""Metadatos del índice de embeddings: qué texto, qué modelo y qué dimensión produjo cada vector.

`embeddings.json` no está en git y su hash lo fija `manifiesto-indice.json`, así que no se reescribe:
sus metadatos viven al lado, en `extraido/embeddings-meta.json` (versionado). Contiene el modelo, la
dimensión, el SHA-256 del archivo de vectores que describe y una huella (SHA-256 recortado) del texto
de cada pasaje que se codificó.

Al cargar el índice, `comprobar()` exige que coincidan: el archivo de vectores con el descrito, el modelo
y la dimensión con los de la consulta (config.py), los identificadores del corpus con los de los vectores
y el texto vigente de cada pasaje con el que se codificó. Ver ING-03 en
workflow/ejecucion/auditoria-integral/04-ingesta-y-recuperacion.md.

    python indice_meta.py              # valida el índice local
    python indice_meta.py --escribir   # escribe los metadatos del índice actual sin recalcular vectores
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import config

ROOT = Path(__file__).resolve().parent
EXTRAIDO = ROOT / "extraido"
META = "embeddings-meta.json"


class IndiceInvalido(RuntimeError):
    pass


def huella(texto: str) -> str:
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()[:16]


def texto_pasaje(fila: dict) -> str:
    """El texto que calcular_embeddings.py codifica por pasaje."""
    return f"{fila['title']}\n{fila['text']}"


def sha256_archivo(ruta: Path) -> str:
    digest = hashlib.sha256()
    with ruta.open("rb") as archivo:
        for bloque in iter(lambda: archivo.read(1 << 20), b""):
            digest.update(bloque)
    return digest.hexdigest()


def dimension(emb: dict) -> int | None:
    dims = {len(v) for tipo in ("passage", "entity", "fact") for v in (emb.get(tipo) or {}).values()}
    return dims.pop() if len(dims) == 1 else None


def describir(corpus: dict, emb: dict, emb_sha256: str) -> dict:
    """Metadatos de un par corpus/vectores. Solo los pasajes del corpus que tienen vector."""
    return {
        "modelo": emb.get("model"),
        "dimensiones": dimension(emb),
        "embeddings_sha256": emb_sha256,
        "pasajes": {pid: huella(texto_pasaje(corpus[pid])) for pid in sorted(emb.get("passage") or {}) if pid in corpus},
    }


def problemas(corpus: dict, emb: dict, emb_sha256: str, meta: dict | None,
              modelo: str = config.MODELO_EMBED, dimensiones: int = config.DIMENSIONES) -> list[str]:
    salida = []
    guardado = emb.get("model")
    if guardado != modelo:
        salida.append(f"los vectores son de «{guardado}» y la consulta usa «{modelo}»")
    dim = dimension(emb)
    if dim != dimensiones:
        salida.append(f"los vectores tienen dimensión {dim} y la consulta pide {dimensiones}")
    ids = set(emb.get("passage") or {})
    if ids != set(corpus):
        faltan, sobran = sorted(set(corpus) - ids), sorted(ids - set(corpus))
        salida.append(f"los ids no coinciden: {len(faltan)} pasajes sin vector {faltan[:3]}, "
                      f"{len(sobran)} vectores sin pasaje {sobran[:3]}")
    if meta is None:
        return salida
    if meta.get("embeddings_sha256") != emb_sha256:
        salida.append("embeddings.json no es el archivo que describe embeddings-meta.json")
    if meta.get("modelo") != guardado or meta.get("dimensiones") != dim:
        salida.append("el modelo o la dimensión de embeddings-meta.json no coinciden con los vectores")
    huellas = meta.get("pasajes") or {}
    distintos = sorted(pid for pid in ids & set(corpus) if huellas.get(pid) != huella(texto_pasaje(corpus[pid])))
    if distintos:
        salida.append(f"{len(distintos)} pasajes cambiaron de texto desde que se codificaron: {distintos[:5]}")
    return salida


def comprobar(corpus: dict, emb: dict, ruta_emb: Path, ruta_meta: Path | None = None, *,
              modelo: str | None = None, dimensiones: int | None = None) -> None:
    """Lanza IndiceInvalido si el índice no corresponde al corpus.

    Sin modelo ni dimensión, se comparan con la consulta del chat. El arranque
    pasa los del propio archivo para poder cargar un índice ya construido.
    """
    ruta_meta = ruta_meta or ruta_emb.with_name(META)
    meta = json.loads(ruta_meta.read_text(encoding="utf-8")) if ruta_meta.is_file() else None
    if meta is None:
        sys.stderr.write(f"índice: falta {ruta_meta.name}; no puedo comprobar el texto de cada pasaje\n")
    kwargs = {}
    if modelo is not None:
        kwargs["modelo"] = modelo
    if dimensiones is not None:
        kwargs["dimensiones"] = dimensiones
    faltas = problemas(corpus, emb, sha256_archivo(ruta_emb), meta, **kwargs)
    if faltas:
        raise IndiceInvalido("índice no válido: " + "; ".join(faltas)
                             + ". Recalcula con calcular_embeddings.py (corpus, OpenIE y embeddings juntos).")


def leer_corpus(ruta: Path) -> dict:
    filas = (json.loads(ln) for ln in ruta.read_text(encoding="utf-8").splitlines() if ln.strip())
    return {fila["id"]: fila for fila in filas}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--extraido", type=Path, default=EXTRAIDO)
    parser.add_argument("--escribir", action="store_true")
    parser.add_argument("--nota", default="", help="procedencia de los metadatos (se guarda en el archivo)")
    args = parser.parse_args()
    corpus = leer_corpus(args.extraido / "corpus-grafo.jsonl")
    ruta_emb = args.extraido / "embeddings.json"
    emb = json.loads(ruta_emb.read_text(encoding="utf-8"))
    sha = sha256_archivo(ruta_emb)
    dim = dimension(emb)
    propio = str(emb.get("model") or "")
    if args.escribir:
        # Integridad del archivo: ids, dimensión uniforme y el modelo que el propio archivo declara.
        faltas = problemas(corpus, emb, sha, None, modelo=propio, dimensiones=dim if dim is not None else -1)
        if faltas:
            raise SystemExit("no escribo metadatos: " + "; ".join(faltas))
        meta = describir(corpus, emb, sha)
        if args.nota:
            meta["nota"] = args.nota
        (args.extraido / META).write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"{META}: {meta['modelo']} · {meta['dimensiones']} dims · {len(meta['pasajes'])} pasajes")
        return 0
    comprobar(corpus, emb, ruta_emb, modelo=propio, dimensiones=dim if dim is not None else -1)
    aviso = ""
    if propio != config.MODELO_EMBED or dim != config.DIMENSIONES:
        aviso = f" aviso: el chat embebe con {config.MODELO_EMBED}/{config.DIMENSIONES} y no busca en este índice"
    print(f"índice válido: {emb['model']} · {dim} dims · {len(corpus)} pasajes{aviso}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except IndiceInvalido as exc:
        raise SystemExit(str(exc)) from exc

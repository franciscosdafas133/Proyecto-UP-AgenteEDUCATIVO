#!/usr/bin/env python3
"""Etiqueta los turnos del alumno que aún no tienen etiqueta.

Para cada pregunta o respuesta del alumno guarda en `etiquetas`:
- modo (saber o hacer), tipo de error y detalle, si resolvió solo y si está fuera del material;
- un vector (gemini-embedding-001, SEMANTIC_SIMILARITY, 256 dimensiones) para agrupar
  preguntas por significado en el panel docente.

El docente valida las etiquetas en el panel antes de que el alumno las vea (`validado`).
Habla con Supabase por HTTPS. Necesita SUPABASE_URL y SUPABASE_SECRET_KEY (la clave
secreta, no la publicable) y la cuenta de Vertex (GCP_SA_JSON). No borra textos (DEC-13).
Se puede correr varias veces: solo procesa lo pendiente, del más antiguo al más nuevo.
Con --simular solo cuenta pendientes, sin descargar turnos ni llamar a Vertex.
"""

import argparse
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

from credencial_gcp import access_token

PROYECTO = os.environ.get("PLUMA_GCP_PROJECT", "agente-ai-tutor")
MODELO = "gemini-3.5-flash"
LLM_URL = (
    f"https://aiplatform.googleapis.com/v1/projects/{PROYECTO}/locations/global/"
    f"publishers/google/models/{MODELO}:generateContent"
)
EMBED_URL = (
    f"https://us-central1-aiplatform.googleapis.com/v1/projects/{PROYECTO}/locations/us-central1/"
    "publishers/google/models/gemini-embedding-001:predict"
)
DIMENSIONES = 256
MAX_POR_CORRIDA = int(os.environ.get("PLUMA_ETIQUETAR_MAX", "120"))
TAMANO_PAGINA = 50
FILTRO_PENDIENTES = "rol=eq.user&texto_anonimizado=not.is.null&etiquetas=is.null"
ERRORES_SERVICIO = (OSError, ValueError, KeyError, IndexError, RuntimeError)

# Propuesta para Nivelación en Lenguaje, alineada con las unidades del manual.
# Falta validarla con los docentes del curso (propuesta-analitica.md, decisiones pendientes).
TIPOS_ERROR = [
    "Acentuación",
    "Puntuación",
    "Ortografía de letras",
    "Concordancia",
    "Categorías gramaticales",
    "Nexos y conectores",
    "Análisis sintáctico",
    "Voz pasiva",
    "Párrafo y oración",
    "Registro formal",
    "Otro",
]

RESPUESTA_QUIZ = re.compile(
    r"^(?:la\s+|el\s+|opcion\s+)?(?:a|b|c|1|2|3|primera|primero|segunda|segundo|tercera|tercero)[.)!]?$"
)
RELLENO = re.compile(
    r"^(?:hola|holi|buenas|buenos dias|buenas tardes|buenas noches|gracias|muchas gracias|ok|okay|vale|si|no|"
    r"listo|chau|adios|perfecto|entiendo|ya)[\s.!¡?¿]*$"
)


def normalizar(texto: str) -> str:
    sin_tildes = unicodedata.normalize("NFD", texto.lower())
    sin_tildes = "".join(c for c in sin_tildes if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", sin_tildes).strip()


def es_consulta(texto: str | None) -> bool:
    """Misma regla que chat-ia/lib/panel.ts: fuera respuestas de quiz y saludos."""
    if not texto:
        return False
    limpio = normalizar(texto)
    return len(limpio) >= 4 and not RESPUESTA_QUIZ.match(limpio) and not RELLENO.match(limpio)


def cabeceras() -> dict:
    clave = os.environ.get("SUPABASE_SECRET_KEY", "").strip()
    if not clave or not os.environ.get("SUPABASE_URL", "").strip():
        raise SystemExit("Faltan SUPABASE_URL y SUPABASE_SECRET_KEY")
    return {"apikey": clave, "Authorization": f"Bearer {clave}", "Content-Type": "application/json"}


def rest(method: str, camino: str, cuerpo=None):
    url = os.environ["SUPABASE_URL"].rstrip("/") + "/rest/v1/" + camino
    data = None if cuerpo is None else json.dumps(cuerpo).encode()
    headers = cabeceras()
    if method in ("POST", "PATCH"):
        headers["Prefer"] = "return=minimal,resolution=ignore-duplicates"
    elif method == "HEAD":
        headers["Prefer"] = "count=exact"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=40) as resp:
        if method == "HEAD":
            return int(resp.headers["Content-Range"].rsplit("/", 1)[-1])
        raw = resp.read().decode()
    return json.loads(raw) if raw else None


def vertex(url: str, body: dict) -> dict:
    espera = 4
    for intento in range(5):
        req = urllib.request.Request(
            url,
            data=json.dumps(body).encode(),
            headers={
                "Authorization": f"Bearer {access_token()}",
                "Content-Type": "application/json",
                "x-goog-user-project": PROYECTO,
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=90) as resp:
                return json.loads(resp.read().decode())
        except urllib.error.HTTPError as exc:
            if exc.code not in (429, 500, 503) or intento == 4:
                raise
        except (TimeoutError, urllib.error.URLError):
            if intento == 4:
                raise
        time.sleep(espera)
        espera *= 2
    raise RuntimeError("vertex")


def clasificar(previo: str, texto: str, respuesta: str) -> dict:
    sistema = (
        "Clasificas un turno de un estudiante con Pluma, un tutor del curso Nivelación en Lenguaje "
        "(ortografía, gramática y redacción en español). Responde solo JSON con estas claves:\n"
        '- "modo": "saber" si pregunta un concepto, "hacer" si resuelve o pide revisar un ejercicio o un texto suyo.\n'
        '- "tipo_error": uno de la lista, solo si el texto del ESTUDIANTE muestra un error de lengua o una idea '
        'equivocada sobre la regla. Si solo pregunta o no se equivoca, "". No cuentes las faltas de tildes o '
        "mayúsculas de un mensaje informal de chat: solo errores en el ejercicio o texto que el estudiante "
        "presenta, o una afirmación equivocada sobre la regla.\n"
        '- "detalle": si hay error, una frase corta y concreta (p. ej. «coma entre sujeto y verbo», '
        '«confunde objeto directo con indirecto»). Si no, "".\n'
        '- "resuelto": true si en este turno el estudiante llega solo a la respuesta correcta; false solo si '
        "en esta respuesta Pluma da la solución completa; null si Pluma solo da una pista, hace una pregunta, "
        "explica un concepto o el ejercicio sigue abierto.\n"
        '- "fuera_material": true si la pregunta no es del curso.\n'
        "Tipos de error: " + "; ".join(TIPOS_ERROR) + "."
    )
    usuario = (
        f"Mensaje anterior de Pluma:\n{previo or '(ninguno)'}\n\n"
        f"Estudiante:\n{texto}\n\n"
        f"Respuesta de Pluma:\n{respuesta or '(ninguna)'}"
    )
    body = {
        "systemInstruction": {"parts": [{"text": sistema}]},
        "contents": [{"role": "user", "parts": [{"text": usuario}]}],
        "generationConfig": {"temperature": 0, "maxOutputTokens": 2048, "responseMimeType": "application/json"},
    }
    payload = vertex(LLM_URL, body)
    partes = payload["candidates"][0]["content"].get("parts") or []
    raw = "".join(p.get("text", "") for p in partes if not p.get("thought"))
    dato = json.loads(raw)
    if not isinstance(dato, dict):
        raise ValueError("La clasificación no es un objeto")
    return dato


def vectores(textos: list[str]) -> list[list[float]]:
    salida: list[list[float]] = []
    for i in range(0, len(textos), 16):
        grupo = textos[i : i + 16]
        body = {
            "instances": [{"content": t[:2000], "task_type": "SEMANTIC_SIMILARITY"} for t in grupo],
            "parameters": {"outputDimensionality": DIMENSIONES},
        }
        data = vertex(EMBED_URL, body)
        salida.extend([round(x, 5) for x in pred["embeddings"]["values"]] for pred in data["predictions"])
    return salida


def etiqueta(turno_id: str, dato: dict, vector: list[float] | None) -> dict:
    tipo = str(dato.get("tipo_error") or "").strip()
    if tipo and tipo not in TIPOS_ERROR:
        tipo = "Otro"
    resuelto = dato.get("resuelto")
    return {
        "turno_id": turno_id,
        "modo": dato.get("modo") if dato.get("modo") in ("saber", "hacer") else None,
        "tipo_error": tipo or None,
        "detalle": (str(dato.get("detalle") or "").strip()[:200] or None) if tipo else None,
        "resuelto": resuelto if isinstance(resuelto, bool) else None,
        "fuera_material": bool(dato.get("fuera_material")),
        "vector": vector,
        "modelo": MODELO if dato else None,
    }


def total_pendientes() -> int:
    return rest("HEAD", f"turnos?select=id,etiquetas()&{FILTRO_PENDIENTES}")


def turnos_paginados(consulta: str, limite: int | None = None):
    cursor = ""
    while limite is None or limite > 0:
        tamano = TAMANO_PAGINA if limite is None else min(TAMANO_PAGINA, limite)
        filas = rest("GET", f"turnos?{consulta}&order=creado.asc,id.asc&limit={tamano}{cursor}")
        if not filas:
            return
        yield from filas
        if limite is not None:
            limite -= len(filas)
        ultimo = filas[-1]
        creado, turno_id = ultimo["creado"], ultimo["id"]
        despues = f"(creado.gt.{creado},and(creado.eq.{creado},id.gt.{turno_id}))"
        cursor = "&" + urllib.parse.urlencode({"or": despues})


def contexto(sesiones: set[str]) -> dict[str, list[dict]]:
    """Todos los turnos de esas sesiones, en orden, para ver el mensaje anterior y la respuesta."""
    por_sesion: dict[str, list[dict]] = {}
    ids = sorted(sesiones)
    for i in range(0, len(ids), 40):
        lista = ",".join(ids[i : i + 40])
        for fila in turnos_paginados(f"select=id,sesion_id,rol,texto_anonimizado,creado&sesion_id=in.({lista})"):
            por_sesion.setdefault(fila["sesion_id"], []).append(fila)
    return por_sesion


def resolver_etiqueta(turno: dict, por_sesion: dict[str, list[dict]], vector: list[float] | None) -> dict:
    dato = {}
    if vector is not None:
        hilo = por_sesion.get(turno["sesion_id"], [])
        pos = next((i for i, f in enumerate(hilo) if f["id"] == turno["id"]), -1)
        previo = next((f["texto_anonimizado"] or "" for f in reversed(hilo[:pos]) if f["rol"] == "assistant"), "") if pos > 0 else ""
        respuesta = next((f["texto_anonimizado"] or "" for f in hilo[pos + 1 :] if f["rol"] == "assistant"), "") if pos >= 0 else ""
        dato = clasificar(previo[-1500:], turno["texto_anonimizado"], respuesta[:2500])
    return etiqueta(turno["id"], dato, vector)


def etiquetar_turnos(turnos: list[dict]) -> tuple[int, int]:
    consultas = [t for t in turnos if es_consulta(t["texto_anonimizado"])]
    por_sesion = {}
    vector_de = {}
    if consultas:
        try:
            por_sesion = contexto({t["sesion_id"] for t in consultas})
            lista_vectores = vectores([t["texto_anonimizado"] for t in consultas])
            vector_de = {t["id"]: v for t, v in zip(consultas, lista_vectores, strict=True)}
        except ERRORES_SERVICIO as exc:
            print(f"etiquetar: no se pudo preparar la clasificación ({type(exc).__name__})", file=sys.stderr)

    procesados = fallidas = 0
    for turno in turnos:
        if es_consulta(turno["texto_anonimizado"]) and turno["id"] not in vector_de:
            fallidas += 1
            continue
        try:
            # Los saludos y las respuestas de quiz se marcan como vistos sin usar el modelo.
            fila = resolver_etiqueta(turno, por_sesion, vector_de.get(turno["id"]))
            rest("POST", "etiquetas", fila)
        except ERRORES_SERVICIO as exc:
            print(f"etiquetar: no se pudo etiquetar un turno ({type(exc).__name__})", file=sys.stderr)
            fallidas += 1
        else:
            procesados += 1
    return procesados, fallidas


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--simular", action="store_true", help="Cuenta pendientes sin escribir ni llamar a Vertex")
    simular = parser.parse_args(argv).simular
    procesados = fallidas = 0
    pendientes = "desconocidos"
    fallo_corrida = False
    try:
        if not simular:
            consulta = f"select=id,sesion_id,creado,texto_anonimizado,etiquetas()&{FILTRO_PENDIENTES}"
            turnos = list(turnos_paginados(consulta, MAX_POR_CORRIDA))
            procesados, fallidas = etiquetar_turnos(turnos)
        pendientes = total_pendientes()
    except ERRORES_SERVICIO as exc:
        print(f"etiquetar: error al consultar los pendientes ({type(exc).__name__})", file=sys.stderr)
        fallo_corrida = True
    modo = " (simulación)" if simular else ""
    print(f"etiquetar{modo}: {procesados} procesados, {fallidas} fallidos, {pendientes} pendientes")
    return int(fallo_corrida or fallidas > 0)


if __name__ == "__main__":
    sys.exit(main())

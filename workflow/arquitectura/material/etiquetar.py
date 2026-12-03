#!/usr/bin/env python3
"""Etiqueta los turnos del alumno que aún no tienen etiqueta.

Para cada pregunta o respuesta del alumno guarda en `etiquetas`:
- modo (saber o hacer), tipo de error y detalle, si resolvió solo y si está fuera del material;
- un vector (gemini-embedding-001, SEMANTIC_SIMILARITY, 256 dimensiones) para agrupar
  preguntas por significado en el panel docente.

El docente valida las etiquetas en el panel antes de que el alumno las vea (`validado`).
Habla con Supabase por HTTPS. Necesita SUPABASE_URL y SUPABASE_SECRET_KEY (la clave
secreta, no la publicable) y la cuenta de Vertex (GCP_SA_JSON). No borra textos (DEC-13).
Se puede correr varias veces: solo procesa lo pendiente, empezando por lo más reciente.
"""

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
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=40) as resp:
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
    return dato if isinstance(dato, dict) else {}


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


def pendientes() -> list[dict]:
    hechos = {fila["turno_id"] for fila in rest("GET", "etiquetas?select=turno_id&limit=100000") or []}
    recientes = rest(
        "GET",
        "turnos?select=id,sesion_id,creado,texto_anonimizado&rol=eq.user"
        "&texto_anonimizado=not.is.null&order=creado.desc&limit=2000",
    ) or []
    return [t for t in recientes if t["id"] not in hechos][:MAX_POR_CORRIDA]


def contexto(sesiones: set[str]) -> dict[str, list[dict]]:
    """Todos los turnos de esas sesiones, en orden, para ver el mensaje anterior y la respuesta."""
    por_sesion: dict[str, list[dict]] = {}
    ids = sorted(sesiones)
    for i in range(0, len(ids), 40):
        lista = ",".join(ids[i : i + 40])
        filas = rest(
            "GET",
            f"turnos?select=id,sesion_id,rol,texto_anonimizado,creado&sesion_id=in.({lista})&order=creado.asc",
        ) or []
        for fila in filas:
            por_sesion.setdefault(fila["sesion_id"], []).append(fila)
    return por_sesion


def main() -> None:
    turnos = pendientes()
    if not turnos:
        print("etiquetar: nada pendiente")
        return
    por_sesion = contexto({t["sesion_id"] for t in turnos})
    consultas = [t for t in turnos if es_consulta(t["texto_anonimizado"])]
    try:
        lista_vectores = vectores([t["texto_anonimizado"] for t in consultas])
    except (urllib.error.URLError, KeyError, TimeoutError, RuntimeError) as exc:
        print(f"etiquetar: sin vectores ({exc})", file=sys.stderr)
        lista_vectores = [None] * len(consultas)
    vector_de = {t["id"]: v for t, v in zip(consultas, lista_vectores)}

    hechas = errores = fallidas = 0
    for turno in turnos:
        if turno["id"] not in vector_de:
            # Respuesta de quiz o saludo: se marca como vista, sin llamar al modelo.
            rest("POST", "etiquetas", etiqueta(turno["id"], {}, None))
            hechas += 1
            continue
        hilo = por_sesion.get(turno["sesion_id"], [])
        pos = next((i for i, f in enumerate(hilo) if f["id"] == turno["id"]), -1)
        previo = next((f["texto_anonimizado"] or "" for f in reversed(hilo[:pos]) if f["rol"] == "assistant"), "") if pos > 0 else ""
        respuesta = next((f["texto_anonimizado"] or "" for f in hilo[pos + 1 :] if f["rol"] == "assistant"), "") if pos >= 0 else ""
        try:
            dato = clasificar(previo[-1500:], turno["texto_anonimizado"], respuesta[:2500])
        except (urllib.error.URLError, json.JSONDecodeError, KeyError, IndexError, TimeoutError, RuntimeError):
            fallidas += 1
            continue
        fila = etiqueta(turno["id"], dato, vector_de[turno["id"]])
        rest("POST", "etiquetas", fila)
        hechas += 1
        errores += 1 if fila["tipo_error"] else 0
    print(f"etiquetar: {hechas} etiquetados, {errores} con error, {fallidas} fallidos, {len(turnos)} pendientes en la corrida")


if __name__ == "__main__":
    main()

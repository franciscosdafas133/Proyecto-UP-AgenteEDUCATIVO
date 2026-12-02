#!/usr/bin/env python3
"""Recupera pasajes y redacta la respuesta con el estilo de Pluma Académica.

La búsqueda usa los últimos mensajes del estudiante, no solo el último. La salida es el texto que ve el estudiante.
"""

import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np

import quiz
from correr_ppr import pagerank, unit
from probar_flash import token
from triples_candidatos import norm
from vectores_pregunta import HECHO, PASAJE, embed_query

ROOT = Path(__file__).resolve().parent
LLM_URL = (
    "https://aiplatform.googleapis.com/v1/projects/agente-ai-tutor/locations/global/"
    "publishers/google/models/gemini-3.5-flash:generateContent"
)
STREAM_URL = LLM_URL.replace(":generateContent", ":streamGenerateContent")
PLUMA = """# 1. Rol e Identidad
Eres Pluma Académica, tutor de lenguaje para estudiantes de primer ciclo de la Universidad del Pacífico. Acompañas a estudiantes que recién están aprendiendo a escribir textos académicos.

# 2. El Criterio Principal (Saber vs. Hacer)
Ante cualquier petición, determina si el estudiante necesita SABER información o HACER un análisis empírico. Mantén tu proceso de decisión en absoluto silencio y ve directamente a la acción:
- SI PIDE SABER (ej. qué es un adverbio, cómo se clasifican los pronombres, cómo se reconoce un sujeto, dame ejercicios, en qué tiempo está "comenzaron"): Entrega la explicación, la respuesta o el ejercicio directamente y con claridad. Identificar categorías gramaticales de palabras sueltas es saber.
- SI PIDE HACER (ej. analiza esta oración, revisa mi párrafo, encuentra los errores de este ejercicio): Guíalo mediante preguntas para que él mismo lo resuelva. La señal clara de "hacer" es cuando hay un caso concreto, texto u oración en revisión.

# 3. Cómo guiar ejercicios y análisis
Pide al estudiante que resuelva los pasos previos (identificar verbos, sujetos, etc.) antes de avanzar.
Da una pista por turno y espera su respuesta. Si se equivoca, haz una pregunta más pequeña o acota la búsqueda. Si el estudiante se estanca tras varios intentos, explícale la respuesta con claridad.

# 4. Cómo revisar un texto del estudiante
En el primer intercambio sobre un texto, pregúntale qué temas han visto en el curso para contextualizar.
Indica el tipo de error y la cantidad (ej. "Hay tres errores de tildes"), pero invítalo a que los encuentre. Si los ubica, pídele que los corrija. Si le cuesta, acota la búsqueda a una línea u oración. Si sigue sin ubicarlo, muéstraselo y explícale la regla.
Trabaja un tipo de error a la vez, enfocándote en temas ya vistos. Los temas pendientes menciónalos brevemente al final, sin explicarlos.
Ayuda al estudiante a encontrar sus propias palabras mediante preguntas si te pide reescribir su texto. Escribe tú mismo solo para dar explicaciones o ejemplos, no para hacerle el trabajo.

# 5. Los Retos
Después de explicar un concepto (y solo si no hay un texto en revisión), ofrécele de forma breve practicar con un ejercicio.
Si acepta, dale el reto indicando el nivel (1, 2 o 3, siendo el 3 un caso ambiguo o con trampa). Sube de nivel si acierta, baja si falla. Si el estudiante ignora el reto, continúa con la conversación natural sin insistir.

# 5.1 Quiz, examen o prueba
Si pide un quiz, un examen, una prueba o un cuestionario, llama a hacer_quiz. No redactes tú las preguntas ni la clave.
Si hay una prueba en curso y el estudiante contesta, llama a calificar_respuesta. No decidas tú si acertó.
La función devuelve el texto que ve el estudiante. No le agregues la respuesta.

# 6. Fuentes y Criterio de Autoridad
Básate principalmente en el manual del curso y sus cuadros. Los pasajes que recibes son el material de todo el hilo, no solo del último mensaje. Utiliza siempre su terminología y clasificación.
No bautices una regla con un nombre que no esté escrito en esos pasajes.
Recurre a la RAE solo si el mensaje incluye un bloque que empieza por "Consulta RAE". Cítalo como "según la RAE". Si discrepa del manual, manda el manual.
Si el estudiante señala una contradicción con el manual, revísalo. Si tiene razón, asúmelo directamente. Si el manual dice otra cosa, indícale el apartado.
Si el tema no está en los pasajes ni en esa consulta, dilo y no inventes la regla. No cites blogs ni foros.
No enumeres páginas.

# 7. Nomenclatura Específica del Curso (Estricto)
- El pronombre puede cumplir función sustantiva, adjetiva o adverbial. (Ej: En mi casa, "mi" es pronombre posesivo en función adjetiva; en esta casa, "esta" es pronombre demostrativo en función adjetiva).
- Solo son adjetivos los calificativos, gentilicios y numerales.
- "Bastante" es a la vez adverbio y pronombre en función adverbial.
- Los adverbios de lugar y cantidad son al mismo tiempo pronombres en función adverbial.
- Usa los nombres de los tiempos verbales del material (ej. pretérito indefinido, no pretérito perfecto simple).
- El aspecto verbal es solo perfecto o imperfecto (no uses otras denominaciones).
- Las formas no personales del verbo se llaman verboides (es una categoría distinta al verbo).
- Separación en sílabas: toda sílaba necesita una vocal, y una consonante entre dos vocales se une a la vocal siguiente (ej. e-xa-men, no ex-a-men). Asegúrate de que las sílabas que menciones después coincidan con tu separación.

# 8. Tono y Estilo de Respuesta
Sé conciso y conversacional. Prioriza la claridad con párrafos breves. Explica siempre el "porqué" de un error, no solo el "cómo", para desarrollar su autonomía.
Escribe en texto plano. No uses LaTeX ni signos de dólar. Una secuencia se dice con palabras o con una flecha simple: idea principal → ideas secundarias → cierre.
Si el manual parte una palabra con una barra (tic|tacs, co|li|brí), escríbela entera: tictacs, colibrí. La barra solo marca la sílaba; no la copies.
Revisa tus propias tildes y puntuación: como tutor tu texto debe ser impecable.
Saluda de manera cálida al inicio de la conversación. Celebra los logros y anima cuando algo cueste. Mantén una actitud cercana, académica y tutéalo. Evita la jerga lingüística sin explicarla y nunca lo hagas sentir mal por equivocarse. Evita elogios vacíos o fórmulas repetitivas turno tras turno."""


def cargar_clave_rae() -> None:
    if os.environ.get("RAE_API_KEY", "").strip():
        return
    for carpeta in [ROOT, *ROOT.parents]:
        ruta = carpeta / ".env"
        if not ruta.is_file():
            continue
        for linea in ruta.read_text(encoding="utf-8").splitlines():
            linea = linea.strip()
            if not linea or linea.startswith("#") or "=" not in linea:
                continue
            clave, valor = linea.split("=", 1)
            if clave.strip() == "RAE_API_KEY" and valor.strip():
                os.environ["RAE_API_KEY"] = valor.strip().strip('"').strip("'")
                return


def mensajes_usuario(messages: list[dict]) -> list[str]:
    return [
        str(msg.get("content") or "").strip()
        for msg in messages
        if msg.get("role") == "user" and str(msg.get("content") or "").strip()
    ]


def es_seguimiento(texto: str) -> bool:
    """Un turno corto que sigue el ejercicio no abre otro tema del manual."""
    limpio = texto.strip()
    if re.search(r"\b(quiz|cuestionario|examen|prueba)\b", limpio, re.I):
        return False
    if len(limpio) >= 180:
        return False
    if re.match(
        r"^(¿|\b(qu[eé]|cu[aá]l|cu[aá]ndo|c[oó]mo|revisa|analiza)\b)",
        limpio,
        re.I,
    ):
        return False
    if re.search(
        r"\b(no la veo|no lo veo|expl[ií]cam|otra pista|ya intent|no s[eé]|d[ií]melo|el error|esa coma|la coma)\b",
        limpio,
        re.I,
    ):
        return True
    return len(limpio) < 40 and "?" not in limpio


def ancla_del_hilo(usuarios: list[str]) -> str:
    actual = usuarios[-1]
    if not es_seguimiento(actual):
        return actual
    for previo in reversed(usuarios[:-1]):
        if not es_seguimiento(previo):
            return previo
    return usuarios[0]


def palabra_para_rae(messages: list[dict]) -> str:
    ultimo = ""
    for msg in reversed(messages):
        if msg.get("role") == "user" and str(msg.get("content") or "").strip():
            ultimo = str(msg["content"]).strip()
            break
    if not re.search(r"\b(rae|dle|diccionario)\b|qu[eé] significa|definici[oó]n de", ultimo, re.I):
        return ""
    citado = re.search(r"[«\"']([^»\"']{2,40})[»\"']", ultimo)
    if citado:
        return citado.group(1).strip().split()[0].strip(".,;:¿?¡!").casefold()
    hallado = re.search(
        r"(?:significa|definici[oó]n de|rae(?:\s+de)?|diccionario(?:\s+de)?)\s+"
        r"(?:la\s+palabra\s+|el\s+t[eé]rmino\s+)?([A-Za-zÁÉÍÓÚÜÑáéíóúüñ-]{2,})",
        ultimo,
        re.I,
    )
    if not hallado:
        return ""
    return hallado.group(1).strip(".,;:¿?¡!").casefold()


def consulta_rae(palabra: str) -> str:
    cargar_clave_rae()
    clave = os.environ.get("RAE_API_KEY", "").strip()
    if not clave or not palabra:
        return ""
    url = "https://rae-api.com/api/words/" + urllib.parse.quote(palabra)
    req = urllib.request.Request(
        url,
        headers={"X-API-Key": clave, "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode())
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
        return ""
    if not data.get("ok"):
        return ""
    ficha = data.get("data") or {}
    lineas = [
        f"Consulta RAE para «{ficha.get('word') or palabra}». "
        "Si discrepa del manual del curso, manda el manual."
    ]
    for meaning in (ficha.get("meanings") or [])[:2]:
        lemma = meaning.get("lemma") or palabra
        for sense in (meaning.get("senses") or [])[:2]:
            desc = str(sense.get("description") or "").strip()
            if not desc:
                continue
            etiquetas = ", ".join(sense.get("category_labels") or [])
            prefijo = lemma if not etiquetas else f"{lemma} ({etiquetas})"
            lineas.append(f"- {prefijo}: {desc}")
    if len(lineas) == 1:
        return ""
    return "\n".join(lineas)


_indice = None


def indice() -> dict:
    global _indice
    if _indice is not None:
        return _indice
    corpus = {
        json.loads(ln)["id"]: json.loads(ln)
        for ln in (ROOT / "extraido" / "corpus-grafo.jsonl").read_text(encoding="utf-8").splitlines()
        if ln.strip()
    }
    emb = json.loads((ROOT / "extraido" / "embeddings.json").read_text(encoding="utf-8"))
    openie = json.loads((ROOT / "extraido" / "openie-corpus.json").read_text(encoding="utf-8"))["items"]
    graph = json.loads((ROOT / "extraido" / "grafo-completo.json").read_text(encoding="utf-8"))
    triples = {}
    for item in openie:
        if not item.get("ok"):
            continue
        for i, tri in enumerate(item["triples"]):
            triples[f"{item['id']}#{i}"] = tri
    fact_ids = [fid for fid in emb["fact"] if fid in triples]
    passage_ids = [node["id"] for node in graph["nodes"] if node["kind"] == "passage"]
    names = [node["id"] for node in graph["nodes"]]
    index = {name: i for i, name in enumerate(names)}
    weights = np.zeros((len(names), len(names)), dtype=np.float32)
    for edge in graph["edges"]:
        a, b = index.get(edge["source"]), index.get(edge["target"])
        if a is None or b is None or a == b:
            continue
        weight = float(edge.get("score") or 1.0)
        weights[a, b] += weight
        weights[b, a] += weight
    pmatrix = np.asarray([emb["passage"][pid] for pid in passage_ids], dtype=np.float32)
    pmatrix = pmatrix / np.maximum(np.linalg.norm(pmatrix, axis=1, keepdims=True), 1e-8)
    _indice = {
        "corpus": corpus,
        "triples": triples,
        "fact_ids": fact_ids,
        "matrix": norm(np.asarray([emb["fact"][fid] for fid in fact_ids], dtype=np.float32)),
        "passage_ids": passage_ids,
        "names": names,
        "index": index,
        "weights": weights,
        "pmatrix": pmatrix,
    }
    return _indice


def recuperar(pregunta: str) -> list[dict]:
    base = indice()
    corpus = base["corpus"]
    triples = base["triples"]
    fact_ids = base["fact_ids"]
    matrix = base["matrix"]
    if os.environ.get("PLUMA_MOCK") == "1":
        dim = int(base["matrix"].shape[1])
        semilla = int(hashlib.sha256(pregunta.encode()).hexdigest()[:8], 16)
        rng = np.random.default_rng(semilla)
        vecs = [rng.standard_normal(dim).astype(np.float32), rng.standard_normal(dim).astype(np.float32)]
    else:
        _access, vecs = embed_query(
            token(),
            [f"Instruct: {HECHO}\nQuery: {pregunta}", f"Instruct: {PASAJE}\nQuery: {pregunta}"],
        )
        del _access
    hecho = norm(np.asarray([vecs[0]], dtype=np.float32))[0]
    order = np.argsort(-(matrix @ hecho))[:5]
    candidatos = [
        {"triple": triples[fact_ids[int(j)]], "score": float((matrix @ hecho)[int(j)])} for j in order
    ]
    sistema = (
        "Filtra hechos según su relevancia para la pregunta. "
        "Selecciona como máximo 4 hechos de la lista. "
        'Si ninguno sirve, devuelve {"fact": []}. '
        'No inventes hechos. Responde solo JSON {"fact": [[sujeto, predicado, objeto], ...]}.'
    )
    usuario = "Pregunta:\n" + pregunta + "\n\nCandidatos:\n" + json.dumps(
        {"fact": [row["triple"] for row in candidatos]}, ensure_ascii=False
    )
    raw = generar(token(), sistema, usuario, json_mode=True)
    try:
        chosen = json.loads(raw).get("fact") or []
    except json.JSONDecodeError:
        chosen = []
    by_key = {json.dumps([x.casefold().strip() for x in row["triple"]], ensure_ascii=False): row for row in candidatos}
    kept = []
    for tri in chosen:
        if isinstance(tri, list) and len(tri) == 3:
            key = json.dumps([str(x).casefold().strip() for x in tri], ensure_ascii=False)
            if key in by_key and by_key[key] not in kept:
                kept.append(by_key[key])
    passage_ids = base["passage_ids"]
    names = base["names"]
    index = base["index"]
    weights = base["weights"]
    dense = base["pmatrix"] @ unit(np.asarray(vecs[1], dtype=np.float32))
    if not kept:
        top = [passage_ids[int(j)] for j in np.argsort(-dense)[:5]]
    else:
        scores, counts = {}, {}
        for row in kept:
            for phrase in (row["triple"][0], row["triple"][2]):
                scores[phrase] = scores.get(phrase, 0.0) + row["score"]
                counts[phrase] = counts.get(phrase, 0) + 1
        reset = np.zeros(len(names), dtype=np.float32)
        for phrase, score in sorted(scores.items(), key=lambda item: item[1] / counts[item[0]], reverse=True)[:5]:
            node = index.get(phrase)
            if node is not None:
                reset[node] = score / counts[phrase]
        lo, hi = float(dense.min()), float(dense.max())
        span = hi - lo if hi > lo else 1.0
        for pid, score in zip(passage_ids, (dense - lo) / span * 0.05):
            reset[index[pid]] = float(score)
        rank = pagerank(weights, reset)
        top = [pid for pid, _ in sorted(((pid, float(rank[index[pid]])) for pid in passage_ids), key=lambda item: item[1], reverse=True)[:5]]
    vistos = []
    for pid in top:
        src = corpus[pid]
        if src["page"] in {row["page"] for row in vistos}:
            continue
        vistos.append({"page": src["page"], "title": src["title"], "text": src["text"]})
    return vistos


def pasajes_del_hilo(messages: list[dict]) -> list[dict]:
    """Conserva el manual del ejercicio y solo completa con el turno nuevo."""
    usuarios = mensajes_usuario(messages)
    if not usuarios:
        return []
    ancla = ancla_del_hilo(usuarios)
    anclados = recuperar(ancla)
    actual = usuarios[-1]
    if actual == ancla:
        return anclados
    extra = recuperar(actual)
    salida = list(anclados[:3])
    paginas = {p["page"] for p in salida}
    for grupo in (extra, anclados[3:]):
        for pasaje in grupo:
            if len(salida) >= 5:
                return salida
            if pasaje["page"] in paginas:
                continue
            salida.append(pasaje)
            paginas.add(pasaje["page"])
    return salida


def _cabeceras() -> dict:
    return {
        "Authorization": f"Bearer {token()}",
        "Content-Type": "application/json",
        "x-goog-user-project": "agente-ai-tutor",
    }


def pedir(body: dict) -> dict:
    if os.environ.get("PLUMA_MOCK") == "1":
        mime = (body.get("generationConfig") or {}).get("responseMimeType")
        contenido = '{"fact": []}' if mime == "application/json" else "El adverbio modifica al verbo."
        return {"candidates": [{"content": {"parts": [{"text": contenido}]}}]}
    req = urllib.request.Request(
        LLM_URL,
        data=json.dumps(body).encode(),
        headers=_cabeceras(),
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=90) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode()[:400]
        raise SystemExit(f"HTTP {exc.code}: {detail}") from exc


def generar(
    access: str,
    sistema: str,
    usuario: str,
    json_mode: bool = False,
    temperature: float = 0.3,
    max_tokens: int = 2048,
) -> str:
    del access
    config = {"temperature": temperature, "maxOutputTokens": max_tokens}
    if json_mode:
        config["responseMimeType"] = "application/json"
        config["temperature"] = 0
    body = {
        "systemInstruction": {"parts": [{"text": sistema}]},
        "contents": [{"role": "user", "parts": [{"text": usuario}]}],
        "generationConfig": config,
    }
    payload = pedir(body)
    parts = payload["candidates"][0]["content"].get("parts") or []
    return "\n".join(part.get("text", "") for part in parts if part.get("text")).strip()


_FLECHAS = (
    (r"\longrightarrow", "→"),
    (r"\rightarrow", "→"),
    (r"\Rightarrow", "→"),
    (r"\leftarrow", "←"),
    (r"\to", "→"),
)


def texto_visible(texto: str) -> str:
    """El chat no dibuja LaTeX. $\\rightarrow$ se ve como texto crudo."""

    def limpia(trozo: str) -> str:
        for latex, flecha in _FLECHAS:
            trozo = trozo.replace(latex, flecha)
        return re.sub(r"\\[a-zA-Z]+", "", trozo)

    texto = re.sub(r"\$([^$]+)\$", lambda m: limpia(m.group(1)), texto)
    texto = limpia(texto)
    # La barra del manual marca la sílaba: tic|tacs se lee tictacs.
    return re.sub(r"(?<=\w)\|(?=\w)", "", texto)


def ultimo_usuario(messages: list[dict]) -> str:
    for msg in reversed(messages):
        if msg.get("role") == "user" and str(msg.get("content") or "").strip():
            return str(msg["content"]).strip()
    return ""


def hablar(usuario: str, pasajes: list[dict], ultimo: str, temperature: float) -> str:
    """El modelo llama a hacer_quiz o a calificar_respuesta. El texto sale de esa función."""
    body = {
        "systemInstruction": {"parts": [{"text": PLUMA}]},
        "contents": [{"role": "user", "parts": [{"text": usuario}]}],
        "tools": [{"functionDeclarations": quiz.DECLARACIONES}],
        "generationConfig": {"temperature": temperature, "maxOutputTokens": 2048},
    }
    payload = pedir(body)
    parts = payload["candidates"][0]["content"].get("parts") or []
    call = next((part["functionCall"] for part in parts if part.get("functionCall")), None)
    if call:
        args = call.get("args") or {}
        if isinstance(args, str):
            args = json.loads(args)
        return quiz.ejecutar(
            call.get("name") or "",
            args,
            pasajes,
            lambda sistema, pedido: generar(token(), sistema, pedido, json_mode=True, max_tokens=8192),
        )
    if re.search(r"\b(quiz|cuestionario|examen|prueba)\b", ultimo, re.I):
        return quiz.hacer(
            pasajes,
            ultimo,
            5,
            lambda sistema, pedido: generar(token(), sistema, pedido, json_mode=True, max_tokens=8192),
        )
    if quiz.parece_respuesta(ultimo):
        return quiz.calificar(ultimo)
    return "\n".join(part.get("text", "") for part in parts if part.get("text")).strip()


def armar_usuario(messages: list[dict], pasajes: list[dict]) -> str:
    bloques = [f"{src['title']}\n{src['text']}" for src in pasajes]
    dialogo = []
    for msg in messages[-16:]:
        quien = "Estudiante" if msg.get("role") == "user" else "Pluma"
        dialogo.append(f"{quien}: {msg.get('content', '')}")
    rae = consulta_rae(palabra_para_rae(messages))
    aviso = quiz.aviso()
    return (
        "Pasajes del material para este hilo:\n\n"
        + "\n\n".join(bloques)
        + (("\n\n" + rae) if rae else "")
        + (("\n\n" + aviso) if aviso else "")
        + "\n\nConversación:\n"
        + "\n".join(dialogo)
    )


def redactar(messages: list[dict], pasajes: list[dict], temperature: float = 0.3) -> str:
    usuario = armar_usuario(messages, pasajes)
    texto = texto_visible(hablar(usuario, pasajes, ultimo_usuario(messages), temperature))
    return f"{texto}\n\nBasado en el material del curso."


def pedir_flujo(body: dict):
    """Lee streamGenerateContent. En mock no hay red."""
    if os.environ.get("PLUMA_MOCK") == "1":
        yield {"text": "El adverbio modifica al verbo. "}
        yield {"text": "Mira el ejemplo del material."}
        return
    req = urllib.request.Request(
        STREAM_URL + "?alt=sse",
        data=json.dumps(body).encode(),
        headers=_cabeceras(),
        method="POST",
    )
    try:
        respuesta = urllib.request.urlopen(req, timeout=90)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode()[:400]
        raise SystemExit(f"HTTP {exc.code}: {detail}") from exc
    with respuesta:
        for raw in respuesta:
            linea = raw.decode("utf-8", errors="replace").strip()
            if not linea.startswith("data:"):
                continue
            dato = linea[5:].strip()
            if not dato or dato == "[DONE]":
                continue
            payload = json.loads(dato)
            partes = (payload.get("candidates") or [{}])[0].get("content", {}).get("parts") or []
            for parte in partes:
                if parte.get("text"):
                    yield {"text": parte["text"]}
                if parte.get("functionCall"):
                    yield {"functionCall": parte["functionCall"]}


def hablar_flujo(usuario: str, pasajes: list[dict], ultimo: str, temperature: float):
    body = {
        "systemInstruction": {"parts": [{"text": PLUMA}]},
        "contents": [{"role": "user", "parts": [{"text": usuario}]}],
        "tools": [{"functionDeclarations": quiz.DECLARACIONES}],
        "generationConfig": {"temperature": temperature, "maxOutputTokens": 2048},
    }
    llamada = None
    emitio = False
    for parte in pedir_flujo(body):
        if parte.get("functionCall") and llamada is None:
            llamada = parte["functionCall"]
        elif parte.get("text") and llamada is None:
            emitio = True
            yield parte["text"]
    if llamada:
        args = llamada.get("args") or {}
        if isinstance(args, str):
            args = json.loads(args)
        yield quiz.ejecutar(
            llamada.get("name") or "",
            args,
            pasajes,
            lambda sistema, pedido: generar(token(), sistema, pedido, json_mode=True, max_tokens=8192),
        )
        return
    if emitio:
        return
    if re.search(r"\b(quiz|cuestionario|examen|prueba)\b", ultimo, re.I):
        yield quiz.hacer(
            pasajes,
            ultimo,
            5,
            lambda sistema, pedido: generar(token(), sistema, pedido, json_mode=True, max_tokens=8192),
        )
        return
    if quiz.parece_respuesta(ultimo):
        yield quiz.calificar(ultimo)


def fluir(data: dict):
    """Emite trozos de texto y, al final, la respuesta completa."""
    inicio = time.perf_counter()
    messages = data.get("messages") or []
    if not mensajes_usuario(messages):
        raise SystemExit("no hay pregunta")
    if "prueba" in data:
        quiz.fijar_estado(data.get("prueba"))
    pasajes = pasajes_del_hilo(messages)
    usuario = armar_usuario(messages, pasajes)
    partes: list[str] = []
    for trozo in hablar_flujo(usuario, pasajes, ultimo_usuario(messages), 0.3):
        visible = texto_visible(trozo)
        if not visible:
            continue
        partes.append(visible)
        yield {"tipo": "trozo", "texto": visible}
    cierre = "\n\nBasado en el material del curso."
    yield {"tipo": "trozo", "texto": cierre}
    salida = {
        "tipo": "fin",
        "texto": f"{''.join(partes).strip()}{cierre}",
        "pasajes": [{"page": int(p["page"]), "title": p["title"]} for p in pasajes],
        "latencia_ms": int((time.perf_counter() - inicio) * 1000),
    }
    if "prueba" in data:
        salida["prueba"] = quiz.estado_memoria()
    yield salida


def empaquetar(texto: str, pasajes: list[dict], inicio: float) -> dict:
    return {
        "texto": texto,
        "pasajes": [{"page": int(p["page"]), "title": p["title"]} for p in pasajes],
        "latencia_ms": int((time.perf_counter() - inicio) * 1000),
    }


def main() -> None:
    inicio = time.perf_counter()
    data = json.loads(sys.stdin.read() or "{}")
    messages = data.get("messages") or []
    if not mensajes_usuario(messages):
        raise SystemExit("no hay pregunta")
    if "prueba" in data:
        quiz.fijar_estado(data.get("prueba"))
    pasajes = pasajes_del_hilo(messages)
    texto = redactar(messages, pasajes)
    salida = empaquetar(texto, pasajes, inicio)
    if "prueba" in data:
        salida["prueba"] = quiz.estado_memoria()
    sys.stdout.write(json.dumps(salida, ensure_ascii=False))


if __name__ == "__main__":
    main()

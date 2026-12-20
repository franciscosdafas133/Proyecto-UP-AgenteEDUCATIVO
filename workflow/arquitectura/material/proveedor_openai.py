"""Enchufe de OpenAI. Recibe los pedidos con la forma de siempre (systemInstruction, contents,
tools, generationConfig) y devuelve la forma de siempre (candidates / partes del stream).
Así el resto del código no sabe qué proveedor hay detrás (ver proveedor.py).

Todo va por /v1/responses: es la única vía en que los modelos GPT-5 razonan con herramientas (las del
quiz), y sirve también para JSON con esquema estricto (la ficha).

La clave sale de OPENAI_API_KEY o de chat-ia/.env.local. Nunca se escribe en un mensaje de error.
"""
from __future__ import annotations

import json
import os
import re
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import error_proveedor
import esquemas

ROOT = Path(__file__).resolve().parent
# PLUMA_OPENAI_URL cambia el servidor (la prueba de humo usa uno local que no cobra).
_BASE = os.environ.get("PLUMA_OPENAI_URL", "https://api.openai.com").rstrip("/")
URL_RESPUESTAS = f"{_BASE}/v1/responses"
URL_EMBED = f"{_BASE}/v1/embeddings"
_CLAVE_EN_TEXTO = re.compile(r"sk-[A-Za-z0-9_\-]{8,}")
# Niveles de razonamiento de la configuración (los de Gemini) → los de OpenAI.
_ESFUERZO = {"": None, "none": "none", "minimal": "none", "low": "low", "medium": "medium", "high": "high"}

# Tokens gastados en este proceso, por modelo: lo leen los scripts de medición para cuidar el presupuesto.
USO: list[dict] = []
_uso_lock = threading.Lock()


def _limpiar(texto: str) -> str:
    return _CLAVE_EN_TEXTO.sub("[clave]", texto or "")[:400]


def cargar_clave() -> str:
    # Las pruebas sin red lo fijan: así ninguna prueba gasta API aunque la clave esté en .env.local.
    if os.environ.get("PLUMA_SIN_RED") == "1":
        raise error_proveedor.ErrorProveedor("PLUMA_SIN_RED=1: no se llama a OpenAI")
    clave = os.environ.get("OPENAI_API_KEY", "").strip()
    if clave:
        return clave
    candidatos = [ROOT.parents[2] / "chat-ia" / ".env.local"]
    candidatos += [carpeta / nombre for carpeta in [ROOT, *ROOT.parents] for nombre in (".env.local", ".env")]
    for ruta in candidatos:
        if not ruta.is_file():
            continue
        for linea in ruta.read_text(encoding="utf-8").splitlines():
            nombre, _, valor = linea.strip().partition("=")
            if nombre.strip() == "OPENAI_API_KEY" and valor.strip():
                os.environ["OPENAI_API_KEY"] = valor.strip().strip('"').strip("'")
                return os.environ["OPENAI_API_KEY"]
    raise error_proveedor.ErrorProveedor("Falta OPENAI_API_KEY (entorno o chat-ia/.env.local).")


def _razona(modelo: str) -> bool:
    return modelo.startswith(("gpt-5", "o1", "o3", "o4"))


def _esquema(valor):
    """Tipos de Gemini («OBJECT», «STRING») → JSON Schema («object», «string»)."""
    if isinstance(valor, dict):
        salida = {}
        for clave, dato in valor.items():
            salida[clave] = dato.lower() if clave == "type" and isinstance(dato, str) else _esquema(dato)
        return salida
    if isinstance(valor, list):
        return [_esquema(v) for v in valor]
    return valor


def _entrada(body: dict) -> tuple[str, list[dict]]:
    sistema = body.get("systemInstruction") or {}
    instrucciones = "\n".join(
        str(p.get("text") or "") for p in (sistema.get("parts") or []) if isinstance(p, dict) and p.get("text")
    ).strip()
    mensajes = []
    for turno in body.get("contents") or []:
        if not isinstance(turno, dict):
            continue
        # «developer»: instrucciones del turno que arma el servidor. Van en su propio mensaje, con más
        # autoridad que el del estudiante y separadas de su texto.
        if turno.get("role") in ("developer", "system"):
            texto = "\n".join(str(p.get("text") or "") for p in turno.get("parts") or []
                              if isinstance(p, dict) and p.get("text") and not p.get("thought")).strip()
            if texto:
                mensajes.append({"role": "developer", "content": [{"type": "input_text", "text": texto}]})
            continue
        rol = "assistant" if turno.get("role") in ("model", "assistant") else "user"
        bloques = []
        for parte in turno.get("parts") or []:
            if not isinstance(parte, dict) or parte.get("thought"):
                continue
            if parte.get("text"):
                tipo = "output_text" if rol == "assistant" else "input_text"
                bloques.append({"type": tipo, "text": str(parte["text"])})
            imagen = parte.get("inlineData") or parte.get("inline_data")
            if isinstance(imagen, dict) and imagen.get("data") and rol == "user":
                mime = imagen.get("mimeType") or imagen.get("mime_type") or "image/jpeg"
                bloques.append({"type": "input_image", "image_url": f"data:{mime};base64,{imagen['data']}"})
        if bloques:
            mensajes.append({"role": rol, "content": bloques})
    return instrucciones, mensajes


def armar_pedido(body: dict, modelo: str, stream: bool) -> dict:
    ajuste = body.get("generationConfig") or {}
    instrucciones, mensajes = _entrada(body)
    pedido: dict = {
        "model": modelo,
        "input": mensajes or [{"role": "user", "content": [{"type": "input_text", "text": ""}]}],
        "max_output_tokens": int(ajuste.get("maxOutputTokens") or 2048),
        "store": False,
    }
    if instrucciones:
        pedido["instructions"] = instrucciones
    nivel = str((ajuste.get("thinkingConfig") or {}).get("thinkingLevel") or "").strip().lower()
    if _razona(modelo):
        esfuerzo = _ESFUERZO.get(nivel, "low")
        pedido["reasoning"] = {"effort": esfuerzo or "none"}
    elif "temperature" in ajuste:
        pedido["temperature"] = ajuste["temperature"]
    if ajuste.get("responseJsonSchema"):
        # Structured Outputs: el modelo solo puede devolver JSON que cumple el esquema (T16). Los largos
        # máximos no viajan (el modo estricto no los admite); los valida esquemas.leer al volver.
        nombre = re.sub(r"[^A-Za-z0-9_-]", "_", str(ajuste.get("nombreEsquema") or "salida"))[:64]
        pedido["text"] = {"format": {"type": "json_schema", "name": nombre, "strict": True,
                                     "schema": esquemas.para_openai(ajuste["responseJsonSchema"])}}
    elif ajuste.get("responseMimeType") == "application/json":
        pedido["text"] = {"format": {"type": "json_object"}}
        # OpenAI exige la palabra «json» en los mensajes (no basta con las instrucciones).
        if "json" not in json.dumps(mensajes, ensure_ascii=False).casefold():
            usuario = next((m for m in reversed(pedido["input"]) if m["role"] == "user"), None)
            if usuario is not None:
                usuario["content"].append({"type": "input_text", "text": "Responde solo JSON."})
    herramientas = [
        {"type": "function", "name": f["name"], "description": f.get("description") or "",
         "parameters": _esquema(f.get("parameters") or {"type": "object", "properties": {}})}
        for grupo in body.get("tools") or [] if isinstance(grupo, dict)
        for f in grupo.get("functionDeclarations") or [] if isinstance(f, dict) and f.get("name")
    ]
    if herramientas:
        pedido["tools"] = herramientas
    if stream:
        pedido["stream"] = True
    return pedido


def _post(url: str, pedido: dict, reintentos: int, plazo: float):
    datos = json.dumps(pedido).encode()
    ultimo = ""
    for intento in range(max(1, reintentos + 1)):
        req = urllib.request.Request(url, data=datos, method="POST", headers={
            "Authorization": f"Bearer {cargar_clave()}", "Content-Type": "application/json"})
        try:
            return urllib.request.urlopen(req, timeout=plazo)
        except urllib.error.HTTPError as exc:
            ultimo = _limpiar(exc.read().decode(errors="replace"))
            if exc.code not in (429, 500, 503) or intento >= reintentos:
                raise error_proveedor.ErrorProveedor(f"HTTP {exc.code}: {ultimo}") from exc
            time.sleep(min(4 * (intento + 1), 20))
        except (OSError, TimeoutError) as exc:
            raise error_proveedor.ErrorProveedor(f"{type(exc).__name__}: {_limpiar(str(exc))}") from exc
    raise error_proveedor.ErrorProveedor(f"HTTP 429: {ultimo}")


def _anotar_uso(modelo: str, uso: dict | None) -> None:
    if not uso:
        return
    detalle = uso.get("input_tokens_details") or {}
    with _uso_lock:
        USO.append({"modelo": modelo, "entrada": int(uso.get("input_tokens") or 0),
                    "cache": int(detalle.get("cached_tokens") or 0), "salida": int(uso.get("output_tokens") or 0)})


def _motivo(respuesta: dict) -> str:
    if respuesta.get("status") == "incomplete":
        razon = (respuesta.get("incomplete_details") or {}).get("reason")
        return "SAFETY" if razon == "content_filter" else "MAX_TOKENS"
    return "STOP"


def _partes(respuesta: dict) -> list[dict]:
    partes = []
    for item in respuesta.get("output") or []:
        if item.get("type") == "message":
            texto = "".join(c.get("text") or "" for c in item.get("content") or [] if c.get("type") == "output_text")
            if texto:
                partes.append({"text": texto})
        elif item.get("type") == "function_call":
            try:
                args = json.loads(item.get("arguments") or "{}")
            except json.JSONDecodeError:
                args = {}
            partes.append({"functionCall": {"name": item.get("name") or "", "args": args if isinstance(args, dict) else {}}})
    return partes


def completar(body: dict, modelo: str, reintentos: int = 0, plazo: float = 90) -> dict:
    """Pedido completo. Devuelve {"candidates": [...]} como el proveedor anterior."""
    respuesta = _post(URL_RESPUESTAS, armar_pedido(body, modelo, stream=False), reintentos, plazo)
    with respuesta:
        payload = json.loads(respuesta.read().decode())
    _anotar_uso(modelo, payload.get("usage"))
    return {"candidates": [{"finishReason": _motivo(payload), "content": {"parts": _partes(payload)}}]}


def stream(body: dict, modelo: str):
    """Entrega {text}, {functionCall} y al final {fin, uso}, como el stream anterior."""
    respuesta = _post(URL_RESPUESTAS, armar_pedido(body, modelo, stream=True), 0, 90)
    terminado = False
    with respuesta:
        for crudo in respuesta:
            linea = crudo.decode("utf-8", errors="replace").strip()
            if not linea.startswith("data:"):
                continue
            dato = linea[5:].strip()
            if not dato or dato == "[DONE]":
                continue
            evento = json.loads(dato)
            tipo = evento.get("type")
            if tipo == "response.output_text.delta" and evento.get("delta"):
                yield {"text": evento["delta"]}
            elif tipo == "response.output_item.done" and (evento.get("item") or {}).get("type") == "function_call":
                yield from (p for p in _partes({"output": [evento["item"]]}) if p.get("functionCall"))
            elif tipo in ("response.completed", "response.incomplete"):
                final = evento.get("response") or {}
                _anotar_uso(modelo, final.get("usage"))
                uso = final.get("usage") or {}
                yield {"fin": _motivo(final), "uso": {"salida": uso.get("output_tokens"),
                                                      "razonamiento": (uso.get("output_tokens_details") or {}).get("reasoning_tokens")}}
                terminado = True
            elif tipo in ("response.failed", "error"):
                error = evento.get("error") or (evento.get("response") or {}).get("error") or {}
                raise error_proveedor.ErrorProveedor(_limpiar(str(error.get("message") or error)))
    if not terminado:
        yield {"fin": "", "uso": {}}


def embedir(textos: list[str], modelo: str, dimensiones: int) -> list[list[float]]:
    pedido: dict = {"model": modelo, "input": [t[:8000] for t in textos]}
    if dimensiones and modelo.startswith("text-embedding-3"):
        pedido["dimensions"] = dimensiones
    respuesta = _post(URL_EMBED, pedido, 2, 60)
    with respuesta:
        payload = json.loads(respuesta.read().decode())
    filas = sorted(payload.get("data") or [], key=lambda fila: fila.get("index", 0))
    if len(filas) != len(textos):
        raise error_proveedor.ErrorProveedor("embeddings incompletos")
    with _uso_lock:
        USO.append({"modelo": modelo, "entrada": int((payload.get("usage") or {}).get("total_tokens") or 0), "cache": 0, "salida": 0})
    return [fila["embedding"] for fila in filas]

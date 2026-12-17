"""Chat, ficha y embeddings del tutor vía OpenAI.

La clave se lee de OPENAI_API_KEY. Si el proceso no la trae (Python lanzado
a mano), se busca en chat-ia/.env.local y en los .env de las carpetas padre.
Esos archivos están en .gitignore. Esta módulo no escribe la clave en logs.
"""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

import error_proveedor

ROOT = Path(__file__).resolve().parent
RAIZ = ROOT.parents[2]
URL_CHAT = "https://api.openai.com/v1/chat/completions"
URL_EMBED = "https://api.openai.com/v1/embeddings"
_CLAVE_EN_TEXTO = re.compile(r"sk-[A-Za-z0-9_\-]{8,}")


def _limpiar(texto: str) -> str:
    return _CLAVE_EN_TEXTO.sub("[clave]", texto or "")[:400]


def _valor_en(ruta: Path) -> str:
    if not ruta.is_file():
        return ""
    for linea in ruta.read_text(encoding="utf-8-sig").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        nombre, valor = linea.split("=", 1)
        if nombre.strip() == "OPENAI_API_KEY":
            return valor.strip().strip('"').strip("'")
    return ""


def rutas_clave() -> list[Path]:
    """Dónde puede estar la clave, en el orden en que se consulta."""
    vistos: list[Path] = []
    candidatos = [
        RAIZ / "chat-ia" / ".env.local",
        RAIZ / "chat-ia" / ".env",
        RAIZ / ".env.local",
        RAIZ / ".env",
    ]
    for carpeta in [ROOT, *ROOT.parents]:
        candidatos.append(carpeta / ".env.local")
        candidatos.append(carpeta / ".env")
    for ruta in candidatos:
        if ruta not in vistos:
            vistos.append(ruta)
    return vistos


def cargar_clave() -> str:
    entorno = os.environ.get("OPENAI_API_KEY", "").strip()
    if entorno:
        return entorno
    for ruta in rutas_clave():
        hallada = _valor_en(ruta)
        if hallada:
            os.environ["OPENAI_API_KEY"] = hallada
            return hallada
    raise error_proveedor.ErrorProveedor(
        "Falta OPENAI_API_KEY. Ponla en chat-ia/.env.local o en el entorno del proceso."
    )


def _esquema(nodo):
    if isinstance(nodo, dict):
        salida = {}
        for clave, valor in nodo.items():
            if clave == "type" and isinstance(valor, str):
                salida[clave] = valor.lower()
            else:
                salida[clave] = _esquema(valor)
        return salida
    if isinstance(nodo, list):
        return [_esquema(item) for item in nodo]
    return nodo


def _parte_a_contenido(parte: dict) -> list:
    if not isinstance(parte, dict) or parte.get("thought"):
        return []
    if parte.get("text"):
        return [{"type": "text", "text": str(parte["text"])}]
    inline = parte.get("inlineData") or parte.get("inline_data") or {}
    datos = inline.get("data") if isinstance(inline, dict) else None
    if datos:
        mime = inline.get("mimeType") or inline.get("mime_type") or "image/jpeg"
        return [{"type": "image_url", "image_url": {"url": f"data:{mime};base64,{datos}"}}]
    return []


def _mensajes(body: dict) -> list[dict]:
    mensajes: list[dict] = []
    sistema = body.get("systemInstruction") or {}
    partes_sistema = sistema.get("parts") if isinstance(sistema, dict) else None
    texto_sistema = "\n".join(
        str(parte.get("text") or "")
        for parte in (partes_sistema or [])
        if isinstance(parte, dict) and parte.get("text") and not parte.get("thought")
    ).strip()
    if texto_sistema:
        mensajes.append({"role": "system", "content": texto_sistema})
    for turno in body.get("contents") or []:
        if not isinstance(turno, dict):
            continue
        rol = "assistant" if turno.get("role") in ("model", "assistant") else "user"
        bloques: list = []
        for parte in turno.get("parts") or []:
            bloques.extend(_parte_a_contenido(parte))
        if not bloques:
            continue
        if len(bloques) == 1 and bloques[0]["type"] == "text":
            mensajes.append({"role": rol, "content": bloques[0]["text"]})
        else:
            mensajes.append({"role": rol, "content": bloques})
    return mensajes


def _herramientas(body: dict) -> list[dict]:
    salida = []
    for grupo in body.get("tools") or []:
        declaraciones = grupo.get("functionDeclarations") if isinstance(grupo, dict) else None
        for funcion in declaraciones or []:
            if not isinstance(funcion, dict) or not funcion.get("name"):
                continue
            salida.append({
                "type": "function",
                "function": {
                    "name": funcion["name"],
                    "description": funcion.get("description") or "",
                    "parameters": _esquema(funcion.get("parameters") or {"type": "object", "properties": {}}),
                },
            })
    return salida


def armar_pedido(body: dict, modelo: str, stream: bool) -> dict:
    """Traduce un cuerpo al estilo de generateContent al JSON de OpenAI."""
    config = body.get("generationConfig") or {}
    mensajes = _mensajes(body)
    if config.get("responseMimeType") == "application/json":
        unidos = " ".join(str(m.get("content") or "") for m in mensajes)
        if "json" not in unidos.casefold():
            mensajes.insert(0, {"role": "system", "content": "Responde solo JSON."})
    pedido: dict = {
        "model": modelo,
        "messages": mensajes or [{"role": "user", "content": ""}],
        "temperature": config.get("temperature", 0.3),
        "max_tokens": int(config.get("maxOutputTokens") or 2048),
    }
    if stream:
        pedido["stream"] = True
    if config.get("responseMimeType") == "application/json":
        pedido["response_format"] = {"type": "json_object"}
    herramientas = _herramientas(body)
    if herramientas:
        pedido["tools"] = herramientas
    return pedido


def _motivo(razon: str | None) -> str:
    return {"stop": "STOP", "length": "MAX_TOKENS", "content_filter": "SAFETY", "tool_calls": "STOP"}.get(
        razon or "stop", "STOP"
    )


def a_candidates(payload: dict) -> dict:
    choices = payload.get("choices") if isinstance(payload, dict) else None
    if not isinstance(choices, list) or not choices:
        raise error_proveedor.ErrorProveedor("sin candidatos")
    mensaje = choices[0].get("message") or {}
    partes = []
    texto = mensaje.get("content") or ""
    if isinstance(texto, list):
        texto = "".join(str(p.get("text") or "") for p in texto if isinstance(p, dict))
    if texto:
        partes.append({"text": texto})
    for llamada in mensaje.get("tool_calls") or []:
        if not isinstance(llamada, dict):
            continue
        funcion = llamada.get("function") or {}
        try:
            args = json.loads(funcion.get("arguments") or "{}")
        except json.JSONDecodeError:
            args = {}
        if not isinstance(args, dict):
            args = {}
        partes.append({"functionCall": {"name": funcion.get("name") or "", "args": args}})
    return {
        "candidates": [{
            "finishReason": _motivo(choices[0].get("finish_reason")),
            "content": {"parts": partes},
        }]
    }


def _post(url: str, pedido: dict, reintentos: int, plazo: float):
    clave = cargar_clave()
    datos = json.dumps(pedido).encode()
    ultimo = ""
    intentos = max(1, reintentos + 1)
    for intento in range(intentos):
        req = urllib.request.Request(
            url,
            data=datos,
            headers={"Authorization": f"Bearer {clave}", "Content-Type": "application/json"},
            method="POST",
        )
        try:
            return urllib.request.urlopen(req, timeout=plazo)
        except urllib.error.HTTPError as exc:
            detalle = _limpiar(exc.read().decode(errors="replace"))
            if exc.code != 429 or intento >= intentos - 1:
                raise error_proveedor.ErrorProveedor(f"HTTP {exc.code}: {detalle}") from exc
            ultimo = detalle
            time.sleep(min(8 * (intento + 1), 20))
        except (OSError, TimeoutError) as exc:
            raise error_proveedor.ErrorProveedor(f"{type(exc).__name__}: {exc}") from exc
    raise error_proveedor.ErrorProveedor(f"HTTP 429: {ultimo}")


def completar(body: dict, modelo: str, reintentos: int | None = None) -> dict:
    if reintentos is None:
        reintentos = int(os.environ.get("PLUMA_REINTENTOS", "0"))
    respuesta = _post(URL_CHAT, armar_pedido(body, modelo, stream=False), reintentos, 90)
    with respuesta:
        payload = json.loads(respuesta.read().decode())
    return a_candidates(payload)


def _eventos(linea_json: dict, llamadas: dict) -> list[dict]:
    choices = linea_json.get("choices") or []
    if not choices:
        return []
    delta = choices[0].get("delta") or {}
    eventos = []
    if delta.get("content"):
        eventos.append({"text": delta["content"]})
    for trozo in delta.get("tool_calls") or []:
        if not isinstance(trozo, dict):
            continue
        indice = int(trozo.get("index") or 0)
        hueco = llamadas.setdefault(indice, {"name": "", "arguments": ""})
        funcion = trozo.get("function") or {}
        if funcion.get("name"):
            hueco["name"] += funcion["name"]
        if funcion.get("arguments"):
            hueco["arguments"] += funcion["arguments"]
    return eventos


def stream(body: dict, modelo: str):
    """Entrega {text}, {functionCall} y al final {fin}, como el stream anterior."""
    respuesta = _post(URL_CHAT, armar_pedido(body, modelo, stream=True), 0, 90)
    llamadas: dict = {}
    razon = None
    with respuesta:
        for crudo in respuesta:
            linea = crudo.decode("utf-8", errors="replace").strip()
            if not linea.startswith("data:"):
                continue
            dato = linea[5:].strip()
            if not dato or dato == "[DONE]":
                continue
            payload = json.loads(dato)
            if isinstance(payload, dict) and payload.get("error"):
                err = payload["error"]
                mensaje = err.get("message") if isinstance(err, dict) else str(err)
                raise error_proveedor.ErrorProveedor(_limpiar(str(mensaje)))
            yield from _eventos(payload, llamadas)
            choices = payload.get("choices") or []
            if choices and choices[0].get("finish_reason"):
                razon = choices[0]["finish_reason"]
    for hueco in llamadas.values():
        try:
            args = json.loads(hueco["arguments"] or "{}")
        except json.JSONDecodeError:
            args = {}
        if not isinstance(args, dict):
            args = {}
        yield {"functionCall": {"name": hueco["name"], "args": args}}
    # Sin finish_reason el chat trata el turno como cortado, no como un STOP.
    yield {"fin": _motivo(razon) if razon else "", "uso": {}}


def embedir(textos: list[str], modelo: str, dimensiones: int) -> list[list[float]]:
    pedido = {"model": modelo, "input": [texto[:8000] for texto in textos]}
    if dimensiones:
        pedido["dimensions"] = dimensiones
    respuesta = _post(URL_EMBED, pedido, int(os.environ.get("PLUMA_REINTENTOS", "0")), 90)
    with respuesta:
        payload = json.loads(respuesta.read().decode())
    datos = payload.get("data") or []
    if len(datos) != len(textos):
        raise error_proveedor.ErrorProveedor("embeddings incompletos")
    ordenados = sorted(datos, key=lambda item: item.get("index", 0))
    return [fila["embedding"] for fila in ordenados]

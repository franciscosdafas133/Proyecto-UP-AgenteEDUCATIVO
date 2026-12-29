"""Enchufe de OpenAI. Recibe los pedidos con la forma de siempre (systemInstruction, contents,
tools, generationConfig) y devuelve la forma de siempre (candidates / partes del stream).
Así el resto del código no sabe qué proveedor hay detrás (ver proveedor.py).

Todo va por /v1/responses: es la única vía en que los modelos GPT-5 razonan con herramientas (las del
quiz), y sirve también para JSON con esquema estricto (la ficha).

La clave sale de OPENAI_API_KEY o de chat-ia/.env.local. Nunca se escribe en un mensaje de error.
"""
from __future__ import annotations

import email.utils
import http.client
import json
import os
import random
import re
import sys
import threading
import time
import urllib.parse
from pathlib import Path

import config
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

_REINTENTABLES = (429, 500, 502, 503, 504)
# El reintento de una llamada empieza, como mucho, a estos segundos de haberla hecho: cabe en el plazo más corto
# de quienes llaman (comprension.PLAZO_S, 4 s).
REINTENTO_MAX_S = 3.0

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
    return modelo.startswith(("gpt-5", "gpt-6", "o1", "o3", "o4"))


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
            # Herramientas (flujo agente): la llamada del modelo y su resultado van como ítems sueltos, sin «id»
            # de la respuesta anterior (con store=False ese id exige su ítem de razonamiento).
            llamada, resultado = parte.get("functionCall"), parte.get("functionResponse")
            if isinstance(llamada, dict) or isinstance(resultado, dict):
                if bloques:
                    mensajes.append({"role": rol, "content": bloques})
                    bloques = []
                if isinstance(llamada, dict):
                    mensajes.append({"type": "function_call", "call_id": str(llamada.get("id") or ""),
                                     "name": str(llamada.get("name") or ""),
                                     "arguments": json.dumps(llamada.get("args") or {}, ensure_ascii=False)})
                else:
                    salida = resultado.get("response")
                    mensajes.append({"type": "function_call_output", "call_id": str(resultado.get("id") or ""),
                                     "output": salida if isinstance(salida, str) else json.dumps(salida, ensure_ascii=False)})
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


def _tipo_http(estado: int, error) -> str:
    """Tipo del fallo según el estado y el código del cuerpo. La falta de saldo también llega como 429."""
    codigos = (error.get("code"), error.get("type")) if isinstance(error, dict) else ()
    if "insufficient_quota" in codigos:
        return "saldo"
    if estado == 429 or "rate_limit_exceeded" in codigos:
        return "limite"
    if estado in _REINTENTABLES or "server_error" in codigos or "server_is_overloaded" in codigos:
        return "sobrecarga"
    return "otro"


def _tipo_excepcion(exc: Exception) -> str:
    if isinstance(exc, TimeoutError):
        return "plazo"
    return "red" if isinstance(exc, (OSError, http.client.HTTPException)) else "otro"


def _registrar(suceso: str, modelo: str, tipo: str, reintento: bool) -> None:
    """Línea para contar los fallos. Nunca lleva el mensaje del proveedor: puede repetir texto del alumno."""
    sys.stderr.write(f"openai: {suceso} modelo={modelo} tipo={tipo} reintento={'si' if reintento else 'no'}\n")


def _fallo(mensaje: str, tipo: str, modelo: str, reintento: bool) -> error_proveedor.ErrorProveedor:
    _registrar("fallo", modelo, tipo, reintento)
    return error_proveedor.ErrorProveedor(mensaje, tipo)


def _retry_after(valor: str | None) -> float:
    """Segundos que pide Retry-After (número o fecha HTTP); 0 si falta o está mal escrito."""
    valor = (valor or "").strip()
    if re.fullmatch(r"[0-9]+(\.[0-9]+)?", valor):
        return float(valor)
    try:
        fecha = email.utils.parsedate_tz(valor)
        return max(0.0, email.utils.mktime_tz(fecha) - time.time()) if fecha else 0.0
    except (ValueError, OverflowError):
        return 0.0


class _Respuesta:
    """Respuesta HTTP abierta: se lee entera (read) o por líneas (for). Cierra la conexión al salir."""

    def __init__(self, conexion: http.client.HTTPConnection, respuesta: http.client.HTTPResponse):
        self._conexion, self._respuesta = conexion, respuesta
        self.pausa = _retry_after(respuesta.getheader("Retry-After"))
        self.reintento = False  # llegó en un segundo intento

    def read(self) -> bytes:
        return self._respuesta.read()

    def __iter__(self):
        return iter(self._respuesta)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self._respuesta.close()
        self._conexion.close()


def _abrir(url: str, datos: bytes, cabeceras: dict, conexion: float, lectura: float):
    """POST con plazos separados (T22): `conexion` para abrir el socket (y TLS), `lectura` para cada
    lectura posterior, también la espera de las cabeceras. Devuelve (estado, _Respuesta).

    urllib usaba un solo plazo para todo; por eso va http.client. Ojo: no lee HTTPS_PROXY (hoy no se usa)."""
    partes = urllib.parse.urlsplit(url)
    clase = http.client.HTTPSConnection if partes.scheme == "https" else http.client.HTTPConnection
    con = clase(partes.hostname, partes.port, timeout=conexion)
    try:
        con.connect()
        con.sock.settimeout(lectura)
        con.request("POST", partes.path + (f"?{partes.query}" if partes.query else ""), body=datos,
                    headers=cabeceras)
        respuesta = con.getresponse()
    except BaseException:
        con.close()
        raise
    return respuesta.status, _Respuesta(con, respuesta)


def _post(url: str, pedido: dict, reintentos: int, plazo: float | None = None):
    """`plazo`: segundos de lectura (por defecto config.PLAZO_LECTURA_S). La conexión usa
    config.PLAZO_CONEXION_S. Cualquier fallo de red o de plazo sale como ErrorProveedor.

    Con `reintentos` 0 repite una vez un límite o una sobrecarga, sin alargar el plazo de la llamada: el segundo
    intento solo tiene el tiempo que queda. Quien pide más reintentos conserva sus esperas de 4, 8… segundos."""
    lectura = config.PLAZO_LECTURA_S if plazo is None else plazo
    datos = json.dumps(pedido).encode()
    modelo, inicio, tipo = pedido["model"], time.monotonic(), ""
    esperas = [min(4 * (i + 1), 20) for i in range(reintentos)]
    # Tiempo para esperar: lo que ya esperaba quien pide reintentos, o el comienzo de la llamada en los demás.
    cupo = sum(esperas) if esperas else min(REINTENTO_MAX_S, lectura / 2)
    # Al azar: una clase entera que choca con el límite no vuelve a chocar toda a la vez.
    pausas = esperas or [random.uniform(0.5, 1.5)]
    gastado = 0.0
    for intento in range(len(pausas) + 1):
        cabeceras = {"Authorization": f"Bearer {cargar_clave()}", "Content-Type": "application/json"}
        restante = lectura if esperas or not intento else lectura - (time.monotonic() - inicio)
        try:
            estado, respuesta = _abrir(url, datos, cabeceras, config.PLAZO_CONEXION_S, max(restante, 0.1))
            if estado < 400:
                respuesta.reintento = intento > 0
                if intento:  # OpenAI aceptó el reintento; si luego falla la lectura, sale además su línea de fallo
                    _registrar("recuperado", modelo, tipo, True)
                return respuesta
            with respuesta:
                crudo = respuesta.read().decode(errors="replace")
        except (OSError, http.client.HTTPException) as exc:  # TimeoutError es OSError
            raise _fallo(f"{type(exc).__name__}: {_limpiar(str(exc))}", _tipo_excepcion(exc), modelo, intento > 0) from exc
        try:
            tipo = _tipo_http(estado, json.loads(crudo)["error"])
        except (ValueError, KeyError, TypeError):  # cuerpo sin la forma de OpenAI (p. ej. HTML de un 502)
            tipo = _tipo_http(estado, None)
        if not esperas:
            gastado = time.monotonic() - inicio
        if estado in _REINTENTABLES and tipo != "saldo" and intento < len(pausas):
            # Si OpenAI pidió esperar más, la espera siguiente se acorta para no perder un intento que cabía.
            propia = min(pausas[intento], cupo - gastado) if esperas else pausas[intento]
            pausa = max(propia, respuesta.pausa)
            if gastado + pausa <= cupo:
                time.sleep(pausa)
                gastado += pausa
                continue
        raise _fallo(f"HTTP {estado}: {_limpiar(crudo)}", tipo, modelo, intento > 0)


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
            partes.append({"functionCall": {"name": item.get("name") or "", "args": args if isinstance(args, dict) else {},
                                            "id": item.get("call_id") or ""}})
    return partes


def completar(body: dict, modelo: str, reintentos: int = 0, plazo: float | None = None) -> dict:
    """Pedido completo. Devuelve {"candidates": [...]} como el proveedor anterior."""
    respuesta = _post(URL_RESPUESTAS, armar_pedido(body, modelo, stream=False), reintentos, plazo)
    try:
        with respuesta:
            payload = json.loads(respuesta.read().decode())
    except (OSError, http.client.HTTPException, ValueError) as exc:
        raise _fallo(f"{type(exc).__name__}: {_limpiar(str(exc))}", _tipo_excepcion(exc), modelo, respuesta.reintento) from exc
    if payload.get("status") == "failed":  # llega con HTTP 200 y sin texto
        _registrar("fallo", modelo, _tipo_http(200, payload.get("error")), respuesta.reintento)
    _anotar_uso(modelo, payload.get("usage"))
    return {"candidates": [{"finishReason": _motivo(payload), "content": {"parts": _partes(payload)}}]}


def stream(body: dict, modelo: str):
    """Entrega {text}, {functionCall} y al final {fin, uso}, como el stream anterior."""
    # Las cabeceras llegan enseguida; después, cada trozo tiene config.PLAZO_STREAM_S para llegar (T22).
    respuesta = _post(URL_RESPUESTAS, armar_pedido(body, modelo, stream=True), 0, config.PLAZO_STREAM_S)
    try:
        with respuesta:
            yield from _leer_stream(respuesta, modelo)
    except (OSError, http.client.HTTPException, ValueError) as exc:  # silencio más largo que el plazo o conexión caída
        raise _fallo(f"stream: {type(exc).__name__}: {_limpiar(str(exc))}", _tipo_excepcion(exc), modelo,
                     respuesta.reintento) from exc


def _leer_stream(respuesta, modelo: str):
    terminado = False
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
            # El evento «error» trae el código y el mensaje sueltos, sin «error» adentro.
            error = evento.get("error") or (evento.get("response") or {}).get("error") or evento
            raise _fallo(_limpiar(str(error.get("message") or error)), _tipo_http(0, error), modelo, respuesta.reintento)
    if not terminado:
        _registrar("fallo", modelo, "red", respuesta.reintento)  # se cortó sin cierre: quien llama lo ve en «fin»
        yield {"fin": "", "uso": {}}


def embedir(textos: list[str], modelo: str, dimensiones: int) -> list[list[float]]:
    pedido: dict = {"model": modelo, "input": [t[:8000] for t in textos]}
    if dimensiones and modelo.startswith("text-embedding-3"):
        pedido["dimensions"] = dimensiones
    respuesta = _post(URL_EMBED, pedido, 2, config.PLAZO_EMBED_S)
    try:
        with respuesta:
            payload = json.loads(respuesta.read().decode())
    except (OSError, http.client.HTTPException, ValueError) as exc:
        raise _fallo(f"{type(exc).__name__}: {_limpiar(str(exc))}", _tipo_excepcion(exc), modelo, respuesta.reintento) from exc
    filas = sorted(payload.get("data") or [], key=lambda fila: fila.get("index", 0))
    if len(filas) != len(textos):
        raise _fallo("embeddings incompletos", "otro", modelo, respuesta.reintento)
    with _uso_lock:
        USO.append({"modelo": modelo, "entrada": int((payload.get("usage") or {}).get("total_tokens") or 0), "cache": 0, "salida": 0})
    return [fila["embedding"] for fila in filas]

"""Única puerta de la versión nueva a la IA: texto, JSON con esquema y herramientas, por /v1/responses.

Con store: false nada queda guardado en OpenAI; por eso cada vuelta devuelve todos los ítems de la respuesta, en
orden (razonamiento cifrado incluido), para mandarlos en la vuelta siguiente. Así Luna no razona desde cero entre una
herramienta y otra. El razonamiento no se muestra ni se guarda: solo viaja de una vuelta a la siguiente.

La conexión, los reintentos y la cuenta del gasto son los de proveedor_openai. Cada pieza elige su modelo con las
variables de PLAN/2-CONTRATOS.md («Modelos»).

Tiempo del turno (tarea 21): dentro de `turno()` cada llamada tiene como plazo el suyo o lo que queda del turno, lo
que sea menor; si ya no queda, sale SinTiempo sin llamar. `reservando(s)` guarda `s` segundos para quien sigue (las
herramientas dejan tiempo para que Luna responda). El tiempo viaja en contextvars: un hilo nuevo lo ve si corre en una
copia del contexto (contextvars.copy_context). `reloj` se puede cambiar en las pruebas.
"""
from __future__ import annotations

import http.client
import json
import math
import os
import time
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field

import error_proveedor
import proveedor_openai as PO


class SinTiempo(Exception):
    """Pasó el plazo. No se reintenta."""


class Limite(Exception):
    """Límite de uso o falta de saldo."""


class Caida(Exception):
    """Cualquier otro fallo: red, servidor, respuesta incompleta o JSON que no cumple el esquema."""


# uso → (variable del modelo, modelo por defecto, variable del razonamiento, razonamiento por defecto)
USOS = {
    "cerebro": ("TUTOR_MODELO", "gpt-6-luna", "TUTOR_PENSAMIENTO", "medium"),
    "revisar": ("TUTOR_MODELO_REVISAR", "gpt-6-luna", "TUTOR_PENSAMIENTO_REVISAR", "medium"),   # 29/12: medido, acierta igual que «high» (10/10 vs 9/10) y tarda ~30 % menos; con «high» una lectura se cortaba y el error se perdía
    "mirada": ("TUTOR_MODELO_MIRADA", "gpt-6-luna", None, "low"),
}
PLAZO_S = 30.0
MAX_SALIDA = 4000
TURNO_S = 45.0
reloj = time.monotonic
_FIN: ContextVar[float | None] = ContextVar("tutor_fin_del_turno", default=None)
_RESERVA: ContextVar[float] = ContextVar("tutor_reserva", default=0.0)


@contextmanager
def turno(segundos: float = TURNO_S):
    """Todo lo de adentro comparte un tiempo de `segundos`."""
    marca = _FIN.set(reloj() + segundos)
    try:
        yield
    finally:
        _FIN.reset(marca)


@contextmanager
def reservando(segundos: float):
    """Lo de adentro deja `segundos` sin usar, para lo que viene después."""
    marca = _RESERVA.set(_RESERVA.get() + segundos)
    try:
        yield
    finally:
        _RESERVA.reset(marca)


def restante() -> float:
    """Segundos que quedan del turno (menos lo reservado); infinito fuera de un turno."""
    fin = _FIN.get()
    return math.inf if fin is None else fin - reloj() - _RESERVA.get()


def _plazo(propio: float) -> float:
    queda = restante()
    if queda <= 0:
        raise SinTiempo("se acabó el tiempo del turno")
    return min(propio, queda)


@dataclass
class Respuesta:
    texto: str = ""
    llamadas: list[dict] = field(default_factory=list)   # [{"nombre", "args", "id"}]
    items: list[dict] = field(default_factory=list)      # todos los ítems de salida, en orden, para la vuelta siguiente


def usuario(texto: str) -> dict:
    return {"role": "user", "content": texto}


def resultado(call_id: str, salida) -> dict:
    """Resultado de una herramienta, para agregarlo a la entrada de la vuelta siguiente."""
    return {"type": "function_call_output", "call_id": call_id,
            "output": salida if isinstance(salida, str) else json.dumps(salida, ensure_ascii=False)}


def _elegir(uso: str) -> tuple[str, str]:
    var_modelo, modelo, var_razona, razona = USOS[uso]
    modelo = os.environ.get(var_modelo, "").strip() or modelo
    if var_razona:
        razona = os.environ.get(var_razona, "").strip() or razona
    return modelo, razona


def _pedido(instrucciones: str, entrada: list[dict], uso: str, herramientas, formato, max_salida: int) -> dict:
    modelo, razona = _elegir(uso)
    pedido = {"model": modelo, "instructions": instrucciones, "input": entrada, "store": False,
              "max_output_tokens": max_salida}
    if PO._razona(modelo):
        pedido["reasoning"] = {"effort": razona}
    if herramientas:
        pedido["tools"] = herramientas
    if formato:
        pedido["text"] = {"format": formato}
    return pedido


def _enviar(pedido: dict, plazo: float) -> dict:
    try:
        cuerpo = PO._post(PO.URL_RESPUESTAS, pedido, 0, plazo)
        with cuerpo:
            payload = json.loads(cuerpo.read().decode())
    except error_proveedor.ErrorProveedor as exc:
        if exc.tipo == "plazo":
            raise SinTiempo(str(exc)) from exc
        if exc.tipo in ("limite", "saldo"):
            raise Limite(str(exc)) from exc
        raise Caida(str(exc)) from exc
    except TimeoutError as exc:
        raise SinTiempo(type(exc).__name__) from exc
    except (OSError, ValueError, http.client.HTTPException) as exc:
        raise Caida(type(exc).__name__) from exc
    PO._anotar_uso(pedido["model"], payload.get("usage"))
    if payload.get("status") not in (None, "completed"):
        razon = (payload.get("incomplete_details") or {}).get("reason") or payload.get("status")
        raise Caida(f"respuesta {razon}")
    return payload


def _leer(payload: dict) -> Respuesta:
    salida = Respuesta(items=list(payload.get("output") or []))
    for item in salida.items:
        if item.get("type") == "message":
            salida.texto += "".join(c.get("text") or "" for c in item.get("content") or [] if c.get("type") == "output_text")
        elif item.get("type") == "function_call":
            try:
                args = json.loads(item.get("arguments") or "{}")
            except json.JSONDecodeError:
                args = {}
            salida.llamadas.append({"nombre": item.get("name") or "", "args": args if isinstance(args, dict) else {},
                                    "id": item.get("call_id") or ""})
    return salida


def vuelta(instrucciones: str, entrada: list[dict], herramientas: list[dict] | None = None, *, uso: str = "cerebro",
           plazo: float = PLAZO_S, max_salida: int = MAX_SALIDA) -> Respuesta:
    """Una vuelta con herramientas: texto, llamadas pedidas e ítems para la vuelta siguiente."""
    return _leer(_enviar(_pedido(instrucciones, entrada, uso, herramientas, None, max_salida), _plazo(plazo)))


def texto(instrucciones: str, entrada: list[dict], *, uso: str = "cerebro", plazo: float = PLAZO_S,
          max_salida: int = MAX_SALIDA) -> str:
    return vuelta(instrucciones, entrada, uso=uso, plazo=plazo, max_salida=max_salida).texto


def objeto(instrucciones: str, entrada: list[dict], nombre: str, esquema: dict, *, uso: str = "revisar",
           plazo: float = PLAZO_S, max_salida: int = MAX_SALIDA) -> dict:
    """JSON con esquema estricto. Un objeto que no cumple el esquema sale como Caida."""
    formato = {"type": "json_schema", "name": nombre, "strict": True, "schema": esquema}
    crudo = _leer(_enviar(_pedido(instrucciones, entrada, uso, None, formato, max_salida), _plazo(plazo))).texto
    try:
        valor = json.loads(crudo)
    except json.JSONDecodeError as exc:
        raise Caida("la respuesta no es JSON") from exc
    if not isinstance(valor, dict) or any(clave not in valor for clave in esquema.get("required", [])):
        raise Caida("la respuesta no cumple el esquema")
    return valor


def pedir_formato_viejo(body: dict) -> dict:
    """Para foto.transcribir (tarea 20), que arma el pedido con la forma anterior ({"contents": …}): lo manda
    proveedor_openai.completar con el modelo de «revisar». Un fallo sube como ErrorProveedor: adjuntos lo toma como
    una foto que no se pudo leer."""
    return PO.completar(body, _elegir("revisar")[0], 0, _plazo(PLAZO_S))

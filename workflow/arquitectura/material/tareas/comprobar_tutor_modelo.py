#!/usr/bin/env python3
"""Tarea 02 de la versión nueva (tutor): una sola puerta a la IA, sin red (el envío se reemplaza por un doble).

Comprueba texto, JSON con esquema y herramientas; que la segunda vuelta lleva el razonamiento y el resultado de la
primera; que gpt-6 razona sin temperatura; y que cada fallo sale con su nombre, sin otro intento por plazo.
"""
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("PLUMA_SIN_RED", "1")
MATERIAL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(MATERIAL))

import error_proveedor  # noqa: E402
import medir_flujo  # noqa: E402
import proveedor_openai as PO  # noqa: E402
from tutor import modelo  # noqa: E402

RAZONA = {"type": "reasoning", "id": "rs_1", "summary": [], "encrypted_content": "cifrado"}


def mensaje(texto):
    return {"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": texto}]}


def llamada(nombre, args, call_id="call_1"):
    return {"type": "function_call", "name": nombre, "arguments": json.dumps(args), "call_id": call_id}


class _Cuerpo:
    def __init__(self, payload):
        self.payload, self.reintento = payload, False

    def read(self):
        return json.dumps(self.payload).encode()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass


class Envio:
    """Doble de proveedor_openai._post: guarda cada pedido y devuelve las salidas en orden (o lanza un fallo)."""

    def __init__(self, *salidas):
        self.salidas, self.pedidos = list(salidas), []

    def __call__(self, url, pedido, reintentos, plazo=None):
        self.pedidos.append({"pedido": json.loads(json.dumps(pedido)), "reintentos": reintentos, "plazo": plazo})
        salida = self.salidas.pop(0)
        if isinstance(salida, Exception):
            raise salida
        return _Cuerpo({"status": "completed", "output": salida, "usage": {"input_tokens": 10, "output_tokens": 5}})


def con(envio):
    PO._post = envio
    return envio


def prueba_texto() -> None:
    envio = con(Envio([RAZONA, mensaje("hola")]))
    assert modelo.texto("Eres breve.", [modelo.usuario("hola")]) == "hola"
    pedido = envio.pedidos[0]["pedido"]
    assert pedido["store"] is False and pedido["instructions"] == "Eres breve."
    assert pedido["input"] == [{"role": "user", "content": "hola"}]


def prueba_esquema_cumple_o_caida() -> None:
    esquema = {"type": "object", "properties": {"ok": {"type": "boolean"}}, "required": ["ok"], "additionalProperties": False}
    envio = con(Envio([mensaje('{"ok": true}')], [mensaje("no es json")], [mensaje('{"otro": 1}')]))
    assert modelo.objeto("x", [modelo.usuario("y")], "salida", esquema) == {"ok": True}
    formato = envio.pedidos[0]["pedido"]["text"]["format"]
    assert formato["type"] == "json_schema" and formato["strict"] is True and formato["schema"] == esquema
    for _ in range(2):
        try:
            modelo.objeto("x", [modelo.usuario("y")], "salida", esquema)
        except modelo.Caida:
            continue
        raise AssertionError("un objeto que no cumple el esquema es Caida")


def prueba_dos_vueltas_con_herramienta() -> None:
    herramienta = {"type": "function", "name": "buscar_manual", "description": "Busca.",
                   "parameters": {"type": "object", "properties": {"duda": {"type": "string"}}, "required": ["duda"],
                                  "additionalProperties": False}, "strict": True}
    envio = con(Envio([RAZONA, llamada("buscar_manual", {"duda": "qué es un hiato"})], [mensaje("Un hiato es…")]))
    entrada = [modelo.usuario("qué es un hiato")]
    primera = modelo.vuelta("x", entrada, [herramienta])
    assert primera.llamadas == [{"nombre": "buscar_manual", "args": {"duda": "qué es un hiato"}, "id": "call_1"}]
    assert primera.items == [RAZONA, llamada("buscar_manual", {"duda": "qué es un hiato"})], "todos los ítems, en orden"
    entrada += primera.items + [modelo.resultado("call_1", {"pagina": 13})]
    segunda = modelo.vuelta("x", entrada, [herramienta])
    assert segunda.texto == "Un hiato es…" and not segunda.llamadas
    enviada = envio.pedidos[1]["pedido"]["input"]
    assert RAZONA in enviada, "la segunda vuelta lleva el razonamiento de la primera"
    assert enviada[-1] == {"type": "function_call_output", "call_id": "call_1", "output": '{"pagina": 13}'}
    assert envio.pedidos[1]["pedido"]["tools"] == [herramienta]


def prueba_gpt6_razona_sin_temperatura() -> None:
    assert PO._razona("gpt-6-luna") and PO._razona("gpt-6.1-terra")
    envio = con(Envio([mensaje("a")], [mensaje("b")]))
    modelo.texto("x", [modelo.usuario("y")])
    pedido = envio.pedidos[0]["pedido"]
    assert pedido["model"] == "gpt-6-luna" and pedido["reasoning"]["effort"] == "medium"
    assert "temperature" not in pedido
    modelo.texto("x", [modelo.usuario("y")], uso="revisar")
    assert envio.pedidos[1]["pedido"]["reasoning"]["effort"] == "medium"   # 29/12: medido, acierta igual y es más rápido


def prueba_variables_de_modelo() -> None:
    os.environ["TUTOR_MODELO_MIRADA"] = "gpt-6.1-terra"
    try:
        envio = con(Envio([mensaje("a")]))
        modelo.texto("x", [modelo.usuario("y")], uso="mirada")
        pedido = envio.pedidos[0]["pedido"]
        assert pedido["model"] == "gpt-6.1-terra" and pedido["reasoning"]["effort"] == "low"
    finally:
        del os.environ["TUTOR_MODELO_MIRADA"]


def prueba_errores_con_nombre() -> None:
    casos = [("plazo", modelo.SinTiempo), ("limite", modelo.Limite), ("saldo", modelo.Limite), ("red", modelo.Caida),
             ("sobrecarga", modelo.Caida), ("otro", modelo.Caida)]
    for tipo, clase in casos:
        envio = con(Envio(error_proveedor.ErrorProveedor("x", tipo)))
        try:
            modelo.texto("x", [modelo.usuario("y")], plazo=7)
        except clase:
            pass
        else:
            raise AssertionError(f"{tipo} debe salir como {clase.__name__}")
        assert len(envio.pedidos) == 1 and envio.pedidos[0]["plazo"] == 7
    assert envio.pedidos[0]["reintentos"] == 0, "sin esperas largas: el plazo manda"


def prueba_cuerpo_cortado_es_caida() -> None:
    import http.client

    class Cortado(_Cuerpo):
        def read(self):
            raise http.client.IncompleteRead(b"{")

    PO._post = lambda *a, **k: Cortado({})
    try:
        modelo.texto("x", [modelo.usuario("y")])
    except modelo.Caida:
        return
    raise AssertionError("un cuerpo cortado es Caida")


def prueba_costo_se_cuenta() -> None:
    antes = len(PO.USO)
    con(Envio([mensaje("a")]))
    modelo.texto("x", [modelo.usuario("y")])
    assert len(PO.USO) == antes + 1 and PO.USO[-1]["modelo"] == "gpt-6-luna"
    assert medir_flujo.gasto() > 0, "gpt-6-luna tiene precio"
    assert medir_flujo.PRECIO["gpt-6-luna"] == (0.10, 0.01, 0.50)
    assert medir_flujo.PRECIO["gpt-6.1-terra"] == (1.0, 0.05, 5.0)


if __name__ == "__main__":
    pruebas = [v for k, v in sorted(globals().items()) if k.startswith("prueba_")]
    for prueba in pruebas:
        prueba()
        print("ok", prueba.__name__)
    print(f"{len(pruebas)} pruebas de la tarea 02")

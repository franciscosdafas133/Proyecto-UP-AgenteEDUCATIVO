#!/usr/bin/env python3
"""El adaptador de OpenAI traduce el pedido del chat. Sin red y sin clave real."""

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import error_proveedor
import proveedor_openai as po


CUERPO = {
    "systemInstruction": {"parts": [{"text": "Responde en JSON."}]},
    "contents": [{
        "role": "user",
        "parts": [
            {"text": "hola"},
            {"inlineData": {"mimeType": "image/jpeg", "data": "QUJD"}},
        ],
    }],
    "tools": [{
        "functionDeclarations": [{
            "name": "hacer_quiz",
            "parameters": {"type": "OBJECT", "properties": {"tema": {"type": "STRING"}}},
        }],
    }],
    "generationConfig": {"temperature": 0, "maxOutputTokens": 32, "responseMimeType": "application/json"},
}


def prueba_pedido() -> None:
    pedido = po.armar_pedido(CUERPO, "gpt-4o-mini", stream=False)
    assert pedido["model"] == "gpt-4o-mini"
    assert pedido["response_format"] == {"type": "json_object"}
    assert pedido["max_tokens"] == 32
    usuario = pedido["messages"][-1]["content"]
    assert usuario[0] == {"type": "text", "text": "hola"}
    assert usuario[1]["image_url"]["url"] == "data:image/jpeg;base64,QUJD"
    esquema = pedido["tools"][0]["function"]["parameters"]
    assert esquema["type"] == "object"
    assert esquema["properties"]["tema"]["type"] == "string"
    assert "OBJECT" not in json.dumps(pedido)


def prueba_respuesta() -> None:
    payload = {
        "choices": [{
            "finish_reason": "tool_calls",
            "message": {
                "content": None,
                "tool_calls": [{
                    "function": {"name": "hacer_quiz", "arguments": '{"tema": "tildes"}'},
                }],
            },
        }],
    }
    candidatos = po.a_candidates(payload)["candidates"][0]
    assert candidatos["finishReason"] == "STOP"
    assert candidatos["content"]["parts"][0]["functionCall"] == {"name": "hacer_quiz", "args": {"tema": "tildes"}}
    largo = po.a_candidates({"choices": [{"finish_reason": "length", "message": {"content": "x"}}]})
    assert largo["candidates"][0]["finishReason"] == "MAX_TOKENS"


def prueba_stream() -> None:
    llamadas: dict = {}
    eventos = po._eventos({
        "choices": [{"delta": {"tool_calls": [{"index": 0, "function": {"name": "hacer_quiz", "arguments": '{"tema":'}}]}}],
    }, llamadas)
    assert eventos == []
    po._eventos({
        "choices": [{"delta": {"tool_calls": [{"index": 0, "function": {"arguments": ' "tildes"}'}}]}, "finish_reason": None}],
    }, llamadas)
    assert json.loads(llamadas[0]["arguments"])["tema"] == "tildes"


def prueba_clave(tmp: Path) -> None:
    previa = os.environ.pop("OPENAI_API_KEY", None)
    rutas = po.rutas_clave
    try:
        po.rutas_clave = lambda: []
        try:
            po.cargar_clave()
            raise AssertionError("sin clave tiene que fallar")
        except error_proveedor.ErrorProveedor as exc:
            assert "sk-" not in str(exc)
        archivo = tmp / ".env.local"
        archivo.write_text("SUPABASE_URL=https://ejemplo.supabase.co\nOPENAI_API_KEY=sk-archivo-prueba\n", encoding="utf-8")
        po.rutas_clave = lambda: [archivo]
        assert po.cargar_clave() == "sk-archivo-prueba"
        assert "supabase" not in po.cargar_clave()
        os.environ["OPENAI_API_KEY"] = "sk-entorno-prueba"
        assert po.cargar_clave() == "sk-entorno-prueba"
        assert po._limpiar("fallo sk-proj-ABCDEFGHIJKLMNOP") == "fallo [clave]"
        assert any(str(ruta).endswith(str(Path("chat-ia") / ".env.local")) for ruta in rutas())
    finally:
        po.rutas_clave = rutas
        if previa is None:
            os.environ.pop("OPENAI_API_KEY", None)
        else:
            os.environ["OPENAI_API_KEY"] = previa


def main() -> None:
    prueba_pedido()
    prueba_respuesta()
    prueba_stream()
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        prueba_clave(Path(tmp))
    print("proveedor: pedido, imagen, herramientas y clave local sin red")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Clasifica turnos sin etiqueta y borra el texto cuando el semestre ya cerró.

Habla con Supabase por HTTPS. Necesita SUPABASE_URL y SUPABASE_SECRET_KEY
(la clave secreta del proyecto, no la publicable) y la cuenta de Vertex.
"""

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from datetime import date

from credencial_gcp import access_token

LLM_URL = (
    "https://aiplatform.googleapis.com/v1/projects/agente-ai-tutor/locations/global/"
    "publishers/google/models/gemini-3.5-flash:generateContent"
)


def cabeceras() -> dict:
    clave = os.environ.get("SUPABASE_SECRET_KEY", "").strip()
    if not clave or not os.environ.get("SUPABASE_URL", "").strip():
        raise SystemExit("Faltan SUPABASE_URL y SUPABASE_SECRET_KEY")
    return {
        "apikey": clave,
        "Authorization": f"Bearer {clave}",
        "Content-Type": "application/json",
    }


def rest(method: str, camino: str, cuerpo=None) -> list | dict | None:
    url = os.environ["SUPABASE_URL"].rstrip("/") + "/rest/v1/" + camino
    data = None if cuerpo is None else json.dumps(cuerpo).encode()
    headers = cabeceras()
    if method in ("POST", "PATCH"):
        headers["Prefer"] = "return=representation"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=40) as resp:
        raw = resp.read().decode()
    return json.loads(raw) if raw else None


def clasificar(texto: str, respuesta: str, temas: list[str]) -> dict:
    sistema = (
        "Clasificas un turno de un tutor de lenguaje. "
        "Responde solo JSON con tema (uno de la lista, o vacío), modo (saber o hacer), "
        "tipo_error (frase corta del error, o vacío si no hay), resuelto (true si el alumno "
        "llegó solo, false si Pluma dio la respuesta, null si no aplica) y fuera_material (true o false). "
        "El tipo de error puede ser nuevo; no lo fuerces a una lista cerrada."
    )
    usuario = "Temas:\n- " + "\n- ".join(temas) + "\n\nEstudiante:\n" + texto + "\n\nPluma:\n" + (respuesta or "")
    body = {
        "systemInstruction": {"parts": [{"text": sistema}]},
        "contents": [{"role": "user", "parts": [{"text": usuario}]}],
        "generationConfig": {
            "temperature": 0,
            "maxOutputTokens": 1024,
            "responseMimeType": "application/json",
        },
    }
    req = urllib.request.Request(
        LLM_URL,
        data=json.dumps(body).encode(),
        headers={
            "Authorization": f"Bearer {access_token()}",
            "Content-Type": "application/json",
            "x-goog-user-project": "agente-ai-tutor",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        payload = json.loads(resp.read().decode())
    raw = payload["candidates"][0]["content"]["parts"][0]["text"]
    return json.loads(raw)


def borrar_textos_si_cerro(hoy: date, cursos, llamar) -> int:
    """Anula los textos en la misma transacción que escribe el registro.

    Si el semestre sigue abierto, no llama a la base. Si la llamada falla o no
    devuelve un entero, la excepción sale: no se informa un borrado de cero filas.
    """
    if not cursos or hoy.isoformat() <= str(cursos[0].get("fin_semestre") or ""):
        return 0
    resultado = llamar("POST", "rpc/borrar_textos_semestre", {})
    if isinstance(resultado, list):
        resultado = resultado[0] if resultado else None
    if not isinstance(resultado, int) or resultado < 0:
        raise RuntimeError("borrado sin registro")
    return resultado


def main() -> None:
    cursos = rest("GET", "cursos?select=fin_semestre&limit=1")
    borrar_textos_si_cerro(date.today(), cursos or [], rest)
    temas_filas = rest("GET", "temas?select=id,unidad,tema") or []
    temas = {f"{fila['unidad']} · {fila['tema']}": fila["id"] for fila in temas_filas}
    turnos = rest(
        "GET",
        "turnos?select=id,texto_anonimizado,sesion_id,creado,rol,etiquetas(turno_id)"
        "&rol=eq.user&texto_anonimizado=not.is.null&order=creado.asc&limit=40",
    ) or []
    respuestas = rest(
        "GET",
        "turnos?select=sesion_id,texto_anonimizado,creado&rol=eq.assistant&order=creado.asc&limit=200",
    ) or []
    for turno in turnos:
        if turno.get("etiquetas"):
            continue
        respuesta = ""
        for fila in respuestas:
            if fila["sesion_id"] == turno["sesion_id"] and fila["creado"] > turno["creado"]:
                respuesta = fila["texto_anonimizado"] or ""
                break
        try:
            dato = clasificar(turno["texto_anonimizado"], respuesta, list(temas))
        except (urllib.error.URLError, json.JSONDecodeError, KeyError, TimeoutError):
            continue
        modo = dato.get("modo") if dato.get("modo") in ("saber", "hacer") else None
        rest(
            "POST",
            "etiquetas",
            {
                "turno_id": turno["id"],
                "tema_id": temas.get(str(dato.get("tema") or "")),
                "modo": modo,
                "tipo_error": dato.get("tipo_error") or None,
                "resuelto": dato.get("resuelto"),
                "fuera_material": bool(dato.get("fuera_material")),
            },
        )


if __name__ == "__main__":
    main()

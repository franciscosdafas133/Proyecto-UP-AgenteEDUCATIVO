#!/usr/bin/env python3
"""T19: mide el largo real de cada salida del modelo y propone su tope (max_output_tokens). Sin red.

No llama al modelo. Lee lo que ya está guardado en el repositorio:
  - chat: respuestas del tutor en extraido/eval (claves texto, pluma, respuesta, respuesta_vieja/nueva);
  - banco socrático: los bancos aprobados de practicas/<curso>/*.json (casos + cierre = lo que genera
    socratico.generar_banco en una llamada);
  - correctores con esquema (revisión, foto, quiz, clasificación, fichas): el JSON más largo que permite
    su esquema en esquemas.py (largos máximos y cantidad máxima de elementos);
  - transcripción de foto: el límite de 10 000 unidades que foto.transcribir deja pasar.

Tokens ≈ caracteres / 3 (el español da ~3,5; con 3 queda del lado seguro).
Propuesta = redondeo a 256 de (p99 × 1,5) para datos reales, o del máximo del esquema. Si el pedido razona
(thinkingLevel «low»: chat y revisión), se suma una reserva de 2048: en GPT-5 y Gemini 3 el razonamiento
cuenta dentro del tope, y con Gemini 2048 no alcanzó en un párrafo largo (E3, responder_pluma.config_chat).
Sin thinkingLevel, proveedor_openai pide effort «none» y no hace falta reserva.
El tope final nunca sube: es el menor entre el actual y la propuesta.

Resultado del 2026-12-20 (PLUMA_SIN_RED=1 python3 tareas/medir_topes.py):

| uso      | datos                                      | n   | tokens     | propuesta | antes | ahora  |
|----------|--------------------------------------------|-----|------------|-----------|-------|--------|
| chat     | respuestas del tutor en extraido/eval      | 178 | p99 652    | 3072      | 8192  | 8192 * |
| banco    | bancos socráticos aprobados (casos+cierre) | 22  | p99 7594   | 11520     | 32768 | 11520  |
| foto     | límite de la transcripción (10 000)        | máx | máx 3511   | 3584      | 8192  | 3584   |
| revision | máx. esquema DETECTAR (30 errores)         | máx | máx 11185  | 13312     | 8192  | 8192   |
| corto    | máx. esquema ANALOGIA / clasificar         | máx | máx 223    | 256       | 512   | 256    |
| ficha    | máx. esquema comprension                   | máx | máx 40     | 256       | 256   | 256    |
| entender | máx. esquema ficha del flujo nuevo         | máx | máx 596    | 768       | 500   | 500    |

* chat: la cuenta da 3072, pero se deja 8192. El incidente E3 (respuesta cortada por el razonamiento) tiene
  su prueba en comprobar_flujo.py (tope ≥ 8192) y no hay datos de cuántos tokens razona OpenAI en un turno.
  Bajarlo pide medir antes uso.razonamiento en producción (stderr «flujo: fin del modelo …»).
revision y entender quedan igual: su esquema admite salidas más largas que el tope actual (entender supera
500 en el peor caso; si se corta, entender usa la ficha mínima).
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import esquemas  # noqa: E402

CHARS_POR_TOKEN = 3.0
RESERVA_RAZONAMIENTO = 2048
# Solo estos usos piden razonamiento (thinkingLevel «low»). Los demás van sin él: proveedor_openai manda
# effort «none» cuando el pedido no trae thinkingLevel, y no hace falta reserva.
RAZONAN = {"chat", "revision"}
# Usos que no bajan aunque la cuenta lo permita, y por qué.
SE_QUEDAN = {"chat": "E3: la prueba de comprobar_flujo.py exige ≥ 8192 y no hay datos del razonamiento de OpenAI"}
CLAVES_TUTOR = {"texto", "pluma", "respuesta", "respuesta_vieja", "respuesta_nueva"}
# Valores antes de T19 (los de config.TOPES hoy viven en config.py).
ANTES = {"chat": 8192, "banco": 32768, "foto": 8192, "revision": 8192, "corto": 512, "ficha": 256, "entender": 500}


def tokens(caracteres: float) -> int:
    return math.ceil(caracteres / CHARS_POR_TOKEN)


def redondear(valor: float, paso: int = 256) -> int:
    return int(math.ceil(valor / paso) * paso)


def p99(valores: list[int]) -> int:
    orden = sorted(valores)
    return orden[min(len(orden) - 1, math.ceil(0.99 * len(orden)) - 1)]


def _textos(valor, salida: set[str]) -> None:
    if isinstance(valor, dict):
        for clave, dato in valor.items():
            if clave in CLAVES_TUTOR and isinstance(dato, str) and len(dato) > 20:
                salida.add(dato)
            else:
                _textos(dato, salida)
    elif isinstance(valor, list):
        for dato in valor:
            _textos(dato, salida)


def respuestas_tutor() -> list[str]:
    textos: set[str] = set()
    for ruta in sorted((ROOT / "extraido" / "eval").rglob("*.json*")):
        if ruta.name.startswith("cache-"):
            continue
        crudo = ruta.read_text(encoding="utf-8")
        try:
            datos = [json.loads(crudo)]
        except json.JSONDecodeError:
            datos = [json.loads(linea) for linea in crudo.splitlines() if linea.strip()]
        _textos(datos, textos)
    return sorted(textos)


def bancos_socraticos() -> list[str]:
    salidas = []
    for ruta in sorted((ROOT / "practicas").glob("*/*.json")):
        dato = json.loads(ruta.read_text(encoding="utf-8"))
        if isinstance(dato, dict) and "casos" in dato:
            salidas.append(json.dumps({"casos": dato["casos"], "cierre": dato.get("cierre")}, ensure_ascii=False))
    return salidas


def maximo_json(esquema: dict) -> int:
    """Caracteres del JSON más largo que admite el esquema (enum: el valor más largo)."""
    if "anyOf" in esquema:
        return max(maximo_json(opcion) for opcion in esquema["anyOf"])
    if "enum" in esquema:
        return max(len(json.dumps(v, ensure_ascii=False)) for v in esquema["enum"])
    tipos = esquema.get("type")
    tipos = tipos if isinstance(tipos, list) else [tipos]
    largo = 0
    for tipo in tipos:
        if tipo == "object":
            props = esquema.get("properties", {})
            largo = max(largo, 2 + sum(len(json.dumps(k)) + 2 + maximo_json(v) for k, v in props.items()))
        elif tipo == "array":
            largo = max(largo, 2 + esquema.get("maxItems", 1) * (maximo_json(esquema.get("items", {})) + 2))
        elif tipo == "string":
            # Comillas más algo de escape (comillas internas, saltos de línea).
            largo = max(largo, 2 + math.ceil(esquema.get("maxLength", 200) * 1.05))
        elif tipo in ("integer", "number"):
            largo = max(largo, 6)
        elif tipo == "boolean":
            largo = max(largo, 5)
        elif tipo == "null":
            largo = max(largo, 4)
    return largo


def medir() -> list[dict]:
    import entender
    import comprension
    import ejercicios as e
    import revision_manual

    filas = []

    def anotar(uso: str, fuente: str, n, medida: str, propuesta: int) -> None:
        ahora = ANTES[uso] if uso in SE_QUEDAN else min(ANTES[uso], propuesta)
        filas.append({"uso": uso, "fuente": fuente, "n": n, "medida": medida, "propuesta": propuesta,
                      "antes": ANTES[uso], "ahora": ahora})

    def reserva(uso: str) -> int:
        return RESERVA_RAZONAMIENTO if uso in RAZONAN else 0

    def por_datos(uso: str, fuente: str, textos: list[str]) -> None:
        largos = [tokens(len(t)) for t in textos]
        alto = p99(largos)
        anotar(uso, fuente, len(textos), f"p99 {alto}", redondear(alto * 1.5) + reserva(uso))

    def por_maximo(uso: str, fuente: str, caracteres: int) -> None:
        alto = tokens(caracteres)
        anotar(uso, fuente, "máx", f"máx {alto}", redondear(alto) + reserva(uso))

    por_datos("chat", "respuestas del tutor en extraido/eval", respuestas_tutor())
    por_datos("banco", "bancos socráticos aprobados", bancos_socraticos())
    # 10 000 unidades de texto, con algo de escape (saltos de línea \\n) y el envoltorio JSON.
    por_maximo("foto", "límite de la transcripción (10 000)", math.ceil(10_000 * 1.05) + len('{"legible": false, "texto": ""}'))
    criterios = [c["id"] for c in revision_manual.CRITERIOS if c["id"] != "tilde"]
    revision = {
        "DETECTAR": esquemas.DETECTAR, "foto_revision": esquemas.foto_revision(criterios),
        "foto_temas": esquemas.foto_temas(e.TEMAS), "REDACCION": esquemas.REDACCION,
        "abiertas(10)": esquemas.abiertas(10),
    }
    nombre, peor = max(((n, maximo_json(s)) for n, s in revision.items()), key=lambda par: par[1])
    por_maximo("revision", f"máx. esquema {nombre}", peor)
    por_maximo("corto", "máx. esquema ANALOGIA", max(maximo_json(esquemas.ANALOGIA),
                                                     maximo_json(esquemas.clasificar(3, ["e" * 40] * 3))))
    por_maximo("ficha", "máx. esquema comprension", maximo_json(comprension.ESQUEMA))
    por_maximo("entender", "máx. esquema ficha del flujo nuevo", maximo_json(entender.ESQUEMA))
    return filas


def main() -> None:
    print("| uso | datos | n | p99/máx tok | propuesta | antes | ahora |")
    print("|---|---|---|---|---|---|---|")
    for f in medir():
        print(f"| {f['uso']} | {f['fuente']} | {f['n']} | {f['medida']} | {f['propuesta']} | {f['antes']} | {f['ahora']} |")


if __name__ == "__main__":
    main()

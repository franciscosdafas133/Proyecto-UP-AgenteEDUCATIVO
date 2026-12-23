"""Registro de eventos de seguridad: una línea JSON por evento en stderr, sin texto del estudiante ni del modelo.

Es el único formato: {"seguridad": <evento>, "ts": <segundos>, ...datos}. Los eventos de hoy:
  - "bloqueo_salida" (filtro_salida.registrar_bloqueo): tipo = canario | nombre_interno | instrucciones | detector,
    más camino, política o categoría según el caso.
  - "nombre_quitado" (responder_pluma.cerrar, T85): un identificador interno que el modelo escribió y se quitó del
    texto; nombre y política.
  - "salida_invalida" (esquemas): un corrector devolvió algo que no cumple su esquema; corrector, motivo, largo.
De los datos solo pasan números, booleanos, None y textos cortos (hasta LARGO_MAXIMO caracteres); las claves que
suelen llevar texto libre (CLAVES_PROHIBIDAS) se descartan siempre. El chat de Node guarda el bloqueo que llega en
el evento final del stream (T15); estas líneas quedan para el registro del servidor.
"""

import json
import sys
import time

LARGO_MAXIMO = 80
CLAVES_PROHIBIDAS = frozenset({
    "texto", "mensaje", "mensajes", "messages", "contenido", "consulta", "crudo", "respuesta", "prompt", "entrada",
})


def _dato_seguro(valor):
    if valor is None or isinstance(valor, (bool, int, float)):
        return True, valor
    if isinstance(valor, str):
        return True, valor[:LARGO_MAXIMO]
    return False, None


def registrar(evento: str, **datos) -> None:
    linea = {"seguridad": evento, "ts": round(time.time(), 3)}
    for clave, valor in datos.items():
        if clave in CLAVES_PROHIBIDAS or clave in linea:
            continue
        ok, limpio = _dato_seguro(valor)
        if ok:
            linea[clave] = limpio
    try:
        sys.stderr.write(json.dumps(linea, ensure_ascii=False) + "\n")
    except (OSError, ValueError):  # el registro nunca tumba la respuesta
        pass

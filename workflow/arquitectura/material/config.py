"""Configuración del índice y del camino del chat.

El camino lo fija D1. El umbral lo fija D3. Los valores de abajo se actualizan
cuando esas reglas quedan aplicadas en decisiones.md.

Rama arquitectura-nueva: el proveedor (gemini | openai) y el flujo (nuevo | main) se eligen aquí.
El resto del código no sabe qué proveedor hay detrás (ver proveedor.py).
"""

import os
import re
import sys

# ---------- Modelos (T18) ----------
# Qué variable de entorno fija cada modelo (valor por defecto con PLUMA_PROVEEDOR=openai):
#   PLUMA_MODELO_LLM    → respuesta del tutor (stream), revisión de textos y tildes, foto (transcripción y
#                         revisión), corrección del quiz práctico y banco socrático en vivo. Hoy: gpt-5.6-luna.
#   PLUMA_MODELO_FICHA  → modelo liviano: ficha del pedido (comprension, entender) y clasificación/analogía de
#                         la práctica socrática (socratico.generar_corto). Hoy: gpt-5.6-luna.
#   PLUMA_MODELO_EMBED  → embeddings de la consulta; debe ser el mismo con que se construyó el índice
#                         (flujo.py lo compara con extraido/embeddings-meta.json). Hoy: text-embedding-3-large.
# Fuera del chat (scripts de medición): medir_flujo.py usa gpt-5.5 como juez; etiquetar.py, gemini-3.5-flash.
# En producción LLM y FICHA deben ser instantáneas con fecha (p. ej. «<modelo>-AAAA-MM-DD»), no alias que
# OpenAI mueve sin aviso. Si no llevan fecha, al arrancar sale un aviso en stderr (una vez por proceso).
# Los embeddings de OpenAI no tienen instantáneas con fecha: el índice ya fija el modelo.

# gemini | openai. Cambia los valores por defecto de los modelos; cada uno se puede fijar por separado.
PROVEEDOR = os.environ.get("PLUMA_PROVEEDOR", "openai").strip().lower()
_OPENAI = PROVEEDOR == "openai"

PROYECTO = os.environ.get("PLUMA_GCP_PROJECT", "agente-ai-tutor")
MODELO_EMBED = os.environ.get("PLUMA_MODELO_EMBED", "text-embedding-3-large" if _OPENAI else "gemini-embedding-001")
DIMENSIONES = int(os.environ.get("PLUMA_DIMENSIONES", "3072" if _OPENAI else "768"))
MODELO_LLM = os.environ.get("PLUMA_MODELO_LLM", "gpt-5.6-luna" if _OPENAI else "gemini-3.5-flash")
# Paso 1: la ficha es corta y va antes de responder.
MODELO_FICHA = os.environ.get("PLUMA_MODELO_FICHA", "gpt-5.6-luna" if _OPENAI else "gemini-3.5-flash-lite")
UMBRAL_SINONIMIA = float(os.environ.get("PLUMA_UMBRAL_SINONIMIA", "0.95"))
INDICE_VERSION = os.environ.get("PLUMA_INDICE_VERSION", "2027-0-openai")
# dpr | grafo. La fase 2 lo deja en dpr si D1 elige la opción (c).
CAMINO = os.environ.get("PLUMA_CAMINO", "dpr")
# Prefijo Instruct/Query de HippoRAG: sirve a Gemini; OpenAI no tiene instrucción aparte
# (HippoRAG lo quita en embedding_model/OpenAI.py).
PREFIJO_EMBED = os.environ.get("PLUMA_PREFIJO", "0" if _OPENAI else "1") != "0"
# Flujo de main: bajo este coseno el chat trata la consulta como sin soporte (D4.4).
# Calibrado 2026-12-02 para Gemini: fuera ≤0,635 · con soporte ≥0,703 → 0,67.
UMBRAL_SOPORTE = float(os.environ.get("PLUMA_UMBRAL_SOPORTE", "0.67"))
# Razonamiento de la respuesta al alumno: none | minimal | low | high. Vacío = lo que decida el modelo.
# Medido 2026-12-03 con Gemini: sin fijar, 299 tokens de razonamiento y ~1 s más por respuesta.
PENSAMIENTO = os.environ.get("PLUMA_PENSAMIENTO", "low").strip()

# ---------- Flujo nuevo (documentacion/arquitectura-nueva/arquitectura.md) ----------
# nuevo | main | agente (experimento: la IA decide, el código vigila; documentacion/ia-decide)
FLUJO = os.environ.get("PLUMA_FLUJO", "nuevo").strip().lower()
# Razonamiento del agente (flujo agente): entiende la conversación y decide; se mide en T8 de ia-decide.
# Fase 2 (28/12, Francisco): sube de «low» a «medium», de a poco y con el mismo modelo, para que lea mejor al alumno.
PENSAMIENTO_AGENTE = os.environ.get("PLUMA_PENSAMIENTO_AGENTE", "medium").strip()
# Páginas que la búsqueda le entrega a PLUMA; PLUMA lee y elige.
K_PASAJES = int(os.environ.get("PLUMA_K_PASAJES", "8"))
# Plazo de la llamada 1 (entender). Si se pasa, sigue con la ficha mínima.
# ENTENDER razona (T68): sin su ficha se pierde el turno entero. Medido 22/12: 2,1–2,8 s solo; dentro del flujo
# a veces pasaba de 4 s y caía la ficha mínima (S3 y S8 de medir_razonar.py). Antes 4.
PLAZO_FICHA_S = float(os.environ.get("PLUMA_PLAZO_FICHA", "8"))
# T88: juez aparte de la respuesta del alumno (solo en los turnos en que responde un ejercicio). Razona (ENTENDER
# corre sin razonamiento y juzgaba mal: E2, E7, E11 del 23/12). Si falla o se pasa del plazo, queda el juicio de ENTENDER.
JUEZ = os.environ.get("PLUMA_JUEZ", "1").strip() != "0"
PENSAMIENTO_JUEZ = os.environ.get("PLUMA_PENSAMIENTO_JUEZ", "low").strip()
PLAZO_JUEZ_S = float(os.environ.get("PLUMA_PLAZO_JUEZ", "12"))
# T9 (documentacion/ia-decide/tareas.md): la guardia de T5 también revisa la pista de un texto del alumno antes de
# enviarla. 0 la apaga sin tocar código.
GUARDIA_REVISION = os.environ.get("PLUMA_GUARDIA_REVISION", "1").strip() != "0"
# T40 (fase 4): la guardia de la pista de un texto mira solo si revela; 1 vuelve a mirar también el método (T30).
METODO_TEXTO = os.environ.get("PLUMA_METODO_TEXTO", "0").strip() == "1"
# Errores que el revisor encontró pero cuya regla el manual no trae (b/v, h, verbos irregulares). «rae» (Francisco,
# 28/12/2026): se marcan y se explican sin atribuirle una regla al manual. «ocultar»: la decisión del 26/12 (T11): no se
# marcan y se le dice que hubo puntos que el manual no explica.
SIN_REGLA = os.environ.get("PLUMA_SIN_REGLA", "rae").strip().lower()
# Pasadas del detector sobre un texto del alumno (en paralelo; se unen). Ronda 3 en vivo: una sola pasada a veces no
# veía un error que sí estaba («aun», «exámenes»). Lo inventado lo siguen filtrando verificar y el respaldo del manual.
DETECCIONES_TEXTO = max(1, int(os.environ.get("PLUMA_DETECCIONES_TEXTO", "2")))
# Piso de parecido: lo calibra calibrar_piso.py y viaja en extraido/embeddings-meta.json (clave «piso»).
# Esta variable solo lo reemplaza a mano.
PISO = os.environ.get("PLUMA_PISO", "").strip()

# ---------- Topes de salida (T19) ----------
# max_output_tokens por uso. Medidos sin red con tareas/medir_topes.py (allí la tabla y el método).
# Cada uno se cambia con PLUMA_TOPE_<USO> (p. ej. PLUMA_TOPE_BANCO=16384).
_TOPES_BASE = {
    "chat": 8192,      # respuesta del tutor: incluye el razonamiento (E3); no baja sin medirlo en OpenAI
    "revision": 8192,  # correctores con esquema (DETECTAR, foto, quiz): el esquema admite más
    "banco": 11520,    # banco socrático generado en vivo (p99 7594 × 1,5); antes 32768
    "foto": 3584,      # transcripción: hasta 10 000 unidades de texto; antes 8192
    "corto": 256,      # clasificar / analogía de la práctica socrática; antes 512
    "ficha": 256,      # ficha de main (comprension)
    "juez": 1500,      # T88: veredicto corto, pero el razonamiento cuenta dentro del tope
    "entender": 500,   # ficha del flujo nuevo. Con el análisis y las tildes (22/12) sale de 155 a 185 tokens reales
}


def _tope(uso: str) -> int:
    try:
        return max(16, int(os.environ.get(f"PLUMA_TOPE_{uso.upper()}", "") or _TOPES_BASE[uso]))
    except ValueError:
        return _TOPES_BASE[uso]


TOPES = {uso: _tope(uso) for uso in _TOPES_BASE}

# ---------- Plazos de las llamadas externas (T22) ----------
# Segundos. Conexión y lectura van por separado; en el stream, el plazo de lectura rige entre trozos.
PLAZO_CONEXION_S = float(os.environ.get("PLUMA_PLAZO_CONEXION", "10"))
# Lectura de un pedido completo (sin stream): OpenAI no manda nada hasta terminar, por eso es largo.
PLAZO_LECTURA_S = float(os.environ.get("PLUMA_PLAZO_LECTURA", "90"))
# Silencio máximo entre dos trozos del stream de la respuesta.
PLAZO_STREAM_S = float(os.environ.get("PLUMA_PLAZO_STREAM", "30"))
# Embeddings de la consulta: respuesta corta, va antes de buscar.
PLAZO_EMBED_S = float(os.environ.get("PLUMA_PLAZO_EMBED", "60"))
PLAZO_RAE_S = float(os.environ.get("PLUMA_PLAZO_RAE", "5"))
PLAZO_BANCO_S = float(os.environ.get("PLUMA_PLAZO_BANCO", "20"))
# Tope de la respuesta del chat en stream, desde que empieza. Con los pasos previos (ficha 4 s, revisión
# hasta 30 s) queda por debajo de PLUMA_PLAZO_MS de Node (100 s): Python cierra con el error controlado
# antes de que Node corte el proceso.
PLAZO_TURNO_S = float(os.environ.get("PLUMA_PLAZO_TURNO", "60"))

# ---------- Cupos y grupos de hilos ----------
# Pedidos que se atienden a la vez. Los usa también la página (chat-ia/lib/semaforo.ts lee las mismas variables,
# con los mismos valores por defecto): quien no tiene lugar espera allí, en una cola que el alumno ve.


def _cupo(nombre: str, defecto: int) -> int:
    crudo = os.environ.get(nombre, "").strip()
    return int(crudo) if re.fullmatch(r"[1-9][0-9]{0,3}", crudo) else defecto


CUPO_CHAT = _cupo("PLUMA_CUPO_CHAT", 40)
CUPO_PRACTICA = _cupo("PLUMA_CUPO_PRACTICA", 40)  # práctica, quiz y foto juntos
# Los hilos pasan el tiempo esperando al modelo. Con menos hilos que pedidos, la tarea vence su plazo en la cola y el
# turno sigue sin juez, sin detector o con la regla de palabras, sin que nadie vea un error. Un chat pide a lo más
# cuatro tareas a la vez a un mismo grupo (agente.errores_del_caso: dos detecciones, y puede correr dos veces); la
# práctica pide una, y el doble cubre las que siguen ocupando su hilo después de vencer el plazo. Python crea cada
# hilo cuando hace falta: un número alto no gasta memoria sin uso.
HILOS_CHAT = 4 * CUPO_CHAT
HILOS_PRACTICA = 2 * CUPO_PRACTICA

# ---------- Aviso de modelos sin fecha (T18) ----------
_CON_FECHA = re.compile(r"-\d{4}-\d{2}-\d{2}$")
_avisado = False


def modelos_sin_fecha(modelos: dict[str, str] | None = None) -> list[str]:
    """Variables cuyo modelo de OpenAI es un alias flotante (sin sufijo -AAAA-MM-DD)."""
    if modelos is None:
        if not _OPENAI:
            return []
        modelos = {"PLUMA_MODELO_LLM": MODELO_LLM, "PLUMA_MODELO_FICHA": MODELO_FICHA}
    return [nombre for nombre, modelo in modelos.items() if not _CON_FECHA.search(modelo.strip())]


def avisar_modelos_sin_fecha(modelos: dict[str, str] | None = None, salida=None) -> bool:
    """Escribe el aviso una sola vez por proceso. Devuelve True si lo escribió ahora."""
    global _avisado
    if _avisado:
        return False
    faltan = modelos_sin_fecha(modelos)
    if not faltan:
        return False
    _avisado = True
    valores = modelos or {"PLUMA_MODELO_LLM": MODELO_LLM, "PLUMA_MODELO_FICHA": MODELO_FICHA}
    detalle = ", ".join(f"{nombre}={valores[nombre]}" for nombre in faltan)
    (salida or sys.stderr).write(f"config: modelo sin fecha (alias flotante): {detalle}. "
                                 "En producción usa una instantánea -AAAA-MM-DD.\n")
    return True


avisar_modelos_sin_fecha()

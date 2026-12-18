"""Configuración del índice y del camino del chat.

El camino lo fija D1. El umbral lo fija D3. Los valores de abajo se actualizan
cuando esas reglas quedan aplicadas en decisiones.md.

Rama arquitectura-nueva: el proveedor (gemini | openai) y el flujo (nuevo | main) se eligen aquí.
El resto del código no sabe qué proveedor hay detrás (ver proveedor.py).
"""

import os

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
INDICE_VERSION = os.environ.get("PLUMA_INDICE_VERSION", "2026-12-18-openai")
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
# nuevo | main
FLUJO = os.environ.get("PLUMA_FLUJO", "nuevo").strip().lower()
# Páginas que la búsqueda le entrega a PLUMA; PLUMA lee y elige.
K_PASAJES = int(os.environ.get("PLUMA_K_PASAJES", "8"))
# Plazo de la llamada 1 (entender). Si se pasa, sigue con la ficha mínima.
PLAZO_FICHA_S = float(os.environ.get("PLUMA_PLAZO_FICHA", "4"))
# Piso de parecido: lo calibra calibrar_piso.py y viaja en extraido/embeddings-meta.json (clave «piso»).
# Esta variable solo lo reemplaza a mano.
PISO = os.environ.get("PLUMA_PISO", "").strip()

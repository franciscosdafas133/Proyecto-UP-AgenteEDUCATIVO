"""Configuración del índice y del camino del chat.

El camino lo fija D1. El umbral lo fija D3. Los valores de abajo se actualizan
cuando esas reglas quedan aplicadas en decisiones.md.
"""

import os

PROYECTO = os.environ.get("PLUMA_GCP_PROJECT", "agente-ai-tutor")
MODELO_EMBED = os.environ.get("PLUMA_MODELO_EMBED", "gemini-embedding-001")
DIMENSIONES = int(os.environ.get("PLUMA_DIMENSIONES", "768"))
MODELO_LLM = os.environ.get("PLUMA_MODELO_LLM", "gemini-3.5-flash")
# Paso 1 (comprension.py): la ficha es corta y va antes de responder; el modelo liviano tarda ~1 s.
MODELO_FICHA = os.environ.get("PLUMA_MODELO_FICHA", "gemini-3.5-flash-lite")
UMBRAL_SINONIMIA = float(os.environ.get("PLUMA_UMBRAL_SINONIMIA", "0.95"))
INDICE_VERSION = os.environ.get("PLUMA_INDICE_VERSION", "2026-12-02")
# dpr | grafo. La fase 2 lo deja en dpr si D1 elige la opción (c).
CAMINO = os.environ.get("PLUMA_CAMINO", "dpr")
# El prefijo Instruct/Query se conserva si la ablación no empeora el recall.
PREFIJO_EMBED = os.environ.get("PLUMA_PREFIJO", "1") != "0"
# Bajo este coseno el chat trata la consulta como sin soporte (D4.4).
# Calibrado 2026-12-02: fuera ≤0,635 · con soporte ≥0,703 → 0,67.
UMBRAL_SOPORTE = float(os.environ.get("PLUMA_UMBRAL_SOPORTE", "0.67"))
# Razonamiento de Gemini en la respuesta del chat: low | minimal | high. Vacío = lo que decida el modelo.
# Medido 2026-12-03: sin fijar, 299 tokens de razonamiento y ~1 s más por respuesta.
PENSAMIENTO = os.environ.get("PLUMA_PENSAMIENTO", "low").strip()

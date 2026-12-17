"""Configuración del índice y del camino del chat.

El camino lo fija D1. El umbral lo fija D3. Los valores de abajo se actualizan
cuando esas reglas quedan aplicadas en decisiones.md.
"""

import os

PROYECTO = os.environ.get("PLUMA_GCP_PROJECT", "agente-ai-tutor")
# Chat. La indexación histórica del corpus sigue en Vertex y no usa estos nombres.
MODELO_EMBED = os.environ.get("PLUMA_MODELO_EMBED", "text-embedding-3-small")
DIMENSIONES = int(os.environ.get("PLUMA_DIMENSIONES", "1536"))
MODELO_LLM = os.environ.get("PLUMA_MODELO_LLM", "gpt-4o-mini")
MODELO_FICHA = os.environ.get("PLUMA_MODELO_FICHA", "gpt-4o-mini")
MODELO_EMBED_INDICE = "gemini-embedding-001"
DIMENSIONES_INDICE = 768
MODELO_LLM_INDICE = "gemini-3.5-flash"
UMBRAL_SINONIMIA = float(os.environ.get("PLUMA_UMBRAL_SINONIMIA", "0.95"))
INDICE_VERSION = os.environ.get("PLUMA_INDICE_VERSION", "2026-12-02")
# dpr | grafo. La fase 2 lo deja en dpr si D1 elige la opción (c).
CAMINO = os.environ.get("PLUMA_CAMINO", "dpr")
# El prefijo Instruct/Query se conserva si la ablación no empeora el recall.
PREFIJO_EMBED = os.environ.get("PLUMA_PREFIJO", "1") != "0"
# Bajo este coseno el chat trata la consulta como sin soporte (D4.4).
# Calibrado 2026-12-02: fuera ≤0,635 · con soporte ≥0,703 → 0,67.
UMBRAL_SOPORTE = float(os.environ.get("PLUMA_UMBRAL_SOPORTE", "0.67"))
# El chat con OpenAI no envía thinkingConfig. La variable queda por si un script viejo la lee.
PENSAMIENTO = os.environ.get("PLUMA_PENSAMIENTO", "").strip()

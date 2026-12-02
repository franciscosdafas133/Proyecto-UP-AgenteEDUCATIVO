# Indexación del material de nivelación

El grafo cubre los 194 pasajes del PDF (páginas 5 a 167).

| Pieza | Cantidad |
|---|---|
| Nodos de pasaje | 194 |
| Nodos de frase | 1084 |
| Aristas de relación | 804 |
| Aristas de contexto | 1287 |
| Aristas de sinonimia | 13778 |

La sinonimia usa el umbral del paper, 0,8, sobre los vectores de las frases. El grafo no es dirigido.

Modelos de esta indexación:

- LLM: `gemini-3.5-flash`
- Embeddings: `gemini-embedding-001` (768 dimensiones)

NV-Embed-v2, el modelo del paper, no corre en esta máquina: no hay GPU. Los vectores salieron del proyecto `agente-ai-tutor`. Eso corresponde a AD-1 y sigue sin aprobarse en `producto.md`. El umbral no se cambió (AD-3 no se aplicó).

La recuperación queda pendiente: pregunta, filtro, PageRank y respuesta.

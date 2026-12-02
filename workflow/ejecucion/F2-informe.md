# Fase 2 — Informe del ejecutor (ronda 1)
Rama: fase-2 · Commit final: df3c0e3 · PR: https://github.com/franciscosdafas133/Proyecto-UP-AgenteEDUCATIVO/pull/7

## Resumen
La fase mide la recuperación con 30 preguntas y deja el chat en búsqueda por pasajes (DPR). Ninguna variante con grafo mejora la cobertura del conjunto difícil: ya está en 9/9 con DPR. El umbral de sinonimia del experimento queda en 0,95. Pluma explica un concepto, da una pista en un ejercicio y cita la fuente que usó. Quedan dos revisiones humanas: 10 preguntas y 20 pares de sinonimia.

La rama sale de `main` (`ab7ed2b`). La fase 1 sigue en su rama y no entra en este diff.

## Tareas
| Tarea | Hallazgos | Estado | Commit(s) | Evidencia |
|---|---|---|---|---|
| 2.1 | R2 | HECHA | 43e9099 | `evaluar.py --variante actual --comprobar --sin-red` reproduce la línea base |
| 2.2 | R1 | HECHA | ddbc311 | El filtro exacto gana en precisión. D1 queda en la opción (c) |
| 2.3 | R1 | HECHA | 86ece54 | `cupo` completa 5 pasajes y conserva `passage_id` |
| 2.4 | R1, M23 | HECHA | 86ece54 | El chat usa DPR. El prefijo no empeora el recall@5 y se queda |
| 2.5 | R3, R4, M16–M22 | HECHA | 3e52487 | Dos reconstrucciones dan el mismo hash. Umbral 0,95 |
| 2.6 | G2, M4 | HECHA | 2677f5a | REQ-10 a REQ-17 y 10 casos de conducta |

2.3 y 2.4 comparten `86ece54`: el cupo de cinco pasajes es el último paso de `recuperar`, que en el chat ya no entra al grafo.

## Criterios de cierre
| Criterio (texto literal del plan) | Resultado | Evidencia |
|---|---|---|
| `python evaluar.py --variante actual` reproduce la línea base de forma determinista, salvo el juez. | CUMPLE | `--comprobar --sin-red` imprimió `linea base actual reproducida` |
| la variante ganadora queda registrada en `decisiones.md`. Este resultado alimenta D1. | CUMPLE | Gana el filtro `actual` (20 útiles, 2 irrelevantes). D1 aplica la opción (c) |
| el tutor siempre recibe 5 pasajes, o menos solo si no hay más. | CUMPLE | `comprobar_pedagogia.py`: de un ranking con página repetida salen 5 ids distintos |
| `evaluar.py` muestra la variante elegida frente a la línea base. No empeora las preguntas directas y mejora o empata las multi-salto. | CUMPLE | DPR empata la cobertura difícil 9/9 y la directa 16/16. Es la variante del chat |
| el índice se reconstruye de cero con un comando y da el mismo hash. La variante promovida mejora la cobertura del conjunto difícil. | CUMPLE PARCIAL | `comprobar_indice.py` iguala el hash. 0,95 empata la mejor cobertura (9/9) y es el más alto; no la sube por encima de DPR |
| los casos muestran cuándo Pluma explica, cuándo guía y qué hace sin soporte. La calificación del quiz sigue siendo por código. | CUMPLE | 10 casos en `conversaciones-v1.jsonl`. `quiz.py` no se tocó |

## Evidencias
Cobertura de todos los apoyos en el top 5:

```text
dpr              difícil 9/9   directas 16/16   grafo 0
actual           difícil 9/9   directas 16/16   grafo 5/9 y 5/16
filtro_ejemplos  difícil 9/9   directas 16/16   grafo 6/9 y 9/16
filtro_ids       difícil 9/9   directas 16/16   grafo 5/9 y 7/16
ppr_paper        difícil 8/9   directas 16/16   grafo 6/9 y 9/16
sin_prefijo      difícil 9/9   directas 16/16   recall@5 1.0
```

Filtro: actual 20 útiles y 2 irrelevantes; ejemplos 21 y 14; ids 19 y 4.

Umbral: 0,80 y 0,95 cubren 9/9. 0,85 y 0,90 bajan a 8/9. Se queda 0,95.

`SEMANTIC_SIMILARITY` también cubre 9/9 y 16/16. En 0,80 arma 71048 aristas. No se adopta.

Anclaje: 54 de 804 triples no aparecen literales en su pasaje (6,72 %). El prompt de OpenIE ya tiene un ejemplo. El corpus no se reextrajo.

Páginas sin pasaje: 15. Tienen capa de texto o están vacías. No se aplicó OCR.

Pares aleatorios de entidades: mediana del coseno 0,717 (2000 pares). 100 pares dudosos quedaron sin etiqueta humana.

## Pendientes humanos de esta fase
- H-14 en `workflow/ejecucion/pendientes-humanos.md`: revisar 10 preguntas.
- H-15: etiquetar 20 de los 100 pares. La columna `etiqueta` está vacía.

## Decisiones propuestas o tomadas
- D1, opción (c), 2026-12-02. El chat no usa el grafo.
- D3: umbral 0,95. El prefijo `Instruct:/Query:` se queda. `task_type` de las entidades sigue en `RETRIEVAL_DOCUMENT`.
- AD-1 queda aprobada. AD-2 documenta el ejemplo que faltaba y el corpus que no se rehízo. AD-3 queda en 0,95.

## Riesgos y deuda conocida
- El conjunto difícil ya lo resuelve DPR en el top 5. No distingue un grafo mejor.
- Dos apoyos de la misma página no caben juntos en el cupo de páginas distintas. Por eso la cobertura tras el recorte es 8/9 en el conjunto difícil.
- `grafo-completo.json` sigue siendo el grafo con el que se midió la línea base, para que `evaluar.py` la reproduzca. El grafo de 0,95 está en `grafo-umbral-095.json` y solo lo carga el camino `grafo`, que el chat no usa.
- Rehacer títulos y embeddings no se promovió: la cobertura ya está completa y un reembed no tenía una pregunta que mejorar.

## Observaciones para otras fases
- La fase 1 no está en `main`. Este PR no la trae.
- La fase 3 puede medir latencia del camino DPR, que ya no paga el filtro de hechos ni el PageRank.

## Cómo verificar (para el auditor)
Desde `workflow/arquitectura/material`:

```text
python tareas/comprobar_eval.py
python tareas/comprobar_pedagogia.py
python tareas/comprobar_aciertos_lectura.py
python tareas/comprobar_informe_recuperacion.py
python tareas/comprobar_grafo_completo.py
python tareas/comprobar_sinonimia.py
python tareas/comprobar_indice.py
python evaluar.py --variante actual --comprobar --sin-red
python evaluar.py --variante dpr --comprobar --sin-red
```

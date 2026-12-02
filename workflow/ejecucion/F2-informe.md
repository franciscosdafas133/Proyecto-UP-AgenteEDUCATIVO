# Fase 2 — Informe del ejecutor (ronda 2)
Rama: fase-2 · Commit final: 948d4f4 · PR: https://github.com/franciscosdafas133/Proyecto-UP-AgenteEDUCATIVO/pull/7

## Resumen
Se cerraron los bloqueantes y mayores de la auditoría 1. Las 7 variantes de la línea base quedan congeladas con un solo grafo (`grafo-completo.json`, hash `b4d6beaf8523…`) y `--comprobar --sin-red` pasa en las 7. La conducta de 2.6 se midió con el prompt real (10/10 en la rúbrica nueva frente a 8/10 en el viejo). El chat conecta `decidir_conducta` y atribuye la fuente por `[P#]` / `[SIN_SOPORTE]`. `preguntas-v2.jsonl` discrimina: DPR baja a 5/6 en difíciles; el grafo no gana por ≥2, así que D1 sigue en (c). 2.5 queda **PARCIAL**.

## Tareas
| Tarea | Hallazgos | Estado | Commit(s) | Evidencia |
|---|---|---|---|---|
| 2.1 | R2, A2.1.1, A2.1.5, A2.1.6 | HECHA | (corrección) | 7/7 `--comprobar --sin-red` con `grafo-completo.json`; F1+contención+juez; `preguntas-v2.jsonl` |
| 2.2 | R1, A2.1.1 | HECHA | ddbc311 + corrección | Tabla D1 unificada al mismo grafo; en v2 sigue (c) |
| 2.3 | R1 | HECHA | 86ece54 | `cupo` con `score`; 5 pasajes |
| 2.4 | R1, M23 | HECHA | 86ece54 | Chat en DPR |
| 2.5 | R3, R4, A2.1.4 | PARCIAL | 3e52487 + corrección | `--desde-cero` + manifiesto; cobertura no supera a DPR; títulos del corpus no regenerados |
| 2.6 | G2, A2.1.2, A2.1.3 | HECHA | 2677f5a + corrección | `conducta-respuestas.json` 10/10; `decidir_conducta` en `redactar`; fuente por `[P#]` |

## Criterios de cierre
| Criterio (texto literal del plan) | Resultado | Evidencia |
|---|---|---|
| `python evaluar.py --variante actual` reproduce la línea base de forma determinista, salvo el juez. | CUMPLE | Las 7 variantes: `linea base … reproducida` con el mismo grafo |
| la variante ganadora queda registrada en `decisiones.md`. Este resultado alimenta D1. | CUMPLE | Filtro `actual`. D1 (c) en v1 y confirmada en v2 (`d1-v2.json`) |
| el tutor siempre recibe 5 pasajes, o menos solo si no hay más. | CUMPLE | `cupo` / `comprobar_pedagogia.py` |
| `evaluar.py` muestra la variante elegida frente a la línea base. No empeora las preguntas directas y mejora o empata las multi-salto. | CUMPLE | DPR 9/9 y 16/16 en v1; en v2 5/6 difíciles, empatado con el grafo |
| el índice se reconstruye de cero con un comando y da el mismo hash. La variante promovida mejora la cobertura del conjunto difícil. | CUMPLE PARCIAL | `run_indexacion.py --desde-cero` → `b01b5be3…`; no mejora cobertura vs DPR |
| los casos muestran cuándo Pluma explica, cuándo guía y qué hace sin soporte. La calificación del quiz sigue siendo por código. | CUMPLE | `medir_pedagogia.py`: nueva 10/10, vieja 8/10; `quiz.py` intacto |

## Corrección de A2.1.1–A2.1.6
| ID | Qué se hizo |
|---|---|
| A2.1.1 | Hash por variante; `--grafo`; congelar y comprobar las 7 con `grafo-completo.json`; tabla D1 corregida (`ppr_paper` 9/9) |
| A2.1.2 | `decidir_conducta` + `hay_soporte` por coseno en `redactar`; `medir_pedagogia.py` + `rubrica-conducta.md` + `conducta-respuestas.json`; CHECK-10..16 apuntan a esa medición |
| A2.1.3 | `fuente_de` lista solo `[P#]` o `Fuente: ninguna.` / RAE; pruebas con las 4 frases de sin soporte |
| A2.1.4 | `--desde-cero` con manifiesto de hashes y `config.py`; 2.5 marcada PARCIAL |
| A2.1.5 | `preguntas-v2.jsonl` (6 ejercicios de dos pasajes); `evaluar` usa `pasajes_del_hilo` en varios turnos; D1 sobre v2 → sigue (c) |
| A2.1.6 | `acierto_respuesta` = contención ∨ recall≥0,8 ∨ F1≥0,5; juez con `PLUMA_JUEZ=1`: 19/23, acuerdo 18/23 |

## Evidencias
v1, grafo único `b4d6beaf8523…`:

```text
dpr              difícil 9/9   directas 16/16
actual           difícil 9/9   directas 16/16
filtro_ejemplos  difícil 9/9   directas 16/16
filtro_ids       difícil 9/9   directas 16/16
ppr_paper        difícil 9/9   directas 16/16
```

v2 (`preguntas-v2.jsonl`, 6 difíciles + 3 directas + 1 fuera):

```text
dpr         difícil 5/6   directas 3/3
actual      difícil 5/6   directas 3/3
ppr_paper   difícil 5/6   directas 3/3
```

Conducta real: nueva 10/10 · vieja 8/10 (`extraido/eval/conducta-respuestas.json`).

Lectura: aciertos 19/23; juez 23; acuerdo determinista↔juez 18/23.

## Pendientes humanos de esta fase
- H-14: revisar 10 preguntas (especificar cuáles en `pendientes-humanos.md`).
- H-15: etiquetar 20 de los 100 pares.

## Decisiones
- D1 (c) se mantiene tras v2.
- D3: umbral 0,95.
- 2.5 PARCIAL: el experimento no supera a DPR; títulos genéricos del corpus no regenerados.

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
python run_indexacion.py --desde-cero
for v in dpr actual filtro_ejemplos filtro_ids ppr_paper sin_prefijo recorte; do
  python evaluar.py --variante $v --comprobar --sin-red --grafo extraido/grafo-completo.json
done
```

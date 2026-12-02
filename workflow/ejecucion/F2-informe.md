# Fase 2 — Informe del ejecutor (ronda 3)
Rama: fase-2 · Commit final: (pendiente) · PR: https://github.com/franciscosdafas133/Proyecto-UP-AgenteEDUCATIVO/pull/7

## Resumen
Tras la auditoría 2 se calibró `UMBRAL_SOPORTE=0.67` (fuera ≤0,635 · soporte ≥0,703), la conducta se midió por `redactar` real con juez LLM (9/10 nuevo · 4/10 viejo), la fuente respeta `[P#]` aunque haya `[SIN_SOPORTE]`, el chat no reintenta 429 por defecto, y `--desde-cero` declara el desfase de títulos con honestidad. 2.5 sigue PARCIAL (DEC-25 propuesta). D1 (c) se mantiene.

## Tareas
| Tarea | Estado | Evidencia |
|---|---|---|
| 2.1 | HECHA | 7/7 `--comprobar` con un grafo; juez de lectura 23/23 |
| 2.2 | HECHA | D1 (c) en v1 y v2 |
| 2.3 | HECHA | `cupo` con `score` |
| 2.4 | HECHA | Chat en DPR |
| 2.5 | PARCIAL | Hash estable; manifiesto con desfase 192 títulos; DEC-25 propuesta |
| 2.6 | HECHA | `redactar` + juez LLM 9/10; fuera con `no_tengo_soporte`; `comprobar_soporte.py` |

## Corrección A2.2.1–A2.2.5
| ID | Qué se hizo |
|---|---|
| A2.2.1 | Umbral 0,67; distribución en `decisiones.md`; `comprobar_soporte.py` |
| A2.2.2 | `medir_pedagogia.py` usa `pasajes_del_hilo` + `redactar` + juez LLM; 9/10 |
| A2.2.3 | `[P#]` manda sobre `[SIN_SOPORTE]`; marcadores ocultos en `texto_visible` |
| A2.2.4 | Manifiesto solo pasos reales + `desfase_corpus`; `config` en embeddings/flash/chat; DEC-25 |
| A2.2.5 | `PLUMA_REINTENTOS` default 0 en el chat |

## Evidencias
```text
soporte umbral=0.67 fuera_max=0.635 dentro_min=0.703
conducta nueva 9/10 · vieja 4/10  (camino=redactar, juez=llm)
7/7 linea base reproducida (grafo-completo b4d6beaf…)
```

## Cómo verificar
```text
python tareas/comprobar_soporte.py
python tareas/comprobar_pedagogia.py
python tareas/comprobar_eval.py
python tareas/comprobar_aciertos_lectura.py
python tareas/comprobar_indice.py
python tareas/comprobar_grafo_completo.py
python run_indexacion.py --desde-cero
# las 7 variantes:
python evaluar.py --variante actual --comprobar --sin-red --grafo extraido/grafo-completo.json
```

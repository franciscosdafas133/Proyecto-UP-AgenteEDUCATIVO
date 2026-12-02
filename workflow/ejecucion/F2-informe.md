# Fase 2 — Informe del ejecutor (ronda 4)
Rama: fase-2 · Commit final: (pendiente) · PR: https://github.com/franciscosdafas133/Proyecto-UP-AgenteEDUCATIVO/pull/7

## Resumen
Se corrigió `es_seguimiento` (`explícame`, `¿Y…?`), con prueba `comprobar_hilo.py` que exige el pasaje de soporte en E21–E25. La conducta se midió otra vez por `redactar` con juez informado (conversación + soporte esperado) y prompt viejo = `PLUMA` de `main`: **nueva 10/10 · vieja 7/10**. Parser único de `[P1, P3]`. UMBRAL_SOPORTE y DEC-25 quedan como PROPUESTA (H-16). 2.5 PARCIAL / bloqueado por decisión humana.

## Tareas
| Tarea | Estado | Evidencia |
|---|---|---|
| 2.1–2.4 | HECHA | Línea base 7/7; D1 (c); cupo; DPR |
| 2.5 | PARCIAL | Manifiesto honesto; DEC-25 e H-16 pendientes de persona |
| 2.6 | HECHA | `redactar` + juez LLM 10/10; hilo E21–E25; fuera OK |

## Corrección A2.3.1–A2.3.5
| ID | Qué |
|---|---|
| A2.3.1 | `es_seguimiento` + `comprobar_hilo.py` |
| A2.3.2 | Juez con conversación y soporte; viejo=`PLUMA` de main; 10/10; CHECK por REQ |
| A2.3.3 | Umbral como PROPUESTA; H-16 |
| A2.3.4 | Parser de listas `[P1, P3]` / `[sin_soporte]` |
| A2.3.5 | H-16 (umbral+DEC-25) y H-17 (revisión humana de las 10) |

## Evidencias
```text
hilo 5 anclas ok
conducta nueva 10/10 · vieja 7/10 (viejo=pluma_main, juez=llm)
soporte umbral=0.67 fuera_max=0.635 dentro_min=0.703
```

## Cómo verificar
```text
python tareas/comprobar_hilo.py
python tareas/comprobar_soporte.py
python tareas/comprobar_pedagogia.py
python evaluar.py --variante actual --comprobar --sin-red --grafo extraido/grafo-completo.json
```

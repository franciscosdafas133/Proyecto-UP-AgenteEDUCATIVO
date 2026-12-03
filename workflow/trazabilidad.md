# Trazabilidad

Matriz al 2026-12-02. REQ → tarea → comprobación → evidencia → estado.

| REQ | Tarea | CHECK | Evidencia | Estado |
|---|---|---|---|---|
| REQ-02 | TASK-11, TASK-12 | CHECK-06, CHECK-07 | `comprobar_extraccion.py`, `comprobar_pasajes.py` | Hecho en el corpus de 194 pasajes |
| REQ-03 | TASK-12 | CHECK-06 | pasajes sin reescritura | Hecho |
| REQ-04 | TASK-39 | CHECK-01 | `comprobar_recuperacion.py` | Hecho en la recuperación |
| REQ-05 | TASK-05 a TASK-10 | CHECK-08 | `comprobar_adaptacion.py`, AD-1 en D3 | AD-1 aprobada. AD-2 aplicada en la adaptación. AD-3 sigue la regla D3 |
| REQ-06 | fase 2, tarea 2.1 | CHECK-07 | el conjunto todavía no está congelado | Pendiente de la fase 2 |
| REQ-07 | TASK-40 | CHECK-02 | `comprobar_informe_recuperacion.py` | El informe existe; el umbral es ASK-07 |
| REQ-08 | fase 2, tarea 2.1 | CHECK-03 | recall del conjunto | Pendiente de la fase 2 y de ASK-07 |
| REQ-09 | TASK-17, TASK-26 | CHECK-04, CHECK-05 | corpus-grafo y lotes OpenIE | Hecho el indexado; la muestra de triples es manual |
| REQ-10 | 3.5 / D4 | — | `responder_pluma.py` (política) | Declarado. La rúbrica de conversaciones es la tarea 2.6 |
| REQ-11 | 3.5 / D4 | — | mismo prompt | Declarado |
| REQ-12 | 3.5 / D4 | — | mismo prompt | Declarado |
| REQ-13 | 3.5 / D4 | — | mismo prompt | Declarado |
| REQ-14 | 3.5 / D4 | — | mismo prompt | Declarado. La frase fija de atribución la quita la tarea 2.6 |

Las tareas TASK-18, TASK-19, TASK-20, TASK-41, TASK-42, TASK-43 y TASK-44 están obsoletas: las reemplazaron las cadenas menudas. No se reabren.

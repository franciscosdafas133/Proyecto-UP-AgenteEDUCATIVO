# Estado de las fases

| Fase | Estado | Auditoría (ronda · dictamen) | PR |
|---|---|---|---|
| 0 | APROBADA CON PENDIENTES | ronda 3 · APROBADA CON PENDIENTES HUMANOS (H-07b después del merge) | https://github.com/franciscosdafas133/Proyecto-UP-AgenteEDUCATIVO/pull/3 |
| 1 | EN FRANCISCO | ronda 3 · RECHAZADA; el código queda integrado, sin auditoría nueva | https://github.com/franciscosdafas133/Proyecto-UP-AgenteEDUCATIVO/pull/4 |
| 2 | EN FRANCISCO | ronda 7 · RECHAZADA; el código queda integrado, sin auditoría nueva | https://github.com/franciscosdafas133/Proyecto-UP-AgenteEDUCATIVO/pull/7 |
| 3 | PENDIENTE | — | — |

## Tareas

| Tarea | Estado | Commit(s) | Nota |
|---|---|---|---|
| 0.0 | HECHA | 34f2e9f | Accesos verificados el 2026-12-02. No hay staging. Producción legible. Ver pendientes-humanos.md |
| 0.1 | HECHA | ae42799 | `npx tsc --noEmit` pasa (antes: 2 TS2339). `npm run build` pasa. |
| 0.2 | HECHA | 04a6c76 | `git ls-files` ya no tiene `.pyc` (había 6). |
| 0.3 | HECHA | 504108d | El PDF de la raíz tenía el mismo sha256 que `material/fuente/material-nivelacion-2026-1.pdf` y se borró. Se versiona el `.tex`. |
| 0.4 | BLOQUEADA_HUMANO | 3d24cdf, a506ff3, b171bbc, ab7ed2b | El servicio web ya despliega `main` en `ab7ed2b` (`dep-dc7sat49v7es73fdlne0`, live). `GET /login` responde 200. `GET /` responde 307. El cron no existe: el plan gratuito rechaza los cron (`invalid plan: free`). |
| 0.5 | HECHA | 4f92b9d | Select antes y después: 0 filas. El update no cambió ninguna sesión. |
| 0.6 | HECHA | 22d0c2b, f5a01f7, dbf9b93, 453a157 | `UPDATE` del rol responde 400. `DELETE` e `INSERT` responden 403. Docentes fuera de la lista: 0. |
| 1.1 | HECHA | 3fff167 | 75 pruebas, con aborto de la petición. |
| 1.2 | HECHA | e546cd0 | Rol y borrado del alumno responden 42501. Redirección probada. |
| 1.3 | HECHA | eb3db99 | DEC-13 y DEC-14. Aviso 2026-12-02c. |
| 1.4 | HECHA | e6f0752 | Solo la RPC. anon ya no la ejecuta. |
| 1.5 | HECHA | 7210d2d | Menú modal. Sin botón de borrar conversación. |
| 1.6 | HECHA | e5645b3 | Imagen local y health 200. DEC-15. |
| 1.7 | HECHA | 55f29b4 | El PR descartable https://github.com/franciscosdafas133/Proyecto-UP-AgenteEDUCATIVO/pull/5 falla en `compilar` con TS2322 en `lib/ci-rojo.ts`. Proteger `main` sigue en H-01b. |
| 2.1 | HECHA | 43e9099 + corrección A2.1 | 7/7 variantes reproducen la línea base con un solo grafo. |
| 2.2 | HECHA | ddbc311 + corrección A2.1 | Filtro exacto. D1 (c) también en `preguntas-v2`. |
| 2.3 | HECHA | 86ece54 | Cupo de 5 pasajes con `passage_id` y `score`. |
| 2.4 | HECHA | 86ece54 | Chat en DPR. |
| 2.5 | PARCIAL | 3e52487 + corrección A2.1 | `--desde-cero` + manifiesto. No mejora cobertura vs DPR. |
| 2.6 | PARCIAL | corrección A2.7 | Soporte del turno; deixis; frase fija; 12/12 medido; pendiente H-17. |
| 3.1 | PENDIENTE | | |
| 3.2 | PENDIENTE | | |
| 3.3 | PENDIENTE | | |
| 3.4 | PENDIENTE | | |
| 3.5 | PENDIENTE | | |
| 3.6 | PENDIENTE | | |
| 3.7 | PENDIENTE | | Opcional: confirmar el correo (DEC-05) |

## Tabla de cierre global
(La completa el ejecutor al terminar la Fase 3: cada hallazgo de las dos auditorías → tarea → estado → evidencia.)

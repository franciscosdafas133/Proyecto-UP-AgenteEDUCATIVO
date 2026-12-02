# Estado de las fases

| Fase | Estado | Auditoría (ronda · dictamen) | PR |
|---|---|---|---|
| 0 | APROBADA CON PENDIENTES | ronda 3 · APROBADA CON PENDIENTES HUMANOS (H-07b después del merge) | https://github.com/franciscosdafas133/Proyecto-UP-AgenteEDUCATIVO/pull/3 |
| 1 | EN_CURSO | ronda 2 · RECHAZADA | https://github.com/franciscosdafas133/Proyecto-UP-AgenteEDUCATIVO/pull/4 |
| 2 | PENDIENTE | — | — |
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
| 1.1 | EN_CURSO | 3fff167 | La corrección de la auditoría 2 añade reserva atómica y pruebas del POST. Falta el aborto del stream. |
| 1.2 | EN_CURSO | e546cd0 | Redirección cerrada y migración `fase1_auditoria2` aplicada. Falta la matriz de identidades. |
| 1.3 | EN_CURSO | eb3db99 | Aviso vigente en el API y borrado transaccional. Falta una corrida del workflow con secretos. |
| 1.4 | EN_CURSO | e6f0752 | La página solo usa la RPC. Falta el ensayo k=4 y k=5. |
| 1.5 | EN_CURSO | 7210d2d | Menú con foco atrapado. Falta la secuencia manual. |
| 1.6 | BLOQUEADA_HUMANO | e5645b3 | Health ya no pasa por Auth. Siguen Docker y el staging de Render (H-06b). |
| 1.7 | EN_CURSO | 55f29b4 | El build local pasa. Proteger `main` sigue en H-01b. |
| 2.1 | PENDIENTE | | |
| 2.2 | PENDIENTE | | |
| 2.3 | PENDIENTE | | |
| 2.4 | PENDIENTE | | |
| 2.5 | PENDIENTE | | |
| 2.6 | PENDIENTE | | |
| 3.1 | PENDIENTE | | |
| 3.2 | PENDIENTE | | |
| 3.3 | PENDIENTE | | |
| 3.4 | PENDIENTE | | |
| 3.5 | PENDIENTE | | |
| 3.6 | PENDIENTE | | |
| 3.7 | PENDIENTE | | Opcional: confirmar el correo (DEC-05) |

## Tabla de cierre global
(La completa el ejecutor al terminar la Fase 3: cada hallazgo de las dos auditorías → tarea → estado → evidencia.)

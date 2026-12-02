# Estado de las fases

| Fase | Estado | Auditoría (ronda · dictamen) | PR |
|---|---|---|---|
| 0 | LISTA_PARA_AUDITORIA | ronda 1 · RECHAZADA; ronda 2 pendiente | https://github.com/franciscosdafas133/Proyecto-UP-AgenteEDUCATIVO/pull/3 |
| 1 | PENDIENTE | — | — |
| 2 | PENDIENTE | — | — |
| 3 | PENDIENTE | — | — |

## Tareas

| Tarea | Estado | Commit(s) | Nota |
|---|---|---|---|
| 0.0 | HECHA | 34f2e9f | Accesos verificados el 2026-12-02. No hay staging. Producción legible. Ver pendientes-humanos.md |
| 0.1 | HECHA | ae42799 | `npx tsc --noEmit` pasa (antes: 2 TS2339). `npm run build` pasa. |
| 0.2 | HECHA | 04a6c76 | `git ls-files` ya no tiene `.pyc` (había 6). |
| 0.3 | HECHA | 504108d | El PDF de la raíz tenía el mismo sha256 que `material/fuente/material-nivelacion-2026-1.pdf` y se borró. Se versiona el `.tex`. |
| 0.4 | BLOQUEADA_HUMANO | 3d24cdf, a506ff3, b171bbc | El manifiesto dice `main` y el PR está `MERGEABLE`. El servicio vivo sigue en `francisco` hasta el merge (H-07b). |
| 0.5 | HECHA | 4f92b9d | Select antes y después: 0 filas. El update no cambió ninguna sesión. |
| 0.6 | HECHA | 22d0c2b, f5a01f7, dbf9b93 | Cuentas en `pluma-academica`. `GET /login` 200 y la demo recibió respuesta de chat. El rol ya no se puede cambiar. |
| 1.1 | PENDIENTE | | |
| 1.2 | PENDIENTE | | |
| 1.3 | PENDIENTE | | |
| 1.4 | PENDIENTE | | |
| 1.5 | PENDIENTE | | |
| 1.6 | PENDIENTE | | |
| 1.7 | PENDIENTE | | |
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

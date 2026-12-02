# Estado de las fases

| Fase | Estado | Auditoría (ronda · dictamen) | PR |
|---|---|---|---|
| 0 | APROBADA CON PENDIENTES | ronda 3 · APROBADA CON PENDIENTES HUMANOS (H-07b después del merge) | https://github.com/franciscosdafas133/Proyecto-UP-AgenteEDUCATIVO/pull/3 |
| 1 | LISTA_PARA_AUDITORIA | ronda 3 · RECHAZADA. Hay un arreglo posterior (`0c8b967`) todavía no auditado | https://github.com/franciscosdafas133/Proyecto-UP-AgenteEDUCATIVO/pull/4 |
| 2 | PENDIENTE | — | — |
| 3 | LISTA_PARA_AUDITORIA | — | https://github.com/franciscosdafas133/Proyecto-UP-AgenteEDUCATIVO/pull/6 |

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
| 1.1 | HECHA | 3fff167, 0c8b967 | 75 pruebas en su momento; el arreglo posterior parchea Next, el corte, el quiz y el filtro. La fase 1 no está aprobada. |
| 1.2 | HECHA | e546cd0 | Rol y borrado del alumno responden 42501. Redirección probada. |
| 1.3 | HECHA | eb3db99 | DEC-13 y DEC-14. Aviso 2026-12-02c. |
| 1.4 | HECHA | e6f0752 | Solo la RPC. anon ya no la ejecuta. |
| 1.5 | HECHA | 7210d2d | Menú modal. Sin botón de borrar conversación. |
| 1.6 | HECHA | e5645b3 | Imagen local y health 200. DEC-15. |
| 1.7 | HECHA | 55f29b4 | El PR descartable https://github.com/franciscosdafas133/Proyecto-UP-AgenteEDUCATIVO/pull/5 falla en `compilar` con TS2322 en `lib/ci-rojo.ts`. Proteger `main` sigue en H-01b. |
| 2.1 | PENDIENTE | | |
| 2.2 | PENDIENTE | | |
| 2.3 | PENDIENTE | | |
| 2.4 | PENDIENTE | | |
| 2.5 | PENDIENTE | | |
| 2.6 | PENDIENTE | | |
| 3.1 | HECHA | dce84d1 | Mediana 7,712 s → 0,009 s con mock. RSS del servidor 63,6–64,5 MB. |
| 3.2 | HECHA | cd7195f | `fase1` 2,08 GB → `fase3` 873 MB. Etiquetado 177 MB. `GET /api/health` → `{"ok":true}`. |
| 3.3 | HECHA | 56c42f7 | `comprobar_indice.py`: 0 archivos de más de 5 MB. |
| 3.4 | HECHA | 91bc555 | `adaptacion-sha256: c9e4785f…`. La CI ejecuta `comprobar_adaptacion.py`. |
| 3.5 | HECHA | 1a3c6d7 | README, producto, descubrimiento, trazabilidad, E02 y eventos. |
| 3.6 | HECHA | 205e0c4 | Tipos generados de `pluma-academica`. Lighthouse a11y de `/login` = 100. |
| 3.7 | HECHA | 06f0571 | Confirmación preparada y apagada. `POST /api/auth/reenviar` → 409. |

## Tabla de cierre global

Cada hallazgo de `auditoria-2026-12-02.md` y de `auditoría codex.md` → tarea → estado → evidencia. La fase 2 no se hizo. La fase 1 no está aprobada: el código de esas tareas está en la rama, el dictamen sigue siendo RECHAZADA.

| Hallazgo | Tarea | Estado | Evidencia |
|---|---|---|---|
| S5 | 0.1, 0.5 | HECHA | `tsc` en 0 y select de sesiones docentes en 0 |
| S4, M3 | 1.1 | HECHA en la rama, fase no aprobada | `route.test.ts` y el commit `0c8b967` |
| M2 errores | 1.1 | HECHA en la rama | mensaje genérico en `mensajeAlumno` |
| M2 streaming | 3.1 | HECHA | `pedir_flujo` usa `streamGenerateContent`. El mock emite trozos. Ya no hay pausa de 12 ms |
| M4 | 1.1, 2.6 | PARCIAL | D4 está decidida y REQ-10 a REQ-14 están escritos (3.5). La rúbrica de conversaciones es la 2.6 |
| M7 | 1.1, 1.3 | HECHA en la rama | consentimiento y validación |
| S2, S3, M8, M9 | 1.2 | HECHA en la rama | migraciones de rol y dominios |
| S1, S6 | 1.3 | HECHA en la rama | anonimizar y DEC-14 |
| M15 | 1.4 | HECHA en la rama | `metricas_docente` |
| M10, M11, M12 | 1.5 | HECHA en la rama | Chat y pruebas de historial |
| M13 | 1.5, 3.6 | HECHA | `aria-label` en copiar, regenerar, enviar y detener. Lighthouse `/login` = 100 |
| M5 tamaño | 3.2 | HECHA | 2,08 GB → 873 MB. Health `{"ok":true}` |
| M5 health y usuario | 1.6 | HECHA en la rama | `/api/health`, `USER node` |
| M6, M14, M26 | 1.6 | HECHA en la rama | Dockerfile de runtime y health |
| M24, M25 | 1.7 | HECHA en la rama | CI. Proteger `main` es H-01b |
| R1, R2, R3, R4, M16–M23 | 2.1–2.5 | PENDIENTE | la fase 2 no empezó |
| G2 | 2.6, 3.5 | PARCIAL | requisitos declarados. La frase fija sigue. La quita la 2.6 |
| M1 | 3.1 | HECHA | `medicion-3.1.json` |
| G5 embeddings y copias | 0.2, 0.3, 3.3, 3.4 | HECHA | sin `.pyc`, sin archivos de más de 5 MB, diff de HippoRAG declarado |
| G1, G3, G4 | 3.5 | HECHA | README del 2026-12-02, `trazabilidad.md`, CHECK-07, E02, eventos desde el 2026-12-02 |

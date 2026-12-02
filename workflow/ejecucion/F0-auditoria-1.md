# Fase 0 — Auditoría 1 (Claude Opus 5.5)
2026-12-02 · Commit auditado: a6a7062a51c30f3b4cfc96496895a1919cb084fd · Rama: fase-0

## Dictamen: RECHAZADA
Hay dos hallazgos BLOQUEANTES:
1. La vista docente que este PR lleva a `main` muestra textos literales de alumnos. Eso rompe la condición obligatoria de DEC-05 y lo que decidió D2.
2. El PR #3 está en conflicto con el `main` real de GitHub (`d3ccf19`), que no está en el clon local. Así, la tarea 0.4 ("Render despliega desde `main`") no puede cumplirse.

Además, no pude reproducir `tsc` ni `build` desde un estado limpio, la inmutabilidad de `perfiles.rol` no tiene evidencia y la tarea 0.6 figura HECHA sin la prueba de chat que se pedía.

## Batería reproducida
| Comando | Resultado |
|---|---|
| `cd chat-ia && npm ci` | **FALLA**, dos veces: `EPERM: operation not permitted, unlink '...\.lightningcss-win32-x64-msvc-yGAEXiCV\lightningcss.win32-x64-msvc.node'` (errno -4048). Es un problema del entorno y no del código, pero impide partir de un estado limpio. **Efecto colateral:** `node_modules` quedó sin `typescript` ni `.bin`. |
| `npx tsc --noEmit` | NO VERIFICABLE AQUÍ: falta `typescript` por el fallo anterior. |
| `npm run lint` / `npm test` | Los scripts no existen. Llegan con la tarea 1.7 y no son criterio de la Fase 0. |
| `npm run build` | NO VERIFICABLE AQUÍ, por la misma causa. |
| `python -I comprobar_*.py` (35 archivos; solo importan `json`, `sys` y `pathlib`, y no escriben archivos) | **33/35 OK.** `openie_lote` pasa en sus 5 rangos: 182/189, 120/123, 155/160, 179/181 y 149/151 anclados. Fallan `comprobar_grafo.py` (falta `grafo-hechos.json`) y `comprobar_informe_grafo.py` (falta `informe-grafo.md`): son las obsoletas ya conocidas de la tarea 1.7, no una regresión. |
| `git ls-files \| grep -c '\.pyc$'` | `0` |
| `git status --porcelain --ignored` | Sin seguimiento solo queda `workflow/ejecucion/logs/`, que el prompt manda commitear. Los cachés, los `.env*`, `respaldos/` y el PDF compilado figuran como ignorados. |
| `gh pr view 3 --json mergeable,mergeStateStatus,baseRefOid` | `CONFLICTING`, `DIRTY`, base `d3ccf19009790449358c466439694025e3209a8e` |
| `git cat-file -t d3ccf19…` | `fatal: bad object`. En el clon local, `origin/main` sigue en `ef675fe`. |
| Búsqueda de secretos, `any`, `@ts-ignore`, `.skip` y `.only` | No hay nada nuevo. La clave `sb_publishable_…` es pública por diseño. |

## Criterios de cierre
| Tarea | Criterio (literal) | Dictamen | Evidencia del auditor |
|---|---|---|---|
| 0.1 | "`npx tsc --noEmit` sin errores y `npm run build` pasa." | NO VERIFICABLE AQUÍ | Revisión manual: `route.ts:38` pide `consentimiento_en, rol, es_demo`. Las líneas `:69-70` y `:78-79` usan esos campos. El único uso de `<Chat>` (`page.tsx:17`) pasa `usuarioId`. No hay salida reproducible ni CI (`statusCheckRollup: []`). |
| 0.2 | "`git status` limpio de `.pyc`." | CUMPLE | 0 `.pyc` versionados, y `.gitignore` está completo. |
| 0.3 | "`git status` sin archivos sin seguimiento ambiguos." | CUMPLE | No quedan PDF en la raíz. El `.tex` está versionado y su PDF, ignorado. `logs/` no es ambiguo. |
| 0.4 | "Render despliega desde `main`." | **NO CUMPLE** | `render.yaml` dice `branch: main`, pero el PR está en conflicto (A0.1.2) y el dashboard sigue sin confirmar (H-07b). |
| 0.5 | "La consulta devuelve 0 filas por corregir." | NO VERIFICABLE AQUÍ | El SQL es correcto y la evidencia del ejecutor es coherente: `sesiones` tenía 0 filas. El respaldo pesa 0 bytes (A0.1.8). |
| 0.6 (DEC-09 y prompt) | "…una pregunta de prueba con la demo … que reciba respuesta." | CUMPLE PARCIAL | La migración `es_demo`, su trigger y su rollback están bien, y los scripts son idempotentes. Falta la pregunta de chat, que no se hizo por el `/login` 500 (A0.1.4). |

## Hallazgos originales
| ID | Tarea | ¿Corregido en la causa? | Comentario |
|---|---|---|---|
| S5 | 0.1, 0.5 | Parcial | Ya se pide `rol`. Siguen sin generarse los tipos de Supabase (tarea 3.6), y `de_docente` lo escribe la aplicación, no un trigger (A0.1.7). |
| G5 | 0.2, 0.3 | Sí (alcance) | Los embeddings grandes quedan para la tarea 3.3. |
| M5 (rama) | 0.4 | No | El cambio no tiene efecto mientras el PR esté en conflicto. |
| M25 | 0.4 | No | El PR está en conflicto y `main` no está protegida (tarea 1.7, H-01b). |

## Hallazgos de esta auditoría

### [BLOQUEANTE] A0.1.1 — La vista docente expone textos literales de alumnos
- **Dónde:** `chat-ia/app/docente/page.tsx:52`, `:72`, `:81` y `:120-135` (commits 3d24cdf y 22d0c2b).
- **Qué pasa:**
  - La vista muestra 8 "Preguntas sueltas" y 8 "Preguntas que el material no cubre". Esta segunda lista es **nueva** en la fase: antes solo había un conteo, `fuera`.
  - `lib/anonimizar.ts:2-7` solo sustituye correos, celulares contiguos y 8 dígitos contiguos.
  - Esto incumple DEC-05 (condición obligatoria) y D2 ("Preguntas sueltas se oculta").
- **Cómo reproducir:** ejecutar el regex en Python (el comando está en el detalle de la batería). Con `'Me llamo Ana María Quispe Huamán, mi DNI es 12.345.678 y mi código 000123456'` y `'llámame al 987 654 321'`, la salida queda intacta. Con `'soy Luis, DNI 12345678'` sale `'soy Luis, DNI [dni]'`.
- **Afecta a:** DEC-05, D2, S1 y M15.
- **Para cerrarlo:**
  - quitar las dos secciones textuales y no volver a pedir `texto_anonimizado`;
  - dejar solo conteos;
  - comprobar que `grep -n "texto_anonimizado\|recorte\|vacios\|ejemplos" chat-ia/app/docente/page.tsx` no devuelve nada.

### [BLOQUEANTE] A0.1.2 — El PR #3 está en conflicto con `main`, y el `main` local está desactualizado
- **Dónde:** el PR #3 y `origin/main` en el clon local.
- **Qué pasa:**
  - GitHub dice `CONFLICTING/DIRTY` frente a la base `d3ccf19`, que no está en el clon.
  - El informe no lo menciona, y su "Cómo verificar" usa un `main` obsoleto.
- **Cómo reproducir:** `gh pr view 3 --json mergeable,mergeStateStatus,baseRefOid` y `git cat-file -t d3ccf19…`.
- **Afecta a:** la tarea 0.4, M5, M25 y DEC-08.
- **Para cerrarlo:**
  1. `git fetch origin`.
  2. Describir en el informe qué trae `origin/main`.
  3. Integrarlo en `fase-0` sin perder S5, `es_demo` ni `render.yaml`.
  4. Volver a ejecutar `tsc` y `build`.
  5. Mostrar `gh pr view 3` → `MERGEABLE`.

### [MAYOR] A0.1.3 — No hay evidencia de que el usuario no pueda cambiar su propio `rol`
- **Dónde:** `public.perfiles`, cuyas RLS y grants no están en git. Dependen del rol `page.tsx:16`, `login/page.tsx:46` y `docente/page.tsx:46`.
- **Qué pasa:**
  - Según el informe (línea 70), un `update` de `es_demo` con el rol `authenticated` llega al trigger. Eso significa que el usuario puede actualizar su fila de `perfiles`.
  - `es_demo` tiene protección; `rol` no tiene ninguna versionada ni probada.
- **Cómo reproducir:** con el JWT de `prueba@alum.up.edu.pe`, `PATCH /rest/v1/perfiles?user_id=eq.<id>` con `{"rol":"docente"}`. También sirve la prueba en SQL con `set local role authenticated` dentro de `begin … rollback`.
- **Afecta a:** DEC-05 y S3.
- **Para cerrarlo:**
  - pegar el error o las 0 filas afectadas;
  - si el cambio pasa, el hallazgo sube a BLOQUEANTE y hay que agregar la migración `proteger_rol` con su rollback.

### [MAYOR] A0.1.4 — La tarea 0.6 está HECHA sin la evidencia exigida, y el `/login` 500 no se diagnosticó
- **Dónde:** `F0-informe.md:16` y `:27`, y `prompt-ejecucion-cursor.md:332`.
- **Qué pasa:** falta la pregunta de chat con la demo. Tampoco se descartó que el 500 sea una regresión: en 3d24cdf cambiaron `login/page.tsx`, `page.tsx` y `Chat.tsx`.
- **Para cerrarlo:**
  - pegar la causa del 500;
  - mostrar `GET /login` → 200 sobre `next start` y un `POST /api/chat` con la demo que responda texto;
  - si no se puede, dejar 0.6 como PARCIAL o BLOQUEADA.

### [MAYOR] A0.1.5 — El criterio de 0.1 no se puede reproducir desde un estado limpio
- **Qué pasa:** `npm ci` falla siempre con EPERM. El ejecutor usó `npm install` sobre un `node_modules` previo, y no hay CI.
- **Para cerrarlo:**
  - liberar el bloqueo (detener `next dev` u OneDrive) o trabajar en un clon fuera de OneDrive;
  - sobre el árbol integrado con `main`, ejecutar `npm ci`, `npx tsc --noEmit` y `npm run build`;
  - pegar las salidas con su código de salida.

### [MENOR] A0.1.6 — Sangría rota en `route.ts:79`
`de_demo` está indentado 6 espacios en vez de 8.

### [MENOR] A0.1.7 — `de_docente` lo fija la aplicación, no un trigger
A diferencia de `fijar_de_demo`, ningún trigger fija `de_docente`. Queda para la tarea 1.2.

### [MENOR] A0.1.8 — Respaldo vacío
`respaldos/2026-12-02-antes-0.5.sql` pesa 0 bytes. Hay que borrarlo o renombrarlo y dejar escrito que no hay respaldo.

### [MENOR] A0.1.9 — `pendientes-humanos.md` desactualizado
La fila H-08 dice que `.env.produccion` no existe, pero ahora existe.

### [MENOR] A0.1.10 — La migración no es reaplicable
Al `add column` de la migración le falta `if not exists`.

### [MENOR] A0.1.11 — `rotar_demo.ts` rota antes de guardar
Cambia la contraseña en Supabase antes de persistirla en el `.env`.

## Revisión del informe del ejecutor
- **PR presentado como listo:** omite el conflicto con `main` (A0.1.2).
- **0.6 "HECHA":** falta la evidencia exigida, aunque el propio informe lo admite en la línea 27.
- **0.4 "HECHA" en la tabla de tareas:** el propio informe marca BLOQUEADO su criterio. Debería figurar PARCIAL o BLOQUEADA.
- **"Riesgos":** no dice que esta fase agregó el listado textual de "Preguntas que el material no cubre".
- **0.1:** la evidencia de `tsc` no salió de un estado limpio. El informe lo declara.
- Todo lo demás que se pudo comprobar es exacto.

## Pendientes humanos y decisiones
- **H-07b:** a la evidencia pedida hay que agregar el SHA del último deploy de los dos servicios, que debe coincidir con el merge en `main`. Solo se puede aportar después de resolver A0.1.2.
- **H-01b, H-05b y H-06b:** están bien especificados y no bloquean la Fase 0.
- **H-08b, DEC-10 y DEC-11:** son coherentes. Ojo: `prueba@up.edu.pe` es docente en producción y hoy puede leer textos de alumnos (A0.1.1).
- **DEC-05:** la incumple A0.1.1. La falta de confirmación de correo no se reporta.
- **El conflicto del PR** no es un pendiente humano: lo resuelve el ejecutor.

## Instrucciones para la ronda de corrección
1. **A0.1.2:** `git fetch`, describir lo que trae `origin/main`, integrarlo en `fase-0`, resolver los conflictos y dejar el PR en `MERGEABLE`.
2. **A0.1.1:** quitar los textos de la vista docente y dejar solo agregados.
3. **A0.1.3:** probar que `rol` es inmutable con la cuenta de prueba de alumno. Si no lo es, agregar la migración `proteger_rol`.
4. **A0.1.5:** restaurar `node_modules`, liberar el bloqueo de EPERM y ejecutar `npm ci`, `tsc` y `build` sobre el árbol integrado, con sus salidas.
5. **A0.1.4:** diagnosticar el `/login` 500 y hacer la pregunta de chat con la demo, o marcar 0.6 como PARCIAL.
6. Corregir los estados de 0.4 y 0.6 en el informe y en `estado-fases.md`.
7. Opcional: los menores A0.1.6, A0.1.8, A0.1.9, A0.1.10 y A0.1.11. A0.1.7 va en la tarea 1.2.

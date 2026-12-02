# Fase 0 — Auditoría 2 (Claude Opus 5.5)
2026-12-02 · Commit auditado: 25a9101433dd8ed8190f8d5fdb1619ae49e7253b · Rama: fase-0

## Dictamen: RECHAZADA
El código mejoró y se cerraron los dos bloqueantes de la ronda 1:
- la vista docente ya no pide ni muestra textos;
- el PR #3 está `MERGEABLE`/`CLEAN` sobre el `main` real.

Quedan dos problemas que impiden aprobar:
1. **El informe sigue afirmando cosas falsas.** Entre ellas, "0.4 HECHA", que la auditoría 1 ya pidió corregir, y que la vista docente aún muestra «Preguntas sueltas» (A0.2.1, BLOQUEANTE).
2. **La protección del `rol` solo está probada por `UPDATE`.** Además, el ejecutor confirmó que en producción un alumno **podía** hacerse docente, pero no comprobó si alguien lo aprovechó (A0.2.2, MAYOR).

Los dos se corrigen en una ronda corta.

## Batería reproducida
| Comando | Resultado |
|---|---|
| `git rev-parse origin/main origin/fase-0 HEAD` | `d3ccf19…`, `25a9101…`, `25a9101…`. La rama está publicada y el clon ya tiene el `main` real. |
| `gh pr view 3 --json mergeable,mergeStateStatus,baseRefOid,headRefOid,statusCheckRollup` | `MERGEABLE`, `CLEAN`, base `d3ccf19`, head `25a9101`, `statusCheckRollup: []` (no hay CI). |
| `git merge-base --is-ancestor origin/main HEAD` | Código 0: `main` es ancestro de `fase-0`. |
| `git diff --stat 265ca5a b171bbc` | Vacío. El merge `b171bbc` conserva intacto el árbol de la fase. |
| `git diff --name-status --diff-filter=DM d3ccf19 HEAD` | 0 borrados respecto de `main`. Solo hay 13 modificaciones esperadas en `workflow/` y `.gitignore`. |
| `cd chat-ia && npm ci` | **FALLA**: `EPERM: operation not permitted, unlink '…\chat-ia\node_modules\@next\swc-win32-x64-msvc\next-swc.win32-x64-msvc.node'` (errno -4048). `node_modules` es un enlace a `C:\Users\USER\AppData\Local\pluma-ci\node_modules`, y el binario de SWC está en uso por otro proceso. **Efecto colateral de esta auditoría:** el `npm ci` fallido dejó `node_modules` sin `typescript` ni `next` (ver A0.2.3). |
| `npx tsc --noEmit` | NO VERIFICABLE AQUÍ: "This is not the tsc command you are looking for" (falta `typescript` por el fallo anterior). El entorno del auditor no permite `npm install` ni clonar fuera de OneDrive. |
| `npm run build` | NO VERIFICABLE AQUÍ: `"next" no se reconoce como un comando interno o externo`. |
| Evidencia indirecta del build | `.next/BUILD_ID` = `O-ukpuH-1Q5pzdRoZ1Dw3`, generado el 2026-12-02 a las 01:56:03, después de los commits de código (01:52:09). `next.config.ts` no tiene `ignoreBuildErrors`, así que ese build pasó la comprobación de tipos. El bundle `.next/server/app/docente/page.js` contiene "Preguntas fuera del material" y no contiene `texto_anonimizado` ni "Preguntas sueltas": se compiló con el código actual. |
| `npm run lint` / `npm test` | `Missing script`. Llegan con la tarea 1.7 y no son criterio de la Fase 0. |
| `python -I comprobar_*.py` | No hay cambios en `workflow/arquitectura` desde `a6a7062` (`git diff --stat`). Repetí 16 de 35 y todos dan lo mismo que en la ronda 1. Por ejemplo: `openie_lote 1 40` → 182/189 anclados; `161 194` → 149/151; `embeddings` → 194 pasajes, 1084 frases y 804 triples; `grafo_completo` → 1278 nodos y 15869 aristas; `ppr`, `recuperacion`, `filtro_hechos`, `semillas` y `preguntas` → 9 preguntas. Siguen fallando solo `comprobar_grafo.py` (falta `grafo-hechos.json`) y `comprobar_informe_grafo.py` (falta `informe-grafo.md`), que son las obsoletas conocidas de la tarea 1.7. |
| `git ls-files \| grep -c '\.pyc$'` | `0` |
| `git status --short` | Sin seguimiento solo queda el log de esta corrida (`workflow/ejecucion/logs/auditoria-F0-20261202-015723.log`). |
| Búsqueda en el diff `a6a7062..HEAD` de `any`, `@ts-ignore`, `.skip`, `.only`, JWT, `sb_secret_` y `private_key` | Nada nuevo. En el árbol versionado tampoco hay JWT, `sb_secret_` ni `private_key`. |

## Criterios de cierre
| Tarea | Criterio (literal) | Dictamen | Evidencia del auditor |
|---|---|---|---|
| 0.1 | "`npx tsc --noEmit` sin errores y `npm run build` pasa." | NO VERIFICABLE AQUÍ (la evidencia indirecta es favorable) | `route.ts:38` pide `consentimiento_en, rol, es_demo`. No pude ejecutar `tsc` ni `build` (ver la batería). El artefacto `.next` de las 01:56 corresponde al código actual y salió de un `next build` con comprobación de tipos. El informe da solo los códigos de salida, no las salidas. |
| 0.2 | "`git status` limpio de `.pyc`." | CUMPLE | 0 `.pyc` versionados. |
| 0.3 | "`git status` sin archivos sin seguimiento ambiguos." | CUMPLE | No hay PDF en la raíz. `documentacion/pluma-academica.pdf` es el compilado ignorado. Sin seguimiento solo queda el log de la auditoría. |
| 0.4 | "Render despliega desde `main`." | BLOQUEADO (después del merge) | `render.yaml` tiene `branch: main` en los dos servicios. El PR está `MERGEABLE`/`CLEAN` y verificado. El servicio vivo sigue en `francisco` hasta el merge, que DEC-08 condiciona a la aprobación. H-07b está poco especificado (A0.2.4). |
| 0.5 | "La consulta devuelve 0 filas por corregir." | NO VERIFICABLE AQUÍ | El SQL está versionado (`sql/0.5-sesiones-docentes.sql`) y la evidencia del ejecutor es coherente. No tengo credenciales. |
| 0.6 (DEC-09 y prompt) | "…una pregunta de prueba con la demo … que reciba respuesta." | CUMPLE PARCIAL | Las migraciones `es_demo` (ahora con `if not exists`) y `proteger_rol` están versionadas y tienen rollback. La pregunta con la demo se declara ("chat 200, 222 caracteres"), pero no se pegó la salida y no es reproducible aquí. La protección del `rol` cubre solo `UPDATE` (A0.2.2). |

## Hallazgos originales
| ID | Tarea | ¿Corregido en la causa? | Comentario |
|---|---|---|---|
| S5 | 0.1, 0.5 | Sí, en el alcance de la fase | Ya se pide `rol`. `de_docente` todavía lo fija la aplicación (A0.1.7 → tarea 1.2). |
| G5 | 0.2, 0.3 | Sí, en el alcance | Los embeddings grandes van en la tarea 3.3. |
| M5 (rama) | 0.4 | Parcial | El manifiesto es correcto y el PR se puede integrar. Falta pasar el servicio a `main` después del merge. |
| M25 | 0.4 | Parcial | El PR quedó `CLEAN`. Proteger `main` y la CI van en la tarea 1.7 (H-01b). |

### Seguimiento de la auditoría 1
| Hallazgo | Estado | Verificación |
|---|---|---|
| A0.1.1 (textos en la vista docente) | **Cerrado en la página** | `grep` de `texto_anonimizado`, `recorte`, `vacios` y `ejemplos` en `docente/page.tsx` → nada. El bundle compilado tampoco los tiene. La causa en la base (RLS de `turnos`) sigue abierta (A0.2.5). |
| A0.1.2 (conflicto con `main`) | **Cerrado** | `MERGEABLE`/`CLEAN`. `main` es ancestro. El árbol del merge es igual a `265ca5a` y no hay borrados frente a `main`. |
| A0.1.3 (inmutabilidad del `rol`) | **Parcial** | El trigger `perfiles_rol` es correcto para `UPDATE`. No hay evidencia sobre `INSERT` ni `DELETE`, y no se comprobó si la escalada ya se usó (A0.2.2). |
| A0.1.4 (`/login` 500 y chat con la demo) | Declarado, no verificable | No se pegó ninguna salida: solo el resumen "chat 200, 222 caracteres". |
| A0.1.5 (reproducibilidad de `npm ci`) | **Parcial** | Se usó un `node_modules` enlazado fuera de OneDrive, pero `npm ci` en el repo sigue fallando con EPERM. Se dieron los códigos de salida y no las salidas (A0.2.3). |
| A0.1.6, A0.1.8, A0.1.9, A0.1.10 | Cerrados | Están verificados en el diff de `265ca5a` y no existe `respaldos/`. |
| A0.1.11 (`rotar_demo.ts`) | Cerrado, con un detalle | Ver A0.2.6. |
| A0.1.7 | Diferido a la tarea 1.2 | Correcto. |
| Instrucción 6 (estados de 0.4 y 0.6) | **No cerrada en el informe** | `estado-fases.md` se corrigió. `F0-informe.md:14` sigue diciendo "0.4 … HECHA" (A0.2.1). |

## Hallazgos de esta auditoría

### [BLOQUEANTE] A0.2.1 — El informe contiene afirmaciones falsas y contradictorias
- **Dónde:** `workflow/ejecucion/F0-informe.md`, líneas 2, 5, 14, 16, 27 y 90.
- **Qué pasa:** la ronda 2 agregó una sección al final, pero no corrigió el cuerpo. Quedan como verdaderas estas afirmaciones, falsas en `25a9101`:
  - `:14`: "0.4 … **HECHA**". El criterio no se cumple: el propio informe (`:24`) lo marca BLOQUEADO y `estado-fases.md:18` dice `BLOQUEADA_HUMANO`. La auditoría 1 ya lo señaló (instrucción 6).
  - `:90`: "La vista docente todavía muestra «Preguntas sueltas»". Es falso desde `a506ff3`.
  - `:5` y `:27`: "no se pudo … hacer una pregunta de chat: el servidor local responde 500". Lo contradice la fila A0.1.4 (`:104`).
  - `:2`: "Commit del informe: 29fa7e9". Es el de la ronda 1.
  - `:16`: a 0.6 le falta el commit `dbf9b93`.
  - `:72`: la explicación de `npm ci` quedó superada por la de `:105`, y no dice cuál vale.
- **Cómo reproducir:** `git show 25a9101:workflow/ejecucion/F0-informe.md` y comparar esas líneas con `estado-fases.md:18` y con `chat-ia/app/docente/page.tsx`.
- **Afecta a:** la honestidad del informe (regla del auditor: una afirmación falsa en el informe es BLOQUEANTE) y a la tarea 0.4.
- **Para cerrarlo:** reescribir el informe como un documento coherente de la ronda vigente, sin texto viejo:
  - 0.4 como `BLOQUEADA` (después del merge);
  - 0.6 con todos sus commits;
  - sin la frase sobre «Preguntas sueltas»;
  - un solo relato de `/login` y `npm ci`;
  - el commit correcto en la cabecera.

### [MAYOR] A0.2.2 — `proteger_rol` solo cubre `UPDATE`, y no se comprobó si la escalada ya se usó en producción
- **Dónde:** `supabase/migrations/20261202133000_proteger_rol.sql:18-21` (`before update` solo). Las RLS y los grants de `public.perfiles` siguen fuera de git (`grep -ri "create policy"` → nada).
- **Qué pasa:**
  - El ejecutor confirmó (`F0-informe.md:103`) que en producción el `PATCH {"rol":"docente"}` con el JWT de un alumno **respondía 200**. Ese servicio (`francisco`, `59d863a`) mostraba al docente textos de alumnos. Era una escalada real, previa a la fase.
  - El trigger nuevo bloquea el `UPDATE`. Sin embargo, no hay evidencia de que el cliente no pueda llegar al mismo resultado por otra vía: `DELETE` de su fila más un `INSERT` con `rol='docente'`, o un `POST` si la fila no existe. Ningún trigger `before insert` fija `rol`, y la política de `INSERT`/`DELETE` de `perfiles` no se conoce.
  - Tampoco se comprobó si alguna cuenta usó la escalada antes del parche. En H-04, el ejecutor contó 3 docentes en `perfiles`.
- **Cómo reproducir** (con el JWT de `prueba@alum.up.edu.pe` y la clave publicable):
  1. `DELETE /rest/v1/perfiles?user_id=eq.<id>` y luego `POST /rest/v1/perfiles` con `{"user_id":"<id>","rol":"docente"}`.
  2. En el SQL editor: `select policyname, cmd, roles, qual, with_check from pg_policies where schemaname='public' and tablename='perfiles';` y `select privilege_type from information_schema.role_table_grants where table_name='perfiles' and grantee='authenticated';`.
  3. Para buscar una escalada previa: `select count(*) from public.perfiles p join auth.users u on u.id=p.user_id where p.rol='docente' and lower(u.email) not in (select lower(email) from privado.docentes_correo);`. Debe dar 0.
- **Afecta a:** DEC-05 (el cliente no puede elegir ni cambiar su rol), S3 y A0.1.3.
- **Para cerrarlo:**
  - pegar la salida de los pasos 2 y 3;
  - si `authenticated` tiene `INSERT` o `DELETE` sobre `perfiles`, agregar a la migración un `revoke insert, delete on public.perfiles from authenticated` (o un trigger `before insert` que ignore el `rol` del cliente), con su rollback, y pegar el paso 1 fallando;
  - si el paso 3 no da 0, devolver esas cuentas a `alumno` y avisar al responsable: sería un posible acceso indebido a textos de alumnos.

### [MENOR] A0.2.3 — `npm ci` sigue sin poder reproducirse en el repo, y las salidas de `tsc` y `build` no se pegaron
- **Dónde:** `chat-ia/node_modules` (enlace a `AppData\Local\pluma-ci`) y `F0-informe.md:105`.
- **Qué pasa:**
  - `npm ci` falla con EPERM sobre `next-swc.win32-x64-msvc.node`, en uso. Probablemente es el `next start` del puerto 3210 que el informe menciona y no dice haber detenido; no pude listar procesos.
  - El informe da "código 0" sin la salida.
  - El `.next` de las 01:56 respalda que el build pasó, así que no se rebaja el criterio. Pero sigue sin haber una reproducción independiente.
  - **Atención:** mi `npm ci` fallido dejó `node_modules` sin `typescript` ni `next`.
- **Cómo reproducir:** `cd chat-ia && npm ci`.
- **Afecta a:** el criterio 0.1 (verificabilidad) y A0.1.5.
- **Para cerrarlo:**
  1. Detener los procesos `node` de `next`.
  2. Restaurar con `npm ci`.
  3. Preferible: agregar ya un `.github/workflows/ci.yml` mínimo (`npm ci`, `npx tsc --noEmit`, `npm run build` en `chat-ia`), que adelanta una parte de la tarea 1.7, para que el auditor lea el resultado con `gh pr checks 3`.
  4. Si no, pegar la salida completa de los tres comandos en `workflow/ejecucion/logs/`.

### [MENOR] A0.2.4 — H-07b no dice los pasos ni la evidencia que pidió la auditoría 1
- **Dónde:** `pendientes-humanos.md:37`.
- **Qué pasa:**
  - No están los pasos exactos ni la evidencia: el SHA del deploy igual al merge en `main`, `healthCheckPath` y el estado del cron.
  - Según H-07 (OK), el ejecutor ya tiene la API de Render. Entonces este paso no es humano: es un paso del ejecutor después del merge.
- **Para cerrarlo:** reescribir H-07b con:
  - quién lo hace;
  - la llamada a la API o el clic exacto (cambiar la rama a `main` y lanzar un deploy);
  - la evidencia: `GET /v1/services/srv-dc7oa2t9fdbs73bqrob0` con `branch=main`, el último deploy con el SHA del merge y `GET /` → 200;
  - qué se hace con el cron `pluma-etiquetar`, que el manifiesto declara pero no existe.

### [MENOR] A0.2.5 — La causa de A0.1.1 sigue en la base: el docente puede leer `turnos.texto_anonimizado` por la API
- **Dónde:** las RLS de `public.turnos`, que no están en git.
- **Qué pasa:**
  - Hasta `a506ff3`, la página docente leía `texto_anonimizado` de turnos ajenos con la sesión del docente. Por lo tanto, la RLS lo permite, y cualquier docente puede pedirlo directamente a PostgREST.
  - Hoy el rol de docente sale de una lista blanca (`privado.docentes_correo`) y no del dominio. Por eso no se rompe la condición de DEC-05 en esta fase, y esto no se clasifica más alto.
  - Mientras no se haga el merge, el servicio vivo (`59d863a`) sigue mostrando textos.
- **Afecta a:** S3, DEC-05 y las tareas 1.2 y 1.4.
- **Para cerrarlo (Fase 1):**
  - en la tarea 1.2, quitar al docente el `select` sobre `turnos` **antes** o **a la vez** que se asigna el rol por dominio;
  - dejarlo anotado en `estado-fases.md` como observación de 1.2;
  - hacer el merge pronto, una vez aprobada la fase, para retirar la vista textual en vivo.

### [MENOR] A0.2.6 — `rotar_demo.ts` no restaura la contraseña si `fetch` lanza una excepción
- **Dónde:** `scripts/rotar_demo.ts:22-32` y `scripts/cuentas.ts:97`.
- **Qué pasa:** si falla la red, `api()` lanza una excepción en vez de devolver un estado. Entonces el `.env` queda con una contraseña nueva que Supabase nunca recibió.
- **Para cerrarlo:** envolver la llamada en `try/catch` y restaurar `anterior` también en ese caso.

### [MENOR] A0.2.7 — `proteger_rol` se aplicó en producción sin dejarlo en las decisiones
- **Dónde:** `decisiones.md:72` (DEC-10: "Las demás migraciones … solo se aplican a producción cuando la fase quede APROBADA") y `:74` (solo menciona `es_demo`).
- **Qué pasa:** aplicarla fue razonable, porque cierra una escalada real. Pero no está registrado, igual que pasa con la vulnerabilidad confirmada.
- **Para cerrarlo:** agregar a DEC-10 o DEC-11 una línea que diga:
  - fecha y motivo;
  - que se confirmó la escalada con el `PATCH` 200;
  - dónde está el rollback (`supabase/rollback/20261202133000_proteger_rol.sql`).

### [MENOR] A0.2.8 — `estado-fases.md` dice más de lo demostrado
`estado-fases.md:20` dice "El rol ya no se puede cambiar". Con la evidencia actual, solo está demostrado para `UPDATE` (A0.2.2).

## Revisión del informe del ejecutor
- **Falsas o desactualizadas:** las líneas 2, 5, 14, 16, 27, 72 y 90 (A0.2.1).
- **Sin evidencia pegada:**
  - A0.1.4: no hay salida del `GET /login` ni del `POST /api/chat`;
  - A0.1.5: hay códigos de salida, pero no salidas;
  - A0.1.3: no se muestra la respuesta 400 del segundo `PATCH`.

  No las doy por falsas: el `.next` respalda el build. Pero no son reproducibles.
- **Verificadas y exactas:**
  - `origin/main` = `d3ccf19`, que revierte `91e0b28`;
  - el merge conserva el árbol;
  - `gh pr view 3` → `MERGEABLE`/`CLEAN`;
  - el `grep` vacío en `docente/page.tsx`;
  - los cambios de los menores A0.1.6, A0.1.9, A0.1.10 y A0.1.11.
- **No declarado:** en `25a9101` el ejecutor modificó `workflow/ejecucion/auditar.sh` (2 líneas que amplían `Edit`/`Write` a variantes de ruta del mismo directorio). Es inocuo, pero toca el arnés del auditor y debería mencionarse.

## Pendientes humanos y decisiones
- **H-07b:** insuficiente (A0.2.4). Es la única dependencia del criterio 0.4. Con esos pasos bien escritos, 0.4 puede quedar BLOQUEADO hasta después del merge sin impedir la aprobación.
- **H-01b, H-05b y H-06b:** bien especificados. No pertenecen a la Fase 0.
- **H-08b, DEC-10 y DEC-11:** coherentes, salvo que falta registrar `proteger_rol` en producción (A0.2.7).
- **DEC-05:**
  - la vista docente ya cumple: solo conteos (la supresión k ≥ 5 es la tarea 1.4);
  - que el cliente no pueda cambiar su rol está demostrado solo para `UPDATE` (A0.2.2);
  - la falta de confirmación de correo no se reporta, como manda DEC-05.

## Instrucciones para la ronda de corrección
1. **A0.2.2:** pegar `pg_policies` y los grants de `perfiles` para `authenticated`, y la consulta de docentes fuera de la lista blanca.
   - Si existe la vía `INSERT`/`DELETE`, cerrarla con una migración y su rollback, y pegar el intento fallido con el JWT de `prueba@alum.up.edu.pe`.
   - Si hay docentes fuera de la lista, devolverlos a `alumno` y avisar al responsable.
2. **A0.2.1:** reescribir `F0-informe.md` como documento coherente de la ronda 3 (0.4 BLOQUEADA hasta después del merge, 0.6 con `dbf9b93`, sin frases superadas). Pegar las salidas reales de A0.1.3, A0.1.4 y A0.1.5, o recortes con la línea de estado.
3. **A0.2.3:**
   - detener los procesos `next` y restaurar `chat-ia/node_modules` (quedó roto por el `npm ci` de esta auditoría);
   - preferible: agregar un `ci.yml` mínimo (`npm ci`, `tsc --noEmit`, `build`) y dejar el check en verde en el PR #3;
   - si no, guardar la salida completa en `workflow/ejecucion/logs/`.
4. **A0.2.4:** reescribir H-07b con los pasos, quién lo hace y la evidencia (rama, SHA del deploy igual al merge y health 200) y decidir qué pasa con el cron.
5. **A0.2.7 y A0.2.8:** registrar `proteger_rol` en DEC-10/11 y ajustar la nota de 0.6 en `estado-fases.md`.
6. **A0.2.5:** anotar en `estado-fases.md` (1.2) que la RLS de `turnos` para el docente se cierra antes o junto con el rol por dominio. Sin cambios de código en esta fase.
7. Opcional: A0.2.6.

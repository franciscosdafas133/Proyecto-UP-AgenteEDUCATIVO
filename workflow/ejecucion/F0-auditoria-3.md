# Fase 0 — Auditoría 3 (Claude Opus 5.5)
2026-12-02 · Commit auditado: 6ceb249963d415b36dac3385cc86243f46577696 · Rama: fase-0

## Dictamen: APROBADA CON PENDIENTES HUMANOS
Se cerraron todos los hallazgos de la ronda 2:
- el informe ya es un relato único y coherente;
- el `rol` queda protegido contra `UPDATE`, `INSERT` y `DELETE`, con migración, rollback y respuestas 400/403;
- la CI de GitHub reproduce en limpio `npm ci`, `tsc --noEmit` y `next build` sobre el commit auditado.

No quedan hallazgos `BLOQUEANTE` ni `MAYOR`. El único criterio sin cerrar es 0.4 ("Render despliega desde `main`"). Por diseño (DEC-08), solo puede cumplirse **después** del merge. H-07b ya dice quién lo hace, qué llamada usa y qué evidencia entrega. Se puede hacer merge. La evidencia de H-07b debe quedar en el informe antes de cerrar la Fase 1.

## Batería reproducida
| Comando | Resultado |
|---|---|
| `git rev-parse HEAD origin/fase-0 origin/main` | `6ceb249…`, `6ceb249…`, `d3ccf19…`. La rama publicada coincide con el commit auditado. |
| `gh pr view 3 --json mergeable,mergeStateStatus,baseRefOid,headRefOid,statusCheckRollup,state` | `OPEN`, `MERGEABLE`, `CLEAN`, base `d3ccf19`, head `6ceb249`. Dos checks `CI / compilar`, ambos `SUCCESS` (eventos `pull_request` y `push`, `headSha` = `6ceb249`). |
| `gh run view 46830057704 --log` (CI en `ubuntu-latest`, Node 22) | `npm ci`: "added 167 packages" (avisa de la CVE de `next@15.5.4`, ya anotada como deuda). `npx tsc --noEmit`: sin salida y el paso siguiente arranca, así que el código de salida es 0. `npm run build`: "✓ Compiled successfully", "Linting and checking validity of types", "✓ Generating static pages (11/11)" y la tabla de rutas (`/`, `/api/chat`, `/api/consentimiento`, `/api/etiquetar`, `/auth/callback`, `/auth/salir`, `/docente`, `/login`). **Es la reproducción limpia e independiente del criterio 0.1.** |
| `npm ci --prefix chat-ia` (local) | **FALLA por el entorno**, igual que en la ronda 2: `EPERM … unlink '…\chat-ia\node_modules\@next\swc-win32-x64-msvc\next-swc.win32-x64-msvc.node'` (errno -4048). Es el binario de SWC bloqueado dentro de OneDrive, no un defecto del código: la CI instala sin error. |
| `npx tsc --noEmit -p chat-ia` (local) | NO VERIFICABLE AQUÍ: "This is not the tsc command you are looking for". El `node_modules` local no tiene `.bin` (`chat-ia/node_modules/.bin/*` → sin archivos). Lo cubre la CI. |
| `npm run build` / `npm run lint` / `npm test` (local) | NO VERIFICABLE AQUÍ: el entorno no tiene `next` instalado. `lint` y `test` no existen todavía (llegan con la tarea 1.7) y no son criterio de la Fase 0. |
| `workflow/ejecucion/logs/f0-ronda3-build.txt` | Salida completa de `next build` del ejecutor, con `BUILD_EXIT=0` y la misma tabla de rutas que la CI. |
| `git diff --stat 0fd1515 HEAD -- workflow/arquitectura chat-ia` | Desde la ronda 1, el recuperador no cambió. En `chat-ia` solo cambiaron `route.ts` (1 línea) y `docente/page.tsx`. |
| `python -I …/comprobar_grafo_completo.py` | `grafo completo nodos=1278 aristas=15869 llm=gemini-3.5-flash embeddings=gemini-embedding-001` |
| `python -I …/comprobar_embeddings.py` | `embeddings modelo gemini-embedding-001 dim 768; pasajes 194 frases 1084 triples 804` |
| `python -I …/comprobar_ppr.py` | `ranking de 9 preguntas, damping 0.5` |
| `python -I …/comprobar_recuperacion.py` | `recuperacion de 9 preguntas, qa_top_k 5` |
| `python -I …/comprobar_filtro_hechos.py` | `filtro de 9 preguntas, maximo 4` |
| `python -I …/comprobar_sinonimia.py` | `sinonimia: 13778 aristas con umbral 0.8` |
| `python -I …/comprobar_grafo.py` | `FileNotFoundError … extraido\grafo-hechos.json`. Es una de las dos comprobaciones obsoletas ya conocidas (tarea 1.7). No es regresión: el recuperador no cambió. |
| `git ls-files "*.pyc" "*__pycache__*" "*.tsbuildinfo"` | Vacío. |
| `git ls-files "*.pdf" documentacion` | Solo `documentacion/pluma-academica.tex` y `…/material/fuente/material-nivelacion-2026-1.pdf`. No hay PDF en la raíz. |
| `git status --short` | Sin seguimiento solo queda el log de esta auditoría (`logs/auditoria-F0-20261202-020821.log`). |
| `git diff --name-status --diff-filter=DM d3ccf19 HEAD` | 0 borrados frente a `main`. Las mismas 13 modificaciones esperadas en `workflow/` y `.gitignore` que en la ronda 2. |
| `git diff 25a9101 HEAD -G "(sb_secret_\|private_key\|eyJhbGci\|@ts-ignore\|: any\b\|\.skip\(\|\.only\()" --name-only` | Solo `F0-auditoria-2.md`, que menciona esos patrones como texto. No hay secretos, `any`, `@ts-ignore`, `skip` ni `only` nuevos en el código. |

## Criterios de cierre
| Tarea | Criterio (literal) | Dictamen | Evidencia del auditor |
|---|---|---|---|
| 0.1 | "`npx tsc --noEmit` sin errores y `npm run build` pasa." | CUMPLE | `route.ts:38` pide `consentimiento_en, rol, es_demo`. En la CI de GitHub sobre `6ceb249`, `tsc --noEmit` y `next build` (con comprobación de tipos) pasan en un `npm ci` limpio. Leí el log de la corrida. En local no se puede reproducir por el EPERM de OneDrive. |
| 0.2 | "`git status` limpio de `.pyc`." | CUMPLE | 0 `.pyc`, `__pycache__` y `tsbuildinfo` versionados. |
| 0.3 | "`git status` sin archivos sin seguimiento ambiguos." | CUMPLE | No hay PDF en la raíz y se versiona el `.tex`. Sin seguimiento solo queda el log del auditor. |
| 0.4 | "Render despliega desde `main`." | BLOQUEADO (después del merge, H-07b) | `render.yaml` tiene `branch: main` en el servicio web y en el cron. El PR #3 está `MERGEABLE`/`CLEAN` con la CI en verde. El servicio vivo seguirá en `francisco` hasta el merge, que DEC-08 condiciona a esta aprobación. H-07b ya dice quién lo hace, cuál es la llamada (`PATCH /v1/services/srv-dc7oa2t9fdbs73bqrob0`) y qué evidencia se entrega (rama, SHA del deploy igual al del merge, `GET /` → 200, id del cron). |
| 0.5 | "La consulta devuelve 0 filas por corregir." | NO VERIFICABLE AQUÍ (la evidencia del ejecutor es coherente) | `sql/0.5-sesiones-docentes.sql` es correcto: hace `select`, `update` y `count` en una transacción y solo toca sesiones de `user_id` con `rol='docente'`. El resultado declarado (0 antes y 0 después, con `sesiones` vacía) es consistente con `0.5-restaurar.sql`. No tengo credenciales de Supabase. |
| 0.6 (DEC-09 y prompt) | La cuenta demo y las cuentas de prueba existen, la demo recibe respuesta y el cliente no puede elegir ni cambiar su rol. | CUMPLE (código y evidencia) · NO VERIFICABLE AQUÍ contra la base | Las migraciones `es_demo`, `proteger_rol` y `cerrar_rol_cliente` tienen rollback. `es_demo` está protegido por un trigger, y `de_demo` lo copia la base. `cerrar_rol_cliente` revoca `INSERT`/`DELETE`/`TRUNCATE` a `authenticated` y `anon`, y fija el `rol` en `before insert` desde la lista blanca. El informe pega las respuestas de PostgREST: `PATCH` → 400 `P0001`, `DELETE`/`POST` → 403 `42501`. Son exactamente los códigos que producen un `raise exception` y un `revoke`. Docentes fuera de la lista: 0. |

## Hallazgos originales
| ID | Tarea | ¿Corregido en la causa? | Comentario |
|---|---|---|---|
| S5 | 0.1, 0.5 | Sí, en el alcance de la fase | Se pide `rol` y el build pasa. `de_docente` todavía lo fija la aplicación (`route.ts:69,78`). Queda para la tarea 1.2 (A0.1.7), como ya hace `de_demo` con un trigger. |
| G5 | 0.2, 0.3 | Sí, en el alcance | Los cachés están ignorados y fuera del índice. El PDF duplicado se borró. Los embeddings grandes son la tarea 3.3. |
| M5 (rama) | 0.4 | Parcial, por diseño | El manifiesto es correcto. Pasar el servicio a `main` es el paso posterior al merge (H-07b). |
| M25 | 0.4 | Parcial, adelantado | Hay una CI mínima en verde en el PR (`ci.yml`). Lint, pruebas, Python, gitleaks y la protección de `main` siguen en la tarea 1.7 (H-01b). |

### Seguimiento de la auditoría 2
| Hallazgo | Estado | Verificación |
|---|---|---|
| A0.2.1 (informe falso) | **Cerrado** | `F0-informe.md` es un relato único de la ronda 3. 0.4 figura como `BLOQUEADA_HUMANO` (`:14`), 0.6 lista `22d0c2b, f5a01f7, dbf9b93, 453a157` (`:16`), ya no aparece «Preguntas sueltas» y hay un solo relato de `/login` (`:84`) y de `npm ci` (`:43`). La cabecera remite al commit del informe. No encontré afirmaciones falsas. |
| A0.2.2 (`rol` por `INSERT`/`DELETE`) | **Cerrado** | `supabase/migrations/20261202141000_cerrar_rol_cliente.sql:4-5` revoca, y `:7-33` contiene `privado.fijar_rol`, `before insert` y `security definer` con `search_path ''`. Las salidas 400/403 están pegadas (`F0-informe.md:97-101`) y el conteo de docentes fuera de la lista es 0. DEC-11 registra que la escalada (`PATCH` 200) se confirmó y que no se usó. |
| A0.2.3 (`npm ci` y salidas) | **Cerrado** | Hay `ci.yml` con el check en verde sobre el head del PR y `f0-ronda3-build.txt` con la salida completa. El EPERM local es del entorno (ver A0.3.4). |
| A0.2.4 (H-07b) | **Cerrado** | `pendientes-humanos.md:37-41` dice quién, la llamada, la evidencia y qué pasa con el cron. |
| A0.2.5 (RLS de `turnos` para el docente) | Diferido a 1.2, anotado | `estado-fases.md:22`. Ver la observación de la sección "Pendientes humanos y decisiones". |
| A0.2.6 (`rotar_demo.ts`) | **Cerrado** | `scripts/rotar_demo.ts:24-34`: el `try/catch` restaura `anterior` y sale con 1. |
| A0.2.7 (`proteger_rol` sin registrar) | **Cerrado** | `decisiones.md:80` (DEC-11). |
| A0.2.8 (`estado-fases` exagerado) | **Cerrado** | `estado-fases.md:20` distingue 400 (`UPDATE`) de 403 (`INSERT`/`DELETE`). |

## Hallazgos de esta auditoría

### [MENOR] A0.3.1 — El rollback de `cerrar_rol_cliente` no devuelve los permisos a `anon`
- **Dónde:** `supabase/migrations/20261202141000_cerrar_rol_cliente.sql:5` frente a `supabase/rollback/20261202141000_cerrar_rol_cliente.sql:7-8`.
- **Qué pasa:** la migración revoca permisos a `authenticated` **y** a `anon`, pero el rollback solo restaura los de `authenticated`. No es un riesgo, porque deja la base más cerrada. Pero el rollback no devuelve el estado anterior, que es lo que promete `como-revertir.md`.
- **Cómo reproducir:** leer los dos archivos.
- **Afecta a:** la reversibilidad de 0.6.
- **Para cerrarlo:** agregar al rollback la línea equivalente para `anon`, o escribir en el rollback que lo de `anon` no se restaura a propósito.

### [MENOR] A0.3.2 — Falta probar un alta nueva después de `fijar_rol`, y las políticas se resumieron en vez de pegarse
- **Dónde:** `F0-informe.md:86` y `:95-101`.
- **Qué pasa:**
  - `fijar_rol` cambia el camino de registro en producción: ahora cada `INSERT` en `perfiles`, incluido el de `privado.alta_perfil`, pasa por el trigger. Las pruebas pegadas usan cuentas ya existentes. No hay evidencia de que un registro nuevo siga creando su perfil. Por lectura del código debería funcionar (todo es `security definer` y la fila de `auth.users` ya existe), pero no está demostrado.
  - La ronda 2 pidió pegar `pg_policies` con `qual` y `with_check`. El informe da solo los nombres y comandos en prosa.
- **Afecta a:** 0.6 y la regresión del registro.
- **Para cerrarlo (puede ir en la tarea 1.2):** registrar una cuenta desechable `@alum.up.edu.pe`, comprobar `perfiles.rol='alumno'` y borrarla con la Admin API. Pegar la salida literal de `pg_policies` (`policyname, cmd, roles, qual, with_check`).

### [MENOR] A0.3.3 — Los logs de la ronda 3 están en UTF-16 y git los trata como binarios
- **Dónde:** `workflow/ejecucion/logs/f0-ronda3-tsc.txt` y `f0-ronda3-build.txt` (`git diff --stat` muestra `Bin`).
- **Qué pasa:** se generaron con la redirección de PowerShell. No se pueden revisar con `git diff` ni `grep`.
- **Para cerrarlo:** guardarlos en UTF-8 (`Out-File -Encoding utf8`, o redirigir desde bash) en las próximas fases.

### [MENOR] A0.3.4 — `node_modules` local sigue sin poder instalarse dentro de OneDrive, y la CI no compila `scripts/`
- **Dónde:** `chat-ia/node_modules` y `.github/workflows/ci.yml:10-12` (`working-directory: chat-ia`).
- **Qué pasa:**
  - `npm ci` local falla con EPERM sobre el binario de SWC. **Efecto colateral de esta auditoría:** el intento fallido pudo dejar `node_modules` aún más incompleto (ya no tenía `.bin`).
  - `scripts/rotar_demo.ts` y `scripts/cuentas.ts` no los compila nadie: ni la CI ni `tsconfig` de `chat-ia`.
- **Para cerrarlo:** restaurar `node_modules` antes de seguir trabajando en local. En la tarea 1.7, incluir `scripts/` en `tsc` (o en un `tsconfig` propio dentro de la CI).

## Revisión del informe del ejecutor
- **Verificadas y exactas:**
  - `origin/main` = `d3ccf19`, `main` es ancestro de `fase-0` y el PR #3 está `MERGEABLE`/`CLEAN`;
  - la CI está en verde y la definen `npm ci`, `tsc` y `build`;
  - hay 0 `.pyc`;
  - no hay PDF en la raíz;
  - el `try/catch` de `rotar_demo.ts`;
  - las migraciones y rollbacks declarados existen;
  - los commits de 0.6 son correctos;
  - DEC-11 registra la escalada y su cierre;
  - H-07b está bien especificado.
- **Coherentes, pero no reproducibles aquí (sin credenciales):** el login de las tres cuentas, la respuesta del chat con la demo (`:77-82`), los códigos 400/403 del `rol` y los conteos de 0.5 y de docentes fuera de la lista. Los códigos de error son los que corresponden a la migración (`P0001` → 400 y `42501` → 403). El informe no se contradice en ningún punto.
- **Afirmaciones falsas:** ninguna.
- **Sin declarar:** nada relevante. En esta ronda `auditar.sh` no se tocó.

## Pendientes humanos y decisiones
- **H-07b (criterio 0.4):** suficiente. Lo ejecuta el ejecutor después del merge y no bloquea la aprobación. La evidencia pedida (rama `main`, SHA del deploy igual al del merge, `GET /` → 200 e id del cron) demuestra el criterio. Debe quedar anotada en `F0-informe.md` o en `estado-fases.md` y la revisará el auditor de la Fase 1.
- **H-01b, H-05b y H-06b:** bien especificados. Pertenecen a las tareas 1.7 y 1.6, no a esta fase.
- **H-08b:** cerrado (DEC-11).
- **DEC-05:**
  - el cliente no puede elegir ni cambiar su `rol` por ninguna de las tres vías de la tabla, y ahora el `rol` lo fija la base al insertar;
  - la vista docente (`docente/page.tsx`) muestra solo conteos por semana y tema, errores y "fuera del material", sin textos ni identidades. La supresión k ≥ 5 es la tarea 1.4;
  - la falta de confirmación de correo no se reporta, como manda DEC-05.
- **Observación para 1.2 (no rechaza esta fase):** la RLS de `turnos` todavía deja al docente leer `texto_anonimizado` por PostgREST (A0.2.5). Sin confirmación de correo, alguien podría registrarse con un correo que esté en `privado.docentes_correo` pero aún no tenga cuenta, y quedaría como docente. Hoy el riesgo es latente: la fase no lo introdujo, no hay alumnos reales (`sesiones` tenía 0 filas) y el piloto no se abre hasta la puerta de la Fase 1. En 1.2, **antes** de asignar el rol por dominio, hay que:
  1. quitar el `select` de `turnos` al docente;
  2. comprobar `select count(*) from privado.docentes_correo d where not exists (select 1 from auth.users u where lower(u.email)=lower(d.email));`.
- **DEC-10 y DEC-11:** coherentes con lo aplicado en producción y con sus rollbacks.

## Instrucciones para la ronda de corrección
No hace falta otra ronda de corrección. Lo que sigue es lo que queda después de la aprobación, en orden:

1. **Merge del PR #3** (DEC-08), cuando la CI esté en verde.
2. **H-07b:** pasar `srv-dc7oa2t9fdbs73bqrob0` a `main`, desplegar el SHA del merge, crear el cron `pluma-etiquetar` y anotar la evidencia (rama, SHA en vivo, `GET /` → 200 e id del cron) en `F0-informe.md` y en la fila 0.4 de `estado-fases.md`. Hasta que esté, 0.4 sigue `BLOQUEADA` y la Fase 1 no puede cerrarse.
3. Restaurar `chat-ia/node_modules` en local (A0.3.4).
4. Opcionales, pueden ir con la tarea 1.2 o 1.7:
   - A0.3.1: rollback de `anon`;
   - A0.3.2: alta nueva y `pg_policies` literal;
   - A0.3.3: logs en UTF-8;
   - A0.3.4: compilar `scripts/` en la CI.

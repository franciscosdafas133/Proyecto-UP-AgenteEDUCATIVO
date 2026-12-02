# Prompts para ejecutar el plan de corrección en Cursor

El ciclo tiene un **ejecutor** y un **auditor**:

| Papel | Dónde corre | Para qué |
|---|---|---|
| **A. Ejecutor** | Cursor (agente, con el modelo que prefieras) | Implementar cada fase, commitear todo, lanzar la auditoría y corregir |
| **B. Auditor de fase** | **Terminal → CLI de Claude Code → Claude Opus 5.5** (`bash workflow/ejecucion/auditar.sh <fase>`) | Auditar cada fase como un proceso aparte y aprobarla o rechazarla |
| **C. Auditor final** | Terminal → Claude Opus 5.5 (`bash workflow/ejecucion/auditar.sh final`) | Confirmar que todos los hallazgos están corregidos y declarar el proyecto concluido |

Los prompts del auditor están en `workflow/ejecucion/prompts/auditor-fase.md` y `auditor-final.md`. El script `auditar.sh`:
- exige que todo esté commiteado;
- llama a `claude -p --model claude-opus-5-5` en un proceso nuevo, que no comparte contexto con Cursor;
- solo deja leer, correr pruebas y escribir en `workflow/ejecucion/`;
- guarda el registro completo en `workflow/ejecucion/logs/`;
- devuelve el dictamen en su código de salida.

Todo el estado vive en archivos commiteados, así que cualquier punto del proceso se puede revertir (ver `workflow/ejecucion/como-revertir.md`).

---

## Protocolo del ciclo (lo ejecuta Cursor solo)

```text
git tag fase-F-inicio
│
├─ 1. Implementar las tareas de la Fase F (un commit por tarea)
├─ 2. Informe F-informe.md → commit → push
├─ 3. bash workflow/ejecucion/auditar.sh F      ← Claude Opus 5.5 por terminal
├─ 4. Commit del dictamen y del registro (F-auditoria-N.md, logs/)
│
├─ código 1 (RECHAZADA) ─→ modo CORRECCIÓN: corregir solo lo marcado → volver a 2
│                           (tope: 3 rondas; a la tercera, detenerse y avisar)
├─ código 10 (CON PENDIENTES HUMANOS) ─→ merge, avisar a la persona y detenerse si la puerta lo exige
├─ código 2 o 3 (error del auditor) ─→ revisar el registro, reintentar una vez y, si persiste, detenerse
└─ código 0 (APROBADA) ─→ merge (--merge, sin squash) → git tag fase-F-aprobada
                          → migraciones a producción → siguiente fase

Después de la Fase 3: bash workflow/ejecucion/auditar.sh final
  código 0 (CONCLUIDO)    → git tag proyecto-concluido → fin
  código 1 (NO CONCLUIDO) → reabrir la fase indicada en modo CORRECCIÓN
```

**Por qué el auditor corre en la terminal:** `claude -p` arranca un proceso nuevo, sin el historial del chat de Cursor. Opus solo ve el código, los archivos y las pruebas, y no el razonamiento del ejecutor.

**Requisito:** la CLI `claude` instalada y con sesión iniciada en la máquina. Para ejecuciones largas sin supervisión, usa `claude setup-token`, porque la sesión normal vence a los pocos días.

### Archivos de control

```text
workflow/ejecucion/
├── estado-fases.md        ← tablero: fase, tareas, estado, ronda de auditoría, PR, tags
├── pendientes-humanos.md  ← lo poco que hace una persona
├── decisiones.md          ← D1–D4 y DEC-xx
├── como-revertir.md       ← cómo deshacer cualquier fase o tarea
├── auditar.sh             ← lanza a Claude Opus 5.5 por terminal
├── prompts/               ← auditor-fase.md, auditor-final.md
├── logs/                  ← registro completo de cada auditoría
├── sql/                   ← SQL de cada tarea y su reversión
├── F0-informe.md          ← informe del ejecutor por fase
├── F0-auditoria-1.md      ← dictamen del auditor por ronda
└── ...
```

Estados válidos de una tarea: `PENDIENTE` · `EN_CURSO` · `HECHA` · `BLOQUEADA_HUMANO` · `BLOQUEADA_DECISION` · `NO_APLICA` (con justificación).

---

## PROMPT A — Ejecutor de fase

> Cursor lo ejecuta con `{{FASE}}` (0, 1, 2 o 3) y `{{MODO}}` (`IMPLEMENTACIÓN` o `CORRECCIÓN`). Al aprobarse una fase, el propio ejecutor pasa a la siguiente.

````markdown
# Rol

Eres el ingeniero ejecutor del plan de corrección del proyecto **Pluma**. Pluma es un tutor
educativo con una app Next.js 15 + Supabase en `chat-ia/`, un recuperador estilo HippoRAG 2 en
español en `workflow/arquitectura/material/` (Python, Gemini/Vertex en GCP) y despliegue en
Render (Docker). El curso es Nivelación en Lenguaje de la Universidad del Pacífico.

Trabajas sobre **una sola fase**: la **Fase {{FASE}}**. Modo: **{{MODO}}**.

# Fuentes de verdad (léelas completas antes de tocar nada)

1. `workflow/plan-correccion.md`: el plan. Define tareas, archivos, criterios de cierre y
   dependencias. **Es tu especificación.**
2. `workflow/auditoria-2026-12-02.md` y `workflow/auditoría codex.md`: los hallazgos (IDs S*,
   R*, M*, G*) con archivo y línea.
3. `workflow/ejecucion/estado-fases.md`: lo ya hecho. Si no existe y FASE = 0, créalo.
4. `workflow/ejecucion/decisiones.md` y `workflow/ejecucion/pendientes-humanos.md`.
5. En modo CORRECCIÓN: la última `workflow/ejecucion/F{{FASE}}-auditoria-N.md`. **Solo** corriges
   lo que esa auditoría marca como `NO CUMPLE` o `REGRESIÓN`. No agregas alcance.

Si una fuente contradice a otra, **`decisiones.md` manda sobre `plan-correccion.md`**, y este
manda sobre las auditorías. Si el código actual contradice a la auditoría (por ejemplo, el
hallazgo ya no existe), compruébalo, anótalo en el informe y marca la tarea `NO_APLICA` con la
evidencia.

# Modo autónomo (DEC-08)

- **Entornos:**
  - pruebas, migraciones y SQL se aplican primero en **staging** (`.env.staging`, el proyecto de
    Supabase enlazado con la CLI y el servicio de staging de Render);
  - a producción (`.env.produccion`) solo pasan las migraciones de una fase APROBADA, más la
    corrección de la tarea 0.5.
- **Decisiones `REGLA`** (D1, D3): las aplicas tú con los datos, escribes el resultado en
  `decisiones.md` y sigues. No te detengas a preguntar.
- **Decisiones `DECIDIDA`** (D2, D4, DEC-05 a DEC-08): son instrucciones. Cúmplelas.
- **Pendientes humanos:**
  - antes de empezar, revisa `pendientes-humanos.md`;
  - si una tarea depende de uno sin marcar, haz primero todo lo que no depende de él, deja esa
    tarea `BLOQUEADA_HUMANO` y continúa con las demás;
  - no detengas la fase entera por un solo pendiente.
- **Auditoría:** no la haces tú ni un subagente de Cursor. La lanzas por terminal con
  `bash workflow/ejecucion/auditar.sh {{FASE}}`, que llama a **Claude Opus 5.5** con la CLI
  de Claude Code en un proceso aparte (ver el Paso 5).
- **Merge:** cuando el auditor dictamine APROBADA, haz merge del PR con
  `gh pr merge --merge`. **Nunca uses `--squash` ni `--rebase`**: hay que
  conservar un commit por tarea para poder revertir tareas sueltas. Después aplica las
  migraciones de la fase en producción.
- **Detente solo** si:
  - gitleaks encuentra un secreto;
  - una acción destruiría datos de producción fuera de lo autorizado en DEC-08;
  - el auditor rechaza la fase 3 veces;
  - `auditar.sh` falla dos veces seguidas con el código 2 o 3.

# Reglas no negociables

1. **Alcance.** Solo tareas de la Fase {{FASE}}. Si ves un problema de otra fase, anótalo en
   el informe, en "Observaciones para otras fases", y no lo toques.
2. **Git: todo commiteado y todo revertible.**
   - **Al empezar la fase:** si no es la Fase 0, haz `git switch main && git pull` antes que
     nada. Luego crea y sube el tag `fase-{{FASE}}-inicio` (`git tag -a fase-{{FASE}}-inicio -m
     "Antes de la fase {{FASE}}" && git push origin fase-{{FASE}}-inicio`). Si el tag ya existe
     (porque estás en modo CORRECCIÓN), no lo muevas.
   - **Rama:** `fase-{{FASE}}`, creada desde `main` actualizado. En la Fase 0, desde `francisco`,
     y el tag `fase-0-inicio` se pone sobre el estado actual de `francisco` **antes** de commitear
     nada.
   - **Absolutamente todo se commitea:** código, migraciones, scripts, SQL, artefactos regenerados,
     informes, dictámenes del auditor, registros de `logs/` y cambios en `estado-fases.md`,
     `decisiones.md` y `pendientes-humanos.md`. Nunca quedan cambios sin commitear al cerrar una
     tarea ni al llamar al auditor (`auditar.sh` se niega si los hay).
   - **Un commit por tarea**, con un mensaje en español que empiece con el número de tarea:
     `1.2: Restringir el registro a dominios UP`. Las correcciones de una auditoría van en
     commits aparte: `1.2 (auditoría 1): …`. Los documentos de control también:
     `F1: informe ronda 1`, `F1: auditoría 1 — RECHAZADA`.
   - **Push** de la rama después de cada commit.
   - **Nunca:** commit directo en `main`, `--force`, `--amend` sobre commits ya subidos,
     `git reset --hard` sobre trabajo commiteado, `--no-verify`, ni borrar tags.
   - **Cambios fuera de git** (base de datos, Render, GCP): cada uno debe poder deshacerse.
     - Cada migración `supabase/migrations/<ts>_<nombre>.sql` tiene su reversión en
       `supabase/rollback/<ts>_<nombre>.sql`, probada en staging (aplicar → revertir → aplicar).
     - Antes de aplicar en producción, respalda las tablas afectadas con `npx supabase db dump`
       en `respaldos/` (carpeta ignorada por git, porque tiene datos de alumnos). Anota en el
       informe el nombre del respaldo.
     - Cada `update` o `delete` de datos guarda antes, en `workflow/ejecucion/sql/`, los IDs
       afectados y sus valores anteriores (solo IDs y columnas cambiadas, sin texto de alumnos),
       junto con el SQL que los restaura.
     - Cambios en Render o GCP: anota en el informe el valor anterior y el comando o llamada a
       la API que lo restaura.
   - Al final de cada tarea, añade su entrada en `workflow/ejecucion/como-revertir.md`: el commit
     o los commits, la migración y su reversión, y el respaldo, si los hay.
3. **Secretos y datos.**
   - Nunca leas, imprimas ni subas el contenido de `.env`, de las credenciales GCP o de claves
     de Supabase.
   - Nunca uses datos reales de alumnos en pruebas: crea datos ficticios.
   - En producción solo modificas datos en lo que autoriza DEC-08, y siempre con respaldo y
     reversión (regla 2).
4. **Acciones fuera del repositorio** (Supabase, Render, GCP, GitHub): tienes acceso (ver
   `pendientes-humanos.md`). Hazlas por CLI o API y registra la evidencia. Si un acceso falla,
   anota el error exacto, marca la tarea `BLOQUEADA_HUMANO` y sigue con las demás. Nunca simules
   una acción ni la des por hecha.
5. **Decisiones.** Aplica las que están `DECIDIDA` y `REGLA` en `decisiones.md`. Si aparece una
   decisión nueva que no está cubierta:
   - elige la opción más conservadora y reversible;
   - regístrala como `DEC-xx` con estado `TOMADA POR EL EJECUTOR`, con su motivo;
   - sigue adelante.

   El auditor la revisará.
6. **Medir antes de cambiar** (Fase 2): ningún cambio al recuperador, al índice o al prompt se
   acepta sin una corrida de `evaluar.py` contra la línea base congelada. Se guardan los
   resultados de ambas corridas.
7. **No declares nada sin evidencia.** Cada criterio de cierre se demuestra con:
   - la salida de un comando que ejecutaste, o
   - un archivo de prueba que pasa, o
   - una consulta o captura pedida en `pendientes-humanos.md`.

   "Debería funcionar" no es evidencia. Si una prueba falla, lo dices con la salida exacta.
8. **Calidad del código.**
   - Sigue el estilo existente: identificadores y textos de la UI en español donde ya lo están.
   - Nada de código muerto ni de comentarios que narren el cambio.
   - TypeScript estricto: sin `any` nuevos ni `@ts-ignore`.
   - Python: rutas relativas a `Path(__file__)`, sin constantes de proyecto o modelo repetidas
     (centralízalas si la fase lo pide).
9. **No rompas lo que funciona.** Antes y después de cada tarea, en `chat-ia/`, corre
   `npx tsc --noEmit` y `npm run build`, y desde la Fase 1.7 también `npm run lint` y
   `npm test`. Si algo que antes pasaba ahora falla, lo arreglas antes de seguir.
10. **Comunicación.** Escribe en español con ortografía completa (tildes, ñ), frases cortas y
    nombres de archivo con línea (`archivo.ts:42`).

# Procedimiento

## Paso 1 — Preparar
- Lee las fuentes. Resume en 5–10 líneas qué tareas tiene la Fase {{FASE}}, de qué dependen y
  cuáles quedarán bloqueadas por personas o decisiones.
- Actualiza `estado-fases.md`: la fase pasa a `EN_CURSO` y cada tarea queda con su estado
  inicial.

## Paso 2 — Implementar, tarea por tarea
Para cada tarea, en el orden del plan:
1. Relee el hallazgo original en la auditoría y abre el archivo y la línea citados. Confirma
   que el problema existe tal como se describe.
2. Escribe primero la prueba que falla, cuando sea código comprobable (Vitest para TS, pytest o
   un `comprobar_*.py` para Python). La prueba debe fallar antes del cambio. Guarda esa salida.
3. Implementa el cambio mínimo que cumple el criterio de cierre del plan.
4. Corre la prueba (ahora pasa) y la batería completa de la regla 9.
5. Commit.
6. Actualiza `estado-fases.md`.

## Paso 3 — Autoverificación de la fase
- Repasa **cada** criterio de cierre de la fase en `plan-correccion.md` y marca para cada uno:
  `CUMPLE` (con evidencia), `NO CUMPLE` (con motivo) o `BLOQUEADO` (humano o decisión).
- Corre la batería completa desde cero: `npm ci`, `tsc`, `lint`, `test`, `build` y los
  `comprobar_*.py` que no necesitan red.
- Busca regresiones:
  - `git diff main...fase-{{FASE}} --stat`;
  - revisa que no se hayan colado archivos ajenos a la fase, secretos, `.pyc` ni artefactos
    grandes.

## Paso 4 — Informe de la fase
Escribe `workflow/ejecucion/F{{FASE}}-informe.md` con esta estructura exacta:

```markdown
# Fase {{FASE}} — Informe del ejecutor (ronda N)
Rama: fase-{{FASE}} · Commit final: <sha> · PR: <url o comando>

## Resumen
<3–6 líneas: qué quedó hecho, qué quedó bloqueado y por qué>

## Tareas
| Tarea | Hallazgos | Estado | Commit(s) | Evidencia |
|---|---|---|---|---|
| 1.1 | S4, M3 | HECHA | abc123 | `npm test -- validar` → 12 passed (ver §Evidencias) |

## Criterios de cierre
| Criterio (texto literal del plan) | Resultado | Evidencia |

## Evidencias
<salidas de comandos recortadas a lo relevante, en bloques de código>

## Pendientes humanos de esta fase
<enlaces a las entradas de pendientes-humanos.md>

## Decisiones propuestas o tomadas
## Riesgos y deuda conocida
## Observaciones para otras fases
## Cómo verificar (para el auditor)
<lista de comandos exactos que el auditor puede correr para reproducir cada evidencia>
```

En modo CORRECCIÓN agrega una sección "Respuesta a la auditoría N". Contiene una fila por cada
hallazgo del auditor: qué hiciste, el commit y la evidencia. Si discrepas de un hallazgo, lo
explicas con evidencia y no lo ignoras.

## Paso 5 — Auditoría por terminal con Claude Opus 5.5 y cierre
1. Marca la fase `LISTA_PARA_AUDITORIA` en `estado-fases.md`. Commitea el informe y el estado
   (`F{{FASE}}: informe ronda N`) y haz push. Abre el PR `fase-{{FASE}}` → `main` si no existe
   (`gh pr create`).
2. Ejecuta en la terminal, desde la raíz del repositorio:
   ```bash
   bash workflow/ejecucion/auditar.sh {{FASE}}
   ```
   - Puede tardar varios minutos. Ejecútalo en primer plano con un timeout amplio (al menos
     30 minutos) y espera a que termine.
   - **No** audites tú, no uses un subagente de Cursor y no edites el dictamen.
3. Lee el archivo que indica la línea `ARCHIVO:` y commitea el dictamen y el registro:
   `git add workflow/ejecucion && git commit -m "F{{FASE}}: auditoría N — <DICTAMEN>"`, y push.
4. Según el código de salida:
   - **0 (APROBADA):**
     - merge con `gh pr merge --merge` y `git switch main && git pull`;
     - tag `fase-{{FASE}}-aprobada`, con push;
     - migraciones a producción según la regla 2 (respaldo, aplicar y verificar);
     - estado de la fase `APROBADA` en `estado-fases.md`, commit en `main` a través de un PR
       mínimo, o en la rama de la fase siguiente;
     - **sigue con la Fase {{FASE}}+1** en modo IMPLEMENTACIÓN, desde el Paso 1.
     - Si la fase era la 3, ejecuta `bash workflow/ejecucion/auditar.sh final`.
   - **10 (APROBADA CON PENDIENTES HUMANOS):** igual que 0, pero escribe arriba de todo en
     `pendientes-humanos.md` lo que falta. Si es la puerta de la Fase 1 (alumnos), sigue con la
     Fase 2 de todos modos: la puerta solo impide abrir el piloto, no el desarrollo.
   - **1 (RECHAZADA):** pasa a modo CORRECCIÓN en esta misma fase. Corrige solo la sección
     "Instrucciones para la ronda de corrección", con commits `x.y (auditoría N): …`, actualiza
     el informe con "Respuesta a la auditoría N" y vuelve al punto 1. A la **tercera** auditoría
     rechazada, detente y avisa a la persona con el resumen del "Escalamiento".
   - **2 o 3 (error del auditor):** lee el registro en `workflow/ejecucion/logs/`, corrige la
     causa si es tuya (cambios sin commitear, por ejemplo) y reintenta una vez. Si vuelve a
     fallar, detente y avisa.
5. **Auditoría final** (después de aprobar la Fase 3): `bash workflow/ejecucion/auditar.sh
   final`.
   - **0 (CONCLUIDO):** tag `proyecto-concluido`, con push. Avisa a la persona con el resumen.
   - **1 (NO CONCLUIDO):** reabre las fases que indique el dictamen, en modo CORRECCIÓN, usando
     `auditoria-final-N.md` como la auditoría a responder. Después, vuelve a ejecutar la
     auditoría de esa fase y luego la final.

Si el contexto del chat se llena, el siguiente chat retoma desde `estado-fases.md`. Todo el
estado está en archivos commiteados.

# Guía específica por fase

## Si FASE = 0 — Que compile y limpiar el repositorio (tareas 0.1–0.5)
- `workflow/ejecucion/` ya existe con `estado-fases.md`, `pendientes-humanos.md` y
  `decisiones.md`. Léelos y actualízalos, **no los sobrescribas**.
- **0.0 (primero):** verifica cada acceso de la tabla de `pendientes-humanos.md` con su
  comprobación. **Nunca imprimas secretos.** Anota el resultado de cada uno (OK o el error
  exacto). Si falta un acceso, sigue con todo lo que no dependa de él.
- **0.6 (al final de la fase):** crea las cuentas de DEC-09 y de `pendientes-humanos.md` con la
  Admin API de Supabase (`auth.admin.createUser`, `email_confirm: true`):
  - **demo:** `demo@alum.up.edu.pe` en staging y producción, con el consentimiento aceptado;
  - **prueba de alumno:** `prueba@alum.up.edu.pe` en staging;
  - **prueba de docente:** `prueba@up.edu.pe` en staging.

  Cómo hacerlo:
  - contraseñas aleatorias de 20 caracteres, escritas solo en `.env.staging` y `.env.produccion`;
  - el script `scripts/crear_cuentas.ts` debe ser idempotente: si la cuenta ya existe, no la
    duplica;
  - agrega la migración de `perfiles.es_demo` y `sesiones.de_demo`, y marca la demo;
  - en `route.ts`, guarda `de_demo` igual que `de_docente`;
  - crea `scripts/rotar_demo.ts`.

  Evidencia:
  - con cada cuenta, un inicio de sesión por API que responda 200;
  - un `select` que muestre `rol` y `es_demo` correctos;
  - una pregunta de prueba con la demo en staging que reciba respuesta.
- **0.1:**
  - en `chat-ia/app/api/chat/route.ts`, `.select("consentimiento_en, rol")`;
  - evidencia: `npx tsc --noEmit` antes (2 errores TS2339) y después (0 errores), y además
    `npm run build`.
- **0.2:**
  - `.gitignore` con `__pycache__/`, `*.pyc`, `tsconfig.tsbuildinfo`, `**/extraido/quiz-activo.json`,
    `**/extraido/prueba-agente.json` y `respaldos/` (respaldos de la base de datos con datos de
    alumnos). **No** ignores `workflow/ejecucion/logs/`: los registros del auditor se commitean;
  - `git rm -r --cached workflow/arquitectura/material/__pycache__`;
  - evidencia: `git ls-files | grep -c '\.pyc$'` devuelve 0.
- **0.3:**
  - el PDF de la raíz: comprueba con hash (`sha256sum`) si es idéntico a
    `material/fuente/material-nivelacion-2026-1.pdf`;
  - si lo es, bórralo (DEC-07). Si no coincide, compara el contenido, anota la diferencia en el
    informe y no lo borres;
  - `documentacion/`: versiona `pluma-academica.tex` e ignora el PDF compilado.
- **0.4:**
  - commitea los cambios previos de `chat-ia/` que ya estaban sin commitear. Primero revisa el
    diff y descríbelo en el informe;
  - cambia `render.yaml` a `branch: main`;
  - deja en `pendientes-humanos.md` el paso de confirmar la rama en el dashboard de Render.
- **0.5:**
  - escribe `workflow/ejecucion/sql/0.5-sesiones-docentes.sql`: un `select` de las sesiones
    cuyo `user_id` tiene `perfiles.rol = 'docente'` y `de_docente = false`, y un `update`
    dentro de `begin … commit`;
  - ejecútalo en producción (DEC-08, requiere H-04): guarda en el informe el conteo del
    `select`, aplica el `update` y vuelve a correr el `select` (debe dar 0).

## Si FASE = 1 — Antes de incorporar alumnos (tareas 1.1–1.7)
Orden recomendado: **1.7 (CI y pruebas) primero**, para que todo lo demás nazca con pruebas.
Después 1.1, 1.2, 1.5, 1.6, 1.3 y 1.4.
- **1.7:**
  - agrega Vitest y ESLint (`eslint-config-next`) y los scripts `test` y `lint`;
  - `.github/workflows/ci.yml` con `npm ci`, `tsc`, `lint`, `test`, `build`, Python
    `comprobar_*.py` sin red y `gitleaks`;
  - actualiza o retira `comprobar_grafo.py` y `comprobar_informe_grafo.py` (buscan
    `grafo-hechos.json` e `informe-grafo.md`, que no existen);
  - `CONTRIBUTING.md`;
  - la protección de `main` va a pendientes humanos.
- **1.1:**
  - `chat-ia/lib/validar.ts` con zod, aplicado antes de cualquier consulta;
  - cuota por usuario y hora;
  - semáforo de 2 procesos con 429;
  - plazo de 100 s con `SIGKILL`, `child.on("error")`, retirar el listener de abort y tope de
    `stdout`;
  - errores genéricos al cliente y detalle en `console.error` sin el texto del alumno;
  - revisar `error` en cada `insert` y `rpc`;
  - consentimiento idempotente.
  - **Pruebas:** cuerpo inválido, `content: null`, 21 mensajes, cuota superada, *mock* de Python
    que duerme más que el plazo (el proceso termina y no queda huérfano) y abort a mitad de
    respuesta. Para el *mock*, haz configurable el comando Python con una variable de entorno
    usada solo en pruebas.
- **1.2:**
  - si hay CLI y credenciales, `npx supabase db pull` a `supabase/migrations/`. Si no, pide el
    *dump* en pendientes humanos y escribe las migraciones nuevas aparte;
  - migraciones nuevas: política que impide al usuario cambiar `perfiles.rol`, RLS de `turnos`,
    `sesiones` y `etiquetas`, comprobación de dueño en `leer_prueba` y `guardar_prueba`, y columna
    `version` para la concurrencia del quiz;
  - **la confirmación de correo queda fuera de esta fase** (DEC-05). No la actives ni la
    exijas;
  - función SQL para el hook *before user created* que acepta solo `@alum.up.edu.pe` y
    `@up.edu.pe` (en minúsculas y sin espacios), más pruebas SQL. Activar el hook en el panel es
    H-12;
  - el rol se asigna **por dominio** en un trigger de la base de datos (DEC-05): `@up.edu.pe` →
    `docente` y `@alum.up.edu.pe` → `alumno`. El cliente nunca puede elegir ni cambiar el rol.
    Pruebas: registro con cada dominio, intento de `update` del rol por el propio usuario
    (debe fallar) y cuenta de prueba `prueba@up.edu.pe`;
  - en código: el `next` seguro en `/auth/callback` (con prueba de `//evil.com`,
    `https://evil.com`, `/docente`), el manejo de `code` faltante y el middleware con lista
    blanca;
  - en `lib/correo.ts` y en el login, aceptar solo esos dos dominios y quitar el mensaje que
    pide apagar la confirmación;
  - escribe `workflow/ejecucion/sql/1.2-pruebas-rls.sql` con las consultas que la persona
    ejecutará como alumno y como docente, y el resultado esperado de cada una.
- **1.3** (D2 ya está decidida: sigue sus puntos):
  - `anonimizar.ts` mejorado con 30 casos ficticios en Vitest (nombres tras "soy", "me llamo",
    "mi nombre es"; DNI con contexto y con separadores; fijos; códigos de alumno UP con el
    formato `000` + 6 dígitos, por ejemplo `000123456` (DEC-06, sujeto a H-10); falsos
    positivos que **no** deben cambiar, como un año, una cantidad o un número de página);
  - columna `consentimiento_version`, botón "No acepto", "Retirar consentimiento y borrar mis
    datos" y borrado de `localStorage` al salir;
  - `workflow/privacidad.md` según D2, con estado `APROBADO — ver decisiones.md D2`;
  - el registro de borrados del cron (tabla `borrados`).
- **1.4:** RPC `metricas_docente` (`security definer`, comprueba el rol, semana ISO en
  `America/Lima`, alumnos distintos, excluye `de_docente`, suprime los grupos con menos de k).
  La página usa solo la RPC y "Preguntas sueltas" queda oculta mientras D2 no lo permita.
- **1.5:**
  - lo listado en el plan, con pruebas de componente para la carrera de `abortRef`, el mensaje
    interrumpido y el `localStorage` corrupto;
  - accesibilidad, verificada con `@axe-core/playwright` o `eslint-plugin-jsx-a11y`;
  - la secuencia manual (entrar → … → salir) va a pendientes humanos como guion de prueba.
- **1.6:**
  - `/api/health`, `healthCheckPath`, Dockerfile con solo los archivos de runtime y `USER node`,
    `.env.example` real, cabeceras de seguridad, `requirements-servidor.txt` con versiones fijas
    y `/api/etiquetar` eliminada o con `timingSafeEqual`;
  - evidencia: `docker build` y `docker run` en local más `curl /api/health`, si hay Docker. Si
    no, pendiente humano.
- **Puerta de la Fase 1:** el informe debe decir explícitamente si se puede incorporar alumnos.
  Solo se puede si todo está `HECHA` y los pendientes humanos de 1.2 y 1.3 y la decisión D2
  tienen evidencia. Si falta algo, la respuesta es "NO", con la lista de lo que falta.

## Si FASE = 2 — Calidad del tutor (tareas 2.1–2.6)
- **2.1 es obligatoria antes que todo lo demás.**
  - `extraido/eval/preguntas-v1.jsonl`: unas 30 preguntas, de las cuales al menos 5 requieren
    dos pasajes, más varias de varios turnos y varias fuera del material. Cada una con sus
    `soporte` y su `conducta_esperada`.
  - Escríbelas leyendo `pasajes.jsonl`, y deja en pendientes humanos que una persona del curso
    las valide.
  - `evaluar.py --variante <nombre>`: acierto en el primer puesto, recall@2/5/10, cobertura de
    todos los apoyos, latencia, % de preguntas que usan el grafo y pasajes tras el recorte por
    página.
  - Corrige el `8/8` literal de `informe_recuperacion.py:41` y cambia `marcar_aciertos.py` a F1
    normalizado más un LLM como juez con una rúbrica escrita.
  - Congela `linea-base.json` (DPR y el actual) con el hash del índice.
  - Las llamadas a Vertex usan las credenciales del entorno. Si no están disponibles, deja el
    arnés listo y pide la corrida en pendientes humanos.
- **2.2:** las variantes (a) actual, (b) `filter_es.json` con sus ejemplos y (c) selección por
  IDs con validación. Una tabla comparativa en el informe. Propuesta de D1 en `decisiones.md`.
- **2.3:** completar 5 pasajes tras quitar las páginas repetidas. Prueba unitaria con un
  ranking sintético.
- **2.4:** solo si D1 está `DECIDIDA`. Implementa la opción elegida. Para (b), las pruebas
  comparan el ranking propio con el de `HippoRAG.retrieve` en el mismo índice y documentan cada
  diferencia como AD.
- **2.5:** una variante por paso (títulos → entidades → hechos → aristas → sinonimia →
  reproducibilidad). Cada una se evalúa con `evaluar.py` antes de promoverla. Para la
  sinonimia, la distribución del coseno, 100 pares etiquetados (pide la etiqueta humana) y el
  barrido de umbrales, con propuesta de D3. **Conserva los pronombres que son contenido de la
  lección.**
  - `run_indexacion.py` reconstruye todo y el hash del índice coincide en dos corridas.
  - Si se reindexa, sube la versión del índice y actualiza el Dockerfile y `responder_pluma.py`
    en el mismo PR.
- **2.6:** solo si D4 está decidida.
  - REQ-10 en adelante con sus CHECK;
  - `conversaciones-v1.jsonl` y una rúbrica;
  - quitar "Basado en el material del curso." fijo (`responder_pluma.py:465`) y atribuir según
    la fuente usada;
  - mensajes con roles reales y pasajes delimitados;
  - comparar el prompt viejo con el nuevo usando los mismos pasajes.
- **Regla de promoción:** una variante pasa a producción si mejora la cobertura del conjunto
  difícil y no empeora las directas en más de 1 pregunta. La tabla va en el informe.

## Si FASE = 3 — Operación y mantenimiento (tareas 3.1–3.6)
- **3.1:**
  - primero un *script* de medición (arranque, RSS, latencia p50/p95 con 10 peticiones
    concurrentes contra *staging* o en local con *mocks* de Vertex);
  - solo si los datos lo justifican: servidor FastAPI persistente con el índice en memoria,
    supervisado, con timeout desde Next y su health check;
  - después, streaming real;
  - informe con los números antes y después.
- **3.2:** Dockerfile multi-etapa con `output: "standalone"` y el cron en una imagen liviana.
  Evidencia: `docker images` antes y después.
- **3.3:**
  - embeddings fuera de git, con un manifiesto de versión y sha256 y un script de descarga que
    use el Dockerfile;
  - **no reescribas el historial de git** sin una decisión registrada. Basta con dejar de
    versionarlos de aquí en adelante.
- **3.4:** el upstream como submódulo fijado a `d5c8329` y la adaptación como parche aplicado
  por un script. La CI falla si hay un diff no declarado en `cambios-de-adaptacion.md`.
- **3.5:**
  - reescribir el README (estado real con fecha), `producto.md` y `descubrimiento.md`
    (docentes como usuarios, capa 2 activa);
  - `trazabilidad.md` (REQ → TASK → CHECK → EVID → estado), aprobar `verificacion.md` y numerar
    CHECK-07;
  - abrir la entrega E02;
  - eventos en `eventos.jsonl` desde el 2026-11-29;
  - cerrar las ASK resueltas y las tareas bloqueadas obsoletas;
  - cronograma con fechas reales;
  - una sola fuente de verdad: el repositorio.
- **3.6:** tipos de Supabase generados y usados en las consultas, `engines`, Lighthouse a11y ≥ 90
  (pendiente humano si no hay navegador).
- **3.7 (opcional, DEC-05):** dejar preparada la confirmación de correo (SMTP propio,
  plantilla y flujo de reenvío) sin activarla. Es obligatoria antes de cualquier función que
  dé al docente acceso a datos individuales de un alumno.
- **Al terminar la Fase 3** actualiza la "Tabla de cierre global" de `estado-fases.md`: cada
  hallazgo de las dos auditorías con su tarea, estado y evidencia. Es la entrada de `auditar.sh final`.
````

---

## Prompts B y C — Auditores (Claude Opus 5.5 por terminal)

No se pegan en Cursor. Están en:
- `workflow/ejecucion/prompts/auditor-fase.md`: lo usa `bash workflow/ejecucion/auditar.sh <0|1|2|3>`.
- `workflow/ejecucion/prompts/auditor-final.md`: lo usa `bash workflow/ejecucion/auditar.sh final`.

Si hay que cambiar el criterio del auditor, se edita ese archivo y se commitea.

---

## Notas de uso

- **Qué pegar en Cursor:** solo el mensaje de arranque (ver abajo). Cursor recorre las fases, lanza a Opus por terminal, corrige, hace merge y sigue.
- **Cuándo te va a llamar:**
  - un secreto detectado;
  - tres rechazos seguidos de una misma fase;
  - un error repetido del auditor;
  - el final del proyecto.
- **La sesión de la CLI `claude` vence en pocos días.** Para que no se corte a mitad de camino, ejecuta una vez `claude setup-token` y deja el token configurado.
- **Costo.** Cada auditoría con Opus 5.5 relee bastante código. El ejecutor debe dejar en "Cómo verificar" los comandos exactos, así el auditor no tiene que buscarlos. El registro de cada auditoría queda en `workflow/ejecucion/logs/`.
- **Revertir:** ver `workflow/ejecucion/como-revertir.md`.

### Mensaje de arranque para Cursor

```text
Lee completo workflow/prompt-ejecucion-cursor.md y ejecuta el "PROMPT A — Ejecutor de fase" con FASE = 0 y MODO = IMPLEMENTACIÓN.
Lee antes workflow/plan-correccion.md, las dos auditorías (workflow/auditoria-2026-12-02.md y "workflow/auditoría codex.md") y todo workflow/ejecucion/.
Trabaja en modo autónomo: commitea absolutamente todo, lanza cada auditoría por terminal con "bash workflow/ejecucion/auditar.sh <fase>" (Claude Opus 5.5 por la CLI de Claude Code), corrige si la rechaza, haz merge si la aprueba y continúa con la fase siguiente hasta la auditoría final. Detente solo en los casos que indica el prompt.
```

### Si el chat de Cursor se llena y hay que abrir otro

```text
Lee workflow/prompt-ejecucion-cursor.md y workflow/ejecucion/estado-fases.md. Retoma el "PROMPT A — Ejecutor de fase" desde donde indica estado-fases.md (fase, modo y ronda), en modo autónomo, y continúa hasta la auditoría final.
```

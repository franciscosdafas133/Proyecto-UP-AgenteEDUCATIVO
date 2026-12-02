# Fase 1 — Auditoría 3 (Codex gpt-6.2-sol)
2026-12-02 · Commit auditado: `d7b29ffb8deac5d7122529b27b568a2785cdf181` · Rama: `fase-1`

## Dictamen: RECHAZADA

Pasan el build, las 75 pruebas y el arranque local de la imagen. El PR de la fase falla en gitleaks y `main` sigue desprotegida.
La versión de Next.js tiene una vulnerabilidad crítica confirmada. Un aborto puede derribar el proceso Node y el quiz puede perder o avanzar indebidamente el progreso. Persisten datos identificables y el esquema versionado aún no permite verificar de forma reproducible la autorización. La puerta del piloto sigue cerrada.

## Batería reproducida

Verifiqué HEAD y extraje `git archive d7b29ff` a un directorio temporal fuera de OneDrive. La instalación fue independiente del enlace `node_modules` del proyecto. El build usó un URL de loopback y una cadena publicable ficticia. Las pruebas adicionales usaron funciones locales, procesos efímeros y dobles de Supabase. Del archivo de ejemplo se comprobaron solo los nombres de variables. No leí archivos de entorno privados ni ejecuté SQL o migraciones contra Supabase.

| Comando | Resultado |
|---|---|
| `git log --oneline main..fase-1`, `git diff --stat main...fase-1`, `git diff --check main...fase-1` y diffs por componente | HEAD `d7b29ff`, 77 archivos. `diff --check` detectó 65 líneas con espacios finales en un log y dos líneas vacías al final de archivos (A1.3.11). |
| `npm.cmd ci --no-audit --no-fund --fetch-retries=0` | Salida 0. `added 461 packages in 17s`. Node `v24.16.0`, npm `11.13.0`. npm marcó Next.js `15.5.4` como vulnerable (A1.3.1). |
| `npx.cmd --no-install tsc --noEmit` | Salida 0 antes y después del build, incluidos los tipos generados por Next. |
| `npm.cmd run lint` | Salida 0. `2 problems (0 errors, 2 warnings)` en `Chat.tsx:38` y `postcss.config.mjs:1`. |
| `npm.cmd test` | Salida 0. `Test Files 7 passed (7)`, `Tests 75 passed (75)`. Aserciones de 400/403/429/499 en la ruta con dependencias simuladas. |
| Prueba aislada de `ejecutarPython` con preaborto y un hijo local ficticio | **NO CUMPLE**. `Error: write EPIPE`, `Unhandled 'error' event`, salida 1 en Windows con Node 24 y en la imagen Linux con Node 22 sin red (A1.3.2). |
| `npm.cmd run build` | Salida 0. `Compiled successfully` y `Generating static pages (11/11)`. Cerrado el fallo de tipos del build de la ronda 2. |
| `python -I -B -X utf8` sobre los `comprobar_*.py` sin red | 39/39 ejecuciones en `material/tareas/`, incluidos los cinco rangos de OpenIE. `grafo completo nodos=1278 aristas=15869`, `lote 161-194: 34/34 json`. Los dos validadores obsoletos imprimen `no aplica` y sus sucesores verifican artefactos. En el barrido ampliado, `codigo/tareas/comprobar_revision.py` pasó y el de `adaptacion-espanol/conocimiento/` dio `FileNotFoundError`. Total 40/41, con un incumplimiento preexistente fuera del glob de CI (A1.3.9). |
| `docker build` con las dos variables públicas ficticias y `docker run --rm` | Build Linux exitoso, con capas de dependencias en caché y un build nuevo de Next. Tras esperar el arranque, `HTTP=200 BODY={"ok":true}`. Usuario `node`, Node `v22.23.5`, Python `3.13.5`, `pip check` → `No broken requirements found.` Imagen `sha256:f030dd6a27431d05c5bbefdfa3063e421c62e5235a4a258e778e8e2abfc30cc5`. El acceso inicial a la tubería de Docker fue denegado y la ejecución autorizada permitió reproducir la prueba. |
| `next start` y solicitudes de loopback | Health `200 {"ok":true}` con CSP, `X-Frame-Options: DENY` y `Referrer-Policy: strict-origin-when-cross-origin`. El callback sin `code` devolvió `307` a `/login?error=codigo`. El flujo autenticado no se ejecutó. |
| `gh pr view 5`, `gh api …/actions/jobs/143326566526`, diagnóstico del run `46842555693` | Check `compilar` falló en `Node`, salida 2. `lib/ci-rojo.ts(1,14): error TS2322: Type 'string' is not assignable to type 'number'.` El archivo del commit `cb87528` también produjo TS2322 con el compilador local. [Ejecución del PR 5](https://github.com/franciscosdafas133/Proyecto-UP-AgenteEDUCATIVO/actions/runs/46842555693/job/143326566526) |
| `gh pr view 4`, `gh api …/actions/jobs/143327151375`, `gh api …/branches/main` y `…/rules/branches/main` | Job del SHA `d7b29ff`: `Node` y `Python sin red` exitosos. Gitleaks registró `fatal: ambiguous argument <rango de Git>: unknown revision or path not in the working tree` y falló. PR `UNSTABLE`. `main` devuelve `protected: false`, reglas activas `[]` y la sesión tiene `viewerPermission: WRITE` (A1.3.8). [Ejecución del PR 4](https://github.com/franciscosdafas133/Proyecto-UP-AgenteEDUCATIVO/actions/runs/46842728965/job/143327151375) |

La búsqueda por nombres de archivo con `git grep -l`, sobre marcadores PEM y prefijos de claves secretas de GitHub y Supabase, dio cero coincidencias en el árbol revisado. Es un muestreo. El resultado de gitleaks se informa por separado. No se añadieron `.pyc`, índices ni binarios grandes. En las líneas añadidas de TypeScript no aparecieron `any`, `@ts-ignore`, `@ts-expect-error`, `.skip` ni `.only`. Las pruebas existentes sí hacen aserciones; sus dobles no acreditan la atomicidad de la RPC, los permisos ni el cierre del hijo real en la ruta. El cambio de F0 en el diff registra el despliegue previo. El log versionado de 463 625 bytes concentra el ruido de la revisión.

## Criterios de cierre

| Tarea | Criterio (literal) | Dictamen | Evidencia del auditor |
|---|---|---|---|
| 1.1 | pruebas para cuerpo inválido, `content: null`, 21 mensajes, cuota superada, Python que no responde (*mock* que duerme) y cancelación a mitad de respuesta. Todas devuelven el código esperado y no dejan procesos huérfanos. | NO CUMPLE | Las pruebas pasan. El POST aislado dio 400 para 21 mensajes y 429 ante reserva denegada. Después de leer el primer fragmento, abortar cerró el lector con el HTTP 200 ya emitido. El 499 de la suite corresponde a un aborto antes de obtener respuesta, con Python simulado. En el proceso real local se reprodujo un `EPIPE` sin manejar (A1.3.2). La reserva tiene bloqueo por usuario en el SQL, sin prueba de contención en una base. |
| 1.2 | el alumno no puede `update perfiles set rol='docente'`; | NO VERIFICABLE AQUÍ | Revocación por columna y trigger en los deltas. El informe cita `42501` sin vincular el resultado a un conjunto aplicado de migraciones. No se pudo reconstruir el esquema efectivo (A1.3.3). |
| 1.2 | el alumno no lee turnos ajenos; | NO VERIFICABLE AQUÍ | La política visible requiere sesión propia. El guion filtra a través de una tabla que ya tiene RLS y carece de controles positivos. Los checks de dueño en las RPC se leen en el SQL. Quedan pendientes las pruebas con una sesión ajena conocida y el esquema completo (A1.3.3). |
| 1.2 | registrarse con `@gmail.com` falla; | NO VERIFICABLE AQUÍ | La migración de ronda 2 agrega un `BEFORE INSERT` sobre `auth.users` si falta el trigger. Falta evidencia de la conexión del control al alta efectiva y de un rechazo por dominio, con un registro UP de control (A1.3.3). DEC-05 permite diferir la confirmación del correo. |
| 1.2 | `next=//evil.com` redirige a `/`. | CUMPLE | `urlInterna` devuelve el origen local con `/` ante `//`, barra invertida, `%2F%2F` y ruta normalizada con doble barra. El callback entrega ese objeto a `redirect`. Un callback sin código dio 307 local. El intercambio de un código real queda sin probar. |
| 1.3 | la universidad aprueba `privacidad.md`, las 30 pruebas del anonimizador pasan y, después de salir, `localStorage` queda vacío para esa cuenta. | CUMPLE PARCIAL | D2 deja constancia de la aprobación declarada y la suite pasa. Ambos botones llaman `removeItem` para la cuenta. Falta la prueba de navegador autenticado y el filtro y el guardado del quiz conservan datos dentro del alcance (A1.3.6). DEC-13 y DEC-14 sustituyen el borrado semestral y el del alumno. |
| 1.4 | un docente ve solo agregados y la página no hace consultas directas a `turnos`. | CUMPLE PARCIAL | La página llama `metricas_docente` y renderiza semana, tema y conteos. El SQL agrupa semana ISO en Lima con k ≥ 5 y excluye sesiones docente y demo. El informe presenta una llamada vacía. Falta demostrar el acceso efectivo y el límite con filas conocidas (A1.3.3). |
| 1.5 | secuencia manual de entrar → preguntar → detener → cambiar de conversación → regenerar → salir, en móvil y con teclado. Sin errores en consola. | NO CUMPLE | Falta el recorrido autenticado con consola. El menú añade rol `dialog`, Escape, ciclo de Tab y retorno de foco. La ruta/reglas del quiz permiten avanzar con Regenerar y los datos locales dañados todavía pueden romper el flujo (A1.3.5 y A1.3.7). |
| 1.6 | la imagen se construye y arranca en local con `docker run`, el health check responde y el flujo login → consentimiento → chat funciona en un servicio de *staging* de Render. | CUMPLE | Docker reprodujo build, arranque y health local, el cierre que exige DEC-15 en lugar de un segundo Render. El control de seguridad del runtime sigue abierto (A1.3.1). |
| 1.7 | un PR con un error de TypeScript a propósito queda en rojo. | CUMPLE | El PR 5 falló en `Node` por TS2322 en `lib/ci-rojo.ts`. El commit negativo queda separado del candidato. [Ejecución del PR 5](https://github.com/franciscosdafas133/Proyecto-UP-AgenteEDUCATIVO/actions/runs/46842555693/job/143326566526) |
| 1.7 | **Protección de `main`.** PR obligatorio con la CI en verde. `CONTRIBUTING.md` de una página. | BLOQUEADO (humano o decisión) | Existe `CONTRIBUTING.md`. `main` tiene `protected: false` y la sesión `WRITE`. Cerrar H-01b requiere al dueño y una CI sana (A1.3.8). |
| 1.7 | `gitleaks`. | NO CUMPLE | El paso se ejecutó y falló para el SHA auditado (A1.3.8). |

La comprobación literal de 1.2 exige «con dos cuentas de prueba (alumno y docente) comprobar en el SQL editor que:». El resultado del ejecutor cubre solo parte de esa matriz. D2 está decidida según el registro del responsable. La puerta exige además cerrar 1.1–1.7.

## Hallazgos originales

| ID | Tarea | ¿Corregido en la causa? | Comentario |
|---|---|---|---|
| S4 | 1.1 | Parcial | Zod acota roles y mensajes, la RPC reserva con bloqueo por usuario y el semáforo tiene dos plazas. El caso de entrada rota al matar al hijo sigue abierto (A1.3.2). |
| M2 | 1.1, 3.1 | Parcial | Los errores esperados son genéricos para el alumno. `stderr` se recopila, pero no se registra un diagnóstico derivado y saneado. Streaming real queda en 3.1 (A1.3.2). |
| M3 | 1.1 | Parcial | Los errores devueltos al insertar turnos se registran y el fallo al guardar el quiz añade un aviso. Persistencia y reintento siguen sin identidad de turno, y el guardado con versión nula acepta actualizaciones (A1.3.4 y A1.3.5). |
| M4 | 1.1, 2.6 | Parcial | Se reconstruyen los últimos 19 turnos y el código no usa los `assistant` enviados por el cliente. Se revocan escrituras directas de `turnos` en los deltas. La exclusividad efectiva depende del esquema. Roles y delimitación del prompt quedan en 2.6. |
| M7 | 1.1, 1.3 | Sí por código | La aceptación para la versión actual es idempotente, se renueva ante un cambio y el chat devuelve 403 para la vieja. El build y la prueba de aviso vencido pasan. |
| S2 | 1.2 | Parcial | Trigger de dominio y asignación desde `auth.users` versionados. Alta válida, rechazo del dominio externo y rol efectivo requieren evidencia (A1.3.3). Rige DEC-05. |
| S3 | 1.2, 1.4 | Parcial | Hay deltas de políticas y revocaciones. Faltan el esquema base y pruebas con datos controlados. La página versionada presenta solo agregados (A1.3.3 y A1.3.4). |
| M8 | 1.2 | Sí | El objeto final se valida por origen y rechaza la normalización con doble barra de la ronda 2. |
| M9 | 1.2 | Sí por código | Middleware protege rutas privadas y excluye health antes de inicializar Auth. Se retiró la ruta de etiquetado. |
| S1 | 1.3 | Parcial | Pasa DNI con puntos de forma simple, código UP sin separadores y fijo con contexto. Fallan nombres y variantes del contexto del identificador. El JSON del quiz tiene otra vía de persistencia (A1.3.6). |
| S6 | 1.3 | Parcial | D2 aprobada según el responsable. Aviso vigente, botones de salida y retiro de borrados según DEC-13/14. Falta el recorrido de limpieza y el estado persistido no siempre concuerda con la política (A1.3.6). |
| M15, vista docente, k-anonimato | 1.4 | Sí en la consulta y en la página | Semanas ISO ordenadas, sin límite de 500 de la consulta anterior, alumnos distintos, k ≥ 5 y exclusión de docente y demo. Falta probar permisos y resultados con datos controlados (A1.3.3). |
| M10 | 1.5 | Sí por código | Solo el controlador de la petición activa limpia la referencia y el identificador de streaming. |
| M11 | 1.3, 1.5 | Parcial | El cliente marca AbortError y vacía el decoder. No envía el parcial de asistente. El servidor persiste la respuesta antes de empezar a enviarla y el reintento puede añadir otra respuesta para la misma pregunta (A1.3.5). |
| M12 | 1.5 | Parcial | Un `null` invalida su conversación sin tirar las demás. Se aceptan campos opcionales dañados que cambian qué pregunta se envía (A1.3.7). |
| M13 y bajos de frontend | 1.5 | Parcial | Nombres accesibles, foco visible, anuncio, Escape, retorno de foco, título, desvío docente y `catch` del portapapeles implementados. El botón de borrar conversación se retiró conforme a DEC-14. Falta demostrar el recorrido manual. |
| M5 | 1.6, 3.2 | Sí en la base de 1.6 | Imagen arrancó sin root. `COPY` acota el material y se usa `/api/health`. `calcular_embeddings.py` es una dependencia del recuperador y `etiquetar.py` tiene consumidor en el manifiesto. Multi-etapa y reducción de dependencias de desarrollo quedan en 3.2. |
| M6 | 1.6 | Sí | Ruta `/api/etiquetar` y su excepción eliminadas. El script de etiquetado conserva una entrada propia en el manifiesto. |
| M14 | 1.5, 1.6 | Sí | Cabeceras verificadas por HTTP. ESLint y frontera de error presentes. En el archivo de ejemplo constan los cinco nombres requeridos, sin variables de Anthropic ni OpenAI. |
| M26 | 1.6 | Sí | Versiones y hashes fijados, `--require-hashes` en Docker y `pip check` exitoso en la imagen. |
| M24, comprobaciones obsoletas | 1.7 | Parcial | La CI sí detecta TS2322. Node y Python del PR 4 pasan. Falla gitleaks y el barrido de validación detecta un comprobador omitido y roto (A1.3.8 y A1.3.9). |
| M25 | 1.7, 0.4 | Parcial | Documentado el flujo de PR. `main` sigue desprotegida (H-01b). |

## Hallazgos de esta auditoría

### [BLOQUEANTE] A1.3.1 — La imagen incorpora una versión de Next.js con una vulnerabilidad crítica

- Dónde: `chat-ia/package.json:16`, `chat-ia/package-lock.json:6524`, `Dockerfile:20`.
- Qué pasa: se fija Next.js `15.5.4`, igual que en `main`. El App Router de esta versión está afectado por CVE-2025-66478, que puede permitir ejecución de código remota. El health check exitoso demuestra arranque. [Aviso oficial de Next.js](https://nextjs.org/blog/CVE-2025-66478)
- Cómo reproducir: `npm ci` en el commit y `npm ls next`. npm avisa sobre la versión y el aviso oficial enumera `15.5.7` como primer parche de esa línea para esta CVE.
- Afecta a: 1.6, despliegue seguro y puerta de la fase.
- Para cerrarlo: fijar una versión soportada que incluya los parches aplicables, regenerar el lock y repetir CI, build de imagen y health desde el SHA candidato. Revisar con el responsable qué versión estuvo expuesta antes de decidir sobre credenciales.

### [BLOQUEANTE] A1.3.2 — El canal de entrada del hijo queda sin control de errores al abortar

- Dónde: `chat-ia/lib/pluma-proceso.ts:55`, `:61`, `:66–74`, `chat-ia/app/api/chat/route.ts:157–169`, `chat-ia/app/api/chat/route.test.ts:139`.
- Qué pasa: se mata al hijo y se escribe a su `stdin` cuando la señal ya está abortada. El manejador de `error` del hijo no captura errores del socket `stdin`. Se reprodujo una excepción no manejada que terminó el proceso Node. La prueba de plazo acepta una salida no cero sin verificar que hubo PID. La prueba del 499 sustituye por completo el hijo. En fallos de ejecución la ruta registra solo el código y descarta el diagnóstico de `stderr`, cuyo acumulador ya se trunca a 8 000 caracteres.
- Cómo reproducir: en `chat-ia`, con Node que admite TypeScript, importar `ejecutarPython` de `./lib/pluma-proceso.ts`. Usar `process.env.PLUMA_PYTHON = process.execPath` como hijo ficticio y llamar `await ejecutarPython('ficticio-auditoria.cjs', 'x'.repeat(1024 * 1024), AbortSignal.abort())` en un proceso Node desechable. En Windows y en la imagen Linux el resultado fue `Error: write EPIPE`, `Unhandled 'error' event`, salida 1. Para el tramo HTTP, invocar el POST con un doble que devuelva cuatro palabras, leer un fragmento y abortar su `Request`. Se obtuvo HTTP 200, `done=true` y ambos turnos ya persistidos.
- Afecta a: 1.1, S4, M2, A1.1.13/A1.1.15 y A1.2.3. La reserva SQL incorpora el bloqueo que faltaba.
- Para cerrarlo: manejar preaborto, los errores de `stdin` y el cierre real del hijo. Versionar pruebas separadas para arranque fallido, timeout con PID observado, aborto de un hijo vivo y cierre del lector tras el primer fragmento. Verificar liberación del semáforo y registrar diagnóstico de servidor sin texto de alumnos.

### [BLOQUEANTE] A1.3.3 — Los permisos efectivos siguen sin esquema base ni prueba que los distinga de una consulta vacía

- Dónde: `supabase/migrations/20261202120000_es_demo.sql:4–10`, `20261202141000_cerrar_rol_cliente.sql:31`, `20261202150000_fase1_permisos.sql:37–73`, `20261202180000_fase1_correccion.sql:81–110`, `20261202193000_fase1_auditoria2.sql:164–179`, `workflow/ejecucion/sql/1.2-pruebas-rls.sql:3–17`.
- Qué pasa: la primera migración altera `perfiles` y `sesiones` y usa el esquema `privado`. La cadena nunca crea esas tablas base ni define `privado.es_docente()`. Tampoco establece todas las políticas y privilegios iniciales. El `JOIN sesiones` de la prueba de turnos puede descartar el turno ajeno aunque `turnos` lo exponga. Un resultado de cero filas como docente también puede significar que no había filas o grupos elegibles. En los deltas revisados no encontré un camino demostrado para elegir o cambiar directamente el rol ni una proyección de textos en la página docente. El estado efectivo sigue abierto.
- Cómo reproducir: ejecutar `git ls-tree -r --name-only d7b29ff -- supabase/migrations` y `git grep -in -E 'create table.*(perfiles|sesiones|turnos|pruebas)|create .*function .*es_docente' d7b29ff -- supabase/migrations`. Contrastar el `JOIN` del guion con la política `sesiones_lectura` y comprobar qué filas puede ver cada rol antes del `JOIN`. El auditor no ejecutó el guion ni tocó Supabase.
- Afecta a: 1.2, 1.4, S2, S3, DEC-05, DEC-14, A1.1.5/A1.1.10 y A1.2.5.
- Para cerrarlo: versionar una base de esquema reconstruible y la configuración efectiva de alta. Adjuntar una reconstrucción aislada y una matriz con identidades reales de prueba y datos ficticios conocidos. Incluir alta institucional y rechazo externo, rol inmutable, lectura propia y ajena directa por ID conocido sin el `JOIN`, ambas RPC del quiz con propietario ajeno, borrado denegado, permisos anónimo/alumno/docente y funcionalidad docente con grupos de cuatro y cinco. Registrar qué migraciones están aplicadas en cada entorno.

### [BLOQUEANTE] A1.3.4 — Dos peticiones sin versión de quiz todavía pueden sobrescribir avances

- Dónde: `chat-ia/app/api/chat/route.ts:113–116`, `:134–142`, `:194–199`, `supabase/migrations/20261202193000_fase1_auditoria2.sql:58–86`.
- Qué pasa: dos solicitudes leen «sin estado» y calculan su primera escritura. Si la segunda llega cuando la primera ya hizo commit, ve una fila y, con `p_version=null`, actualiza usando la versión que acaba de leer dentro de la RPC. La detección de `unique_violation` cubre la carrera en que ambas llegan al `INSERT`. La ruta también continúa cuando `leer_prueba` devuelve error, usando `null` como estado inferido.
- Cómo reproducir: seguir el SQL con una sesión propia nueva, dos lecturas que devuelven `null` y dos escrituras con estados ficticios distintos y versión `null`. La secuencia tras el primer commit toma las ramas `actual=1` → `p_version is null` → `UPDATE` y deja la segunda escritura. Es una traza estática. La prueba de confirmación corresponde a una base local aislada.
- Afecta a: 1.2, S3, estado de quiz de la auditoría Codex, A1.1.12 y A1.2.6.
- Para cerrarlo: hacer que «sin fila» solo permita crear, exigir versión explícita al actualizar y tratar un error de lectura como error. Demostrar dos escrituras desde la misma lectura, con fila y sin ella, donde exactamente una tenga éxito y el estado ganador se conserve.

### [BLOQUEANTE] A1.3.5 — Regenerar puede responder otro turno y volver a calificar una respuesta

- Dónde: `chat-ia/components/Chat.tsx:173–184`, `chat-ia/app/api/chat/route.ts:92–104`, `:113–142`, `workflow/arquitectura/material/responder_pluma.py:427–444`, `workflow/arquitectura/material/quiz.py:251–273`.
- Qué pasa: el servidor compara textos anonimizados para decidir qué turno se regenera. Dos preguntas distintas pueden quedar iguales tras filtrar. Además, regenerar una respuesta del quiz usa el estado posterior a la calificación original. La misma letra se vuelve a calificar sobre la siguiente pregunta. El reintento normal siempre vuelve a anexar la pregunta, incluso cuando la respuesta se alcanzó a guardar y falló la entrega.
- Cómo reproducir: con un doble de Supabase que entregue el último turno `Soy [nombre]`, enviar `Soy Jaime Lima` y `regenerar: true`. El POST devolvió 200 y Python recibió `Soy [nombre]`. Ante la pregunta ficticia `Pregunta A` y una respuesta ya persistidas, el POST de reintento incluyó `Pregunta A` dos veces. Cargar un quiz ficticio de tres opciones A/B/C mediante `quiz.fijar_estado` y llamar `calificar('A')` antes y después de simular Regenerar. La prueba local dio `indice 1` y luego `indice 2` sin una nueva respuesta del alumno.
- Afecta a: 1.1, 1.5, M3, M11, A1.1.1/A1.1.9 y A1.2.4.
- Para cerrarlo: vincular la operación a un turno inequívoco que pertenezca a la sesión, hacer idempotente el reintento de una respuesta ya procesada y preservar el progreso del quiz al regenerar. Probar colisión del texto filtrado y fallo antes y después de guardar.

### [BLOQUEANTE] A1.3.6 — La persistencia conserva identificadores dentro del alcance de D2

- Dónde: `chat-ia/lib/anonimizar.ts:6–23`, `chat-ia/app/api/chat/route.ts:118–138`, `workflow/arquitectura/material/quiz.py:195–243`, `workflow/privacidad.md:7–10`, `:24`.
- Qué pasa: el filtro conserva apellidos tras partículas y admite variantes de DNI y código fuera de las pruebas. El texto que se guarda como `pruebas.estado` lo toma la ruta del JSON de Python sin pasar por el filtro. El quiz copia el tema recibido y las cadenas generadas a ese estado. El aviso y D2 precisan que el texto almacenado se anonimiza.
- Cómo reproducir: importar `anonimizar` en Node y evaluar `Soy María del Pilar Rojas` → `Soy [nombre] del Pilar Rojas`, `SOY ELENA RÍOS` → sin cambios, `documento N.º 12.345.678` → sin cambios, `código: 12345678` → sin cambios. `DNI: 12.345.678` y `Mi fijo es (01) 234-5678` sí se enmascaran. En Python aislado, fijar estado en memoria y llamar `quiz.hacer` con tema `Tema alumno-ficticio@example.invalid`, un pasaje ficticio y un doble determinista del modelo con preguntas válidas. `estado_memoria()['tema']` conserva el correo. `route.ts:136` pasa ese estado a la RPC.
- Afecta a: 1.3, S1, S6, D2, A1.1.8 y A1.2.9.
- Para cerrarlo: cubrir en persistencia los campos textuales del quiz y los patrones acordados de identificación, sin alterar claves estructurales del quiz. Versionar regresiones sintéticas para nombres compuestos, mayúsculas y acentos descompuestos, abreviaturas de DNI, código con dos puntos y negativos como un número legítimo sin contexto.

### [MAYOR] A1.3.7 — El historial local admite campos que desvían el envío del chat

- Dónde: `chat-ia/lib/conversaciones.ts:3–23`, `chat-ia/components/Chat.tsx:104–107`, `:234–240`.
- Qué pasa: un `interrumpido` de tipo cadena pasa el filtro y JavaScript lo toma como verdadero. Un `sesionId` objeto también pasa y luego el POST lo rechaza. La limpieza de Salir ejecuta `removeItem` antes de iniciar el cierre sin manejar su excepción, aunque la carga inicial permite continuar después de un error de almacenamiento.
- Cómo reproducir: llamar `leerConversaciones` sobre una conversación válida con `sesionId: {fake: true}` y un mensaje user con `interrumpido: "false"`. El resultado observado retiene ambos. El predicado de `Chat.tsx:105` omite esa pregunta y la validación de `sesionId` rechaza ese objeto. Para la salida, simular `removeItem` que lanza `SecurityError` y comprobar si el handler llega a `form.submit()`.
- Afecta a: 1.3, 1.5, M12 y A1.2.10. La corrección de rol y recorrido de foco del menú sí está presente.
- Para cerrarlo: validar campos que el cliente usa y preservar conversaciones históricas válidas. Garantizar que el POST de salida se inicia si el navegador bloquea el almacenamiento. Registrar la secuencia literal de 1.5 y verificar la clave de cuenta tras Salir y «No acepto».

### [BLOQUEANTE] A1.3.8 — La CI del SHA candidato falla en gitleaks y `main` sigue sin protección

- Dónde: `.github/workflows/ci.yml:11–14`, `:36–39`, `workflow/ejecucion/F1-informe.md:16`, `workflow/ejecucion/pendientes-humanos.md:41`.
- Qué pasa: el PR negativo cumple su propósito. El PR 4 en `d7b29ff` pasa `Node` y los validadores de `material/tareas`. El log de Gitleaks confirma que Git no puede resolver el rango de commits (`fatal: ambiguous argument`, `unknown revision or path not in the working tree`) y que falla el escaneo (`ERROR: Unexpected exit code [1]`). El checkout usa la profundidad predeterminada y Gitleaks documenta `fetch-depth: 0` para escanear historial. La API confirma `protected: false`, cero reglas activas y permiso `WRITE` de la sesión. [Pauta oficial de Gitleaks](https://github.com/gitleaks/gitleaks-action/blob/master/README.md)
- Cómo reproducir: `gh pr checks 4` y `gh api repos/franciscosdafas133/Proyecto-UP-AgenteEDUCATIVO/actions/jobs/143327151375 --jq '.steps[] | {name,conclusion}'`. Para la rama, consultar el endpoint `branches/main` y seleccionar `protected`. [Ejecución del PR 4](https://github.com/franciscosdafas133/Proyecto-UP-AgenteEDUCATIVO/actions/runs/46842728965/job/143327151375)
- Afecta a: 1.7, M24, M25, H-01b y la puerta. El escaneo local por patrones no determina si hubo una fuga.
- Para cerrarlo: asegurar que el checkout incluye ambos extremos del rango que escanea Gitleaks y verificar PR y push. Aportar un check verde para el SHA candidato. Si hay una coincidencia real, manejarla sin publicar valores y la rotación corresponde al responsable. El dueño debe hacer obligatorio PR y check `compilar` sobre `main` y aportar evidencia de las reglas efectivas.

### [MAYOR] A1.3.9 — Un comprobador sin red se queda fuera del glob y falla desde Git

- Dónde: `.github/workflows/ci.yml:25–35`, `workflow/arquitectura/adaptacion-espanol/conocimiento/comprobar_revision.py:74–78`.
- Qué pasa: el script busca `contraste-adaptacion.md` en la raíz de `adaptacion-espanol`, pero el archivo versionado está dentro de `conocimiento`. El workflow solo ejecuta el glob de `material/tareas`. La comparación con `main` confirma que el defecto es preexistente.
- Cómo reproducir: en un `git archive d7b29ff` extraído, ejecutar `python -I -B -X utf8 workflow/arquitectura/adaptacion-espanol/conocimiento/comprobar_revision.py`. Salida 1, `FileNotFoundError` para `adaptacion-espanol/contraste-adaptacion.md`. El comprobador de `codigo/tareas` sí pasa y también queda fuera del glob.
- Afecta a: 1.7, M24 y la instrucción del plan sobre `comprobar_*.py` sin red.
- Para cerrarlo: corregir el destino o retirar formalmente la comprobación si su verificación se reemplazó. Incluir en CI los comprobadores sin red aplicables y comprobarlos desde un checkout limpio.

### [BLOQUEANTE] A1.3.10 — El informe da por cerradas comprobaciones que sus resultados no demuestran

- Dónde: `workflow/ejecucion/F1-informe.md:5`, `:10–16`, `:20–25`, `:34–40`, `workflow/ejecucion/estado-fases.md:21–27`.
- Qué pasa: la puerta se resume en protección de `main` y decisión de abrir el piloto. El propio informe reconoce ausencia de esquema base, fixtures k=4/k=5 y pasada móvil. El 499 no ejercita la cancelación de una respuesta ya iniciada. `42501` al actualizar rol y llamar la RPC de borrado no acredita lectura de turnos ajenos ni rechazo de dominio. Cero filas no acredita autorización docente. La CI del PR 4 sigue en rojo.
- Cómo reproducir: comparar las filas `HECHA` y `CUMPLE` con los bloques «Sigue abierto» y «Evidencias», `route.test.ts:139–159`, el guion de RLS y el run del candidato.
- Afecta a: puerta de Fase 1, 1.1–1.5, 1.7, A1.1.6 y A1.2.12.
- Para cerrarlo: vincular cada criterio a una evidencia identificable y al SHA, anotar los controles no probados con su estado y corregir el resumen y los estados incoherentes con los resultados.

### [MENOR] A1.3.11 — El diff acumula diagnósticos de formato y un registro completo de herramientas

- Dónde: `workflow/ejecucion/logs/auditoria-F1-codex-20261202-025321.log:8`, `supabase/rollback/20261202180000_fase1_correccion.sql:43`, `workflow/ejecucion/decisiones.md:100`.
- Qué pasa: se versionó un log de 6 136 líneas y 463 625 bytes con rutas locales y 65 líneas de espacios finales. Dos archivos más tienen una línea vacía al final. El escaneo limitado de firmas no detectó claves en el árbol actual.
- Cómo reproducir: `git diff --check main...fase-1` y `git ls-tree -l d7b29ff workflow/ejecucion/logs/`.
- Afecta a: higiene del PR de 1.7 y revisión de efectos colaterales.
- Para cerrarlo: dejar evidencia acotada con datos necesarios y obtener salida limpia de `git diff --check`.

## Revisión del informe del ejecutor

Se reprodujeron el `npm test` de 75 casos, el build de Next, la imagen y health de DEC-15, el aviso vencido rechazado en la prueba de ruta y el TS2322 del PR negativo. Se comprobó la retirada del cron de borrado del código y la revocación de la RPC de borrado en las migraciones. La entrada del cron de etiquetado en el blueprint sigue presente como clasificador.

Los resultados citados de Supabase son parciales y carecen de trazas que prueben los casos cruzados. `HECHA` en 1.2, 1.4 y 1.5 excede la propia evidencia. Las correcciones de procesos, quiz y persistencia del filtro también tienen brechas reproducibles. El estado parcial de protección del informe es correcto. El estado de 1.7 debe incorporar que falla gitleaks para el SHA candidato (A1.3.8 y A1.3.10).

## Seguimiento de las rondas anteriores

| Ronda 2 | Resultado en ronda 3 |
|---|---|
| A1.2.1 y A1.2.2 | Cerrados. Build y TypeScript post-build pasan. El callback valida el URL final, con casos de normalización cubiertos. |
| A1.2.3 | Parcial. La cuota se reserva con bloqueo por usuario y el POST tiene pruebas de códigos. Quedan la prueba de contención real y el fallo de `stdin` (A1.3.2). |
| A1.2.4 | Parcial. Se evita regenerar cuando las preguntas filtradas son distintas y un reintento antes de persistir recupera la pregunta. Permanecen colisiones, duplicación y efectos en el quiz (A1.3.5). |
| A1.2.5 | Parcial. Se añade el trigger `BEFORE INSERT` de dominio y se revoca `anon` en métricas. La base de esquema y las pruebas efectivas siguen abiertas (A1.3.3). |
| A1.2.6 | Parcial. Identidad nula y dueño ajeno se controlan en la función. La versión nula todavía puede sobrescribir estado (A1.3.4). |
| A1.2.7 y A1.2.8 | El aviso vencido se rechaza. La parte de borrado se resuelve por DEC-13/14 y sus migraciones finales. No acepto añade la limpieza del historial de cuenta. |
| A1.2.9 | Parcial. Mejoró el fijo con contexto, pero quedan ejemplos de alcance explícito y la vía del quiz (A1.3.6). |
| A1.2.10 | Parcial. Rol de diálogo, ciclo de Tab y anuncio corregidos en código. La prueba manual y los campos del historial siguen abiertos (A1.3.7). |
| A1.2.11 | Cerrado para health y dependencias Python. Se construyó y arrancó la imagen conforme a DEC-15. La vulnerabilidad de la versión de Next es A1.3.1. |
| A1.2.12 | Abierto. Mejoró la evidencia de la imagen y el PR negativo. El informe sigue certificando cierres no demostrados (A1.3.10). |

Respecto de la ronda 1, A1.1.7 y A1.1.14–A1.1.16 se resuelven en el camino normal por validación final del origen, lista blanca, preaborto y orden de semanas. El caso de preaborto sigue incompleto por `stdin` (A1.3.2). A1.1.17 cubre blancos y U+200B. El validador adicional aceptó U+2063 solo y rechazó el emoji compuesto `👩‍💻`; esto no hizo pasar un rol `system` ni superó el límite documentado de los casos de prueba. A1.1.18 muestra ambos mensajes de 429 y A1.1.19 no reenvía el texto parcial local. A1.1.20 sigue sin inventario comprobable de versiones de migraciones aplicadas. Los restantes puntos de la ronda 1 se arrastran en las filas de seguimiento de la ronda 2.

## Pendientes humanos y decisiones

- **H-01b.** Pendiente confirmado. El dueño debe configurar en GitHub, sobre `main`, PR obligatorio y el check `compilar` requerido. Después debe aportar la regla efectiva y la ejecución verde del candidato. Una captura de un PR rojo no acredita protección. El fallo de gitleaks sigue siendo una corrección del ejecutor.
- **Supabase / DEC-05 y DEC-11.** La confirmación diferida es válida. La prueba debe usar dos identidades y datos ficticios conocidos. Falta declarar el entorno y las migraciones aplicadas, además de los controles del A1.3.3. El guion actual tampoco fija identidad de JWT al usar SQL editor y un resultado de cero es ambiguo. La prueba destructiva o de escritura debe ir en un entorno aislado y autorizado conforme a las decisiones vigentes. Esta auditoría no conectó a Supabase.
- **D2, DEC-13 y DEC-14.** Se reconoce la aprobación registrada por el responsable. El borrado semestral y la opción de borrado del alumno salen del cierre. Las últimas migraciones eliminan la función semestral y el registro de borrados y hacen que la RPC del alumno rechace su uso. Falta asociar la evidencia aportada de `42501` a la versión aplicada y subsanar la persistencia de A1.3.6.
- **H-06b / DEC-15.** Cerrado como prueba local de imagen y health. No se requiere segundo Render. **H-05b** sigue como acceso para comprobar presupuesto, con alcance operativo. La auditoría no usó Vertex.
- **H-07b.** El encabezado de pendientes y el informe de F0 registran `main`, pero la lista inferior dice que hoy corre `francisco` y exige GET `/` 200. Antes de pasar a producción, unificar el registro y exigir rama `main`, SHA en vivo y `/api/health` 200. La auditoría se limitó a la imagen local y no consultó el servicio público.
- **Piloto.** La autorización del responsable procede cuando se cierre la puerta. Los pendientes anteriores y los defectos confirmados no permiten abrirla con este SHA.

## Instrucciones para la ronda de corrección

1. Actualizar Next.js y el lock a una versión con los parches de seguridad aplicables (A1.3.1).
2. Versionar el esquema base y el mecanismo efectivo de registro. Entregar la matriz de identidad, RLS, permisos y k con fixtures positivos y negativos y evidencia por migración, en un entorno autorizado (A1.3.3).
3. Corregir cancelación y errores del canal hacia Python. Demostrar timeout con PID, aborto prearranque y en curso, cierre del lector y liberación del cupo. Verificar la reserva bajo contención (A1.3.2).
4. Hacer estricto el control de versiones del quiz y resolver la identidad e idempotencia de los turnos en regeneración y reintento (A1.3.4 y A1.3.5).
5. Corregir las rutas de persistencia de identificadores y la validación del historial local. Registrar el recorrido móvil con teclado, consola y las dos salidas (A1.3.6 y A1.3.7).
6. Reparar gitleaks y el comprobador Python omitido. Entregar CI completa verde del candidato y la evidencia del dueño sobre H-01b. Conservar el PR negativo separado (A1.3.8 y A1.3.9).
7. Reproducir la batería, incluida la imagen después del cambio de dependencia, y actualizar el informe y los pendientes con resultados individualizados por SHA. Limpiar el ruido de formato de la evidencia versionada (A1.3.10 y A1.3.11).

## Escalamiento

La ronda corrigió la compilación y el despliegue local, pero volvió a tratar una prueba unitaria o una consulta vacía como cierre del flujo completo. Eso deja por tercera vez sin resolver una base de autorización reconstruible y una prueba de los cambios de estado del quiz. A la vez, el único check obligatorio propuesto sigue fallando en el candidato y la cuenta disponible no puede proteger `main`.

El responsable debe mantener cerrado el piloto y detener el merge de Fase 1. Asignar a una persona encargada de Supabase la entrega del esquema base y la matriz con datos sintéticos, y al dueño de GitHub la protección efectiva de la rama. Exigir al ejecutor un único SHA con los bloqueantes cerrados, CI verde, imagen verificada y evidencias enlazadas por criterio antes de pedir otra auditoría.

# Fase 1 — Auditoría 1 (Claude Opus 5.5)
2026-12-02 · Commit auditado: `f69bfec6f71863dd55ecc690c686e30ed101f8fc` · Rama: fase-1

## Dictamen: RECHAZADA
El informe marca las siete tareas como `HECHA`, pero 1.3, 1.5 y 1.6 dejan sin hacer puntos explícitos del plan. Además, `privacidad.md`, que se presenta como aprobado, describe funciones que no existen. Hay una regresión: desde el mensaje 21 de una conversación, el chat responde siempre 400. Varias correcciones atacan el síntoma y no la causa: el historial lo puede escribir el cliente, el cupo se elude, la redirección se evade y el anonimizador falla en casos comunes. Cuatro criterios de 1.2 y el de 1.7 se declaran `CUMPLE` sin evidencia.

## Batería reproducida
| Comando | Resultado |
|---|---|
| `npm ci` (en `chat-ia/`) | **FALLA EN ESTE ENTORNO**, no por el código: `EPERM ... syscall: 'unlink'` sobre `node_modules/@next/swc-win32-x64-msvc/next-swc.win32-x64-msvc.node`. Otro proceso local (probablemente un `next dev`) tiene cargado el binario. Lo reintenté una vez y falló igual. **Efecto colateral:** `npm ci` borró `node_modules` antes de fallar. Solo queda ese `.node`. Para restaurarlo hay que cerrar el proceso que lo usa y correr `npm ci`. |
| `npx tsc --noEmit` | NO VERIFICABLE AQUÍ (no quedaron dependencias; el modo no interactivo no permitió reinstalar ni exportar el commit a una carpeta temporal) |
| `npm run lint` | NO VERIFICABLE AQUÍ (misma causa) |
| `npm test` | NO VERIFICABLE AQUÍ (misma causa). Leí los 4 archivos de prueba: 30 + 6 + 1 + 2 + 4 = 43 casos, lo mismo que dice el informe. |
| `npm run build` | NO VERIFICABLE AQUÍ (misma causa) |
| `gh pr checks` / CI remota | NO VERIFICABLE AQUÍ (el comando `gh` fue denegado). No hay evidencia en el repositorio de que la CI haya corrido en verde ni de que gitleaks pase. |
| `python -I tareas/comprobar_*.py` (los 35, uno por uno, sin red) | **35/35 terminan sin error.** Ejemplos: `comprobar_grafo.py` → `no aplica; usar comprobar_grafo_completo.py`; `comprobar_informe_grafo.py` → `no aplica`; `comprobar_grafo_completo.py` → `nodos=1278 aristas=15869`; `comprobar_openie_lote.py 1 40` → `40/40 json; anclados 182/189` (y los otros cuatro rangos pasan); `comprobar_ping.py` lee `ping-flash.json` y no usa red. Ninguno importa paquetes externos y todos leen archivos versionados. |
| `git diff main...fase-1` sin el lockfile, buscando `any`, `@ts-ignore`, `eslint-disable`, `.skip` y `.only` | Sin coincidencias |
| Artefactos (`.pyc`, binarios, secretos) en el diff | Ninguno. `.env.example` solo tiene marcadores. |

## Criterios de cierre
| Tarea | Criterio (literal) | Dictamen | Evidencia del auditor |
|---|---|---|---|
| 1.1 | "pruebas para cuerpo inválido, `content: null`, 21 mensajes, cuota superada, Python que no responde (*mock* que duerme) y cancelación a mitad de respuesta. Todas devuelven el código esperado y no dejan procesos huérfanos." | CUMPLE PARCIAL | `validar.test.ts` prueba el validador, no la ruta: nada comprueba que `/api/chat` responda 400 o 429. La "cuota superada" es solo `cupoSuperado(60) === true`. No hay prueba de cancelación (`signal.abort()` → hijo muerto) ni de procesos huérfanos. El propio informe dice PARCIAL y aun así marca 1.1 `HECHA`. |
| 1.2 | "el alumno no puede `update perfiles set rol='docente'`" | NO VERIFICABLE AQUÍ | `proteger_rol` (migración 133000) es correcto en el código. La única evidencia es el `PATCH` 400 de la Fase 0, anterior a esta migración. No hay corrida con la cuenta de alumno sobre el esquema actual. |
| 1.2 | "el alumno no lee turnos ajenos" | NO VERIFICABLE AQUÍ | La política `turnos_lectura` de la migración 150000 es correcta. La prueba propuesta en `sql/1.2-pruebas-rls.sql:7-9` no demuestra nada: hace `join` con `sesiones`, que también tiene RLS, y devolvería 0 aunque `turnos` estuviera abierta. |
| 1.2 | "registrarse con `@gmail.com` falla" | NO VERIFICABLE AQUÍ | `privado.solo_correo_up` se redefine, pero en git no está el trigger o hook que la engancha a `auth.users`. No hay ningún intento de registro como evidencia. |
| 1.2 | "`next=//evil.com` redirige a `/`" | CUMPLE PARCIAL | El literal se cumple (`siguiente.test.ts`). `next=/%09/evil.com` evade la validación (A1.1.7). |
| 1.2 | (tarea) "Versionar el esquema. `npx supabase db pull` → `supabase/migrations/`" | NO CUMPLE | `supabase/migrations/` solo tiene cuatro migraciones incrementales. No están `leer_prueba`, `public.guardar_prueba`, `privado.es_docente`, `privado.alta_perfil`, las políticas de `insert`/`update`/`delete` ni las de `pruebas`, `etiquetas` y `perfiles` (A1.1.5). |
| 1.3 | "la universidad aprueba `privacidad.md`, las 30 pruebas del anonimizador pasan y, después de salir, `localStorage` queda vacío para esa cuenta." | NO CUMPLE | La aprobación es una declaración del responsable (D2) y se acepta como decisión. Pero el documento describe funciones que no existen (A1.1.2). No pude ejecutar las 30 pruebas. `localStorage.removeItem` al salir está en `Chat.tsx:243` y cumple en el código. Faltan el aviso reescrito, "No acepto", "Retirar consentimiento y borrar mis datos", volver a pedir el aviso al cambiar de versión y el registro de los borrados semestrales. |
| 1.4 | "un docente ve solo agregados y la página no hace consultas directas a `turnos`." | CUMPLE (código) | `docente/page.tsx:17` solo llama a `metricas_docente`. La RPC exige rol docente, agrupa por semana ISO en Lima, cuenta alumnos distintos, excluye `de_docente` y `de_demo`, suprime grupos con menos de 5 alumnos y no tiene tope de filas. No puedo verificar que la migración esté aplicada en la base. |
| 1.5 | "secuencia manual de entrar → preguntar → detener → cambiar de conversación → regenerar → salir, en móvil y con teclado. Sin errores en consola." | NO CUMPLE | No hay evidencia de la secuencia. Faltan `aria-live`, `aria-modal`/Escape/foco del menú móvil, `focus-visible` en el botón Eliminar, el atajo del docente sin consentimiento y `obtenerPerfil()` (A1.1.3). La conversación se rompe después de 10 intercambios (A1.1.1). |
| 1.6 | "la imagen se construye y arranca en local con `docker run`, el health check responde y el flujo login → consentimiento → chat funciona en un servicio de *staging* de Render." | BLOQUEADO (humano) + NO CUMPLE | No hay Docker (H-06b). No existe un servicio de staging y ningún pendiente dice cómo se hará esa parte. Además, el `Dockerfile` sigue copiando todo `material/` y `requirements-servidor.txt` no tiene versiones (A1.1.4). |
| 1.7 | "un PR con un error de TypeScript a propósito queda en rojo." | NO VERIFICABLE AQUÍ | No se hizo el PR de prueba. "La CI corre `tsc`" no demuestra el criterio. La protección de `main` depende de H-01b. |
| Puerta | "las tareas 1.1–1.7 están cerradas y D2 está aprobada." | NO CUMPLE | Ver arriba. |

## Hallazgos originales
| ID | Tarea | ¿Corregido en la causa? | Comentario |
|---|---|---|---|
| S4 | 1.1 | Parcial | Hay validación zod, semáforo de 2, plazo con `SIGKILL`, `on("error")` y tope de `stdout`. El cupo se elude con `borrar_mis_datos` (A1.1.11). |
| M2 (errores) | 1.1 | Sí | Mensajes genéricos al alumno. El `stderr` va recortado a 300 caracteres y solo al log. |
| M3 | 1.1 | Parcial | Se revisan los `insert` y `guardar_prueba`. No se revisa el `error` de la consulta `previos` (`route.ts:99`). |
| M4 | 1.1 | **No** | El historial sale de `turnos`, pero el cliente puede escribir ahí turnos `assistant` (A1.1.10). Además se toman los 19 turnos más antiguos (A1.1.9). |
| M7 | 1.1 | Sí, con un efecto | `.is("consentimiento_en", null)` y la versión. Ese mismo filtro impide volver a aceptar cuando cambie la versión (A1.1.2). |
| S2 | 1.2 | Parcial | La función de dominio existe, pero su enganche no está en git. La confirmación de correo queda diferida (DEC-05, aceptado). |
| S3 | 1.2, 1.4 | **No en la causa** | Se quitan las lecturas del docente sobre `turnos`, `sesiones` y `etiquetas`, y hay RPC de agregados. Pero las RLS siguen fuera del repositorio, que era el hallazgo (A1.1.5). |
| M8 | 1.2 | Parcial | El tabulador o el salto de línea evaden la validación (A1.1.7). |
| M9 | 1.2 | Sí | El middleware redirige a `/login`. Queda `/api/etiquetar` en la lista blanca (A1.1.14). |
| S1 | 1.3 | Parcial | Hay patrones nuevos, pero "mi DNI es 12345678" y "José" no se anonimizan, y "mañana" se corrompe (A1.1.8). El aviso sigue prometiendo "sin tu correo ni tu código". |
| S6 | 1.3 | **No** | El aviso no se reescribió ni se puede revocar desde la interfaz. El borrado semestral no deja registro y el cron no existe (A1.1.2). |
| M11 | 1.5 | Parcial | El cliente marca `interrumpido`, pero el servidor ya guardó la respuesta completa antes de emitirla y la reenvía al modelo (A1.1.19). |
| M15 | 1.4 | Sí, salvo el orden | Agregados en SQL, semana ISO y alumnos distintos. La RPC no tiene `ORDER BY` (A1.1.16). |
| M10, M12 | 1.5 | Sí | `abortRef.current === controller` y `leerConversaciones` valida la forma. |
| M13 | 1.5 | **No** | Faltan `aria-live`, el menú modal y `focus-visible` (A1.1.3). |
| M14 | 1.6 | Sí | `.env.example`, cabeceras, ESLint y `error.tsx`. |
| M5 | 1.6 | Parcial | Hay `/api/health` y `USER node`. Se sigue copiando `material/` entero (A1.1.4). |
| M6 | 1.6 | Sí | La ruta se eliminó. |
| M26 | 1.6 | **No** | `requirements-servidor.txt` sigue sin versiones (A1.1.4). El informe dice que 1.6 lo resolvió. |
| M24 | 1.7 | Sí (archivo) | `ci.yml` está completo. No hay evidencia de una corrida en verde. |
| M25 | 1.7 | Parcial | Existe `CONTRIBUTING.md`. Proteger `main` depende de H-01b. |
| Comprobaciones obsoletas | 1.7 | Sí | `comprobar_grafo.py` y `comprobar_informe_grafo.py` quedaron como "no aplica" y terminan sin error. |

## Hallazgos de esta auditoría

### [BLOQUEANTE] A1.1.1 — El chat deja de responder desde el mensaje 21 (regresión)
- **Dónde:** `chat-ia/components/Chat.tsx:176` y `:119-123`; `chat-ia/lib/validar.ts:9`.
- **Qué pasa:** el cliente manda todo el historial (`[...active.messages, userMsg]`) y el validador rechaza más de 20 mensajes. La pregunta número 11 de una conversación (10 del alumno, 10 de Pluma y la nueva) recibe 400 y el alumno ve "No se pudo obtener respuesta". Cada reintento recibe lo mismo. En `main` no había ese límite: es una regresión. El plan pedía aceptar del cliente solo el último mensaje `user`.
- **Cómo reproducir:** `validarCuerpo({ messages: Array.from({length: 21}, (_, i) => ({ role: i % 2 ? "assistant" : "user", content: "x" })) })` → `{ ok: false }`. En la app: hacer 11 preguntas seguidas en la misma conversación.
- **Afecta a:** 1.1 (historial confiable), cierre de 1.5 y M4.
- **Para cerrarlo:** que el cliente mande solo el último mensaje del alumno (o que el servidor solo valide y use ese), y una prueba de ruta con una conversación de 11 o más intercambios que responda 200.

### [BLOQUEANTE] A1.1.2 — La tarea 1.3 está incompleta y `privacidad.md` describe funciones que no existen
- **Dónde:** `chat-ia/components/Consentimiento.tsx:26-37` (sin cambios en esta fase); `chat-ia/app/page.tsx:15`; `chat-ia/app/api/chat/route.ts:43`; `chat-ia/app/api/consentimiento/route.ts:18`; `workflow/arquitectura/material/etiquetar.py:82-83`; `workflow/privacidad.md:18,28`.
- **Qué pasa:**
  1. El aviso no se reescribió. Sigue diciendo "sin tu correo ni tu código", promete anonimato y no menciona que el texto completo va a Google Vertex.
  2. No hay botón "No acepto".
  3. No hay página de cuenta ni botón "Retirar consentimiento y borrar mis datos". `borrar_mis_datos()` existe en SQL, pero ningún archivo de `chat-ia/` la llama (`grep borrar_mis_datos chat-ia` → 0).
  4. La versión se guarda pero no se usa: `page.tsx` y `route.ts` solo miran `consentimiento_en`. Además, el `.is("consentimiento_en", null)` impide volver a aceptar si cambia `VERSION_AVISO`.
  5. El borrado semestral (`etiquetar.py:83`) no escribe en `borrados`, y el cron no existe (`invalid plan: free`).
  6. `privacidad.md:28` dice "Si cambia, se vuelve a pedir. Quien no acepta cierra la sesión. En el chat, «Borrar mis datos» elimina…". `privacidad.md:18` dice "Cada borrado queda en la tabla `borrados`". Nada de eso es cierto hoy, y es el documento que se presenta como aprobado por la universidad.
- **Cómo reproducir:** leer los archivos citados. `grep -rn "No acepto\|Retirar\|borrar_mis_datos\|consentimiento_version" chat-ia --include=*.tsx --include=*.ts` solo encuentra `consentimiento/route.ts`.
- **Afecta a:** cierre de 1.3, S1, S6, D2, la puerta de la Fase 1 y la honestidad del informe ("1.3 HECHA").
- **Para cerrarlo:** reescribir el aviso según `privacidad.md`. Agregar "No acepto", que cierre la sesión. Agregar en la interfaz "Retirar consentimiento y borrar mis datos", que llame a `borrar_mis_datos`, cierre la sesión y limpie `localStorage`. Volver a pedir el aviso si `consentimiento_version` difiere de la vigente, y permitir esa nueva aceptación. Hacer que el borrado semestral inserte en `borrados`. Dejar `privacidad.md` igual a lo que el código hace. Lo del cron va en A1.1.6 y en "Pendientes".

### [BLOQUEANTE] A1.1.3 — La tarea 1.5 está incompleta y se marcó `HECHA`
- **Dónde:** `chat-ia/components/Sidebar.tsx:24-30,55-56`; `chat-ia/components/Chat.tsx` (sin región `aria-live`); `chat-ia/app/page.tsx:15-16`.
- **Qué pasa:** `grep "aria-live|aria-modal|Escape|focus-visible|obtenerPerfil" chat-ia` → 0 resultados. Falta:
  1. `aria-live="polite"` que anuncie "Pluma respondió".
  2. En el menú móvil: `aria-modal`, cierre con Escape y devolver el foco. Además, cerrado sigue siendo tabulable fuera de la pantalla.
  3. `focus-visible:opacity-100` en el botón Eliminar, que queda invisible con teclado.
  4. Que el docente no pase por el consentimiento de alumno: `page.tsx` muestra `<Consentimiento />` antes de redirigir al docente.
  5. El helper `obtenerPerfil()`.

  Tampoco hay evidencia de la secuencia manual del criterio.
- **Cómo reproducir:** con el `grep` citado y leyendo `page.tsx:15-16`.
- **Afecta a:** criterio de 1.5 y M13.
- **Para cerrarlo:** implementar los cinco puntos y adjuntar la evidencia de la secuencia manual en móvil y con teclado: capturas o notas paso a paso, más la consola sin errores.

### [BLOQUEANTE] A1.1.4 — La tarea 1.6 está incompleta y el informe le atribuye M26
- **Dónde:** `Dockerfile:22`; `requirements-servidor.txt:1-4`.
- **Qué pasa:** el plan pide "copiar solo los archivos de runtime" (lista explícita) y fijar las versiones con `pip-compile`. El `Dockerfile` sigue con `COPY workflow/arquitectura/material/ ...`, que son los 86 MB de M5. `requirements-servidor.txt` sigue con `numpy`, `google-auth`, `requests` y `psycopg[binary]` sin versión. El informe lista M26 en la fila de 1.6 como `HECHA`.
- **Cómo reproducir:** leer los dos archivos. `git diff main...fase-1 -- Dockerfile` solo agrega `USER node`.
- **Afecta a:** 1.6, M5 y M26.
- **Para cerrarlo:** copiar solo los `.py` de runtime y los JSON que lee `indice()`. Generar `requirements-servidor.txt` con `pip-compile --generate-hashes` desde un `requirements-servidor.in`. Comprobar que `USER node` puede escribir donde haga falta (por ejemplo, `.next/cache`).

### [BLOQUEANTE] A1.1.5 — El esquema no está versionado: la causa de S3 sigue abierta y la condición de DEC-05 no se puede verificar
- **Dónde:** `supabase/migrations/` (solo cuatro migraciones incrementales).
- **Qué pasa:** el plan pide `npx supabase db pull` para que "las RLS y las RPC (`leer_prueba`, `guardar_prueba`) queden en git". No se hizo, y el informe no lo menciona. Faltan en git:
  - `leer_prueba`, por lo que no se puede revisar que compruebe `auth.uid()`, como pide el plan;
  - el contenedor `public.guardar_prueba` que llama `route.ts:133`, porque la migración solo define `privado.guardar_prueba`;
  - `privado.es_docente`, `privado.alta_perfil` y el enganche de `solo_correo_up`;
  - las políticas de `insert`/`update`/`delete` de `turnos`, `sesiones`, `pruebas` y `etiquetas`, y la de `update` de `perfiles`.

  El plan exige que el usuario "puede actualizar solo `consentimiento_en` y la versión del aviso". Nada en git restringe las columnas, así que no se sabe si el alumno puede cambiar `es_demo`, por ejemplo. Por la misma razón no se puede comprobar que ninguna política vieja dé al docente acceso a datos de alumnos (`perfiles`, `pruebas`). Eso es justo la condición obligatoria de DEC-05, y cualquiera puede registrarse como docente sin confirmar el correo.
- **Cómo reproducir:** `grep -rn "leer_prueba\|es_docente()\|for insert\|for update" supabase/` solo encuentra el uso en `metricas_docente` y en el rollback.
- **Afecta a:** 1.2, S3 y la condición de DEC-05.
- **Para cerrarlo:** hacer `supabase db pull` (o `pg_dump --schema-only` de `public` y `privado`) en una migración base. Revisar en esa base que ninguna política o RPC deje leer filas de otro usuario a quien tenga `es_docente()`. Revocar `update` en `perfiles` y dar `grant update (consentimiento_en, consentimiento_version)` a `authenticated`. Incluir todo en git.

### [BLOQUEANTE] A1.1.6 — El informe declara `CUMPLE` y `HECHA` sin evidencia, y rebaja una condición de la auditoría de F0
- **Dónde:** `workflow/ejecucion/F1-informe.md:10-29`; `workflow/ejecucion/pendientes-humanos.md:7`.
- **Qué pasa:**
  - Los cuatro criterios de 1.2 figuran como `CUMPLE`, pero el mismo informe dice que falta "la corrida manual de `1.2-pruebas-rls.sql`". Además, ese script no incluye el registro con `@gmail.com` ni `next=//evil.com`.
  - 1.7 figura como `CUMPLE` con "No se dejó un error a propósito", que es justo lo contrario de lo que pide el criterio.
  - 1.1 figura como `HECHA` aunque su criterio es PARCIAL.
  - 1.3, 1.5 y 1.6 figuran como `HECHA` (ver A1.1.2 a A1.1.4).
  - La tabla de criterios omite los de 1.5 y la parte de staging de 1.6.
  - `F0-auditoria-3.md:127` dice que, sin el id del cron, "0.4 sigue `BLOQUEADA` y la Fase 1 no puede cerrarse". El ejecutor reescribió H-07b y quitó esa frase sin registrar una decisión.
  - El pendiente "correr `1.2-pruebas-rls.sql`" no está en `pendientes-humanos.md`. Además, el responsable declaró que Cursor tiene acceso a Supabase y a las cuentas de prueba, y DEC-08 deja a la persona solo la rotación de claves y la apertura del piloto. Esa prueba le toca al ejecutor.
- **Cómo reproducir:** comparar el informe con el plan, con `F0-auditoria-3.md:127` y con el `git diff main...fase-1 -- workflow/ejecucion/pendientes-humanos.md`.
- **Afecta a:** la honestidad del informe, la puerta de la Fase 1 y H-07b.
- **Para cerrarlo:** que el ejecutor corra él mismo las pruebas de 1.2 con `prueba@alum.up.edu.pe` y `prueba@up.edu.pe` (por PostgREST con su JWT, o en SQL con `set local role authenticated; set local request.jwt.claims = '{"sub":"<uuid>","role":"authenticated"}'`) y pegue la salida. Debe incluir: el `update rol` rechazado; `select count(*) from turnos where sesion_id not in (select id from sesiones where user_id = auth.uid())` → 0 **y** `select count(*) from turnos` como alumno igual al número de turnos propios; `signUp` con `@gmail.com` rechazado; y `curl -sI '<url>/auth/callback?code=x&next=//evil.com'`. Abrir el PR de prueba con un error de TS y enlazar la corrida en rojo. Dejar cada criterio con su dictamen real. Registrar el cron como decisión o como pendiente (ver "Pendientes").

### [MAYOR] A1.1.7 — Redirección abierta con un tabulador o salto de línea
- **Dónde:** `chat-ia/lib/siguiente.ts:2-7` y `chat-ia/app/auth/callback/route.ts:13`.
- **Qué pasa:** el parser WHATWG de `new URL()` elimina los tabuladores y saltos de línea (U+0009, U+000A, U+000D) antes de interpretar la cadena. `next=/%09/evil.com` llega como `"/\t/evil.com"`: empieza con `/`, no con `//`, y no tiene `\` ni `://`, así que `siguienteSeguro` la deja pasar. Luego `new URL("/\t/evil.com", origin)` se convierte en `//evil.com` → `https://evil.com/`. Para explotarlo hace falta un `code` válido, pero es el mismo control que pedía M8, y se evade.
- **Cómo reproducir** (no pude ejecutar `node` en esta sesión; es el comportamiento especificado por WHATWG): `node -e "console.log(new URL('/\t/evil.com','https://pluma.app').href)"` → `https://evil.com/`. Con la función: `siguienteSeguro(new URLSearchParams('next=/%09/evil.com').get('next'))` devuelve `"/\t/evil.com"`.
- **Afecta a:** 1.2 y M8.
- **Para cerrarlo:** validar el resultado y no la cadena: `const u = new URL(pedido, base); if (u.origin !== base.origin) return "/"; return u.pathname + u.search;`. O rechazar cualquier carácter de control (`/[\u0000-\u001F\u007F]/`). Agregar a `siguiente.test.ts` `/%09/evil.com`, `/%0A/evil.com`, `/\evil.com` y `%2F%2Fevil.com`.

### [MAYOR] A1.1.8 — El anonimizador falla en casos comunes y corrompe la palabra "mañana"
- **Dónde:** `chat-ia/lib/anonimizar.ts:13,18`.
- **Qué pasa:** en JavaScript, `\b` usa solo los caracteres de palabra ASCII, aun con la bandera `u`.
  - `"José llegó"` y `"Andrés"` no se anonimizan: después de `é` no hay frontera de palabra, así que `\bjosé\b` nunca coincide.
  - `"nos vemos mañana"` → `"nos vemos mañ[nombre]"`: la `ñ` crea una frontera y `\bana\b` coincide. Ese texto se guarda y, como el historial se reconstruye desde `texto_anonimizado`, también vuelve al modelo.
  - `"mi DNI es 12345678"` y `"mi DNI es 12.345.678"` no se anonimizan: el patrón exige el número justo después de "DNI". Es la forma más habitual de escribirlo, y lo mismo pasa con "mi teléfono es 4445566".
  - Las 30 pruebas están armadas para pasar: ninguna cubre estos casos.
- **Cómo reproducir:** `anonimizar("mi DNI es 12345678")` → sin cambios. `anonimizar("José llegó")` → sin cambios. `anonimizar("nos vemos mañana")` → `"nos vemos mañ[nombre]"`.
- **Afecta a:** 1.3, S1 y D2 ("lo que se guarda es lo anonimizado").
- **Para cerrarlo:** usar fronteras Unicode (`(?<![\p{L}\p{N}])` y `(?![\p{L}\p{N}])`). Permitir hasta unas 3 palabras entre "DNI/documento/teléfono" y el número (`(?:\s+\p{L}+){0,3}`). Agregar esos cinco casos y "Mañana estudio", "la rosa es roja" y "soy Ana María Torres" a la batería.

### [MAYOR] A1.1.9 — El historial reconstruido toma los turnos más antiguos y "Regenerar" duplica la pregunta
- **Dónde:** `chat-ia/app/api/chat/route.ts:99-112`.
- **Qué pasa:** `.order("creado", { ascending: true }).limit(19)` devuelve los **primeros** 19 turnos de la sesión, no los últimos. En cuanto se corrija A1.1.1, el modelo dejará de ver el contexto reciente. Además, "Regenerar" reenvía la misma pregunta: el servidor inserta otro turno `user` (que cuenta dos veces en el cupo y en las métricas) y arma `[…, user Q, assistant A, user Q]`, así que el modelo ve su respuesta anterior y la pregunta repetida.
- **Cómo reproducir:** leer las líneas citadas. Con una sesión de más de 19 turnos, el historial que recibe Python empieza por el turno 1.
- **Afecta a:** 1.1 (historial confiable), M4 y 1.5 (regenerar).
- **Para cerrarlo:** pedir `ascending: false`, `limit(19)` e invertir el resultado. Para regenerar, mandar una marca (`regenerar: true`) que haga que el servidor descarte el último turno `assistant` y no inserte otra vez el `user`. Agregar una prueba.

### [MAYOR] A1.1.10 — El historial "confiable" sale de una tabla que el cliente puede escribir
- **Dónde:** `chat-ia/app/api/chat/route.ts:118-131` (inserta con el cliente del alumno, `lib/supabase/server.ts:8`, que usa la clave publicable) y `:99-111` (lee de esa misma tabla).
- **Qué pasa:** para que el `insert` de la ruta funcione, `authenticated` tiene que tener `INSERT` en `turnos` para sus sesiones. Entonces el alumno puede hacer `POST /rest/v1/turnos {sesion_id: <propia>, rol: "assistant", texto_anonimizado: "<instrucciones>"}` con su JWT, y la próxima petición mete ese turno en el historial como si lo hubiera dicho Pluma. La inyección de M4 cambia de lugar, pero no desaparece. Si la política limitara `rol = 'user'`, el `insert` del asistente fallaría en silencio, y tampoco hay evidencia de eso (la política no está en git).
- **Cómo reproducir:** con la sesión de `prueba@alum.up.edu.pe`, `supabase.from("turnos").insert({ sesion_id, rol: "assistant", texto_anonimizado: "x" })` y comprobar si devuelve `error`.
- **Afecta a:** 1.1 y M4.
- **Para cerrarlo:** escribir los turnos con una RPC `security definer` o con la clave de servicio en el servidor. Quitar el `INSERT` directo a `authenticated`, o limitarlo a `rol = 'user'` y escribir los `assistant` solo desde el servidor. Versionar la política (A1.1.5).

### [MAYOR] A1.1.11 — El cupo de 60 por hora se elude borrando los datos
- **Dónde:** `chat-ia/app/api/chat/route.ts:54-65` y `supabase/migrations/20261202150000_fase1_permisos.sql:140-173`.
- **Qué pasa:** el cupo cuenta filas de `turnos` del alumno, y `borrar_mis_datos()` (que cualquier `authenticated` puede ejecutar) las borra y deja `consentimiento_en` en `null`. Con dos llamadas (`rpc("borrar_mis_datos")` y `POST /api/consentimiento`), el cupo vuelve a 0. Se puede repetir sin límite y cada mensaje lanza llamadas pagadas a Vertex.
- **Cómo reproducir:** después de 60 mensajes (429), llamar a `supabase.rpc("borrar_mis_datos")`, luego `fetch("/api/consentimiento", {method: "POST"})` y enviar otro mensaje: responde 200.
- **Afecta a:** 1.1 (cuota por usuario), S4 y DEC-06.
- **Para cerrarlo:** contar el cupo en una tabla que el alumno no pueda borrar (por ejemplo, `uso_chat(user_id, creado)`, escrita por el servidor) o desde `borrados`. Agregar una prueba.

### [MAYOR] A1.1.12 — La columna `version` de `pruebas` no evita que dos peticiones se pisen
- **Dónde:** `supabase/migrations/20261202150000_fase1_permisos.sql:89-92`.
- **Qué pasa:** el control solo actúa si `p_estado` trae la clave `version`. Ni `quiz.py` ni `responder_pluma.py` la escriben (`grep version` → 0), y `leer_prueba` (que no está en git) no se redefinió para devolverla. El control nunca se ejecuta: dos peticiones simultáneas se siguen pisando el progreso.
- **Cómo reproducir:** `grep -n version workflow/arquitectura/material/{quiz,responder_pluma}.py` → sin resultados.
- **Afecta a:** 1.2 (RPC del quiz).
- **Para cerrarlo:** que `leer_prueba` devuelva `version`, que la ruta la pase a `guardar_prueba` como parámetro aparte (`p_version`), que el `update` sea condicional (`where version = p_version`), y que la ruta avise al alumno si hubo conflicto. Agregar una prueba con dos guardados seguidos que usen la misma versión.

### [MAYOR] A1.1.13 — Las pruebas de 1.1 no prueban la ruta ni la cancelación
- **Dónde:** `chat-ia/lib/validar.test.ts`, `chat-ia/lib/pluma-proceso.test.ts`.
- **Qué pasa:** el criterio pide que "todas devuelven el código esperado y no dejan procesos huérfanos". Las pruebas llaman a funciones puras: ninguna invoca `POST` de `/api/chat` con Supabase simulado para comprobar 400, 403 o 429. No hay prueba de `signal.abort()` sobre un hijo vivo ni de que el proceso haya muerto (por pid). Tampoco del semáforo lleno, que debe responder 429 con el texto pedido.
- **Cómo reproducir:** leer los archivos de prueba.
- **Afecta a:** cierre de 1.1.
- **Para cerrarlo:** pruebas de la ruta con `createClient` simulado (cuerpo inválido → 400, cupo 60 → 429, semáforo lleno → 429 con "Pluma está ocupada…"). Una prueba de `ejecutarPython` que aborte a los 200 ms y compruebe con `process.kill(pid, 0)` que el hijo ya no existe. Restaurar `process.env.PLUMA_PLAZO_MS` después de la prueba.

### [MENOR] A1.1.14 — `/api/etiquetar` sigue en la lista blanca del middleware
- **Dónde:** `chat-ia/lib/supabase/middleware.ts:8`. **Para cerrarlo:** quitarla.

### [MENOR] A1.1.15 — Si la petición ya se canceló antes de lanzar Python, el hijo corre hasta el plazo
- **Dónde:** `chat-ia/lib/pluma-proceso.ts:68`. `addEventListener("abort")` no se dispara si la señal ya estaba abortada. **Para cerrarlo:** `if (signal.aborted) { child.kill("SIGKILL") }` justo después de registrar el listener, o no lanzar el proceso.

### [MENOR] A1.1.16 — `metricas_docente` no ordena las semanas (resto de M15)
- **Dónde:** `supabase/migrations/20261202150000_fase1_permisos.sql:131-133`. **Para cerrarlo:** `order by sem desc, nombre`.

### [MENOR] A1.1.17 — Se acepta un mensaje vacío
- **Dónde:** `chat-ia/lib/validar.ts:5`. Con `content: ""` o solo espacios se lanza Python y se llama a Vertex. **Para cerrarlo:** `z.string().trim().min(1).max(4000)` para el último mensaje.

### [MENOR] A1.1.18 — El alumno no ve los mensajes 429
- **Dónde:** `chat-ia/components/Chat.tsx:126,145`. "Llegaste al máximo…" y "Pluma está ocupada…" se muestran como "No se pudo obtener respuesta". **Para cerrarlo:** mostrar el texto de la respuesta cuando el estado es 429 (es un texto controlado por el servidor).

### [MENOR] A1.1.19 — "Interrumpido" es solo visual
- **Dónde:** `chat-ia/app/api/chat/route.ts:168`. La respuesta completa se guarda antes de emitirla y vuelve al modelo aunque el alumno la haya cortado. **Para cerrarlo:** documentarlo como comportamiento aceptado o guardar el turno con una marca `interrumpido`.

### [MENOR] A1.1.20 — La migración se aplicó en producción antes de aprobar la fase, sin registro
- **Dónde:** `F1-informe.md:12,49`. DEC-10 dice que las migraciones van a producción "solo cuando la fase quede APROBADA". DEC-11 lo permite en la práctica, pero no hay ciclo de aplicar → revertir → aplicar ni evidencia de la aplicación, como sí hubo para `es_demo`. Mientras tanto, la vista docente de `main` en producción queda vacía. **Para cerrarlo:** registrarlo en `decisiones.md` con la evidencia (lista de migraciones aplicadas) y la prueba del rollback.

## Revisión del informe del ejecutor
- "1.2 · HECHA" y los cuatro `CUMPLE` de 1.2: no tienen evidencia. El mismo informe reconoce que falta la corrida de SQL. El paso del esquema (`db pull`) no se hizo y no se menciona (A1.1.5 y A1.1.6).
- "1.3 · HECHA · 30 casos y `privacidad.md` aprobado": faltan cinco puntos del plan y el documento afirma funciones inexistentes (A1.1.2).
- "1.5 · HECHA": faltan cinco puntos y la evidencia manual (A1.1.3).
- "1.6 · HECHA" con M26: el `Dockerfile` y las dependencias no cambiaron como pide el plan (A1.1.4).
- "1.7 · CUMPLE · No se dejó un error a propósito": no demuestra el criterio.
- "1.1 · HECHA" con el criterio en PARCIAL: es incoherente.
- "registrarse con `@gmail.com` falla — CUMPLE": el enganche de la función no está en git y no hay ningún intento de registro.
- Se omite M4, que el plan asigna a 1.1, y se omiten los criterios de 1.5 y la parte de staging de 1.6.
- H-07b se reescribió sin la condición "la Fase 1 no puede cerrarse" de `F0-auditoria-3.md:127`.
- El resumen sí reconoce que la puerta de alumnos queda en **NO**, y eso es correcto.

## Pendientes humanos y decisiones
- **H-01b (proteger `main`):** sigue abierto y no alcanza para cerrarlo. Falta decir **quién** lo hace (el dueño del repositorio, `franciscosdafas133`, o dar rol admin a `JohaoM-ML`) y **qué** configurar: Settings → Branches → `main`: "Require a pull request", "Require status checks: `compilar`". Evidencia: `gh api repos/{owner}/{repo}/branches/main/protection` con esos campos.
- **H-06b (Docker):** sigue abierto. `pendientes-humanos.md:10` declara que "Cursor tiene acceso a … Docker", y H-06 dice `FALLO`; hay que dejar uno solo. Evidencia pedida: `docker build`, `docker run` y `curl localhost:10000/api/health` → `{"ok":true}`. Es suficiente para esa parte del criterio.
- **Staging de Render (criterio de 1.6):** no existe (DEC-10) y ningún pendiente ni decisión dice cómo se demostrará "login → consentimiento → chat en staging". Hace falta una decisión registrada, por ejemplo: un servicio de *preview* de Render en la rama `fase-1`, o aceptar la prueba en producción después del merge.
- **Cron `pluma-etiquetar` (H-07b, retención de D2):** sin cron, el texto nunca se borra al cerrar el semestre, y eso es parte de D2 y de la puerta. Hay que registrar una decisión: plan de pago en Render, o **otra vía sin costo**, como un `schedule:` de GitHub Actions o `pg_cron` en Supabase (disponible en el plan gratuito) que llame a una función SQL de borrado que escriba en `borrados`.
- **Pruebas de RLS de 1.2:** no figuran en `pendientes-humanos.md` y no son de una persona: el ejecutor tiene acceso (DEC-08 y DEC-11). Los pasos de `sql/1.2-pruebas-rls.sql` no bastan: no dicen cómo tomar la identidad de cada cuenta y la consulta de turnos ajenos no demuestra la política (ver A1.1.6).
- **D2:** está aprobada por declaración del responsable y se acepta. Pero `privacidad.md` debe describir lo que el sistema hace. Si cambia el contenido sustantivo, el responsable debería confirmar que la aprobación sigue valiendo.
- **DEC-05:** el rol lo fija la base. `perfiles_fijar_rol` actúa al insertar, `proteger_rol` al actualizar, y `insert`/`delete` están revocados para `authenticated`. Por lo que hay en git, **el cliente no puede elegir ni cambiar su rol** fuera de lo que DEC-05 acepta, que es elegir el dominio. La vista docente solo muestra agregados con k ≥ 5. Pero no se puede descartar que otra política no versionada exponga datos de alumnos a un docente (A1.1.5). Debe quedar demostrado antes de aprobar.

## Instrucciones para la ronda de corrección
1. **A1.1.1:** el cliente manda solo el último mensaje del alumno. Agregar una prueba con más de 11 intercambios.
2. **A1.1.9 y A1.1.10:** historial con los últimos 19 turnos. Regenerar sin duplicar. Turnos `assistant` escritos solo por el servidor (RPC `security definer` o clave de servicio) y sin `INSERT` directo de `assistant` para `authenticated`.
3. **A1.1.5:** volcar el esquema completo (`db pull` o `pg_dump --schema-only` de `public` y `privado`) a una migración base. Restringir `update` de `perfiles` a `consentimiento_en` y `consentimiento_version`. Revisar y documentar en el informe que ninguna política o RPC da al docente filas de alumnos.
4. **A1.1.2:**
   - reescribir el aviso;
   - agregar "No acepto";
   - agregar "Retirar consentimiento y borrar mis datos" en la interfaz;
   - volver a pedir el aviso al cambiar la versión y permitir esa nueva aceptación;
   - hacer que el borrado semestral escriba en `borrados`;
   - alinear `privacidad.md` con lo implementado.
5. **A1.1.11:** cupo en una tabla que el alumno no pueda borrar.
6. **A1.1.12:** control de versión real en `leer_prueba` y `guardar_prueba`, con prueba.
7. **A1.1.7:** validar `next` por origen tras `new URL`, con pruebas de `%09`, `%0A`, `/\` y `%2F%2F`.
8. **A1.1.8:** fronteras Unicode y contexto flexible para DNI y teléfono, con los casos nuevos en la batería.
9. **A1.1.3:**
   - `aria-live`;
   - menú móvil con `aria-modal`, Escape y foco;
   - `focus-visible` en Eliminar;
   - docente sin consentimiento de alumno;
   - `obtenerPerfil()`;
   - evidencia de la secuencia manual.
10. **A1.1.4:** `Dockerfile` solo con los archivos de runtime y `requirements-servidor.txt` fijado con `pip-compile --generate-hashes`.
11. **A1.1.13:** pruebas de la ruta (400, 429 por cupo, 429 por semáforo) y de cancelación sin huérfanos.
12. **A1.1.6:**
   - correr las pruebas de 1.2 con las cuentas de prueba (incluidos el registro con `@gmail.com` y la redirección) y pegar la salida;
   - abrir un PR con un error de TS y enlazar la corrida en rojo;
   - adjuntar `gh pr checks` en verde del PR de la fase;
   - corregir los dictámenes del informe;
   - restaurar en H-07b la condición de F0 o registrar una decisión sobre el cron (con la alternativa sin costo) y otra sobre el staging de 1.6.
13. Menores A1.1.14 a A1.1.20, si cabe en la ronda.

Nota para quien siga: en esta sesión, `npm ci` dejó `chat-ia/node_modules` casi vacío porque un proceso local tenía bloqueado `next-swc.win32-x64-msvc.node`. Hay que cerrar ese proceso (por ejemplo, el `next dev`) y correr `npm ci` antes de seguir.

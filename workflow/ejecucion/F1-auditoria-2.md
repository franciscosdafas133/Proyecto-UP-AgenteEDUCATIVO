# Fase 1 — Auditoría 2 (Codex gpt-6.2-sol)
2026-12-02 · Commit auditado: `2bec687060c2115f7e058efe6a2c5b8c56ebed02` · Rama: `fase-1`

## Dictamen: RECHAZADA

`next build` falla por una exportación inválida de la ruta de consentimiento. La ruta de chat procesa peticiones de alumnos con aviso vencido y admite dos peticiones simultáneas cuando queda un solo uso. Regenerar o reintentar puede recuperar una pregunta equivocada.
Quedan abiertos el esquema y la evidencia de permisos, el borrado semestral obligatorio y las comprobaciones de despliegue. La vista docente versionada solo renderiza agregados. La autorización efectiva de los datos de alumnos queda sin demostrar. La puerta del piloto sigue cerrada.

## Batería reproducida

Se extrajo `git archive fase-1` a una carpeta temporal dentro de `workflow/ejecucion/`. La instalación limpia se hizo con Node v24.16.0 y npm 11.13.0. La caché usada se copió a esa carpeta. El enlace del proyecto quedó intacto. La compilación recibió un URL y un valor publicable ficticios. Las pruebas sintéticas usaron datos ficticios en memoria. Se trabajó sin archivos de entorno, sin SQL ejecutado y sin llamadas a Supabase.

| Comando | Resultado |
|---|---|
| `git log --oneline main..fase-1`, `git diff --stat main...fase-1`, diffs de archivos y `git diff --check main...fase-1` | HEAD coincide con el SHA indicado. 59 archivos en el diff, con la actualización de F0 sobre Render en un commit previo a 1.x. `diff --check` salió 0. |
| `npm.cmd ci` en la copia limpia, con caché vacía | Salida 1, `npm error Exit handler never called!`. |
| `npm.cmd ci --offline` en la copia con la caché local disponible | Salida 0, `added 461 packages in 23s`. |
| `npx.cmd --no-install tsc --noEmit` antes del build | Salida 0. La copia aún carecía de los tipos generados por Next. |
| `npm.cmd run lint` | Salida 0, `3 problems (0 errors, 3 warnings)`. Uno confirma que `aria-modal` se aplica a un rol incompatible en `Sidebar.tsx:45`. Los otros aparecen en `Chat.tsx:55` y `postcss.config.mjs:1`. |
| `npm.cmd test` | Salida 0. `Test Files 5 passed (5)`, `Tests 55 passed (55)`. Incluye las 30 entradas de `anonimizar.test.ts`. |
| `npm.cmd run build` | **REGRESIÓN**, salida 1. Next.js 15.5.4 compila el bundle y falla al verificar los tipos generados de la ruta. Véase A1.2.1. |
| `python -I -B <script>` sobre los `comprobar_*.py` de CI | 39 ejecuciones con salida 0 (35 scripts, con 5 rangos para `comprobar_openie_lote.py`). Ejemplos: `grafo completo nodos=1278 aristas=15869`, `194 pasajes congelados para el grafo`, `lote 161-194: 34/34 json`. Los dos comprobadores obsoletos imprimen `no aplica`; los del grafo completo y del informe de indexación sí verifican artefactos. `comprobar_ping.py` lee un artefacto local. |
| `gh pr checks` | **NO VERIFICABLE AQUÍ**. La conexión a `api.github.com:443` dio `connectex: An attempt was made to access a socket in a way forbidden by its access permissions`. |
| `docker build .`, `docker run` | **NO VERIFICABLE AQUÍ**. `docker` no existe en el PATH. El `RUN npm run build` del Dockerfile ya tiene un fallo local reproducible. |
| `gitleaks`, revisión local del diff | **NO VERIFICABLE AQUÍ** para gitleaks. No está instalado y el check remoto no se pudo consultar. La búsqueda `rg -l` de marcadores PEM y prefijos de claves secretas de Supabase/GitHub, con exclusión de archivos de entorno, devolvió 0 coincidencias en el código revisado. |

Salida relevante de Next:

```text
✓ Compiled successfully
Linting and checking validity of types ...
Failed to compile.
.next/types/app/api/consentimiento/route.ts:12:13
Property 'VERSION_AVISO' is incompatible with index signature.
  Type '"2026-12-02"' is not assignable to type 'never'.
Next.js build worker exited with code: 1 and signal: null
BUILD=1
```

El diff no añade `.pyc`, binarios grandes ni cambios en el índice del recuperador. Los dos archivos de embeddings de unos 36 MB y el PDF de 9,8 MB ya existían. No aparecieron nuevos `any`, `@ts-ignore`, `@ts-expect-error`, `.skip` ni `.only` en el diff TypeScript. Las pruebas de funciones puras contienen aserciones sobre resultados. Su alcance es menor al de la ruta (A1.2.3). Los dos logs versionados son de ejecución y el cambio en `F0-informe.md` registra el despliegue previo de F0.

## Criterios de cierre

| Tarea | Criterio (literal) | Dictamen | Evidencia del auditor |
|---|---|---|---|
| 1.1 | pruebas para cuerpo inválido, `content: null`, 21 mensajes, cuota superada, Python que no responde (*mock* que duerme) y cancelación a mitad de respuesta. Todas devuelven el código esperado y no dejan procesos huérfanos. | NO CUMPLE | Validación unitaria y timeout pasan. Un hijo con PID observado se cerró por plazo y otro por aborto. La ruta, con dependencias simuladas, dio 400 para `null` después de consultar Supabase y dos 200 al partir de 59 usos. El tercer proceso simultáneo recibió 429 de saturación. Falta prueba versionada de la ruta y de cancelación del lector en mitad de respuesta (A1.2.3). |
| 1.2 | el alumno no puede `update perfiles set rol='docente'`; | NO VERIFICABLE AQUÍ | Se versionaron revocaciones y el trigger por dominio. El resultado de F0 antecede a las migraciones de esta fase. La prueba de permisos efectivos con la cuenta de alumno queda pendiente (A1.2.5). |
| 1.2 | el alumno no lee turnos ajenos; | NO VERIFICABLE AQUÍ | `turnos_lectura` exige sesión propia en el SQL visible. El guion usa un `JOIN` que puede ocultar datos ajenos antes de que la prueba mida `turnos`. Falta la base de políticas y una prueba positiva y otra negativa con filas conocidas (A1.2.5). |
| 1.2 | registrarse con `@gmail.com` falla; | NO VERIFICABLE AQUÍ | El cuerpo de `privado.solo_correo_up` rechaza ese dominio. Faltan en git el mecanismo que lo conecta al alta y evidencia verificable del 500 relatado (A1.2.5). |
| 1.2 | `next=//evil.com` redirige a `/`. | CUMPLE PARCIAL | El helper devuelve `/` para el caso literal, para barra invertida y para `%2F%2F`. La comprobación de origen se pierde al reconstruir el URL después de algunas normalizaciones (A1.2.2). El callback completo con intercambio de código queda sin verificar. |
| 1.3 | la universidad aprueba `privacidad.md`, las 30 pruebas del anonimizador pasan y, después de salir, `localStorage` queda vacío para esa cuenta. | CUMPLE PARCIAL | D2 registra la aprobación según la declaración del responsable y las 30 pruebas pasan. El botón Salir contiene `removeItem`. La rama No acepto omite esa limpieza y la secuencia autenticada queda sin ejecutar. El borrado semestral sigue sin programación efectiva y el filtro falla en casos de alcance explícito (A1.2.7 a A1.2.9). |
| 1.4 | un docente ve solo agregados y la página no hace consultas directas a `turnos`. | CUMPLE PARCIAL | La página selecciona su perfil y llama la RPC, y la consulta SQL visible devuelve semana ISO en Lima, tema y conteos con k ≥ 5. Las semanas ya se ordenan. Las consultas directas por un docente y los límites k=4/k=5 quedan **NO VERIFICABLE AQUÍ** con el esquema y evidencia actuales (A1.2.5). |
| 1.5 | secuencia manual de entrar → preguntar → detener → cambiar de conversación → regenerar → salir, en móvil y con teclado. Sin errores en consola. | NO CUMPLE | Falta la secuencia con sesión real. Se reprodujo la dependencia de historial persistido que rompe reintentar y regenerar. El lint confirma el rol incompatible del menú modal (A1.2.4 y A1.2.10). |
| 1.6 | la imagen se construye y arranca en local con `docker run`, el health check responde y el flujo login → consentimiento → chat funciona en un servicio de *staging* de Render. | NO CUMPLE | Falla la compilación que requiere la imagen. Arranque en Docker y staging quedan **NO VERIFICABLE AQUÍ**. El middleware de health inicializa Supabase y siguen sin fijarse las dependencias Python (A1.2.1 y A1.2.11). |
| 1.7 | un PR con un error de TypeScript a propósito queda en rojo. | NO VERIFICABLE AQUÍ | El workflow contiene los pasos. `gh pr checks` no pudo conectar. El error de tipos reproducido en el código actual no acredita el experimento pedido en un PR. La batería actual falla al compilar (A1.2.1 y A1.2.12). |

El encabezado literal de 1.2 exige «con dos cuentas de prueba (alumno y docente) comprobar en el SQL editor que:». La revisión de código y las simulaciones no sustituyen esa evidencia. En la puerta de Fase 1 se reconoce D2 como aprobada según el acta del responsable. El cumplimiento de la retención y el cierre de 1.1–1.7 siguen abiertos.

## Hallazgos originales

| ID | Tarea | ¿Corregido en la causa? | Comentario |
|---|---|---|---|
| S4 | 1.1 | Parcial | Zod, semáforo de dos y plazo existen. Validación después de Supabase y cuota no atómica basada en éxitos (A1.2.3). |
| M2, errores | 1.1 | Parcial | 500 genérico en la ruta normal. El log corta `stderr` a 300 caracteres y copia texto del proveedor sin garantizar exclusión de conversación. El streaming real pertenece a 3.1. |
| M3 | 1.1 | Parcial | Se comprueban los errores de escritura y se avisa si guardar el quiz devuelve error. Un fallo de persistencia del turno puede desasociar la siguiente regeneración (A1.2.4). |
| M4 | 1.1 y 2.6 | Parcial | Se ignora el historial de asistente recibido del navegador, se leen los 19 registros recientes y se revocan escrituras directas en `turnos`. La exclusividad efectiva depende del esquema y permisos. Los roles y delimitación del prompt siguen en 2.6. |
| M7 | 1.1 y 1.3 | Parcial | El filtro de actualización conserva fecha para la misma versión y permite renovar. El chat acepta una versión anterior y la ruta y la página duplican la constante (A1.2.7). |
| S2 | 1.2 | Parcial | El rechazo por dominio está escrito y el disparador de rol toma el correo desde `auth.users`. Su activación y un alta rechazada requieren evidencia. La confirmación de correo está diferida mediante DEC-05. |
| S3 | 1.2, 1.4 | No | Hay deltas de RLS y privilegios. Faltan las definiciones y permisos de partida, y la demostración del acceso efectivo. La página no muestra registros individuales en el código revisado (A1.2.5 y A1.2.6). |
| M8 | 1.2 | No | Los ejemplos de la ronda 1 pasan. La segunda interpretación del destino reabre la salida de origen (A1.2.2). |
| M9 | 1.2 | Sí, por código | El middleware redirige sin usuario fuera de la lista pública y quitó `/api/etiquetar`. El caso especial de health mantiene una dependencia de Auth (A1.2.11). |
| S1 | 1.3 | Parcial | Pasan los ejemplos previos de nombre compuesto, DNI con puntos, «mañana» y «rosa». Faltan contextos y formas de DNI/fijo (A1.2.9). |
| S6 | 1.3 | Parcial | Aviso, versión, RPC de borrado y registro semestral en código. Quedan fallos en revocación, limpieza local, operación real y conteo de filas (A1.2.7 y A1.2.8). |
| M15, vista docente y k-anonimato | 1.4 | Sí en la consulta y la página versionadas | Sin `limit(500)` sobre turnos, alumnos distintos, semana ISO, orden, exclusión docente/demo y supresión con k ≥ 5. Sin texto en la selección. Quedan los permisos efectivos y una comprobación con datos de prueba (A1.2.5). |
| M10 | 1.5 | Sí por código | `finally` solo libera el controlador actual. |
| M11 | 1.3 y 1.5 | Parcial | El decoder se vacía y el cliente marca AbortError. El texto parcial del cliente queda fuera del envío de historial. El servidor ya persiste la respuesta completa antes del streaming simulado. Reintentar tras un fallo previo a persistencia rompe el flujo. |
| M12 | 1.5 | Parcial | Se comprueban array, título, rol y contenido. Faltan forma de IDs y fechas, y un `null` dentro de `messages` hace caer todo el lote al `catch` (A1.2.10). |
| M13, bajos de frontend | 1.5 | Parcial | Labels, confirmación al borrar conversación, Escape, retorno de foco, título, desvío docente, manejo de rechazo del portapapeles, `error.tsx` y `loading.tsx` están en código. El foco escapa del menú, el anuncio no cambia tras la primera respuesta y `obtenerPerfil()` solo se usa en la portada. |
| M5 | 1.6, 3.2 | Parcial | Render declara `main` y el health nuevo. Se acotó `COPY` y se usa `USER node`. `calcular_embeddings.py` es una dependencia importada por `vectores_pregunta.py`; `etiquetar.py` sustenta el cron del mismo Dockerfile. Imagen multi-etapa y reducción de devDependencies corresponden a 3.2. |
| M6 | 1.6 | Sí | Se quitó la ruta pública muerta y su entrada en middleware. |
| M14 | 1.5 y 1.6 | Sí por código | El ejemplo declara las cinco variables requeridas, sin variables de Anthropic/OpenAI. Hay CSP, X-Frame-Options, Referrer-Policy, ESLint y frontera de errores. La entrega por HTTP queda sin verificar. |
| M26 | 1.6 | No | Los cuatro requisitos Python siguen sin versiones fijas ni hashes (A1.2.11). |
| M24, comprobaciones obsoletas | 1.7 | Parcial | CI, Vitest y chequeos Python añadidos. Los dos comprobadores obsoletos se retiraron funcionalmente. Build falla y falta evidencia del PR negativo y de gitleaks. |
| M25 | 1.7, 0.4 | Parcial | `CONTRIBUTING.md` documenta el flujo y Render declara `main`. Protección requerida de la rama sin evidencia (H-01b). |

## Hallazgos de esta auditoría

### [BLOQUEANTE] A1.2.1 — La ruta de consentimiento rompe el build de producción

- **Dónde** `chat-ia/app/api/consentimiento/route.ts:4`, `chat-ia/lib/perfil.ts:3`, `Dockerfile:19`, `.github/workflows/ci.yml:28`.
- **Qué pasa** Next rechaza la exportación de una constante que no pertenece al contrato de un Route Handler. El `tsc` inicial pasa porque los tipos de rutas todavía no existen en la copia limpia.
- **Cómo reproducir** En el árbol limpio, `npm ci` y `npm run build`. El fallo de `VERSION_AVISO` y el código 1 están en la batería.
- **Afecta a** 1.6, 1.7 y el despliegue del consentimiento de 1.3.
- **Para cerrarlo** Compartir una constante en un módulo normal y obtener build y checks verdes sobre un checkout limpio del SHA corregido.

### [BLOQUEANTE] A1.2.2 — La redirección vuelve a interpretar la ruta validada

- **Dónde** `chat-ia/lib/siguiente.ts:4–17`, `chat-ia/app/auth/callback/route.ts:8–13`.
- **Qué pasa** Se valida el origen de un objeto URL y se devuelve su ruta serializada. Esa ruta puede empezar por dos barras tras normalizar segmentos. El callback vuelve a interpretarla como URL y pierde la garantía de origen. Además se aceptan entradas relativas sin la barra inicial que pide el plan.
- **Cómo reproducir** Prueba local del helper. `siguienteSeguro("docente")` devolvió `/docente`. Con una ruta interna de prueba con segmento `..` seguido por una barra adicional, la propiedad `!siguienteSeguro(entrada).startsWith("//")` resultó `false`. Se comprobaron también los casos directos de la ronda 1, que retornaron `/`. La propiedad debe probarse sobre el destino final que usa `NextResponse.redirect`.
- **Afecta a** 1.2, M8, A1.1.7.
- **Para cerrarlo** Admitir solo el formato interno exigido y verificar el origen del mismo objeto que se entrega a la redirección. Cubrir segmentos normalizados y controles en una prueba del callback con intercambio simulado, junto con `code` ausente, fallido y válido.

### [BLOQUEANTE] A1.2.3 — La cuota no se reserva antes de Python y falta probar la ruta

- **Dónde** `chat-ia/app/api/chat/route.ts:32–68,115–117,158–185`, `chat-ia/lib/validar.ts:3–11`, `chat-ia/lib/pluma-proceso.ts:61–72`, `chat-ia/lib/pluma-proceso.test.ts:7–26`.
- **Qué pasa** La tabla separada evita reiniciar el contador borrando conversaciones, pero la lectura y la marca son independientes. Los fallos de Python tampoco cuentan, aunque ya puedan haber consumido Vertex. La ruta consulta el usuario y perfil antes de validar el cuerpo. El máximo se aplica después de quitar espacios. En diagnóstico, el log recorta `stderr` y registra parte del cuerpo de errores HTTP de Vertex que Python imprime, sin controlar si contiene texto del alumno (`responder_pluma.py:355–357`). El tope de stdout se comprueba antes de anexar el bloque completo.
- **Cómo reproducir** Invocar el `POST` real en Node con un cliente Supabase en memoria y una promesa de Python detenida hasta liberarla. Sembrar 59 marcas, arrancar dos peticiones válidas, comprobar 0 marcas nuevas mientras ambas esperan, y liberar ambos resultados. Se obtuvieron `[200, 200]` y 61 marcas finales. Una tercera solicitud mientras estaban en curso devolvió `429 Pluma está ocupada, intenta en unos segundos`. Un `content: null` devolvió 400 después de `auth.getUser` y `select perfiles`. El validador aceptó `" ".repeat(4001) + "a"` y rechazó 21 mensajes, `system` y 4001 caracteres no blancos. Un Python ficticio que imprime su PID y duerme 30 s terminó por plazo en 361 ms y por aborto en 416 ms. En ambos casos `process.kill(pid, 0)` confirmó que el PID observado ya no existía. La señal previamente abortada terminó en 3 ms.
- **Afecta a** 1.1, S4, M2 y A1.1.11/A1.1.13. La cancelación del usuario en mitad del stream HTTP sigue sin prueba versionada.
- **Para cerrarlo** Validar antes de consultar Supabase, reservar de forma atómica por usuario antes del trabajo costoso y probar el límite también ante concurrencia, error y saturación. Incluir pruebas de `POST`, aborto del lector, arranque fallido, cierre del hijo y registros de diagnóstico sin conversaciones.

### [BLOQUEANTE] A1.2.4 — Reintentar puede perder la pregunta o responder otra

- **Dónde** `chat-ia/components/Chat.tsx:105–129,142–153,185–190,289–292`, `chat-ia/app/api/chat/route.ts:101–123`, `chat-ia/lib/historial.ts:3–12`, `workflow/arquitectura/material/responder_pluma.py:476–481`.
- **Qué pasa** Reintentar usa el mismo modo que regenerar una respuesta persistida. El cliente manda la última pregunta, pero el servidor la ignora en ese modo. Una primera pregunta que falló antes de persistir deja historial vacío. Con una pregunta anterior persistida, se usa esa pregunta anterior. `regenerar` tampoco tiene validación booleana estricta. El 429 se lee y luego se sustituye en `catch` por un texto genérico.
- **Cómo reproducir** Con Node, importar `armarHistorial` y evaluar `armarHistorial([], "Pregunta nueva", true)` → `[]`. Con filas previas en orden descendente `[{rol:"assistant",texto_anonimizado:"Respuesta A"},{rol:"user",texto_anonimizado:"Pregunta A"}]` y último texto «Pregunta B», devuelve solo «Pregunta A». Repetir mediante el botón Reintentar tras simular un 500 en el primer envío.
- **Afecta a** 1.1, 1.5, M3, M10–M12, A1.1.1/A1.1.9/A1.1.18. El límite de 21 del cliente y el recorte a los últimos turnos sí quedaron corregidos en el camino normal.
- **Para cerrarlo** Distinguir reintento de una pregunta no persistida y regeneración de una respuesta ya registrada. Asociar servidor y cliente al turno correcto. Probar primera pregunta fallida, pregunta nueva fallida con historial, regeneración repetida sin duplicados, cancelación y mensajes 429 del producto.

### [BLOQUEANTE] A1.2.5 — El esquema de autorización aún no se puede reconstruir

- **Dónde** `supabase/migrations/20261202120000_es_demo.sql:4`, `20261202150000_fase1_permisos.sql:19,59–74,109`, `20261202180000_fase1_correccion.sql:11–39`, `workflow/ejecucion/sql/1.2-pruebas-rls.sql:1–17`.
- **Qué pasa** La primera migración altera tablas ya existentes. Las cinco migraciones no contienen la base de tablas, todas las políticas ni sus grants. Faltan, entre otras piezas, el wrapper público `leer_prueba`, `privado.es_docente` y el mecanismo que conecta el rechazo de dominio al alta. El guion une `turnos` con `sesiones` bajo RLS. Esa unión puede devolver cero para los ajenos aun cuando `turnos` acepte lectura directa. El guion tampoco prueba RPC cruzada, identidad anónima, filas de etiquetas, k=4/k=5 ni una consulta positiva con filas conocidas.
- **Cómo reproducir** `git ls-files supabase/migrations` y `rg -n -i 'create table|create policy|create trigger|grant|leer_prueba|es_docente|solo_correo_up' supabase/migrations`. Revisar el guion línea por línea con la política de lectura de `sesiones` al lado. La aplicación efectiva queda **NO VERIFICABLE AQUÍ**. No se observó escalamiento de rol ni exposición efectiva de textos en vivo.
- **Afecta a** 1.2, 1.4, S2/S3, DEC-05, A1.1.5/A1.1.10. La presencia de revocaciones y la página agregada sí son mejoras verificables.
- **Para cerrarlo** Versionar un esquema base saneado y la activación del control de dominio. Comprobar permisos por rol y vía RPC con fixtures discriminantes, consultas directas por ID conocido y un control positivo. Adjuntar salidas vinculadas a migración, entorno, rol y fecha, sin identificadores sensibles.

### [BLOQUEANTE] A1.2.6 — La RPC del quiz no garantiza dueño ni versión en todos los casos

- **Dónde** `supabase/migrations/20261202180000_fase1_correccion.sql:16–39,43–79`, `supabase/rollback/20261202180000_fase1_correccion.sql:1–5`.
- **Qué pasa** Para una sesión con dueño y un `auth.uid()` nulo, `dueno <> auth.uid()` resulta `NULL`. Ese `IF` no deniega. La RPC pública nueva de escritura tampoco revoca explícitamente la ejecución a `PUBLIC` y `anon`. Los privilegios efectivos dependen del esquema ausente. Por separado, si dos peticiones leen un quiz inexistente y envían `p_version = null`, ambas pueden insertar o actualizar: la condición del UPSERT compara la versión consigo misma. El rollback elimina la función nueva y deja sin restaurar la firma previa que la migración eliminó.
- **Cómo reproducir** Seguir las dos ramas de la función con una sesión existente y actor nulo, y luego con dos lecturas iniciales de un quiz todavía inexistente. En la segunda, `coalesce(null, version)` iguala la versión vigente y habilita la sobrescritura. Comparar la migración con su rollback. Esta auditoría no ejecutó SQL, por lo que el acceso anónimo efectivo y el ciclo de rollback en base quedan **NO VERIFICABLE AQUÍ**.
- **Afecta a** 1.2, S3 y A1.1.12. La versión explícita ayuda al actualizar una fila existente.
- **Para cerrarlo** Rechazar identidad nula, restringir ejecución a los roles previstos, distinguir creación de actualización esperada y hacerlas atómicas. Ensayar propietario, otro alumno, docente y anónimo, dos escrituras concurrentes desde estado inexistente y desde una versión existente, y la vuelta al esquema previo.

### [BLOQUEANTE] A1.2.7 — El chat acepta un consentimiento vencido y el borrado puede simular éxito

- **Dónde** `chat-ia/app/page.tsx:9–11`, `chat-ia/app/api/chat/route.ts:36–45`, `chat-ia/components/Chat.tsx:244–267`, `chat-ia/components/Consentimiento.tsx:23–29`, `workflow/privacidad.md:28`.
- **Qué pasa** La portada pide el aviso vigente, pero la API solo verifica que exista una fecha anterior. El botón de borrado no comprueba el estado HTTP, por lo que ante un 400 limpia el navegador y sale como si la revocación hubiera concluido. La ruta No acepto sale sin limpiar la clave del historial de esa cuenta.
- **Cómo reproducir** En la simulación del `POST` de A1.2.3, el perfil tenía `consentimiento_version: "anterior"` y una fecha no nula. Ambos trabajos avanzaron a Python y terminaron con 200. Para el borrado, sustituir `fetch` en el navegador de prueba por una respuesta 400 y observar el flujo del manejador. Para No acepto, preparar una clave de historial de esa cuenta y un aviso vencido, pulsar No acepto y revisar la clave en el siguiente ingreso. Los recorridos en navegador con sesión real están pendientes.
- **Afecta a** 1.1, 1.3, S6, M7, A1.1.2.
- **Para cerrarlo** Exigir la versión vigente antes de procesar datos, informar de un borrado fallido y limpiar el historial de esa cuenta en todas las salidas relevantes. Probar aviso antiguo, alta aceptación, reaceptación, éxito y fallo de borrado, y limpieza tras salir desde chat y aviso.

### [BLOQUEANTE] A1.2.8 — La retención de D2 carece de ejecución y de registro fiable

- **Dónde** `workflow/arquitectura/material/etiquetar.py:80–85`, `render.yaml:24–30`, `workflow/privacidad.md:18,28`, `workflow/ejecucion/pendientes-humanos.md:7,44–48`, `.github/workflows/ci.yml:3–6`.
- **Qué pasa** Render declara un cron que el propio registro dice que no se creó. La acción programada de GitHub descrita en privacidad no existe en git. El script cuenta con un GET separado del PATCH y registra la supresión con un POST posterior. Si el POST falla, el borrado queda sin registro. La selección previa también puede estar paginada.
- **Cómo reproducir** Con `python -I -B`, extraer solo la función `main` mediante `ast`; usar un semestre pasado y un doble de `rest` con 1 200 filas, PATCH exitoso y fallo del primer POST a `borrados`. Resultado observado: `Restantes tras fallo: 0 auditoria: []`. Al reintentar se registró `filas: 0`. `rg -n 'schedule:|cron:' .github/workflows render.yaml` localiza solo la declaración de Render.
- **Afecta a** 1.3, S6, D2 y la puerta de Fase 1; A1.1.2/A1.1.6.
- **Para cerrarlo** Aprobar y activar un programador operativo. Hacer que el número corresponda a las filas realmente borradas y que ningún borrado quede sin registro si falla un paso. Presentar evidencia de una ejecución programada con filas ficticias y un reintento que conserve la trazabilidad.

### [MAYOR] A1.2.9 — El filtro sigue conservando identificadores dentro del alcance

- **Dónde** `chat-ia/lib/anonimizar.ts:10–22`, `chat-ia/lib/anonimizar.test.ts:3–47`.
- **Qué pasa** Faltan el contexto «código» para identificadores de ocho dígitos, DNI con guiones y formas habituales de fijo con prefijo entre paréntesis. El patrón móvil puede reemplazar el sufijo de un número más largo.
- **Cómo reproducir** Importar la función con `node --input-type=module` y pasar los textos ficticios `DNI 12-345-678`, `código 12345678` y `Mi número fijo es (01) 234-5678`. Los tres salieron intactos. `1941234567` salió `1[telefono]`. Como controles positivos, `Soy Ana María Pérez.` salió `Soy [nombre].` y `DNI 12.345.678` salió `[dni]`.
- **Afecta a** 1.3, S1, A1.1.8.
- **Para cerrarlo** Cubrir formatos y contextos comprometidos y usar fronteras al inicio y fin de los números. Agregar casos que preserven números legítimos, sustantivos comunes y texto Unicode.

### [MAYOR] A1.2.10 — El menú se declara modal sin el rol o manejo de foco que requiere

- **Dónde** `chat-ia/components/Sidebar.tsx:25–49,59–88`, `chat-ia/components/Chat.tsx:12–26,105–110,140–141,301`.
- **Qué pasa** `aria-modal` se aplica a un `aside` con rol implícito `complementary`. Se maneja Escape y se restaura el foco, pero Tab puede salir del panel abierto. La región viva recibe el mismo texto tras cada respuesta sin restablecer el anuncio al empezar otra. El lector de almacenamiento comprueba parte de la forma, acepta mensajes sin ID y descarta también las conversaciones sanas si encuentra un mensaje `null` en otra.
- **Cómo reproducir** `npm run lint` emite `jsx-a11y/role-supports-aria-props` en `Sidebar.tsx:45`. En el recorrido móvil pendiente, abrir con teclado y avanzar más allá del último botón del panel. Para el lector local, usar una lista con una conversación válida seguida de otra con `messages: [null]` y recargar.
- **Afecta a** 1.5, M12/M13, A1.1.3.
- **Para cerrarlo** Modelar el menú abierto con semántica y foco modal, restablecer el anuncio entre respuestas y validar cada conversación y mensaje completo. Adjuntar la secuencia manual del plan en móvil y con teclado, incluida la consola.

### [BLOQUEANTE] A1.2.11 — Health depende del middleware de Auth y las dependencias Python siguen abiertas

- **Dónde** `chat-ia/middleware.ts:8–10`, `chat-ia/lib/supabase/middleware.ts:4–12,28–34`, `chat-ia/app/api/health/route.ts:1–3`, `requirements-servidor.txt:1–4`, `Dockerfile:8–9`.
- **Qué pasa** La ruta devuelve `ok` por sí sola, pero el matcher la procesa con middleware, que crea el cliente y llama a `getUser` antes de aplicar la lista pública. La independencia de Supabase se incumple en el recorrido completo. Docker instala `numpy`, `google-auth`, `requests` y `psycopg[binary]` sin versiones fijas.
- **Cómo reproducir** Seguir el matcher para `/api/health` y el orden de llamadas de `updateSession`. Comparar los cuatro requisitos con la instrucción pip del Dockerfile. El HTTP final en contenedor quedó sin ejecutar por el build fallido y la ausencia de Docker.
- **Afecta a** 1.6, M5, M26, A1.1.4.
- **Para cerrarlo** Sacar health del camino de Auth y probarlo por HTTP sin configuración de Supabase, fijar las dependencias de runtime y ejecutar la imagen con el usuario `node`. Adjuntar build, arranque y recorrido en staging del SHA corregido.

### [BLOQUEANTE] A1.2.12 — El informe mantiene cierres que la evidencia no demuestra

- **Dónde** `workflow/ejecucion/F1-informe.md:9–31,42–59`, `workflow/ejecucion/estado-fases.md:20–26`, `workflow/ejecucion/pendientes-humanos.md:7,41–49`.
- **Qué pasa** El informe marca 1.1–1.7 como `HECHA` pese a criterios pendientes o fallidos. Trata como cumplidos el PR negativo y las lecturas ajenas con evidencia de configuración e inspección parcial. Afirma que M26 está hecho y que el borrado de semestre escribe en `borrados`, sin distinguir código, ejecución y consistencia del registro. Omite aún el recorrido de 1.5 y la prueba de staging de 1.6.
- **Cómo reproducir** Comparar la tabla del informe con los cierres de `workflow/plan-correccion.md:68–164`, las cuatro líneas de requisitos y A1.2.1/A1.2.5/A1.2.8. Buscar en el informe el enlace al PR negativo, la salida del alta rechazada y el identificador de una ejecución programada.
- **Afecta a** La fiabilidad de la evidencia de 1.1–1.7, A1.1.6 y la puerta de Fase 1.
- **Para cerrarlo** Publicar estados por criterio con el SHA efectivo, salidas o enlaces a la evidencia, entorno y separación explícita de código versionado, aplicado y validado. Dejar abiertas las tareas con criterios aún pendientes.

## Revisión del informe del ejecutor

- Los 43 casos y dos avisos de lint corresponden a la evidencia de ronda 1. En el SHA auditado salen 55 casos y tres avisos. El bloque «Respuesta a la auditoría 1» reconoce las limitaciones de Docker y del volcado. La tabla de cierre conserva estados incompatibles con ellas.
- El registro externo de «500 Solo correos de la Universidad del Pacífico» es una declaración del ejecutor. Acreditar el rechazo requiere una salida saneada que identifique la prueba y el entorno, con un control positivo. Fase 0 aporta evidencia histórica sobre el PATCH del rol, previa a este cambio de políticas.
- «Regenerar no inserta otra pregunta» coincide con la rama de persistencia. Falta distinguir que ese mismo mecanismo usa un historial vacío o la pregunta anterior tras un fallo. «El cupo cuenta `uso_chat`» es literal, pero no demuestra ni atomicidad ni conteo de los fallos.
- La hoja de estado sigue atribuyendo solo el commit inicial a cada tarea. El informe identifica `e546cd0` como aplicado en producción y no identifica qué parte de `464aa8b` quedó aplicada, en qué fecha y con qué verificación. DEC-11 documenta el uso de un proyecto, sin acreditar por sí misma ese estado de migraciones.

## Seguimiento de la ronda 1

| Hallazgos previos | Estado en ronda 2 |
|---|---|
| A1.1.1, A1.1.9, A1.1.10 | Cliente de un mensaje, últimos 19 y escrituras de turnos por servicio con revocaciones en git. Reintento roto y permisos efectivos pendientes (A1.2.4/A1.2.5). |
| A1.1.2, A1.1.8 | Aviso nuevo, No acepto, botón de borrado y filtro ampliado. Siguen aviso vencido aceptado por el API, resultados de borrado no comprobados, retención inoperante y datos ficticios que pasan el filtro. |
| A1.1.3 | Perfil auxiliar, Escape, restauración de foco, botón accesible, anuncio y desvío docente incorporados. Modal, anuncio repetido y recorrido manual siguen abiertos. |
| A1.1.4, A1.1.6 | Ruta de etiquetado eliminada previamente. COPY acotado. Dependencias sin fijar, build roto, cron sin alta e informe con cierres sin evidencia. |
| A1.1.5, A1.1.12 | Mejoras de privilegios por columna y CAS para actualizaciones con versión. Faltan esquema reproducible, primera escritura y manejo explícito de identidad nula. |
| A1.1.7 | Los casos previos pasan; resta el control del destino final. |
| A1.1.11, A1.1.13 | El alumno ya no puede borrar directamente el contador según las revocaciones. Sigue la carrera y faltan pruebas de integración versionadas. |
| A1.1.14–A1.1.17 | Lista blanca ajustada, preaborto corta al hijo, semanas ordenadas y espacios solos rechazados. Los caracteres invisibles como U+200B aún se aceptan. |
| A1.1.18–A1.1.20 | El 429 específico sigue sin verse. Se marca AbortError y el parcial del navegador queda fuera del historial que llega a Python. La aplicación en producción se menciona y sigue sin registro completo de migración y verificación. |

## Pendientes humanos y decisiones

| Pendiente o decisión | Estado y evidencia suficiente |
|---|---|
| D2, DEC-06 | Se reconocen la aprobación registrada, k=5, 60/h y código `000` + 6 dígitos. La aprobación del documento no demuestra su operación. H-07b sigue condicionando el borrado. |
| DEC-05 | Válida. El código visible asigna el rol por dominio en el servidor y la página docente renderiza solo agregados. Acreditar la condición exige descartar lecturas directas y RPC que devuelvan datos individuales conforme a A1.2.5/A1.2.6. |
| Supabase y DEC-11 | Está registrado el uso de un único proyecto. El SQL actual no especifica cómo garantizar la identidad efectiva de cada sesión y sus consultas negativas pueden dar falsos positivos. El ejecutor debe preparar la evidencia de propietario, ajeno, docente y anónimo con datos ficticios, sin usar el rol administrador como identidad de prueba. |
| H-01b | El propietario del repositorio debe configurar un PR obligatorio y el job `compilar` como check requerido para `main`, o asignar a quien pueda configurarlo. Evidencia: configuración efectiva y PR descartable con un error TypeScript intencional y una corrida que falle debido a ese error, una vez exista un SHA de control verde. |
| H-06b y staging | Un entorno con Docker debe comprobar build, arranque y `GET /api/health` con HTTP 200 y `{"ok":true}`. El responsable debe disponer un destino Render de prueba o registrar una decisión que cambie expresamente ese criterio. DEC-11 solo decide Supabase. El recorrido de staging exige login, aviso y respuesta para el SHA candidato. |
| H-07b | El cambio del servicio web a `main` figura completado en el bloque superior del pendiente, mientras que el bloque inferior sigue describiendo el despliegue viejo y pide un 200 de `/` donde se registró 307. La parte del cron sigue abierta. La condición de `F0-auditoria-3.md:127` requiere evidencia de coordinación con esta puerta. Un job declarado o una instalación de Docker no demuestran retención. |
| H-05b | Reautenticar para consultar el presupuesto. Es pendiente de acceso y no sustituye el ensayo con Vertex del flujo en Render. |

## Instrucciones para la ronda de corrección

1. Reparar el export del Route Handler y pasar la batería limpia completa. Fijar los requisitos Python y desacoplar health de Auth. Adjuntar Docker build, arranque, health y recorrido de staging del SHA probado (A1.2.1/A1.2.11).
2. Corregir la construcción del destino final de autenticación. Versionar el esquema y configuración de dominio, cerrar permisos y concurrencia de quiz, probar rollback y aportar la matriz de identidades con filas conocidas (A1.2.2/A1.2.5/A1.2.6).
3. Validar el cuerpo antes de Supabase, reservar la cuota atómicamente, corregir la asociación del turno en regeneración y reintento y probar la ruta, la cancelación, los límites y los fallos de persistencia (A1.2.3/A1.2.4).
4. Aplicar el aviso vigente al API, verificar el resultado del borrado, limpiar el historial en las salidas del alumno, activar y demostrar la retención, y completar los casos del filtro (A1.2.7–A1.2.9).
5. Completar el foco del menú y la validación local. Ejecutar y registrar la secuencia móvil y con teclado, incluido el reintento tras fallar el primer mensaje (A1.2.10).
6. Demostrar los checks del PR, el PR negativo y la protección de `main`. Actualizar el informe y los pendientes con estados contrastables y cerrar H-07b mediante la evidencia del borrado programado, junto con la decisión de staging que corresponda (A1.2.12).

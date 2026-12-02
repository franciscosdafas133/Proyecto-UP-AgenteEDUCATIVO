# Plan de corrección — Pluma

**Fecha:** 2026-12-02 · **Base:** [auditoria-2026-12-02.md](auditoria-2026-12-02.md) y [auditoría codex.md](auditoría%20codex.md) · **Rama de partida:** `francisco` (con cambios sin commitear)

Los IDs entre corchetes (S5, R1, M8…) son los de la auditoría. Al final hay una tabla que asigna cada hallazgo a una tarea.

## Principios

1. **Primero lo que rompe y lo que expone a alumnos; después la calidad; al final la operación.** No se incorporan alumnos hasta cerrar la Fase 1.
2. **Medir antes de cambiar el recuperador.** Ningún cambio en el índice, el filtro o el PPR se acepta sin compararlo contra una línea base congelada (tarea 2.1).
3. **Un cambio, una rama, un PR a `main`.** Cada PR pasa la CI mínima de la tarea 1.7. Render despliega desde `main`.
4. **Toda decisión queda escrita.** Las de la sección de decisiones se registran como `DEC-xx` en `workflow/decisiones.md`, con fecha y evidencia.

> **Actualización del 2026-12-02:** D1–D4 ya están decididas o tienen una regla de decisión aprobada. La confirmación de correo queda diferida y el rol de docente se asigna a mano. Ver `workflow/ejecucion/decisiones.md`, que manda sobre este plan.

## Decisiones del equipo (bloquean tareas)

| ID | Decisión | Opciones | Cuándo | Bloquea |
|---|---|---|---|---|
| **D1** | Fidelidad a HippoRAG 2 | (a) Integrar `HippoRAG.retrieve` de la copia adaptada. (b) Mantener el recuperador propio y registrar cada desviación como AD. (c) Simplificar a DPR si el grafo no gana. | Al cerrar 2.2 | 2.4, 3.1 |
| **D2** | Política de datos | Retención, qué se envía a Vertex, si el docente ve textos o solo agregados, k mínimo de alumnos por grupo. Requiere el OK de la universidad. | Antes de terminar la Fase 1 | 1.3, piloto |
| **D3** | Adaptaciones AD-1 (embeddings Gemini) y AD-3 (umbral de sinonimia) | Aprobar con evidencia o revertir | AD-1 ahora; AD-3 al cerrar 2.5 | 2.5 |
| **D4** | Política pedagógica | Cuándo explicar, cuándo dar pista y qué hacer sin soporte | Antes de 2.6 | 2.6 |

---

## Fase 0 — Hoy (≈1 hora)

Objetivo: que la rama compile y que el repositorio deje de acumular basura.

| # | Tarea | Archivos | Criterio de cierre |
|---|---|---|---|
| 0.1 | Pedir `rol` al cargar el perfil: `.select("consentimiento_en, rol")` **[S5]** | `chat-ia/app/api/chat/route.ts:38` | `npx tsc --noEmit` sin errores y `npm run build` pasa. |
| 0.2 | Ignorar los cachés y estados locales: `__pycache__/`, `*.pyc`, `tsconfig.tsbuildinfo`, `extraido/quiz-activo.json`, `extraido/prueba-agente.json`. Ejecutar `git rm -r --cached workflow/arquitectura/material/__pycache__` **[G5]** | `.gitignore` | `git status` limpio de `.pyc`. |
| 0.3 | Decidir qué pasa con el PDF duplicado de la raíz y con `documentacion/`: borrar el PDF (ya existe en `material/fuente/`) y versionar solo el `.tex` **[G5]** | raíz | `git status` sin archivos sin seguimiento ambiguos. |
| 0.4 | Commitear los 5 archivos modificados de `chat-ia/` junto con 0.1, abrir un PR de `francisco` a `main` y cambiar `render.yaml` a `branch: main` **[M5, M25]** | `render.yaml` | Render despliega desde `main`. |
| 0.5 | Revisar si hay sesiones de docentes mal clasificadas (`de_docente=false` con `user_id` de un docente) y corregir solo las que tengan dueño seguro **[S5]** | SQL en Supabase | La consulta devuelve 0 filas por corregir. |

---

## Fase 1 — Antes de incorporar alumnos (≈1 semana)

### 1.1 Endurecer `/api/chat` **[S4, M2, M3, M4, M7]**

- **Validar el cuerpo con `zod` antes de consultar Supabase o lanzar Python.**
  - Hasta 20 mensajes y hasta 4.000 caracteres por mensaje.
  - `role` ∈ {`user`, `assistant`} y `content` de tipo string.
  - El último mensaje debe ser del usuario.
  - Si algo falla, responder 400.
- **Cuota por usuario.** Contar los `turnos` de la última hora y responder 429 al superar N (proponer N = 60).
- **Concurrencia.** Un semáforo en memoria de hasta 2 procesos Python por instancia. Si está lleno, responder 429 con el mensaje "Pluma está ocupada, intenta en unos segundos".
- **Proceso hijo:**
  - plazo total de 100 s con `kill("SIGKILL")`;
  - `child.on("error")` para detectar fallos de arranque;
  - retirar el listener de `abort` al terminar;
  - tope de tamaño de `stdout`.
- **Errores:**
  - al alumno, un mensaje genérico;
  - el `stderr` completo, solo en los logs del servidor (sin el texto de la conversación);
  - `controller.error` con un texto legible.
- **Persistencia:**
  - revisar el `error` de cada `insert` y de cada `rpc`;
  - si falla la analítica, registrarlo y seguir;
  - si falla `guardar_prueba`, avisar al alumno de que el progreso no se guardó.
- **Historial confiable.** Los turnos `assistant` se toman de lo que emitió el servidor y no de lo que manda el cliente. Mientras D2 define qué se puede guardar en texto completo, basta con aceptar del cliente solo el último mensaje `user` y reconstruir los `assistant` desde la tabla `sesiones/turnos` (la columna se define en 1.3).
- **`/api/consentimiento`:** agregar `.is("consentimiento_en", null)` y guardar la versión del aviso **[M7]**.
- **Archivos:** `chat-ia/app/api/chat/route.ts`, `chat-ia/app/api/consentimiento/route.ts` y un nuevo `chat-ia/lib/validar.ts`.
- **Cierre:** pruebas para cuerpo inválido, `content: null`, 21 mensajes, cuota superada, Python que no responde (*mock* que duerme) y cancelación a mitad de respuesta. Todas devuelven el código esperado y no dejan procesos huérfanos.

### 1.2 Identidad y permisos en Supabase **[S2, S3, M8, M9]**

- **Versionar el esquema.** `npx supabase db pull` → `supabase/migrations/`. Así las RLS y las RPC (`leer_prueba`, `guardar_prueba`) quedan en git.
- **Registro.** Activar "Confirm email" y crear un hook *before user created* que rechace los dominios fuera de `@up.edu.pe` y `@alum.up.edu.pe`. Quitar del login el mensaje que pide apagar la confirmación.
- **Tabla `perfiles`:**
  - el usuario puede actualizar solo `consentimiento_en` y la versión del aviso;
  - `rol` lo asigna un trigger según el dominio (`@up.edu.pe` → docente, `@alum.up.edu.pe` → alumno; DEC-05). El usuario no puede cambiarlo.
- **Tablas `turnos`, `sesiones` y `etiquetas`:** el alumno lee solo lo suyo y el docente no lee filas sueltas (ver 1.4).
- **RPC del quiz.** Revisar que `leer_prueba` y `guardar_prueba` comprueben `auth.uid()` como dueño de la sesión. Agregar una columna `version` para evitar que dos peticiones se pisen el progreso.
- **`/auth/callback`:**
  - aceptar `next` solo si empieza con `/` y no con `//`;
  - si `code` falta o falla, redirigir a `/login?error=...`.
- **`middleware.ts`.** Redirigir a `/login` si no hay usuario. Lista blanca: `/login`, `/auth/*`, `/api/health` y `/api/etiquetar`.
- **Cierre:** con dos cuentas de prueba (alumno y docente) comprobar en el SQL editor que:
  - el alumno no puede `update perfiles set rol='docente'`;
  - el alumno no lee turnos ajenos;
  - registrarse con `@gmail.com` falla;
  - `next=//evil.com` redirige a `/`.

### 1.3 Privacidad **[S1, S6, M11-parcial]** — depende de D2

- **`privacidad.md`.** Qué datos se guardan, para qué, por cuánto tiempo, quién accede, qué se envía a Google Vertex, cómo revocar el consentimiento y cómo pedir el borrado. Enviarlo a la universidad para su aprobación.
- **Anonimizador** (`lib/anonimizar.ts`):
  - patrones de DNI con separadores, teléfonos fijos y códigos de alumno UP (confirmar el formato);
  - nombres después de "me llamo", "soy" o "mi nombre es";
  - nombres de pila de una lista breve de nombres frecuentes;
  - no tratar como DNI cualquier número de 8 dígitos, sino solo los que vengan con contexto ("DNI", "documento", "código").
  - **Pruebas unitarias** con 30 casos ficticios (Vitest).
- **Aviso de consentimiento:**
  - reescribirlo según lo que realmente pasa, sin prometer anonimato total;
  - columna `consentimiento_version` y volver a pedirlo si cambia la versión;
  - botón "No acepto" que cierra la sesión;
  - en la página de cuenta: "Retirar consentimiento y borrar mis datos".
- **Navegador.** Al salir, borrar `chat-ia:conversations:<id>` de `localStorage` (el handler de "Salir" pasa a ser cliente → `localStorage.removeItem` → POST).
- **Borrado al cierre de semestre.** Comprobar el cron `pluma-etiquetar` y hacer que escriba un registro (tabla `borrados` con fecha y filas afectadas).
- **Cierre:** la universidad aprueba `privacidad.md`, las 30 pruebas del anonimizador pasan y, después de salir, `localStorage` queda vacío para esa cuenta.

### 1.4 Vista docente **[S3, M15, G-k anonimato]**

- **RPC `metricas_docente(semanas int)`** (`security definer`, comprueba que el rol sea docente):
  - devuelve agregados por semana ISO en `America/Lima`;
  - cuenta alumnos distintos y turnos;
  - excluye las sesiones con `de_docente = true`;
  - suprime los grupos con menos de k alumnos (k según D2);
  - no tiene el tope de 500 filas.
- **"Preguntas sueltas".** Ocultar la sección hasta que D2 lo permita.
- **Archivos:** `chat-ia/app/docente/page.tsx` y la migración SQL.
- **Cierre:** un docente ve solo agregados y la página no hace consultas directas a `turnos`.

### 1.5 Robustez del frontend **[M10–M14, bajos]**

- **`Chat.tsx`:**
  - limpiar `abortRef` y `streamingId` solo si `abortRef.current === controller`;
  - marcar `interrumpido: true` en el mensaje cortado y no reenviarlo al modelo;
  - llamar a `decoder.decode()` al terminar;
  - validar la forma de lo que se lee de `localStorage` y descartar lo inválido;
  - mostrar un mensaje de error amigable en vez de `res.text()` crudo.
- **Accesibilidad:**
  - `aria-label` en el textarea y en los botones de icono;
  - `focus-visible:opacity-100` en los botones que aparecen con hover;
  - `aria-live="polite"` que anuncie "Pluma respondió", no cada fragmento;
  - en el menú móvil, `aria-modal`, cierre con Escape y devolver el foco;
  - `role="alert"` en los errores;
  - confirmar antes de borrar una conversación.
- **Detalles:**
  - `title` "Pluma Académica" en `layout.tsx`;
  - el docente no pasa por el consentimiento de alumno;
  - quitar la prop `docente` de `Chat`, o habilitar que el docente pruebe el chat si D2 lo pide;
  - `catch` en `clipboard.writeText`;
  - helper `obtenerPerfil()`;
  - `error.tsx` y `loading.tsx`.
- **Cierre:** secuencia manual de entrar → preguntar → detener → cambiar de conversación → regenerar → salir, en móvil y con teclado. Sin errores en consola.

### 1.6 Despliegue mínimo seguro **[M5, M6, M14, M26]**

- **`/api/health`.** Responde `ok` sin tocar Supabase. Cambiar `healthCheckPath` en `render.yaml`.
- **`Dockerfile`:**
  - copiar solo los archivos de runtime: `responder_pluma.py`, `quiz.py`, `correr_ppr.py`, `credencial_gcp.py`, `triples_candidatos.py`, `vectores_pregunta.py`, `probar_flash.py` y los JSON de `extraido/` que lee `indice()`;
  - poner `USER node`.
- **`.env.example`.** Las variables reales: `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY`, `SUPABASE_SECRET_KEY`, `GCP_SA_JSON`, `RAE_API_KEY`. Quitar las de Anthropic y OpenAI.
- **Cabeceras de seguridad** en `next.config.ts`: CSP básica, `X-Frame-Options` y `Referrer-Policy`.
- **Fijar las versiones** de `requirements-servidor.txt` con `pip-compile`.
- **`/api/etiquetar`.** Eliminarla si nadie la usa. Si se queda, comparar el secreto con `timingSafeEqual`.
- **Cierre:** la imagen se construye y arranca en local con `docker run`, el health check responde y el flujo login → consentimiento → chat funciona en un servicio de *staging* de Render.

### 1.7 CI mínima **[M24, M25]**

- **`.github/workflows/ci.yml`:**
  - `npm ci`, `tsc --noEmit`, `next lint` (agregar ESLint) y `next build`;
  - Vitest (anonimizador y validador);
  - los `comprobar_*.py` que no necesitan red;
  - `gitleaks`.
- **Comprobaciones obsoletas.** Actualizar o retirar `comprobar_grafo.py` y `comprobar_informe_grafo.py`, que buscan archivos que ya no existen.
- **Protección de `main`.** PR obligatorio con la CI en verde. `CONTRIBUTING.md` de una página.
- **Cierre:** un PR con un error de TypeScript a propósito queda en rojo.

> **Puerta de la Fase 1:** las tareas 1.1–1.7 están cerradas y D2 está aprobada. Recién entonces entran alumnos al piloto.

---

## Fase 2 — Calidad del tutor (≈2 semanas, en paralelo con el piloto pequeño)

### 2.1 Línea base y conjunto de evaluación **[R2]** — va primero

- **Conjunto de evaluación** `extraido/eval/preguntas-v1.jsonl`, congelado antes de medir:
  - 5 ejercicios reales que necesiten **dos pasajes**;
  - ampliar a unas 30 preguntas: directas, de varios turnos, multi-salto y fuera del material;
  - cada pregunta con sus pasajes esperados y la conducta esperada: explicar, dar pista o "no tengo soporte".
- **Arnés `evaluar.py`:**
  - métricas: acierto en el primer puesto, recall@2/5/10, cobertura de *todos* los apoyos, latencia y proporción de preguntas que usan el grafo;
  - además, qué pasajes llegan realmente al tutor después del recorte por página.
- **Corregir:**
  - el `8/8` fijo en `informe_recuperacion.py:41`;
  - la métrica de subcadena de `marcar_aciertos.py`, que pasa a F1 normalizado más un LLM como juez con una rúbrica fija.
- **Congelar la línea base:** DPR y el Pluma actual. El resultado va a `extraido/eval/linea-base.json` con el hash del índice.
- **Cierre:** `python evaluar.py --variante actual` reproduce la línea base de forma determinista, salvo el juez.

### 2.2 Filtro de hechos **[R1]**

- **Variantes a comparar:**
  - (a) la actual;
  - (b) el prompt de `filter_es.json` con sus 10 ejemplos;
  - (c) pedirle al modelo los **IDs** de los candidatos y validar que pertenezcan a la lista, lo que elimina el problema de que el texto coincida igual.
- **Métricas:** hechos útiles conservados, hechos irrelevantes que pasan, preguntas que caen a DPR (hoy 17 de 25) y el efecto en recall.
- **Cierre:** la variante ganadora queda registrada en `decisiones.md`. Este resultado alimenta **D1**.

### 2.3 Recorte por página **[R1]**

- Completar el cupo de 5 pasajes con los siguientes del ranking después de quitar las páginas repetidas, y conservar los `passage_id` de origen.
- **Cierre:** el tutor siempre recibe 5 pasajes, o menos solo si no hay más.

### 2.4 Fidelidad al paper **[R1, M23]** — depende de D1

- Según D1:
  - **(a)** construir el índice con `HippoRAG.index()` de `adaptacion-espanol/` y llamar a `retrieve()` desde el servidor;
  - **(b)** agregar a `recuperar()` la normalización min-max de los hechos, dividir el peso de cada frase entre su número de pasajes y usar `igraph.personalized_pagerank`. Cada diferencia que quede se registra como AD con una prueba que compare el ranking con el oficial;
  - **(c)** retirar el grafo del camino del chat.
- Evaluar por separado el prefijo `Instruct:/Query:` con Gemini.
- **Cierre:** `evaluar.py` muestra la variante elegida frente a la línea base. No empeora las preguntas directas y mejora o empata las multi-salto.

### 2.5 Índice **[R3, R4, M16–M22]**

En este orden, midiendo cada paso con 2.1:

1. **Títulos y segmentación:** títulos reales del PDF o solo el cuerpo. Registrar cada página descartada con su motivo. Revisar las 15 páginas omitidas y aplicar OCR si son relevantes.
2. **Entidades:**
   - clave de nodo normalizada en Unicode (NFC, minúsculas, sin puntuación de borde), conservando el nombre original como etiqueta;
   - en `keep()`, contar letras con `\w` Unicode;
   - revisar a mano las entidades largas y los pronombres; **conservar los pronombres cuando son contenido de la lección**.
3. **Hechos:** comprobar que cada triple esté anclado en su pasaje. Añadir el ejemplo few-shot al prompt de OpenIE, o registrar su ausencia en AD-2.
4. **Aristas:** consolidar las relaciones repetidas con un `weight` igual al conteo, conservando la evidencia.
5. **Sinonimia:**
   - medir la distribución del coseno entre pares aleatorios;
   - etiquetar a mano 100 pares válidos o dudosos;
   - probar umbrales de 0,80 a 0,95 y `SEMANTIC_SIMILARITY` para entidades;
   - con eso se decide **D3 / AD-3**.
6. **Reproducibilidad:**
   - un `run_indexacion.py` que ejecute todos los pasos;
   - configuración (proyecto, modelo, dimensiones) en variables de entorno o `config.py`;
   - un manifiesto con el hash de entrada en cada artefacto;
   - limpiar `vectores_pregunta.py`;
   - normalizar los embeddings al guardarlos;
   - ordenar `names`.
- **Cierre:** el índice se reconstruye de cero con un comando y da el mismo hash. La variante promovida mejora la cobertura del conjunto difícil.

### 2.6 Comportamiento pedagógico **[G2, M4]** — depende de D4

- **Requisitos.** Escribir REQ-10 en adelante en `workflow/aprendizaje/requisitos.md`: explicar cuando se pide un concepto, dar una pista al revisar un ejercicio, explicar después de N intentos, decir "no tengo soporte" fuera del material y qué hacer con preguntas ambiguas, contradicciones y consultas a la RAE.
- **Cada REQ con su CHECK:** casos en `extraido/eval/conversaciones-v1.jsonl` y una rúbrica de fidelidad, utilidad de la pista, claridad y tono.
- **Atribución.** Quitar la frase fija "Basado en el material del curso." (`responder_pluma.py:465`). La fuente se indica según lo que se usó: páginas citadas, RAE o ninguna.
- **Mensajes separados.** Instrucciones, pasajes delimitados e historial con roles reales de la API.
- **Medir el prompt aparte.** Con los mismos pasajes, comparar el prompt actual con el nuevo.
- **Cierre:** los casos muestran cuándo Pluma explica, cuándo guía y qué hace sin soporte. La calificación del quiz sigue siendo por código.

---

## Fase 3 — Operación y mantenimiento (continuo)

| # | Tarea | Hallazgos | Cierre |
|---|---|---|---|
| 3.1 | **Medir primero** (arranque, memoria, latencia, llamadas al modelo). Si se justifica: un servidor Python persistente (FastAPI) con el índice en memoria, que Next llame por HTTP local con timeout y con supervisión. Después, streaming real con `streamGenerateContent`. | M1, M2 | La latencia mediana baja y la memoria es estable bajo 10 peticiones concurrentes. |
| 3.2 | Dockerfile multi-etapa con `output: "standalone"` y el cron de etiquetado en una imagen liviana. | M5 | La imagen pesa menos de la mitad que la actual. |
| 3.3 | Sacar los embeddings de git (LFS o un bucket, con un manifiesto de versión y hash) y borrar `embeddings-parcial.jsonl`. | G5 | `git ls-files` sin archivos de más de 5 MB. |
| 3.4 | HippoRAG oficial como submódulo fijado a `d5c8329`, y la adaptación como parche verificado en la CI. | G5, M11-cfg | La CI falla si aparece un diff no declarado. |
| 3.5 | Gobierno: reescribir el README, `producto.md` y `descubrimiento.md`; crear `decisiones.md` y la matriz `trazabilidad.md` (REQ→TASK→CHECK→EVID); aprobar `verificacion.md` y numerar CHECK-07; abrir la entrega E02; registrar los eventos desde el 29/11; cerrar las ASK resueltas y las tareas bloqueadas; cronograma con fechas reales hasta el cierre del semestre; una sola fuente de verdad (el repositorio). | G1–G4, bajos-doc | Una persona nueva entiende el estado real leyendo solo el README. |
| 3.6 | Accesibilidad completa (WCAG AA), tipos de Supabase generados (`supabase gen types`), `engines` en `package.json`. | M13, bajos | Lighthouse a11y ≥ 90. |

---

## Calendario sugerido

```text
Semana 1 (2–6 dic)    Fase 0 · 1.1 · 1.2 · 1.7 · enviar privacidad.md (D2)
Semana 2 (9–13 dic)   1.3 · 1.4 · 1.5 · 1.6 · 2.1 (línea base)      → puerta Fase 1
Semana 3 (16–20 dic)  Piloto pequeño · 2.2 · 2.3 · decidir D1 · 2.6 (requisitos)
Semana 4 (6–10 ene)   2.4 · 2.5 (títulos, entidades, sinonimia → D3)
Continuo              Fase 3, empezando por 3.5 (documentación) y 3.1 (medición)
```

Se puede adelantar en paralelo: 2.1 no depende de la Fase 1 y 3.5 no depende de nada.

## Correspondencia hallazgo → tarea

| Hallazgos | Tarea |
|---|---|
| S5 | 0.1, 0.5 |
| S4, M2 (errores), M3 | 1.1 |
| M4 | 1.1, 2.6 |
| M7 | 1.1, 1.3 |
| S2, S3, M8, M9 | 1.2 |
| S1, S6 | 1.3 |
| M15, vista docente | 1.4 |
| M10–M13, bajos de frontend | 1.5 |
| M5, M6, M14, M26 | 1.6 (base), 3.2 |
| M24, M25, comprobaciones obsoletas | 1.7 |
| R2 | 2.1 |
| R1 | 2.2, 2.3, 2.4 |
| M23 | 2.4 |
| R3, R4, M16–M22, bajos de indexación | 2.5 |
| G2, atribución fija | 2.6 |
| M1, M2 (streaming) | 3.1 |
| G5 | 0.2, 0.3, 3.3, 3.4 |
| G1, G3, G4, bajos de documentación | 3.5 |

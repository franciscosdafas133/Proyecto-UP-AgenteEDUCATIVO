# Auditoría del repositorio — Pluma (2026-12-02)

> **Método.** Cinco agentes Claude Sonnet auditaron en paralelo, en solo lectura, un frente cada uno: frontend `chat-ia/`, API y despliegue, indexación del material, recuperación y adaptación al español, y documentación y procesos. Un Claude Opus los coordinó, consolidó los hallazgos, quitó duplicados y volvió a revisar en el código los más importantes (marcados con ✔).
> **Rama:** `francisco`, incluidos los cambios sin commitear.
> **Leyenda de severidad:** 🔴 Crítica · 🟠 Alta · 🟡 Media · ⚪ Baja. "Plausible" significa que depende de algo que no está en el repositorio, como las políticas RLS de Supabase.

---

## 1. Resumen

El proyecto avanzó mucho en poco tiempo: hay un grafo de 1.278 nodos, una app con login, consentimiento y vista docente, y un despliegue en Render. Los problemas de fondo son cuatro:

1. **El recuperador no es HippoRAG 2, aunque la regla del proyecto es seguir el paper al pie de la letra.** La app no usa la copia adaptada (`adaptacion-espanol/hipporag`). Usa una reimplementación manual en `responder_pluma.py` y otros scripts. Esa versión se aparta del método en al menos tres puntos que ningún documento recoge.
2. **No hay prueba sólida de que el grafo aporte algo.** El recall@5 es igual con PPR y con la búsqueda solo por embeddings (DPR). El PPR cambia el orden en 10 de 34 preguntas y mejora el primer puesto en el conjunto inicial (6/8 → 7/8), pero la muestra es demasiado chica para concluir. El grafo está dominado por aristas de sinonimia de baja calidad: 86,8 % de las aristas.
3. **Privacidad y seguridad aún no están listas para un piloto con alumnos.** El anonimizador es débil y el aviso promete más de lo que hace. El registro está abierto sin confirmación de correo. El chat no tiene límites de uso ni timeouts. No hay una política de datos aprobada.
4. **La documentación de gobierno quedó congelada en noviembre.** El README dice que "no hay código", la capa de aprendizaje no tiene requisitos y la trazabilidad de requisitos a evidencia está rota.

---

## 2. Hallazgos críticos y altos (actuar primero)

### 2.1 Recuperador

**🔴 R1. La recuperación en producción reimplementa HippoRAG 2 y se aparta del método sin documentarlo.** ✔
- **Dónde:** `material/responder_pluma.py:247-316`, la función `recuperar`, que usa el chat. También el pipeline de evaluación: `triples_candidatos.py`, `armar_semillas.py:13-41`, `filtrar_hechos.py`, `correr_ppr.py`. Ningún script instancia `HippoRAG(`.
- **Desviaciones frente al código oficial (`HippoRAG.py`):**
  - **No se normaliza el puntaje de los hechos.** El oficial aplica `min_max_normalize` en `get_fact_scores`. Aquí se usa el coseno crudo del top 5, entre 0,70 y 0,78.
  - **El peso de una frase no se divide entre el número de pasajes donde aparece** (oficial: `HippoRAG.py:2064-2067`). Las entidades genéricas, como "Lenguaje" o "El verbo", no se penalizan.
  - **El filtro de hechos no es el del paper.** El paper filtra los hechos con un LLM ("recognition memory"), con DSPy y los 10 ejemplos de `filter_es.json`, y tolera variaciones con `difflib.get_close_matches`. Aquí se usa un prompt de una sola frase, y el hecho elegido tiene que coincidir con el candidato salvo mayúsculas y espacios al inicio o al final (`casefold().strip()`). Cualquier otro cambio de redacción lo descarta. Resultado: **17 de 25 preguntas de lectura se quedan con 0 hechos**, y entonces el sistema vuelve a la búsqueda solo por embeddings (DPR).
  - **El PageRank es propio:** 40 iteraciones fijas, en vez de `personalized_pagerank` de igraph/prpack.
  - **Recorte después del ranking:** `recuperar` descarta los pasajes repetidos por página después de tomar el top 5, así que puede entregar menos de 5 pasajes.
- **Lo que sí coincide con el paper:** damping 0,5, peso de pasaje 0,05, top 5 y el respaldo DPR cuando no quedan hechos.
- **Mejora:** construir el índice con `HippoRAG.index()` de la copia adaptada y servir con `retrieve()` y `qa()`. Si por rendimiento conviene mantener una versión propia, registrar cada desviación como adaptación (AD-x) y añadir una prueba que compare su ranking con el oficial sobre las mismas preguntas.

**🟠 R2. La evaluación no demuestra el valor del grafo.** ✔
- **Resultados:** recall@5 DPR = PPR = 8/8 (preguntas con soporte) y 23/23 (lectura).
- **Corrección del 2026-12-02, contrastada con la auditoría de Codex:** el grafo sí cambia los resultados. Recalculé DPR con los vectores guardados:
  - el orden del top 5 cambia en 10 de 34 preguntas, y los pasajes del top 5 cambian en 6;
  - en el conjunto inicial, el primer puesto acierta 6/8 con DPR y 7/8 con PPR;
  - en el conjunto de lectura empatan, 19/23 al primer puesto.

  La versión anterior de este documento decía que "ninguna pregunta cambia", y eso era incorrecto. Lo que sí se sostiene: el recall@5 no distingue entre los dos métodos y la muestra es demasiado chica para afirmar una mejora.
- **Bug del informe:** `informe_recuperacion.py:41` escribe el texto literal `8/8` en vez de usar la variable `hits`.
- **Bug de la métrica de respuesta:** `marcar_aciertos.py:20` mide con `cita in respuesta` (subcadena). Da 5/23, con falsos negativos evidentes por puntuación o paráfrasis.
- **Mejora:**
  - Armar un conjunto con preguntas **multi-salto**, que es justo donde HippoRAG debería ganar.
  - Reportar recall@2, @5 y @10 de DPR frente a PPR.
  - Medir la respuesta con F1/EM normalizado o con un LLM como juez.
  - Hasta tener esos datos, no se puede afirmar que el grafo mejora la recuperación.

**🟠 R3. El grafo está dominado por sinonimia de baja calidad (AD-3 sin resolver).**
- **Evidencia:** 13.778 de 15.869 aristas (86,8 %) son de sinonimia y solo 804 son de relación. La mediana del score es 0,8147, pegada al umbral 0,8.
- **Ejemplos reales:** "El auto ↔ la naturaleza", "La aduana ↔ Nosotros", "146 ↔ Karen". Hay nodos hub con grado 242 ("España").
- **Causa:** el umbral 0,8 se calibró para NV-Embed-v2. `gemini-embedding-001` a 768 dimensiones tiene otra distribución de coseno, y además se usa `RETRIEVAL_DOCUMENT` también para frases cortas.
- **Mejora:**
  - Medir la distribución del coseno entre pares aleatorios.
  - Barrer el umbral entre 0,80 y 0,95 con el conjunto de R2.
  - Probar `task_type=SEMANTIC_SIMILARITY` para las entidades.
  - Aprobar o rechazar AD-3 con esos datos.

**🟠 R4. El título de casi todos los pasajes es ruido.** ✔
- **Dónde:** `segmentar_pasajes.py:41-45`. En 192 de 194 pasajes el título queda en "Nivelación en lenguaje · página N".
- **Efecto:** ese texto se antepone a cada pasaje antes de calcular su embedding y de extraer entidades. Sesga los vectores y crea la entidad "Nivelación en lenguaje".
- **Mejora:** sacar los encabezados reales del PDF o indexar solo el cuerpo, y luego reindexar.

### 2.2 Seguridad, privacidad y servicio

**🟠 S1. El anonimizador promete más de lo que hace.** ✔
- **Dónde:** `chat-ia/lib/anonimizar.ts`.
- **Qué hace:** solo borra correos, celulares `9xxxxxxxx` y números de 8 dígitos.
- **Qué deja pasar:** nombres propios ("Soy Ana Torres"), códigos de alumno con otros formatos, DNI con puntos o espacios y teléfonos fijos. Además, cualquier número legítimo de 8 dígitos se reemplaza por `[dni]`.
- **Dónde termina el texto:** la vista docente lo muestra ("Preguntas sueltas", `docente/page.tsx:127`), y se envía completo, sin anonimizar, a Vertex.
- **Mejora:** ampliar los patrones o usar NER para nombres. Ajustar el aviso de consentimiento para no prometer anonimato total. Añadir pruebas unitarias del anonimizador.

**🟠 S2. Cualquiera puede registrarse con el correo UP de otra persona.**
- **Dónde:** `login/page.tsx:62-67`.
- **Qué pasa:** el flujo indica apagar "Confirm email", y el dominio solo se valida en el navegador (`lib/correo.ts`). Llamando directo a `signUp` se puede crear una cuenta con un correo ajeno o de otro dominio.
- **Mejora:** activar la confirmación de correo o un hook "before user created" que restrinja el dominio en Supabase.

**🟠 S3. Las reglas de acceso de Supabase (RLS) no están en el repositorio y de ellas depende la autorización.** (plausible)
- **Vista docente:** `/docente` comprueba el rol en el servidor, y eso está bien. Pero:
  - Si un usuario puede actualizar su propia fila en `perfiles`, puede darse el rol de docente.
  - La vista consulta `turnos` con la sesión del docente. Según cómo esté la política, el docente ve los textos de todos o la página sale vacía.
- **Mejora:**
  - Versionar el SQL de las políticas (`supabase/migrations/`).
  - Impedir que el usuario modifique la columna `rol`.
  - Servir la vista docente desde una vista o RPC `security definer` que devuelva solo agregados, con un umbral mínimo de k alumnos.

**🟠 S4. El chat no tiene límites de uso, validación ni timeout.**
- **Dónde:** `chat-ia/app/api/chat/route.ts:33-52` y `:120-132`.
- **Validación:** del cuerpo solo se comprueba que `messages` sea un array. No se valida `role`, ni `content` (si viene `null` da error 500), ni el número o el largo de los mensajes.
- **Uso y costo:** no hay rate limit ni cuota por usuario. Cada petición lanza un proceso Python que hace de 2 a 4 llamadas a Vertex.
- **Procesos colgados:** al proceso hijo no se le pone timeout (`maxDuration` no aplica en Docker), y no se maneja `child.on("error")`. Si Vertex se cuelga, los procesos se acumulan y agotan los 512 MB del plan gratuito.
- **Mejora:**
  - Validar el cuerpo con zod: hasta 20 mensajes, 4.000 caracteres por mensaje y `role` ∈ {user, assistant}.
  - Poner una cuota por usuario y por hora.
  - Limitar los procesos simultáneos (responder 429 al pasarse).
  - Cortar el proceso hijo a los 100 s con `kill("SIGKILL")` y manejar su evento `error`.

**🟠 S5. Bug en tu cambio sin commitear: `de_docente` siempre se guarda en `false`.** ✔
- **Dónde:** `route.ts:36-40`. La consulta del perfil pide solo `consentimiento_en`, pero las líneas 69 y 76 leen `perfil?.rol`.
- **Efecto:** las sesiones de prueba de los docentes se mezclan con las métricas de los alumnos.
- **Arreglo de una línea:** `.select("consentimiento_en, rol")`. Generar los tipos de Supabase para que TypeScript detecte este tipo de error.

**🟠 S6. Falta una política de datos aprobada.**
- `propuesta-analitica.md` todavía tiene pendiente "Política de retención y consentimiento con la universidad".
- El aviso dice que "el texto se borra al cerrar el semestre". El borrado depende del cron `etiquetar.py`, sin verificación ni registro.
- El consentimiento no tiene versión, no se puede revocar y el alumno no puede pedir que borren sus datos.
- `localStorage` guarda el historial completo sin anonimizar y no se borra al salir, lo que es un riesgo en computadoras de laboratorio compartidas (`Chat.tsx:58`).
- **Mejora:**
  - Crear `privacidad.md`: qué datos se guardan, para qué, por cuánto tiempo, quién accede, qué se envía a Google, y cómo revocar o borrar.
  - Conseguir la aprobación de la universidad (o del comité de ética) antes del piloto.
  - Borrar `localStorage` al cerrar sesión.

### 2.3 Gobierno del proyecto

**🔴 G1. El README y los documentos de producto no reflejan la realidad.**
- **README:** "Actualizado 2026-11-07 … todavía no hay código", con la lista de decisiones del día 3 sin marcar, aunque ya se tomaron en la práctica (código oficial, Gemini, corpus de Nivelación).
- **`producto.md` y `descubrimiento.md`:** dicen "solo alumnos" y que la capa 2 está "en espera". En la realidad ya existen la vista docente y el chat socrático.
- **Mejora:** reescribir la sección "Estado actual" y llevar las decisiones a un registro `DEC-xx` con fecha.

**🔴 G2. La capa de aprendizaje (socrática) no tiene requisitos ni evaluación.**
- `aprendizaje/requisitos.md` tiene solo 3 viñetas, pero `responder_pluma.py` ya implementa el comportamiento pedagógico y el quiz.
- **Falta definir:**
  - cuándo dar una pista y cuándo la respuesta;
  - qué hacer con una pregunta fuera del material;
  - el tono;
  - cómo se mide el aprendizaje (pre y post test, tasa de resolución con pistas, rúbrica sobre conversaciones).
- **Mejora:** crear REQ-10 en adelante para esta capa, cada uno con su CHECK medible.

**🟠 G3. La trazabilidad de requisito a evidencia está rota.**
- Hay huecos en la numeración de REQ y falta CHECK-07. REQ-02 dice "cuatro pasos" y lista dos.
- `verificacion.md` sigue "propuesto; falta el OK", aunque `estado.json` marca 46 tareas como verificadas.
- ASK-07 (el umbral de la métrica) sigue aplazada, y de ella dependen CHECK-02 y CHECK-03.
- Las adaptaciones AD-1, AD-2 y AD-3 figuran "por aprobar" y ya están aplicadas.
- **Mejora:** una matriz `trazabilidad.md` (REQ → TASK → CHECK → EVIDENCIA → estado). Aprobar formalmente AD-1 a AD-3 o revertirlas.

**🟠 G4. El estado y el cronograma están atrasados.**
- `estado.json` y `eventos.jsonl` terminan el 2026-11-29.
- Hay 6 tareas bloqueadas sin resolver y las 9 preguntas abiertas (ASK) siguen activas aunque varias ya se resolvieron.
- El cronograma de 7 días no tiene fecha de inicio ni incluye la app, el despliegue o el piloto.
- **Mejora:** abrir la entrega E02 (app, ingreso, analítica), registrar lo hecho desde el 29 de noviembre y cerrar o archivar lo obsoleto. Hacer un cronograma con fechas reales hasta el cierre del semestre.

**🟠 G5. Falta limpieza en el repositorio.** ✔
- Hay 6 archivos `.pyc` versionados y 9 nuevos sin seguimiento. `.gitignore` no cubre `__pycache__/` ni `*.pyc`.
- `embeddings-parcial.jsonl` (36 MB) duplica `embeddings.json` (36 MB) y ambos están versionados.
- Hay un PDF duplicado de 9,4 MB en la raíz, sin seguimiento. Falta revisar si la licencia del material permite tenerlo en git.
- Hay dos copias completas de HippoRAG (`codigo/` y `adaptacion-espanol/`), sin un diff automático. Hoy las diferencias son limpias y corresponden a AD-2.
- **Mejora:**
  - Añadir `__pycache__/`, `*.pyc`, `extraido/quiz-activo.json` y `extraido/prueba-agente.json` a `.gitignore`, y quitar los `.pyc` del índice con `git rm --cached`.
  - Sacar los embeddings de git (LFS o un bucket, guardando un manifiesto con hash).
  - Dejar el código oficial como submódulo fijado a `d5c8329` y la adaptación como parche.

---

## 3. Hallazgos medios

### Servicio y despliegue

| # | Hallazgo | Dónde | Mejora |
|---|---|---|---|
| M1 | Cada pregunta lanza un proceso Python que vuelve a cargar el índice (36 MB de embeddings, construye la matriz y pide un token OAuth nuevo). Con un hilo de varias preguntas, `pasajes_del_hilo` recupera dos veces. | `route.ts:120`, `responder_pluma.py:201-244, 317-327` | Servidor Python persistente (FastAPI) que cargue el índice al arrancar. Next lo llamaría por HTTP local con timeout. |
| M2 | El streaming es simulado: espera la respuesta completa y la reparte con pausas de 12 ms. `stderr` de Python y los errores de Vertex llegan al navegador. | `route.ts:137-165`, `responder_pluma.py:357` | Mostrar un mensaje genérico al alumno y registrar el detalle en el servidor. Streaming real con `streamGenerateContent`. |
| M3 | Al guardar turnos no se revisa `error`. Si guardar falla, el alumno pierde una respuesta que ya se pagó. | `route.ts:89-104` | Usar `try/catch` y registrar el fallo sin cortar la respuesta. |
| M4 | Inyección de prompt: el historial que manda el cliente, incluidos turnos `assistant` inventados, se concatena en un solo mensaje `user` junto con los pasajes. | `responder_pluma.py:57-64` | Reconstruir el historial en el servidor desde `turnos`, usar roles reales y delimitar los pasajes. |
| M5 | La imagen Docker copia los 86 MB de `material/`. Tiene una sola etapa, corre como root y conserva las devDependencies. El health check apunta a `/`, que pasa por Supabase. Se despliega desde la rama personal `francisco`. | `Dockerfile:20-21`, `render.yaml:8` | Copiar solo lo que se usa en runtime, `output: "standalone"`, `USER node`, endpoint `/api/health` y desplegar desde `main`. |
| M6 | `/api/etiquetar` es código muerto: el cron llama al script directamente y `ETIQUETAR_SECRETO` no está declarado. El secreto se compara con `!==`. | `api/etiquetar/route.ts:27-41` | Eliminar la ruta o declarar el secreto y comparar con `timingSafeEqual`. |
| M7 | `/api/consentimiento` sobrescribe la fecha del consentimiento en cada POST. | `api/consentimiento/route.ts` | Agregar `.is("consentimiento_en", null)` para conservar la primera fecha. |

### Frontend

| # | Hallazgo | Dónde | Mejora |
|---|---|---|---|
| M8 | Redirección abierta: `next=//evil.com` lleva a otro sitio. ✔ | `auth/callback/route.ts:7,12` | Aceptar solo rutas que empiecen con `/` y no con `//`. |
| M9 | El middleware no protege rutas, solo refresca la sesión. Una página nueva sin chequeo queda expuesta. | `lib/supabase/middleware.ts:22` | Redirigir a `/login` si no hay sesión, con una lista blanca de rutas públicas. |
| M10 | Condición de carrera en `abortRef`: el `finally` de un stream viejo limpia el controlador del nuevo y el botón Detener deja de funcionar. | `Chat.tsx:154-161` | Limpiar solo si `abortRef.current === controller`. |
| M11 | El texto parcial de un stream abortado se guarda como respuesta completa y se reenvía al modelo. Falta el `decoder.decode()` final. | `Chat.tsx:118-125` | Marcar las respuestas interrumpidas y vaciar el decoder al terminar. |
| M12 | `localStorage` se lee con `JSON.parse` sin validar la forma. Datos corruptos rompen la interfaz. | `Chat.tsx:39-53` | Validar la forma y descartar los datos inválidos. |
| M13 | Accesibilidad: faltan `aria-label` en los botones de icono y en el textarea. No hay `aria-live` para las respuestas. Los botones que aparecen con hover no se ven con teclado. El menú móvil no tiene trampa de foco. Borrar una conversación no pide confirmación. | `Composer.tsx`, `Sidebar.tsx`, `MessageBubble.tsx` | Corregir con WCAG AA como referencia. |
| M14 | `.env.example` está desactualizado: menciona Anthropic y OpenAI y no tiene `NEXT_PUBLIC_SUPABASE_*`. Sin cabeceras de seguridad, sin ESLint y sin `error.tsx`. | `chat-ia/` | Actualizar el ejemplo, agregar las cabeceras en `next.config.ts` y un script de lint. |
| M15 | La vista docente usa `limit(500)` y trunca en silencio. Las semanas no son ISO y no se ordenan. Cuenta turnos, no alumnos. | `docente/page.tsx` | Agregar en SQL y contar alumnos distintos. |

### Indexación

| # | Hallazgo | Dónde | Mejora |
|---|---|---|---|
| M16 | Las entidades no se normalizan: hay 9 nodos duplicados por mayúsculas o comillas ("NASA/Nasa", "Yo/yo"). | `armar_aristas.py:33-35` | Usar como clave del nodo la versión normalizada y conservar el nombre original como etiqueta. |
| M17 | Entidades ruidosas: pronombres como entidad ("yo", "que", "me") y 16 entidades de más de 60 caracteres. El filtro `keep()` solo cuenta letras ASCII, así que deja fuera palabras como "él". | `calcular_sinonimia.py:18-19`, prompts de OpenIE | Usar `\w` Unicode. **Ojo:** el curso es de lenguaje, así que pronombres como "yo" o "me" pueden ser contenido de la lección (observación de Codex). Revisarlos caso por caso en vez de filtrarlos en bloque. |
| M18 | El 1,1 % de los sujetos u objetos de los triples no aparece en su pasaje. El prompt de OpenIE no tiene el ejemplo few-shot del paper, y esa desviación no está registrada. | `openie_lote.py:38-49` | Validar que cada triple esté anclado en su pasaje y registrar la desviación en AD-2. |
| M19 | Las aristas de relación no tienen peso y hay 16 pares repetidos. | `armar_aristas.py:37-45` | Agregar el campo `weight` (conteo) y consolidar los duplicados. |
| M20 | Quedan 15 páginas sin pasaje sin registrar el motivo. El 69 % de los pasajes termina a mitad de frase. No hay OCR. | `segmentar_pasajes.py:12,91` | Registrar lo descartado y revisar las páginas 24 a 168. |
| M21 | Reproducibilidad: no hay un orquestador de pasos, los lotes y el modelo están fijos en el código, la caché de embeddings no tiene hash y el proyecto GCP está fijo en varios archivos. | `unir_openie.py:10,22`, `calcular_embeddings.py:22-25,99-104` | Un `run_indexacion.py` o `Makefile`, guardar el hash de entrada en cada artefacto y leer la configuración de variables de entorno. |
| M22 | `vectores_pregunta.py` tiene la cabecera y las constantes duplicadas (dos archivos concatenados). ✔ | `vectores_pregunta.py:1-23,58-62` | Limpiar el archivo. |
| M23 | AD-1 (Gemini embeddings) se aplicó sin aprobación. Además se envía el prefijo `Instruct:/Query:`, propio de NV-Embed, junto con `RETRIEVAL_QUERY`. | `vectores_pregunta.py`, `responder_pluma.py:253-256` | Aprobar AD-1 y evaluar los resultados sin el prefijo. |

### Proceso

| # | Hallazgo | Mejora |
|---|---|---|
| M24 | No hay CI ni pruebas automáticas. Un error de TypeScript solo se ve al desplegar. | GitHub Actions con `npm ci && lint && build`, los `comprobar_*.py` que no necesitan red, pruebas de `anonimizar` y gitleaks. |
| M25 | No hay convención de ramas ni de PR, y `main` no está protegida. | Un `CONTRIBUTING.md` corto: rama por funcionalidad, PR con revisión y qué no se sube. |
| M26 | Dependencias de Python sin versión fija (`numpy`, `google-auth`…). | Fijarlas con `pip-compile --generate-hashes`. |

---

## 4. Hallazgos bajos (resumen)

- **Frontend:** el `title` de `layout.tsx` es genérico ("Chat IA"). El docente debe aceptar el consentimiento del alumno. `Chat` recibe `docente` siempre en `false` (código muerto). La consulta a `perfiles` se repite en tres lugares. `clipboard.writeText` no maneja el rechazo. Los errores del servidor se muestran tal cual.
- **Servicio:** el modelo y el proyecto GCP están fijos en el código en varios archivos. `quiz.py` usa un archivo de estado compartido cuando no recibe `prueba`. `cargar_clave_rae` busca `.env` subiendo por todos los directorios padre.
- **Indexación:** los embeddings se guardan sin normalizar (norma de 0,57 a 0,60); hoy se normalizan antes de usarlos, pero es una trampa para código nuevo. El orden de `names` afecta el tope de sinonimia. Los IDs de hechos cambian si OpenIE se vuelve a correr. `elegir_muestra.py` sesga la muestra hacia los pasajes largos.
- **Respuesta:** el one-shot de QA tiene 3 documentos y el oficial 5. `armar_mensajes.py` carga la plantilla con `exec()`. El default `dataset='curso'` en `config_utils.py` no tiene una AD que lo registre.
- **Documentación:** `material/README.md` dice "Recuperación: pendiente". `AGENTS.md` no menciona `material/`. El README apunta a la carpeta `Proyecto_UP_Agente_Educativo/`, que no existe. El cronograma existe en dos lugares (el repositorio y un artefacto de claude.ai).

## 5. Lo que está bien (verificado)

- **Copia adaptada de HippoRAG:** el diff entre `codigo/` y `adaptacion-espanol/` es limpio. Solo cambian prompts y etiquetas (AD-2) y la configuración. Los hiperparámetros del algoritmo están intactos.
- **Artefactos de indexación consistentes:** 194 pasajes sin IDs duplicados, 5 lotes de OpenIE bien fusionados, embeddings que coinciden 1 a 1 con entidades y hechos (768 dimensiones, sin NaN), grafo sin aristas colgantes y sin caracteres corruptos.
- **Vista docente:** `/docente` comprueba el rol en el servidor, leyéndolo de la base de datos.
- **Secretos:** no se encontraron secretos en el historial de git. Las claves sensibles están como `sync: false` en `render.yaml`, y `.gitignore` cubre `.env*` y las credenciales.
- **Calificación del quiz:** la hace código Python, no el LLM.

---

## 6. Plan de mejora propuesto

| Prioridad | Acción | Hallazgos | Esfuerzo |
|---|---|---|---|
| **Hoy** | Corregir `.select("consentimiento_en, rol")` | S5 | 5 min |
| **Hoy** | `.gitignore` para `__pycache__/` y `*.pyc` + `git rm --cached` | G5 | 10 min |
| **Antes del piloto** | Validar el cuerpo, poner cuota por usuario y timeout del proceso hijo en `/api/chat` | S4 | ½ día |
| **Antes del piloto** | Confirmar el correo o restringir el dominio en Supabase. Versionar las RLS y revisar `perfiles` y `turnos` | S2, S3 | ½ día |
| **Antes del piloto** | Mejorar el anonimizador y sus pruebas. Ajustar el aviso. Borrar `localStorage` al salir. Escribir `privacidad.md` y conseguir la aprobación de la universidad | S1, S6 | 1–2 días |
| **Antes del piloto** | Corregir la redirección abierta, que el middleware proteja rutas y la carrera en `abortRef` | M8–M10 | 2 h |
| **Semana 1** | Conjunto de evaluación multi-salto y métricas DPR vs PPR @2/5/10. Corregir el `8/8` fijo y la métrica de subcadena | R2 | 1–2 días |
| **Semana 1** | Barrer el umbral de sinonimia y decidir AD-3. Arreglar los títulos de los pasajes y normalizar entidades. Reindexar | R3, R4, M16–M19 | 2 días |
| **Semana 2** | Reemplazar `recuperar()` por `HippoRAG.retrieve` de la copia adaptada, o registrar cada desviación como AD y probarla contra el oficial | R1 | 2–3 días |
| **Semana 2** | Servidor Python persistente con el índice en memoria. Imagen Docker más liviana. Health check propio. Desplegar desde `main` | M1, M5 | 1–2 días |
| **Semana 2** | Actualizar README, producto y descubrimiento. Escribir los REQ y CHECK de la capa de aprendizaje. Matriz de trazabilidad. Abrir E02 y cerrar las ASK resueltas | G1–G4 | 1–2 días |
| **Continuo** | CI (lint, build, pruebas, gitleaks), `CONTRIBUTING.md`, dependencias fijas, accesibilidad | M13, M24–M26 | incremental |

> **Pregunta clave para el equipo:** si después de R2 y R3 el PPR sigue sin superar a DPR en preguntas multi-salto, el grafo solo agrega costo (dos llamadas extra a la API más la carga del índice) sin beneficio. En ese caso conviene decidir explícitamente si se sigue con HippoRAG 2 o se simplifica a DPR más la capa pedagógica.

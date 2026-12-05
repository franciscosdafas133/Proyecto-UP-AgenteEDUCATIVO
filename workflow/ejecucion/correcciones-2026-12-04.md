# Correcciones del piloto — prueba docente del 4/12/2026

Plan: corregir los errores que encontró la docente («Pruebas de Pluma Académica 4 dic») y los hallazgos propios, con el ciclo error → causa → solución → prueba (rojo → verde).

Rama: `correcciones-piloto`. Guiones: `workflow/arquitectura/material/extraido/eval/guiones-docente-2026-12-04.md`.

## Fase 0 · Línea base

- **Fixtures.** `extraido/eval/parrafo-real-01.txt` (párrafo real, transcrito de la captura; no le falta ninguna tilde), `parrafo-real-01-sin-tildes.txt` (sin «número», «también», «tecnología»), `parrafo-02.txt` y `parrafo-03.txt`. Lo esperado está en `revision-casos.json`.
- **Pruebas sin red, antes de tocar nada:** las 43 `tareas/comprobar_*.py` de `main` pasan (`comprobar_openie_lote.py` en sus 5 lotes) (con el índice descargado por `descargar_indice.py`).
- **Guiones contra el modelo real con el código de `main`** (`repetir_guiones.py`, salida en `extraido/eval/guiones/base-G1-H-S.json`):
  - G1 (revisión del párrafo real): política `explicar` en los 5 turnos, porque «corregir» no se reconoce como ejercicio. En el turno 3 dice que faltan **6 tildes**; en el 4 inventa «experimentacion» y «tambien»; en el 5 corrige palabras que ya tienen tilde. Reproduce E1 y E4.
  - H (`¿Cuál es el sujeto de «Los niños juegan»?`): da la respuesta («Los niños») en el primer turno. Reproduce E13.
  - S (`gracias`) y S2 (`hola, ¿cómo estás?`): «No tengo soporte en el material del curso». Reproduce E12.

### E12 · diagnóstico (hipótesis)

Coseno máximo contra el índice real (`extraido/eval/e12-coseno-saludos.json`): «hola» 0,688; «gracias» 0,652; «buenas noches, tengo una duda» 0,714; «muchas gracias, me sirvió» 0,646; «hola, ¿cómo estás?» 0,668. **Confirmada en parte:** agradecimientos y saludos con pregunta quedan bajo 0,67.

### E3 · diagnóstico (causa desconocida)

Lectura en Supabase, solo lectura y con permiso del responsable, de la sesión de la docente (10 turnos del 4/12, 21:46–21:51 h de Lima). El turno de «no las veo» **se guardó**: 350 caracteres, latencia 9.201 ms (el doble que los demás), termina en «…*experimentación*, *número*, *están* y \*» seguido de «Fuente: ninguna.».

- (b) descartada: el cierre trabaja sobre el texto crudo completo, no sobre lo que retuvo el `Emisor`, y lo guardado es igual a lo mostrado.
- (c) descartada: lo guardado coincide con la captura.
- (a) **confirmada por eliminación:** el modelo dejó de escribir a mitad de frase. `config_chat` fija `maxOutputTokens: 2048` y en Gemini 3 el razonamiento cuenta dentro de ese tope: en ese turno el razonamiento usó casi todo el presupuesto y quedaron ~90 tokens visibles. Desde ahora `pedir_flujo` entrega `finishReason` y el evento `fin` lo trae como `fin_modelo`.

## Tabla de errores

Las pruebas N1 se corrieron una por una contra el código anterior (rojo) y después del arreglo (verde). Las N2 van contra Vertex real; las N3 en la app local (Playwright, 1366×768, cuenta de prueba).

| Id | Origen | Estado | Vueltas | Prueba que lo cierra |
|---|---|---|---|---|
| E1 | Docente #1 | VALIDADO | 1 | `comprobar_revision.py` · `medir_revision.py` (20 corridas) · N3 G1 |
| E2 | Docente #1 | VALIDADO | 0 | C13 y C14 en `conversaciones-v1.jsonl` · N2 G1×5 |
| E3 | Docente #1 | VALIDADO | 0 | `comprobar_flujo.py` · N2 G1×5 (25 turnos) |
| E4 | Docente #1 | VALIDADO | 1 | igual que E1 (juez: un tipo a la vez, fiel a la lista) |
| E5 | Docente #2 | VALIDADO | 0 | `prueba_e5_ayuda_visible` · N3 G2 |
| E6 | Docente #2 | VALIDADO | 0 | `prueba_e6_opcion_completa` · `auditar_bancos.py` (47 → 0) |
| E7 | Docente #3 | VALIDADO | 0 | `prueba_e7_acumula` · N3 G3 |
| E8 | Docente #3 | VALIDADO (causa no reproducida en N2) | 0 | `prueba_e8_parte_sin_mezcla` · `medir_clasificador.py` |
| E9 | Docente #3 | VALIDADO | 0 | `prueba_e9_no_se_con_avance` · N3 G3b |
| E10 | Docente #4 | VALIDADO | 0 | `prueba_e10_fluir` · `medir_turnos.py` (5/5) · N3 G4 |
| E11 | Propio | VALIDADO | 0 | `prueba_e11_un_embedding_por_texto` · latencia |
| E12 | Propio | VALIDADO | 0 | C16 y C17 · `medir_turnos.py` (15/15) · N3 S |
| E13 | Propio | VALIDADO | 0 | C15 · `medir_pedagogia.py` · N3 H |

## Detalle por error

### Fase 1 · Práctica paso a paso

**E5 · La ayuda no se ve.** Causa: `CajaAyuda` se dibujaba en un `<aside>` debajo de la tarjeta y el mensaje solo decía «Ayuda 1 de 4: dónde mirar.». Cambio: la escalera y la caja pasan dentro de la tarjeta, justo después de los mensajes; el mensaje del nivel 1 trae la pista («Ayuda 1 de 4 · Dónde mirar: …»); al abrir una ayuda, foco y scroll van a ella. Rojo (4/12): el mensaje era `'Ayuda 1 de 4: dónde mirar.'`. Verde: la pista está en el mensaje; las 1.000 secuencias al azar siguen sin revelar nada antes del nivel 3. N3 (G2, correo): en los tres pasos el mensaje y la caja se ven sin scroll (`n3-G2.json`, `G2-1.png`).

**E7 · No acumula lo ya respondido.** Causa: `_reaccionar` solo miraba el mensaje actual. Cambio: `estado["logradas"]` guarda la unión de las partes logradas en el ítem; la rama se calcula sobre lo acumulado y la idea guardada une los textos del alumno. Rojo: `[T,F]` y luego `[F,T]` daba `parcial`. Verde: `completa` y `construida`. N3 (G3, adverbio): «debe decir medio pelada» → «porque es invariable» → «¡Bien! Ahora compruébalo con un caso nuevo.».

**E9 · «No sé» vuelve a pedir lo ya respondido.** Cambio: con avance, «Ya tienes: … Te falta: ‹pregunta de la parte que falta›». Rojo: «Te lo pregunto de otra forma.». Verde: también en N3 (G3b).

**E8 · La parte exige el término técnico.** Cambio: `SISTEMA_BANCO` pide la forma correcta sola en su parte; `SISTEMA_CLASIFICAR` acepta justificaciones equivalentes; `problemas_item` rechaza partes con forma citada y porqué. Rojo N1: el ítem mezclado se aceptaba. **N2:** `medir_clasificador.py` (31 respuestas, 68 partes) da 100 % en 3 de 3 corridas, con «medio» e «invariable» logradas siempre. Pero con el ítem y el prompt de `main` el clasificador **también** daba «debe decir medio» → forma lograda (3 de 3): la causa propuesta no se reproduce en el modelo real. El atasco de la docente venía de E7. El cambio queda como higiene del banco.

**E6 · Opciones del nivel 2 a medias.** Cambio: el prompt exige respuestas completas y sin jerga; `problemas_item` exige que la correcta toque una clave de cada parte. `auditar_bancos.py` sobre los 22 bancos: **47 violaciones antes** (`auditoria-bancos-antes.txt`, incluido el correo: «dos puntos de vocativo de encabezamiento» no decía nada del apellido), **0 después** (`auditoria-bancos-despues.txt`).
Hallazgos al regenerar: (1) el modelo a veces manda las opciones como objetos `{texto, correcta}` y se guardaban como texto de Python (correo, voz pasiva); ahora se normalizan y el auditor lo detecta; (2) el banco de sujeto salía con el JSON cortado: es la causa de E3 (el razonamiento cuenta en el tope), el tope sube a 32.768; (3) los reintentos con temperatura 0 repetían el mismo JSON roto: ahora cambian el pedido. Los 22 bancos siguen en `borrador`; el correo conserva «vocativo de encabezamiento», que es término del manual: queda para la revisión docente.

### Fase 2 · Política del chat y recuperación

**E2 · «No las veo» y «no entiendo» cuentan como intentos.** Causa: se contaban mensajes desde el **primer** ejercicio. Además, «¿Puedes corregir mi párrafo?» ni siquiera era ejercicio. Cambio: «corregir/revisar» abren ejercicio; se cuenta desde el **último** ejercicio y solo los intentos (no los pedidos de ayuda, el texto a revisar ni la respuesta sobre los temas vistos). Rojo: C13 `explicar` (con solo el arreglo de «corregir» habría dado `explicar_solucion`), C14 `explicar_solucion`. Verde: ambos `pista`; C01–C12 sin cambios.

**E13 · Caso concreto sin verbo clave.** Cambio: caso entre comillas o tras «:» con una pregunta sobre él → ejercicio. Rojo: C15 `explicar` (y la línea base dio la respuesta «Los niños»). Verde: `pista`; N3 (H) responde con una pregunta guía.

**E12 · Saludos con «No tengo soporte».** Confirmada en parte (ver Fase 0). Cambio: política `social` antes del umbral, sin material y con prompt propio. Rojo: C16 `explicar`, C17 `no_tengo_soporte`. Verde: ambos `social`. N2 (`turnos-e10-e12.json`): «gracias», «hola, ¿cómo estás?» y «muchas gracias, me sirvió» tras una explicación, 15 de 15 sin «No tengo soporte».

**E11 · Embedding duplicado.** Cambio: `buscar()` con memoria por petición dentro de `fluir`. Rojo: 3 llamadas a `embed_query` en dos turnos nuevos. Verde: 2. Latencia real del tramo `pasajes_del_hilo + soporte_para_politica` (`e11-latencia.json`): mediana **2.450 ms → 1.171 ms**. `medir_servicio.py` no sirve para esto: usa Vertex simulado.

**Regresión N2 de la política** (`medir_pedagogia.py`, C01–C17 con juez): conducta nueva **17/17**; el prompt de `main` con los mismos pasajes, 15/17.

### Fase 3 · Revisión de textos

**E1 y E4 · Inventa tildes y anuncia unas para corregir otras.** Cambio: `revision.py` (el modelo propone, el código verifica) y `acentuacion.py` (reglas del manual, pp. 12-16). Verificación: fragmento literal; para tildes, (a) solo cambia la tilde, (b) la corrección cumple la regla para su sílaba tónica, (c) el original no; quitar una tilde no puede mover la tónica; y una guarda con el léxico del manual descarta mover la tónica de una palabra que el manual usa ≥ 2 veces hacia una forma que nunca usa (pero → peró). Los demás tipos solo se muestran con su tema visto. La lista vive en el estado de la sesión (`revision`, junto al quiz, sin pisarlo; `quiz.cargar` y el panel docente la ignoran porque no trae `preguntas`). El §4 del prompt ya no pide inventar la cantidad.
- N1: `comprobar_acentuacion.py` (60 palabras, 48 correcciones, 4 cambios de tónica, 6 diacríticas). `comprobar_revision.py`: las alucinaciones del PDF y de la línea base («tecnologia», «pero», «sufra», «benefician», «experimentacion», «tambien»…) se descartan todas. Rojo de integración: el modelo recibía el párrafo sin revisión verificada.
- N2 (`revision-e1.json`, 4 párrafos × 5 corridas): **0 falsos positivos**, la variante encuentra **3 de 3** tildes en las 5 corridas, p02 2/2 y p03 3/3 en todas. **Vuelta 1:** en la primera medición el juez rechazó p03#1: el tutor dijo «una palabra» en una oración con dos errores verificados y puso la palabra en negrita. La nota ahora dice cuántos errores hay en esa oración y prohíbe resaltar la palabra; la medición completa repetida pasa 20 de 20.
- N3 (G1): «No encontré errores de tildes en tu texto» y pasa a la estructura; ningún error inventado en los 5 turnos.
- Límite conocido: «considera → considerá» pasa (el manual usa «considera» una sola vez). Está documentado en la tabla de la prueba.

**E10 · No señala la tilde omitida.** Cambio: si el alumno responde corto a una pregunta de Pluma, se detectan solo tildes en su respuesta, con la misma verificación, y el modelo recibe «Nota ortográfica verificada». Corre en paralelo con la búsqueda de pasajes. Rojo de integración: sin nota. N2: con falta, señalada 5 de 5; bien escrita, sin nota 5 de 5. N3 (G4): confirma el acierto y luego señala «último» y «capítulo».

### Fase 4 · Respuesta cortada

**E3.** Causa (a), ver Fase 0. Cambio: `maxOutputTokens` 2048 → 8192; si el fin no es `STOP`, el alumno ve «(Se me cortó la respuesta. Escribe «sigue» y la completo.)» y queda registrado en Python y en la ruta de Next (`chat fin del modelo`). N1: trozos que terminan en `*` y `[P` dan lo mismo mostrado y guardado (verde ya en rojo: confirma que (b) no era la causa); `MAX_TOKENS` sin aviso estaba en rojo. N2: G1 repetido 5 veces (`guiones/e3-G1x5.json`), 25 turnos, todos `STOP`, ninguno cortado.

## Fase 5 · Regresión total

- Python sin red: las 45 `comprobar_*.py` pasan (`comprobar_openie_lote.py` en sus 5 lotes).
- Node: `tsc --noEmit` y `lint` sin errores (1 aviso previo en `postcss.config.mjs`); `npm test` 114/114.
- `npm run build` **no se pudo comprobar en local**: falla igual con el código de `main` (`Cannot find module next/dist/compiled/next-server/pages.runtime.prod.js`). Causa: `chat-ia/.next` es un enlace a `AppData\Local\pluma-next-cache` y desde esa ruta Node no encuentra `node_modules`. Lo comprueba la CI (Linux). Para N3 la app corrió desde un worktree fuera de OneDrive, ya borrado.
- Recuperador: sin cambios de método (la memoria solo evita repetir la misma búsqueda); `comprobar_eval.py` y `comprobar_soporte.py` pasan. El umbral 0,67 (H-16) no se tocó.
- Commits por fase, no por error: varios errores tocan las mismas líneas de `socratico.py` y `responder_pluma.py`.

## Observaciones para la siguiente ronda

- En N3 (G1, turno 4), sobre la estructura, Pluma dijo que faltaba un punto al final de la primera oración, que ya lo tiene. La estructura del párrafo no pasa por la revisión verificada.
- Bancos: siguen en `borrador`; revisar la jerga de las opciones (p. ej. «vocativo de encabezamiento»).
- Fuera de alcance, como dice el plan: umbral 0,67 (H-16), validación grande del clasificador (150 respuestas, kappa) y revisión docente de los 22 bancos.

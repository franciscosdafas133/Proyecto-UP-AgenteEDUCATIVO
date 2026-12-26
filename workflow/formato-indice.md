# Índice del manual 2027-0

El índice del manual 2027-0 está en uso en `workflow/arquitectura/material/extraido/`. Su copia de construcción se conserva en `extraido/2027-0/` (la usa `comprobar_indice_2027.py`), y el corpus anterior (194 fragmentos) se guarda en `extraido/2026-1/` para las pruebas de experimentos viejos.

En este documento, `M` es `workflow/arquitectura/material`.

## Cómo se construye

Desde `M`, con Python 3.12 y numpy:

| Paso | Comando | Llama a OpenAI |
|---|---|---|
| 1. Extraer el texto | `python3 construir_indice.py extraer "ruta/al/manual.pdf"` | no |
| 2. Partir | `python3 construir_indice.py partir` | no |
| Ver el costo | `python3 construir_indice.py estimar` | no |
| 3. Calcular los embeddings | `python3 construir_indice.py calcular` | sí, 10 llamadas |
| Ver el costo de medir | `python3 medir_indice.py --estimar` | no |
| 4. Medir | `python3 medir_indice.py` | sí, 1 llamada |
| Recalcular solo el piso | `python3 medir_indice.py --piso` | no |
| Comprobar | `python3 tareas/comprobar_indice_2027.py` | no |

- El paso 1 pide `pypdf` 7.4.2, en un entorno aparte. No es una dependencia del proyecto.
- Los pasos 3 y 4 piden `OPENAI_API_KEY`. Si el paso 3 se corta, se repite el mismo comando y sigue donde quedó.
- **El título forma parte del texto codificado** (`indice_meta.texto_pasaje` codifica `título\ntexto`): cambiar el título de un fragmento obliga a recalcular su embedding y repetir la medición.
- Si cambia el texto o algún título después de publicar el índice, hay que cambiar `VERSION` en `construir_indice.py`.

## Qué hay en la carpeta

| Archivo | Contenido |
|---|---|
| `paginas.jsonl` | Texto de las 156 páginas del PDF |
| `fuente.json` | Nombre, huella y tamaño del PDF, y versión de `pypdf` |
| `corpus-grafo.jsonl` | 152 fragmentos (uno por página con número impreso, 5 a 156). `page` es la página del PDF; `page_impresa`, la del papel |
| `paginas-descartadas.json` | Páginas 1 a 4: portada, créditos, contenido y una vacía. No llevan número impreso |
| `preguntas.jsonl`, `eval/preguntas-v1.jsonl`, `eval/preguntas-v2.jsonl` | 41 preguntas de control y 7 sin respuesta en el manual |
| `embeddings.json`, `embeddings-parcial.jsonl` | Vectores. No van en git |
| `embeddings-meta.json`, `manifiesto-indice.json` | Modelo, huellas, versión y `piso`. Los escriben los pasos 3 y 4 |
| `eval/medicion.json` | Resultado de cada pregunta. Lo escribe el paso 4 |

**Reglas para partir.** **Una página, un fragmento:** cada página con número impreso (5 a 156) es un solo fragmento con todo su texto limpio (`construir_indice.limpiar`), en su orden y con sus saltos de línea. Son 152 fragmentos; la página más larga tiene 539 palabras (3396 caracteres), por debajo del tope de 8000 caracteres al codificar. Un fragmento nunca mezcla páginas ni parte tablas, consignas o ejemplos. El título es un encabezado real de la página (prioriza un encabezado de sección en mayúsculas con numeral romano que introduzca contenido en la página, o el encabezado inicial) sin números de nota al pie pegados, o «Página N» (impresa). Como el título entra en `indice_meta.texto_pasaje`, cualquier cambio de título obliga a recalcular vectores y volver a medir.

**Medición.** Calculada sobre los 152 fragmentos con `text-embedding-3-large` (3072 dimensiones; `embeddings.json` huella `5bfaa004…`). Las 41 preguntas de control hallan su página entre las 5 primeras (33 en primer lugar; máximo 1 fallo permitido). El `piso` (0,369) se calcula como el punto medio entre la pregunta del curso más baja (0,3954) y la de fuera no conocida más alta (0,3423), desde `eval/medicion.json` sin llamar a OpenAI (`medir_indice.py --piso`). De las 15 de fuera, la excepción aceptada el 24/12 para «¿cómo se conjuga to be en inglés?» (`FUERA_CONOCIDAS` en `medir_indice.py`, 0,4464) se sigue midiendo y mostrando, pero no hace fallar; cualquier otra de fuera sobre el piso sí.

## Páginas: 2026 → 2027

La página impresa es la del PDF menos 4, en los dos manuales. **Hoy el alumno ve la página del PDF**, no la impresa.

| Tema | PDF 2026 | PDF 2027 | Impresa 2027 |
|---|---|---|---|
| Párrafo y oración | 5–11 | 5–11 | 1–7 |
| Acentuación | 12–19 | 12–19 | 8–15 |
| Sustantivo | 20–24 | 20–24 | 16–20 |
| Adjetivo | 25–32 | 25–32 | 21–28 |
| Artículo | 33–36 | 33–36 | 29–32 |
| Adverbio | 37–42 | 37–42 | 33–38 |
| Pronombres | 43–50 | 43–50 | 39–46 |
| Verbo | 51–63 | 51–63 | 47–59 |
| Verboides | 64–69 | 64–69 | 60–65 |
| Nexos | 70–79 | 70–79 | 66–75 |
| La coma | 80–84 | 80–84 | 76–80 |
| Punto y coma y dos puntos | 85–89 | 85–89 | 81–85 |
| Oración, proposición y locución | 90–97 | 90–97 | 86–93 |
| Sujeto | 98–103 | 98–103 | 94–99 |
| Objeto directo e indirecto | 104–109 | 104–109 | 100–105 |
| Complemento circunstancial | 110–114 | 110–114 | 106–110 |
| Predicativos | 115–119 | 115–119 | 111–115 |
| Voz pasiva | 120–126 | 120–126 | 116–122 |
| Ortografía de letras | 127–130 | 127–130 | 123–126 |
| Correo formal | 131–133 | 131–133 | 127–129 |
| Lecturas | 134–156 | 134–144, textos nuevos | 130–140 |
| Repaso | 157–168 | 145–156 (la vieja menos 12) | 141–152 |

Hasta la 133, cada página conserva su número. Solo unas líneas pasaron a la página vecina:

| Qué | PDF 2026 | PDF 2027 |
|---|---|---|
| Ejercicio 3, casi todo el párrafo b | 9 | 8 |
| Ejercicio 5, consigna e inicio del texto de Aristóteles | 10 | 9 |
| Oración 13, «¿Me podría decir qué tan buenas…» | 50 | 49 |
| Oración 25, «Solo él sabía de teoría de juegos…» | 74 | 73 |
| Título «sino / si no» | 77 | 76 |
| Oración 19, «Decidió, sobre la base…» | 78 | 77 |
| Oración 7, «Asegura que este es el único veneno…» | 79 | 78 |

## Lo que cambia de contenido

- **Párrafo analizante (PDF 7 y 8).** Ya no hay «cierre». El manual todavía dice «tres partes», pero lista dos: idea principal e ideas secundarias. Conviene preguntarle a la coordinadora. También desaparece la fila «Cierre» de las plantillas de redacción (PDF 10, 19, 24, 32, 36, 41, 48, 69, 75, 84 y 109).
- **Nexos (PDF 72 y 79).** Sale el par «por consecuencia» / «en consecuencia» de la lista de la 72, y la oración 15 de la 79, que lo practicaba.
- **Ejercicios.** Cambian unas palabras en las páginas PDF 100 y 113.
- **Lecturas (PDF 134–144).** Salen las 19 anteriores y entran cinco: números romanos (134–136), latinismos (137–138), narración cronológica (139–140), regiones del Perú (141–142), y prefijos griegos y latinos (143–144).
- **Repaso (PDF 145–156).** Es el mismo, con otra numeración.

## Lista para la ficha «manual-2027»

### Decisión previa: qué página ve el alumno

`page` sigue siendo la del PDF porque el tutor la usa para ubicar el tema y para no repetir páginas. El corpus nuevo trae además `page_impresa`. La ficha «manual-2027» decide si el alumno ve la impresa y dónde se convierte. Si se convierte, tiene que ser en todos estos lugares y una sola vez:

- El título de los fragmentos sin encabezado ya dice «Página N» con la **impresa**, y el modelo lo lee junto a `page`. Si se sigue citando la del PDF, hay que cambiar ese título.
- Tutor: `M/responder_pluma.py:810, 1293, 1309, 1350`; `M/pedagogia.py:378, 383`; `M/flujo.py:344, 478, 809`; `M/agente.py:356, 400, 785, 1057, 1073, 1127`; `M/revision_manual.py:156, 199, 223`; `M/temas_manual.py:118`.
- Pantallas: `chat-ia/components/Practica.tsx:215, 388`; `chat-ia/components/FotoManuscrita.tsx:134`; `chat-ia/lib/temas.ts:95`; `chat-ia/lib/datos-prueba.ts:249, 287`.
- `chat-ia/lib/panel.ts:255` lee la página del texto de la respuesta y busca el tema en `curso.json`: si el texto lleva la impresa, tiene que volver a la del PDF.
- Páginas escritas a mano en textos: `(p. 7)` pasa a `(p. 3)` en `M/revision_manual.py:47, 71, 72, 73, 135, 176, 227`, `M/responder_pluma.py:90` y `M/ejercicios.py:361`; y «página 135/137/138/140/141/144» pasan a 131/133/134/136/137/140 en `M/practicas/nivelacion-lenguaje/lecturas.json:46, 49, 62, 92, 105, 148, 151, 164, 195, 198, 211, 256, 269, 305, 308, 321, 370`.
- `M/preguntas_nuevas.py:281, 292` y las explicaciones del banco dicen «manual, p. N» con la del PDF.

### Cambios obligatorios

| Archivo | Hoy | Le toca |
|---|---|---|
| `M/extraido/`: `paginas.jsonl`, `corpus-grafo.jsonl`, `paginas-descartadas.json`, `embeddings-meta.json`, `manifiesto-indice.json`, `preguntas.jsonl`, `eval/preguntas-v1.jsonl`, `eval/preguntas-v2.jsonl` | manual 2026 | copia de los de `2027-0/`; esa carpeta se conserva, porque la usa su comprobación |
| `M/extraido/pasajes.jsonl` | igual a `corpus-grafo.jsonl` | copia del `corpus-grafo.jsonl` nuevo |
| `M/extraido/temas-manual.json` | manual 2026 | se vuelve a generar con `python3 temas_manual.py`, después de cambiar `curso.json` |
| `chat-ia/lib/curso.json:4` | `material-nivelacion-2026-1` | `material-nivelacion-2027-0` |
| `chat-ia/lib/curso.json:267` (lecturas, hasta) | 156 | 144 |
| `chat-ia/lib/curso.json:277-278` (repaso) | 157–167 | 145–156 |
| `M/temas_manual.py:31` (`_EXTRA`) | 134–156 | 134–144 |
| `M/config.py:38` (`INDICE_VERSION`) | `2026-12-18-openai` | `2027-0-openai` |
| `Dockerfile:56` (comentario) | `2026-12-18-openai` | `2027-0-openai` |
| `M/simulador_carga.py:27` | `material-nivelacion-2026-1:p12:0009` | `material-nivelacion-2027-0:p12:0008` |
| `M/agente.py:44` (`MAX_TEXTO_PAGINA`) | `2500` | subir al menos a `3600` (la página más larga tiene 3396 caracteres; 10 páginas pasan de 2500) |
| `M/agente.py:400` (`manual_del_ejercicio`) y `M/flujo.py:469` (`MAX_TEXTO_MANUAL`) | `1200` | subir al menos a `3600` (105 páginas pasan de 1200 caracteres, incluidas las PDF 8 y 72) |
| `M/extraer_paginas.py:10`, `M/segmentar_pasajes.py:15` | PDF y nombre de 2026 | quedan para rehacer el índice viejo; el nuevo usa `construir_indice.py` |
| `M/practicas/nivelacion-lenguaje/lecturas.json` | páginas 134, 145, 155 y 156, también en las pistas (líneas 51, 93, 106, 149, 238, 251 y 349) | se escribe de nuevo: esas lecturas ya no están |
| `M/practicas/nivelacion-lenguaje/repaso.json:87, 134, 316` | 160 | 148 |
| `M/practicas/nivelacion-lenguaje/repaso.json:202, 247` | 165; el pasaje de las líneas 203 y 248 incluye el pie «161» | 153 y «149» |
| `M/practicas/nivelacion-lenguaje/estructura.json:288-358` | «tres partes» y «cierre» | se escribe de nuevo con la página PDF 7 nueva |
| `M/revision_manual.py:32-34, 73, 173-180` | pide un cierre | sin cierre, según lo que diga la coordinadora |
| `M/responder_pluma.py:90` y `128`, `M/agente.py:109` | nombran el cierre | igual |
| `M/extraido/eval/variantes-coloquial.json` | P04, E14, V06 y E17 con el texto viejo | tres se escriben de nuevo; E17 sale |
| Banco del quiz (fuera de git) | páginas 157–168 y preguntas sobre el cierre o las lecturas viejas | páginas menos 12; se revisan las preguntas |

Las demás prácticas citan páginas hasta la 133: su número no cambia, y su texto sigue en la misma página.

### Comprobaciones que fallan al cambiar el índice

Se probó en una copia, con vectores simulados. Las de `chat-ia` siguen pasando.

| Archivo | Hoy | Le toca |
|---|---|---|
| `M/tareas/comprobar_extraccion.py:2, 13, 16, 17` | 168 páginas, `range(1, 169)`, 150 con texto | 156, `range(1, 157)`, 155 |
| `M/tareas/comprobar_indice_meta.py:5, 96` | 194 | 152 |
| `M/tareas/comprobar_pasajes.py:16`, `comprobar_corpus_grafo.py:21` | `material-nivelacion-2026-1#p` | `material-nivelacion-2027-0#p` |
| `M/tareas/comprobar_eval.py:23` | 30 preguntas o más | 29 |
| `M/tareas/comprobar_produccion.py:22` | `material-nivelacion-2026-1:p5:0001` | `material-nivelacion-2027-0:p5:0001` |
| `M/tareas/comprobar_revision_manual.py:30, 320` | esperan el cierre | según la decisión sobre el cierre |

Hay otros diez lugares que miran experimentos viejos, hechos con los 194 fragmentos: `comprobar_openie_corpus.py`, `comprobar_openie_completo.py`, `comprobar_openie_lote.py`, `comprobar_ppr.py`, `comprobar_recuperacion.py`, `comprobar_pasajes_cinco.py`, `comprobar_bloque_titulo.py` y `comprobar_mensaje_lectura.py`, más `M/unir_openie.py:10` y los lotes 161–194 de `.github/workflows/ci.yml:97`. El chat no usa esos datos. No se cambian sus números: se guarda el corpus viejo en `M/extraido/2026-1/` y esas pruebas leen de ahí.

Las demás páginas que aparecen en `M/tareas/`, `M/medir_*.py` y las pruebas de `chat-ia` son ejemplos o están antes de la 134: no cambian.

### Orden para ponerlo en uso

1. Tener la medición con «CUMPLE» y las demás fichas en marcha ya publicadas.
2. Hacer los cambios de arriba en una rama y correr todas las comprobaciones.
3. Subir `embeddings.json` a una carpeta nueva del almacén, `indice/2027-0-openai/`. La anterior no se borra.
4. Cambiar el enlace del índice en GitHub y en Render. Desde ahí, una rama con el manifiesto viejo no puede descargar su índice: la huella no coincide y la construcción se detiene.
5. Publicar la rama y preguntar por el párrafo, la tilde diacrítica y el repaso. Las páginas PDF son 7, 14 y 145; las impresas, 3, 10 y 141.

Al publicar, los ejercicios a medio resolver pierden las páginas que tenían guardadas y vuelven a buscarlas. En el panel, las respuestas viejas que citan de la 145 a la 156 pasan a contarse como repaso. Las prácticas a medias de lecturas, estructura y repaso conservan el banco viejo guardado en la base hasta que el estudiante las cierre; las nuevas ya usan el banco actualizado.

### Cómo volver atrás

1. Poner otra vez el enlace de la carpeta anterior en Render y en GitHub.
2. Revertir el cambio y publicar. El código, el manifiesto y el enlace vuelven juntos: ninguno funciona con el índice del otro.

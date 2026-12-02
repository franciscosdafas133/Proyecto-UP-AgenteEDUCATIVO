# Fase 2 — Auditoría 1 (Claude Opus 5.5)
2026-12-02 · Commit auditado: aa4fa1f9cd921205fda2dbec54076adf3f660d75 · Rama: fase-2

## Dictamen: RECHAZADA
La decisión de fondo (D1 → DPR en el chat) se sostiene y el camino del chat funciona: entrega siempre 5 pasajes y coincide con el arnés en las 30 preguntas. Pero hay dos BLOQUEANTES:
1. La línea base congelada mezcla dos grafos y registra el hash de un índice que no es el que mide. Por eso 4 de las 7 variantes no se reproducen, y la cifra `ppr_paper 8/9` de D1 no corresponde al grafo de la línea base: con ese grafo da 9/9.
2. El criterio de 2.6 se declara CUMPLE, pero los 10 casos prueban un clasificador por regex (`decidir_conducta`) que el chat nunca llama. No muestran qué hace Pluma.

Hay además cuatro MAYORES: la reconstrucción del índice "de cero", el conjunto de evaluación, la atribución de fuente y la métrica F1.

## Batería reproducida
| Comando | Resultado |
|---|---|
| `cd chat-ia && npm ci`, `npx tsc --noEmit`, `npm run lint`, `npm test`, `npm run build` (local) | NO VERIFICABLE AQUÍ. En este modo no interactivo se denegó la ejecución de `npm ci` y de comandos encadenados. `chat-ia/node_modules` está vacío (0 entradas), así que `tsc` y `build` no pueden correr. `lint` y `test` no existen en `package.json`: llegan con la Fase 1, que no está en esta rama. |
| CI del PR #7 (`gh run view 46853084339`) sobre `58258ed` = merge de `aa4fa1f` en `main` `ab7ed2b` | **OK**: `npm ci` ("added 167 packages"), `npx tsc --noEmit` y `npm run build` terminan en `success`. El diff de la fase no toca `chat-ia/`. |
| `gh pr view 7` | `MERGEABLE` / `CLEAN`, base `main`. |
| `python -I tareas/comprobar_eval.py` | `preguntas 30 con dos pasajes 9` · `comprobar_eval ok` |
| `python -I tareas/comprobar_pedagogia.py` | `conducta 10` (ver A2.1.2: prueba una función que el chat no usa) |
| `python -I tareas/comprobar_aciertos_lectura.py` | `marcas 25` |
| `python -I tareas/comprobar_informe_recuperacion.py` | OK |
| `python -I tareas/comprobar_grafo_completo.py` | `nodos=1269 aristas=2109` (ahora apunta a `grafo-umbral-095.json`, ver A2.1.8) |
| `python -I tareas/comprobar_sinonimia.py` | `13778 aristas con umbral 0.8` (artefacto heredado) |
| `python -I tareas/comprobar_indice.py` | `hash estable 509850 bytes` |
| Reconstrucción 0,95 en un directorio temporal frente a lo versionado | `b01b5be3…` = `sha256(grafo-umbral-095.json)`. **Coincide.** |
| `evaluar.py --comprobar --sin-red` en memoria (sin escribir `corridas/`), las 7 variantes contra `linea-base.json` | `actual` y `dpr`: **reproducidas**. `filtro_ejemplos`: reproducida. `filtro_ids`, `ppr_paper`, `sin_prefijo` y `recorte`: **`E01: el top 10 no coincide con la línea base`** (ver A2.1.1). |
| Las mismas 7 con `grafo-umbral-095.json` en lugar de `grafo-completo.json` (copia temporal) | Ahora se reproducen `dpr`, `filtro_ids`, `ppr_paper`, `sin_prefijo` y `recorte`, y fallan `actual` y `filtro_ejemplos`. |
| `responder_pluma.recuperar` (DPR, vectores de la caché, sin red) frente a `ranking_dpr` + `recortar_paginas(llenar=True)` | **0 diferencias en 30 preguntas.** 30/30 con 5 pasajes. Cobertura del conjunto difícil tras el cupo: 8/9. |
| `responder_pluma.redactar` con el modelo y la RAE simulados, y un mensaje `role: "system"` en el historial | Roles `user, model, user`. El `system` se descarta. Cierra con `Fuente: material del curso (p. 5).` |
| Archivos de la rama: `.pyc`, secretos (`ya29.`, `AIza…`, `PRIVATE KEY`, `sb_secret_`), `@ts-ignore`, `.skip`/`.only`, tamaños | Ninguno. El archivo más grande es `cache-vectores.json` (1,55 MB). Fuera de `workflow/` solo cambia un comentario del `Dockerfile`. |
| `docker build` | NO VERIFICABLE AQUÍ: no hay Docker (H-06b). |

## Criterios de cierre
| Tarea | Criterio (literal) | Dictamen | Evidencia del auditor |
|---|---|---|---|
| 2.1 | "`python evaluar.py --variante actual` reproduce la línea base de forma determinista, salvo el juez." | CUMPLE PARCIAL | `actual` y `dpr` se reproducen. Pero la línea base "con el hash del índice" registra `grafo: b01b5be…` (el grafo 0,95), mientras `evaluar.py` carga `grafo-completo.json` (`b4d6bea…`). Además, 4 de las 7 variantes congeladas se midieron con otro grafo (A2.1.1). El conjunto no cumple "5 ejercicios reales que necesiten dos pasajes" (A2.1.5). |
| 2.2 | "la variante ganadora queda registrada en `decisiones.md`. Este resultado alimenta **D1**." | CUMPLE PARCIAL | La tabla del filtro (20/2, 21/14, 19/4) no depende del grafo y es coherente. La tabla de cobertura de D1 mezcla grafos: `filtro_ejemplos` medido con el grafo 0,8 y `ppr_paper` con el 0,95 (A2.1.1). La opción (c) no cambia, porque DPR ya está en el techo de 9/9. |
| 2.3 | "el tutor siempre recibe 5 pasajes, o menos solo si no hay más." | CUMPLE | `cupo()` en `responder_pluma.py:272`. 30/30 preguntas reciben 5 pasajes por el camino real. `passage_id` se conserva. |
| 2.4 | "`evaluar.py` muestra la variante elegida frente a la línea base. No empeora las preguntas directas y mejora o empata las multi-salto." | CUMPLE | DPR frente a `actual`: difícil 9/9 = 9/9, directas 16/16 = 16/16, hit@1 0,889/1,0 igual. `config.CAMINO="dpr"` por defecto. Para la ablación del prefijo, ver A2.1.7. |
| 2.5 | "el índice se reconstruye de cero con un comando y da el mismo hash. La variante promovida mejora la cobertura del conjunto difícil." | NO CUMPLE | Solo se reconstruye el grafo, desde OpenIE y embeddings en caché. `python run_indexacion.py` sin argumentos usa 0,8, no 0,95. El grafo de la línea base no se puede reconstruir: 15869 aristas frente a 15441. Los títulos siguen genéricos en 192 de 194 pasajes. La cobertura no mejora (el propio informe la marca PARCIAL y la tarea, HECHA). Ver A2.1.4. |
| 2.6 | "los casos muestran cuándo Pluma explica, cuándo guía y qué hace sin soporte. La calificación del quiz sigue siendo por código." | NO CUMPLE | `quiz.py` no cambia: esa parte cumple. Pero los casos evalúan `pedagogia.decidir_conducta`, que no se llama en ningún lugar del chat (A2.1.2). No hay comparación entre el prompt viejo y el nuevo ni una rúbrica de pista, claridad y tono. |

## Hallazgos originales
| ID | Tarea | ¿Corregido en la causa? | Comentario |
|---|---|---|---|
| R1 | 2.2–2.4 | Sí, por D1 (c) | El chat ya no usa el PPR propio; el grafo queda solo como experimento (`PLUMA_CAMINO=grafo`). La evidencia comparativa está contaminada (A2.1.1), pero la conclusión se mantiene. |
| R2 | 2.1 | Parcial | Hay arnés, conjunto y línea base, pero el conjunto difícil no discrimina (A2.1.5), la línea base mezcla índices (A2.1.1) y el F1 da falsos negativos (A2.1.6). El `8/8` fijo sí se corrigió. |
| R3 | 2.5 | Sí, en su alcance | Umbral 0,95 por la regla D3, con distribución de cosenos y barrido. Faltan las etiquetas humanas (H-15). El grafo no está en el chat. |
| R4 | 2.5 | **No** | `title_of` cambió, pero el corpus no se regeneró: 192 de 194 pasajes siguen con "Nivelación en lenguaje · página N", y ese título llega al modelo en `<<<PASAJE …>>>`. No se midió una variante con títulos nuevos. |
| M16 | 2.5 | Sí, en el experimento | `entidades.clave` (NFC, casefold y bordes). Solo afecta al grafo 0,95. |
| M17 | 2.5 | Parcial | Ahora usa `\w` Unicode y conserva los pronombres. La "revisión a mano" de las entidades largas es automática y tiene errores (A2.1.10). |
| M18 | 2.5 | Parcial | Se midió el anclaje (54/804) y se registró en AD-2. El ejemplo few-shot no viene del paper (A2.1.14). |
| M19 | 2.5 | Sí, en el experimento | `weight` = conteo, con `passage_ids`. |
| M20 | 2.5 | Parcial | Se registran las 15 páginas con su motivo. No se revisaron las páginas de ejercicios ni el 69 % de cortes a mitad de frase (A2.1.9). |
| M21 | 2.5 | Parcial | Hay `run_indexacion.py` y `config.py`, pero `config` no lo usan `calcular_embeddings.py`, `probar_flash.py`, `responder_pluma.py` ni `run_indexacion.py`, y no hay manifiesto con el hash de entrada (A2.1.4). |
| M22 | 2.5 | Sí | `vectores_pregunta.py` ya no duplica nada. |
| M23 | 2.4 | Sí, con reparo | AD-1 aprobada. La ablación se hizo sobre la variante con grafo y no sobre DPR. Mi medición confirma la decisión (A2.1.7). |
| G2 | 2.6 | **No** | Hay REQ-10 a REQ-17, pero sus CHECK prueban una función desconectada del chat (A2.1.2). |
| M4 | 2.6 | Sí, en el alcance de la fase | Roles reales de la API, pasajes delimitados y `system` descartado. El historial sigue viniendo del cliente: eso es la tarea 1.1. |
| Atribución fija | 2.6 | Parcial | La frase fija desaparece, pero la fuente lista las páginas *recuperadas*, no las usadas (A2.1.3). |

## Hallazgos de esta auditoría

### [BLOQUEANTE] A2.1.1 — La línea base mezcla dos grafos y registra un hash falso
- **Dónde:**
  - `extraido/eval/linea-base.json` (`indice.grafo`);
  - `evaluar.py:177-196` (`congelar` sobrescribe `base["indice"]` en cada variante);
  - `decisiones.md:17-27` (tabla de D1);
  - `F2-informe.md:39` y `:67`.
- **Qué pasa:**
  - `linea-base.json` dice `grafo: b01b5be…`, que es `sha256(grafo-umbral-095.json)`, pero `evaluar.py` carga `grafo-completo.json` (`b4d6bea…`).
  - `actual` y `filtro_ejemplos` se congelaron con `grafo-completo.json`; `filtro_ids`, `ppr_paper`, `sin_prefijo` y `recorte`, con el grafo 0,95. Al congelar las segundas, el hash del encabezado se pisó.
  - Con el grafo de la línea base, `ppr_paper` da **9/9**, no el 8/9 de D1 y del informe, y `filtro_ejemplos` da 9/9; con el 0,95, 8/9.
  - Es falso que "`grafo-completo.json` sigue siendo el grafo con el que se midió la línea base" para 4 de las 7 variantes.
  - Esto rompe el principio 2 del plan: comparar contra una línea base congelada y trazable a su índice.
- **Cómo reproducir:** desde `workflow/arquitectura/material`:
  ```text
  python -c "import hashlib;print(hashlib.sha256(open('extraido/grafo-completo.json','rb').read()).hexdigest())"   # b4d6bea…
  python -c "import json;print(json.load(open('extraido/eval/linea-base.json',encoding='utf-8'))['indice'])"      # grafo b01b5be…
  python evaluar.py --variante ppr_paper --comprobar --sin-red   # → "ppr_paper E01: el top 10 no coincide con la línea base" (y reescribe corridas/ppr_paper.json)
  ```
- **Afecta a:** los criterios de 2.1 y 2.2, la evidencia de D1, R2 y la honestidad del informe.
- **Para cerrarlo:**
  - que `congelar` guarde el hash del índice **por variante** y que `evaluar.py` acepte `--grafo <ruta>`;
  - volver a congelar las 7 variantes con el mismo grafo, o con el grafo declarado en cada una;
  - corregir las tablas de D1 y del informe;
  - que `evaluar.py --variante X --comprobar --sin-red` pase para las 7, y pegar la salida.

### [BLOQUEANTE] A2.1.2 — Los casos de 2.6 prueban una función que el chat no usa
- **Dónde:** `pedagogia.py:43` (`decidir_conducta`), `tareas/comprobar_pedagogia.py:19`, `extraido/eval/conversaciones-v1.jsonl` y los CHECK-10 a CHECK-16 de `workflow/aprendizaje/requisitos.md`.
- **Qué pasa:**
  - `decidir_conducta` solo aparece en `pedagogia.py` y en su prueba. `responder_pluma.py` importa `cerrar_nuevo` y `contenidos_api`, pero no esa función. La conducta real la decide el modelo con el prompt `PLUMA`.
  - En los casos `fuera`, `hay_soporte=false` lo escribe el propio caso, y el chat no calcula esa señal: DPR devuelve siempre 5 pasajes. La prueba es circular.
  - No se hizo "Medir el prompt aparte. Con los mismos pasajes, comparar el prompt actual con el nuevo": `prompt_viejo` solo se usa en un `assert "Estudiante:" in viejo`.
  - No hay "rúbrica de fidelidad, utilidad de la pista, claridad y tono": `rubrica-respuesta.md` solo trata la fidelidad de la lectura.
  - El informe marca el criterio CUMPLE.
- **Cómo reproducir:** `grep -rn "decidir_conducta" workflow/arquitectura/material --include=*.py` solo encuentra `pedagogia.py` y `tareas/comprobar_pedagogia.py`.
- **Afecta a:** el criterio de 2.6, G2, D4 y la honestidad del informe.
- **Para cerrarlo:**
  - ejecutar los 10 casos (y los `varios_turnos` y `fuera` de `preguntas-v1`) contra `responder_pluma.redactar` real, con el prompt viejo y el nuevo y los mismos pasajes;
  - guardar las respuestas en `extraido/eval/` y calificarlas con una rúbrica escrita (fidelidad, utilidad de la pista, claridad y tono), sea un juez LLM con la rúbrica fija o una revisión humana;
  - reescribir los CHECK sobre ese resultado;
  - si la conducta se quiere forzar por código, conectar `decidir_conducta` al flujo y calcular `hay_soporte` con un criterio real, por ejemplo un umbral de similitud.

### [MAYOR] A2.1.3 — La fuente cita las páginas recuperadas, no las usadas
- **Dónde:** `pedagogia.py:128-145` y `responder_pluma.py:500`.
- **Qué pasa:**
  - Como DPR siempre entrega 5 pasajes, toda respuesta cierra con las 5 páginas, salvo que el texto contenga exactamente "no tengo/no hay soporte" o "no está/figura/aparece en el material".
  - Con "El material del curso no trata ese tema", "No encuentro eso en los pasajes del curso", "Ese tema no lo cubre el material" y "No tengo información sobre la fotosíntesis en el material", el cierre es `Fuente: material del curso (p. 1, p. 2, p. 3, p. 4, p. 5).`
  - `uso_rae` significa "se consultó la RAE", no "se usó", y para saberlo se llama a la API una segunda vez.
- **Cómo reproducir:** `python -c "import sys;sys.path.insert(0,'.');from pedagogia import cerrar_nuevo;print(cerrar_nuevo('Ese tema no lo cubre el material.',[{'page':i} for i in range(1,6)],False))"`
- **Afecta a:** REQ-17, D4.5 y "Atribución" de 2.6.
- **Para cerrarlo:**
  - que el modelo cite los pasajes que usa (por ejemplo, `[P2]`, que ya están numerados en `<<<PASAJE i>>>`) y que el cierre liste solo esos;
  - o, como mínimo, una señal explícita de "sin soporte" en la salida del modelo, en lugar de un regex sobre su prosa;
  - pruebas con las cuatro frases de arriba.

### [MAYOR] A2.1.4 — 2.5 no reconstruye "de cero" y queda marcada HECHA con el criterio parcial
- **Dónde:** `run_indexacion.py:29` y `:147`, `config.py`, `segmentar_pasajes.py:42-51`, `calcular_embeddings.py:23` y `:38`, y `F2-informe.md:16` y `:28`.
- **Qué pasa:**
  - `run_indexacion.py` solo rearma el grafo desde `openie-corpus.json` y `embeddings.json` ya guardados. No segmenta, no extrae y no embebe.
  - Sin argumentos usa 0,8, no el 0,95 decidido, y no lee `config.UMBRAL_SINONIMIA`.
  - El grafo de la línea base (`grafo-completo.json`: 1278 nodos y 15869 aristas) no se puede reconstruir: a 0,8, `run_indexacion` da 1269 nodos y 15441 aristas.
  - No hay "un manifiesto con el hash de entrada en cada artefacto".
  - `config.py` existe, pero el proyecto, el modelo y las dimensiones siguen fijos en `calcular_embeddings.py`, `probar_flash.py`, `responder_pluma.py:29` y `run_indexacion.py:132`.
  - `segmentar_pasajes.title_of` cambió, pero el corpus no se regeneró: 192 de 194 títulos siguen genéricos, y `calcular_embeddings.py` ahora normaliza, pero `embeddings.json` es el de antes. El código y los artefactos divergen.
  - "La variante promovida mejora la cobertura" no se cumple, y el informe lo admite (CUMPLE PARCIAL), pero la tarea figura HECHA en el informe y en `estado-fases.md`.
- **Cómo reproducir:**
  - `python run_indexacion.py` → `umbral 0.8`;
  - el conteo de títulos: `python -c "import json;print(sum(json.loads(l)['title'].startswith('Nivelación en lenguaje') for l in open('extraido/corpus-grafo.jsonl',encoding='utf-8')))"` → 192.
- **Afecta a:** el criterio de 2.5, R4, M20 y M21.
- **Para cerrarlo:**
  - un comando (`run_indexacion.py --desde-cero`) que encadene la segmentación, el OpenIE y los embeddings (con caché por hash), el grafo y el manifiesto, leyendo todo de `config.py`;
  - documentar qué pasos necesitan red;
  - regenerar o medir la variante de títulos con 2.1 y decidir con datos;
  - marcar 2.5 como PARCIAL mientras la mejora de cobertura no sea medible (ver A2.1.5).

### [MAYOR] A2.1.5 — El conjunto de evaluación no tiene "5 ejercicios reales que necesiten dos pasajes" y no discrimina
- **Dónde:** `extraido/eval/preguntas-v1.jsonl` y `evaluar.py:137`.
- **Qué pasa:**
  - De las 9 difíciles, 7 son dos preguntas de concepto pegadas ("¿Qué es X y por qué Y?"). Solo E25 (y en parte E16) es un ejercicio.
  - DPR las resuelve 9/9, así que la regla D1 ("mejora en 2 o más") no se puede cumplir con ningún recuperador: el techo ya está alcanzado. El ejecutor lo admite como riesgo, pero esto invalida el uso del conjunto como juez de D1 y de 2.5.
  - Para las preguntas de varios turnos, `evaluar.py` recupera con `consulta` (un solo texto), mientras el chat usa `pasajes_del_hilo` (ancla + último turno). La métrica "qué pasajes llegan realmente al tutor" no mide el camino real en esos casos.
- **Cómo reproducir:** listar los `consulta` con `conjunto == "dificil"`. `evaluar.py --variante dpr --sin-red` da difícil 9/9.
- **Afecta a:** 2.1, R2, D1 y el criterio de 2.5.
- **Para cerrarlo:**
  - agregar al menos 5 ejercicios reales del material (de las páginas de ejercicios) cuya solución requiera dos pasajes y que DPR no resuelva trivialmente, en un `preguntas-v2.jsonl` (v1 queda congelada);
  - en los casos de varios turnos, evaluar con `pasajes_del_hilo`;
  - volver a ejecutar la regla D1 sobre v2 y registrar el resultado.

### [MAYOR] A2.1.6 — El F1 marca como fallo respuestas que contienen la cita literal, y el juez nunca corrió
- **Dónde:** `marcar_aciertos.py:46-48`, `metricas_eval.py:16-32` y `extraido/lectura/aciertos.json`.
- **Qué pasa:**
  - L04 y L08 contienen la cita **literal** y antes eran acierto. Ahora quedan `acierto: false`, con F1 0,19 y 0,44, porque la precisión penaliza cualquier respuesta más larga que la cita.
  - `juez` es `null` en las 25 filas: la rúbrica existe, pero nunca se ejecutó. El plan pedía "F1 normalizado **más** un LLM como juez".
- **Cómo reproducir:** con `f1_normalizado(P['L04']['cita'], R['L04']['respuesta'])`, la cita está contenida y el F1 da 0,19.
- **Afecta a:** R2 y la tarea 2.1 ("Corregir… la métrica de subcadena").
- **Para cerrarlo:**
  - usar la cobertura de la cita (recall de tokens) o `max(F1, contención)` como métrica determinista;
  - ejecutar el juez con `PLUMA_JUEZ=1` una vez, versionar su salida y reportar el acuerdo entre F1 y juez.

### [MENOR] A2.1.7 — La ablación del prefijo se hizo sobre la variante con grafo, no sobre DPR
`sin_prefijo` usa `filtro=actual`. Medí DPR sin prefijo con la caché:
- difícil: recall@5 1,0 = 1,0; hit@1 1,0 frente a 0,889;
- directas: recall@2 0,938 frente a 1,0; hit@1 0,812 frente a 1,0.

La decisión de conservar el prefijo se sostiene. Falta registrar la medición sobre el camino real (DPR).

### [MENOR] A2.1.8 — Pruebas que no anclan el artefacto versionado
- `comprobar_indice.py` compara dos corridas del mismo proceso, pero no contra `grafo-umbral-095.json`. Yo comprobé que coinciden.
- `comprobar_grafo_completo.py` se redirigió al grafo 0,95, así que ya nada valida `grafo-completo.json`, que es el que carga `evaluar.py`.
- Para cerrarlo: agregar `assert reconstruir(tmp, 0.95) == sha256(grafo-umbral-095.json)` y una comprobación del grafo de la línea base.

### [MENOR] A2.1.9 — Páginas de ejercicios descartadas sin revisión de contenido
- Las páginas 30, 59, 66, 84, 103, 114, 154 y 168 (49 a 65 palabras) son ejercicios reales del curso y salen como `trozos_cortos`.
- La página 4, `vacia`, no se comprobó como imagen, y `paginas-descartadas.json` afirma "No son lecciones en imagen" sin evidencia.
- El 69 % de pasajes cortados a mitad de frase (M20) no se trató.

### [MENOR] A2.1.10 — La revisión de entidades largas es automática y se equivoca
`entidades-revision.json` pone el mismo motivo en todas ("Es un título o una definición del material"). Lo aplica incluso a "al menos dos causas por las que la vida en el bosque es más tranquila que en la ciudad". El plan pedía una revisión a mano.

### [MENOR] A2.1.11 — `redactar` consulta la RAE dos veces y mezcla el aviso del quiz en el bloque RAE
En `responder_pluma.py:494-500`, el aviso del quiz se concatena dentro de `<<<RAE>>>`, y `consulta_rae` se llama otra vez solo para calcular `uso_rae`.

### [MENOR] A2.1.12 — `requisitos.md` borró los requisitos del usuario
Se eliminó "Lo que ya se sabe (fuente: usuario, 2026-11-07)": método socrático, no dar la respuesta fácil, apoyarse solo en lo recuperado. No hay registro de por qué. La regla 2 de `AGENTS.md` exige conservar el origen.

### [MENOR] A2.1.13 — `probar_agente.py` sigue esperando la frase fija
`probar_agente.py:83` y `:92` buscan "Basado en el material del curso.", así que la señal `cierre_sin_paginas` quedó obsoleta.

### [MENOR] A2.1.14 — El ejemplo few-shot de OpenIE es inventado
`openie_lote.py:49-50` agrega un ejemplo propio, pero AD-2 dice "con la misma estructura y los mismos ejemplos" del código oficial. Hay que traducir el ejemplo oficial o registrar la diferencia en AD-2.

### [MENOR] A2.1.15 — Pendientes H-14 y H-15 poco especificados y redefinidos
- **H-15:** pasó de "20 pares etiquetados por el LLM juez" a "la etiqueta la pone una persona". Así, 0 de 100 pares tienen etiqueta, frente al "etiquetar a mano 100 pares" del plan. Como D3 se decide por cobertura, no bloquea.
- **H-14:** no dice qué 10 preguntas revisar, qué revisar en cada una (consulta, soporte, anclas, conducta) ni qué evidencia dejar.

## Revisión del informe del ejecutor
- **"2.6 … CUMPLE":** es falso en lo sustancial. Los casos no muestran a Pluma (A2.1.2).
- **"`ppr_paper` difícil 8/9" (línea 39 y D1):** con el grafo de la línea base da 9/9. La cifra sale del grafo 0,95 y no se declara (A2.1.1).
- **"`grafo-completo.json` sigue siendo el grafo con el que se midió la línea base" (línea 67):** es falso para 4 de las 7 variantes, y `linea-base.json` registra el hash del otro grafo.
- **2.5 "HECHA" con el criterio en "CUMPLE PARCIAL":** el estado no corresponde al criterio. También en `estado-fases.md`.
- **"Cómo verificar":** solo lista `--comprobar` para `actual` y `dpr`, las dos únicas que pasan junto con `filtro_ejemplos`. Además, `evaluar.py --comprobar` reescribe `corridas/<variante>.json` con latencias nuevas: la verificación ensucia el árbol.
- **"Páginas sin pasaje … están vacías. No se aplicó OCR.":** la página 4 vacía no se comprobó (A2.1.9).
- Lo demás que comprobé es exacto:
  - la tabla de filtros;
  - el umbral 0,95 con su barrido;
  - los 54 de 804 triples sin anclaje;
  - la coseno mediana de 0,717;
  - el hash estable;
  - que `quiz.py` no se tocó;
  - el cupo de 5 pasajes.

## Pendientes humanos y decisiones
- **D1 (REGLA):** la opción (c) está bien aplicada. Cualquier variante empata a lo sumo con DPR, que está en el techo. Hay que rehacer la tabla con un solo grafo (A2.1.1) y, cuando exista, aplicar de nuevo la regla con un conjunto que discrimine (A2.1.5).
- **D3 (REGLA):** 0,95 es correcto según la regla (empata con 0,80 y es el más alto). La decisión del prefijo se sostiene también sobre DPR (A2.1.7). `SEMANTIC_SIMILARITY` quedó descartado con evidencia.
- **D4:** está reflejada en el prompt y en REQ-10 a REQ-17, pero no se verifica sobre el comportamiento real (A2.1.2).
- **DEC-05:** esta fase no toca la vista docente, los roles ni `chat-ia/`. No hay exposición nueva de textos de alumnos.
- **H-14 y H-15:** no forman parte de una puerta de fase y no bloquean. Hace falta especificarlos mejor (A2.1.15). Todavía no hay evidencia aportada.

## Instrucciones para la ronda de corrección
1. **A2.1.1:** guardar el hash del índice por variante y permitir `--grafo`. Volver a congelar las 7 variantes con un grafo declarado, corregir las tablas de D1, del informe y de `decisiones.md`, y pegar `--comprobar --sin-red` OK para las 7. Que `--comprobar` no reescriba `corridas/`.
2. **A2.1.2:** ejecutar los casos de conducta (10 + los de varios turnos y `fuera`) contra `redactar` real, con el prompt viejo y el nuevo sobre los mismos pasajes. Calificarlos con una rúbrica escrita (fidelidad, utilidad de la pista, claridad y tono), versionar respuestas y calificaciones, y rehacer los CHECK-10 a CHECK-16 sobre ese resultado. Si se mantiene `decidir_conducta`, conectarla al flujo o retirarla.
3. **A2.1.3:** atribuir la fuente según los pasajes que el modelo cita (marcadores `[P#]`) y no según los recuperados. Agregar pruebas con las cuatro formulaciones de "sin soporte".
4. **A2.1.5:** crear `preguntas-v2.jsonl` con al menos 5 ejercicios reales de dos pasajes. Evaluar los casos de varios turnos con `pasajes_del_hilo` y volver a aplicar la regla D1 sobre v2.
5. **A2.1.4:** un comando de reconstrucción desde la segmentación, con manifiesto de hashes de entrada, que lea `config.py` (umbral por defecto 0,95). Medir los títulos nuevos con 2.1 y decidir. Marcar 2.5 como PARCIAL si la mejora de cobertura no se demuestra.
6. **A2.1.6:** usar una métrica determinista que no castigue la contención literal y ejecutar el juez una vez, con su salida versionada.
7. Actualizar `F2-informe.md` y `estado-fases.md` para que los estados de 2.5 y 2.6 correspondan a sus criterios.
8. Opcional: los menores A2.1.7 a A2.1.15.

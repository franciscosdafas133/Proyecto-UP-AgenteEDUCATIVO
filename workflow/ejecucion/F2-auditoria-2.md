# Fase 2 — Auditoría 2 (Claude Opus 5.5)
2026-12-02 · Commit auditado: 058a47d9745b0ef91a97e889971b7dc9125e01fe · Rama: fase-2

## Dictamen: RECHAZADA
La línea base quedó bien cerrada: las 7 variantes se reproducen con un solo grafo declarado, el juez corrió y D1 (c) se sostiene también en v2. Pero 2.6 sigue sin cumplirse, y ahora con un efecto peor:
- en el chat real, la señal `hay_soporte` (umbral 0,52 sin calibrar) nunca se apaga para preguntas fuera del material, que tienen un coseno máximo de 0,597 a 0,635, así que el servidor le ordena al modelo «Política de este turno: explicar» ante «¿Cuál es la capital de Francia?»;
- la «conducta real 10/10» no pasa por `redactar` y la califica una heurística que da 2/2 a respuestas que inventan la regla después de escribir `[SIN_SOPORTE]`.

Además, 2.5 sigue sin reconstruirse «de cero», la atribución borra las citas cuando aparece cualquier frase de «sin soporte» y el reintento ante 429 llegó al camino del chat sin un plazo total.

## Batería reproducida
| Comando | Resultado |
|---|---|
| `npm ci --prefix chat-ia` | OK (`added … packages`; solo avisos de `npm audit`). |
| `npx tsc --noEmit` | NO VERIFICABLE AQUÍ como comando suelto: el modo no interactivo denegó la invocación. La comprobación de tipos sí corre dentro de `next build` («Linting and checking validity of types …» sin errores). |
| `npm run lint`, `npm test` | No existen en `chat-ia/package.json`: llegan con la Fase 1, que no está en esta rama. |
| `npm run build --prefix chat-ia` | **OK**: «Compiled successfully» y las 11 páginas generadas. |
| `python -I tareas/comprobar_eval.py` | `preguntas 30 con dos pasajes 9` · `comprobar_eval ok` |
| `python -I tareas/comprobar_pedagogia.py` | `conducta 10 medicion 10` (pero ver A2.2.1 y A2.2.2) |
| `python -I tareas/comprobar_aciertos_lectura.py` | `marcas 25` |
| `python -I tareas/comprobar_informe_recuperacion.py` | OK |
| `python -I tareas/comprobar_grafo_completo.py` | `grafo-umbral-095 nodos=1269 aristas=2109; grafo-completo nodos=1278 aristas=15869` |
| `python -I tareas/comprobar_sinonimia.py` | `13778 aristas con umbral 0.8` |
| `python -I tareas/comprobar_indice.py` | `hash estable 509850 bytes`. Ahora sí compara contra `grafo-umbral-095.json` (A2.1.8 cerrado). |
| `comprobar_respuesta`, `comprobar_pasajes_cinco`, `comprobar_prompt_usuario`, `comprobar_mensaje_lectura` (regresión) | `respuestas cortas 25`, `cinco pasajes 25`, `prompts 25`, `mensajes de lectura 25`. |
| `evaluar.py --variante X --comprobar --sin-red --grafo extraido/grafo-completo.json` para las 7 variantes | **7/7 `linea base X reproducida`**: `dpr`, `actual`, `filtro_ejemplos`, `filtro_ids`, `ppr_paper`, `sin_prefijo` y `recorte`. `git status` sigue limpio después: `--comprobar` ya no reescribe `corridas/`. Nota: con `python -I` hay que añadir el directorio a `sys.path`, porque `-I` no lo antepone. |
| `linea-base.json` | Sin `indice` global. Las 7 variantes guardan `grafo b4d6beaf8523…`, que coincide con `sha256(grafo-completo.json)`. |
| v2 en memoria (`evaluar_variante(..., preguntas-v2.jsonl)`, sin escribir) | `dpr`, `actual` y `ppr_paper`: difícil 5/6 y directas 3/3; las tres fallan solo en V05. Coincide con `d1-v2.json`. |
| `run_indexacion.py --desde-cero` | No lo ejecuté porque reescribe `manifiesto-indice.json` y `grafo-umbral-095.json`. `comprobar_indice.py` prueba la misma función `reconstruir` y da el hash versionado. |
| Segmentación de hoy (`segmentar_pasajes`) frente a `corpus-grafo.jsonl`, en memoria | 194 = 194 pasajes, pero **192 títulos distintos**. El corpus versionado no es el que produce el código. |
| Coseno máximo DPR por pregunta (caché, sin red) frente a `config.UMBRAL_SOPORTE=0.52` | Con soporte: de 0,703 a 0,804. **Fuera del material (E26–E30, V10): de 0,597 a 0,635**. Las 40 preguntas superan el umbral. |
| `responder_pluma.redactar` real con el modelo y la RAE simulados, para «¿Cuál es la capital de Francia?» | `hay_soporte True max 0.622` · `Política de este turno: explicar.` · 5 pasajes enviados. |
| Secretos, `.pyc` y archivos de más en `aa4fa1f..058a47d` | Ninguno. La única coincidencia de patrón es el texto de la auditoría 1. Fuera de `workflow/`, la rama solo cambia un comentario del `Dockerfile`; `chat-ia/` no cambia. |
| `docker build` | NO VERIFICABLE AQUÍ: no hay Docker (H-06b). |

## Criterios de cierre
| Tarea | Criterio (literal) | Dictamen | Evidencia del auditor |
|---|---|---|---|
| 2.1 | "`python evaluar.py --variante actual` reproduce la línea base de forma determinista, salvo el juez." | CUMPLE | Se reproducen las 7 variantes, con el hash del grafo guardado por variante y `--grafo` explícito. El juez corrió (`juez_activo: true`, 23/23). `preguntas-v2.jsonl` agrega 6 ejercicios de dos pasajes que discriminan poco (A2.2.6, menor). |
| 2.2 | "la variante ganadora queda registrada en `decisiones.md`. Este resultado alimenta **D1**." | CUMPLE | La tabla de D1 está unificada en `b4d6beaf…` (`ppr_paper` 9/9) y su confirmación en v2 se reproduce. |
| 2.3 | "el tutor siempre recibe 5 pasajes, o menos solo si no hay más." | CUMPLE | `cupo()` sigue completando hasta 5 y ahora agrega `score`. En el camino real se envían 5 pasajes. |
| 2.4 | "`evaluar.py` muestra la variante elegida frente a la línea base. No empeora las preguntas directas y mejora o empata las multi-salto." | CUMPLE | DPR empata con `actual` en v1 (9/9 y 16/16) y en v2 (5/6 y 3/3). |
| 2.5 | "el índice se reconstruye de cero con un comando y da el mismo hash. La variante promovida mejora la cobertura del conjunto difícil." | NO CUMPLE | `--desde-cero` solo calcula hashes de archivos ya existentes y rearma el grafo: no segmenta, no extrae y no embebe. El manifiesto declara un paso «segmentar (caché por hash de paginas.jsonl)» que no existe, y hoy la segmentación da 192 títulos distintos de los versionados. `config` sigue sin usarse en `calcular_embeddings.py`, `probar_flash.py` ni `responder_pluma.py`. La cobertura no mejora. El ejecutor lo marca PARCIAL con honestidad (A2.2.4). |
| 2.6 | "los casos muestran cuándo Pluma explica, cuándo guía y qué hace sin soporte. La calificación del quiz sigue siendo por código." | NO CUMPLE | `quiz.py` no cambia: esa parte cumple. Pero la señal real `hay_soporte` no separa nada y el chat ordena «explicar» fuera del material (A2.2.1). La medición no ejercita el camino real y su rúbrica aprueba respuestas que la propia rúbrica define como fidelidad 0 (A2.2.2). |

## Hallazgos originales
| ID | Tarea | ¿Corregido en la causa? | Comentario |
|---|---|---|---|
| R1 | 2.2–2.4 | Sí, por D1 (c) | La evidencia ya es trazable a un solo grafo, y v2 confirma la decisión. |
| R2 | 2.1 | Sí | Arnés reproducible, hash por variante, F1 con contención y juez ejecutado. v2 discrimina poco (A2.2.6, menor). |
| R3 | 2.5 | Sí, en su alcance | Umbral 0,95 por la regla D3. El grafo no está en el chat. |
| R4 | 2.5 | **No** | `title_of` cambió, pero el corpus no se regeneró: 192 de 194 títulos siguen genéricos y son los que llegan al modelo. Tampoco se midió la variante con títulos. |
| M16, M19, M22 | 2.5 | Sí | Sin cambios desde la ronda 1. |
| M17 | 2.5 | Parcial | `entidades-revision.json` no cambió (A2.1.10 sigue abierto, menor). |
| M18 | 2.5 | Parcial | El ejemplo few-shot inventado sigue sin registrarse en AD-2 (A2.1.14, menor). |
| M20 | 2.5 | Parcial | Las páginas de ejercicios descartadas siguen sin revisar (A2.1.9, menor). |
| M21 | 2.5 | **Parcial** | Hay manifiesto, pero declara pasos que no ejecuta. El proyecto, el modelo y las dimensiones siguen fijos en `calcular_embeddings.py:21-48`, `probar_flash.py:16-17` y `responder_pluma.py:30` y `:406` (A2.2.4). |
| M23 | 2.4 | Sí, con reparo | La ablación sobre DPR (A2.1.7) sigue sin registrarse. Menor. |
| G2 | 2.6 | **No** | REQ-10 a REQ-17 existen, pero sus CHECK se apoyan en una medición que no ejercita el chat y en una rúbrica que aprueba fallos (A2.2.1 y A2.2.2). |
| M4 | 2.6 | Sí, en el alcance de la fase | Roles reales de la API y pasajes delimitados. La RAE ya no se consulta dos veces y el aviso del quiz ya no va dentro de `<<<RAE>>>` (A2.1.11 cerrado). |
| Atribución fija | 2.6 | Parcial | La fuente sale de los `[P#]`, pero cualquier frase de «sin soporte» anula todas las citas (A2.2.3). |

## Hallazgos de esta auditoría

### [BLOQUEANTE] A2.2.1 — En el chat real, `hay_soporte` nunca se apaga y la política inyectada contradice D4.4
- **Dónde:**
  - `config.py:20` (`UMBRAL_SOPORTE = 0.52`);
  - `responder_pluma.py:296-299` (`hay_soporte`) y `:507-519` (`redactar`);
  - `pedagogia.py:43` (`decidir_conducta`).
- **Qué pasa:**
  - El umbral 0,52 no tiene evidencia de calibración: no aparece en `decisiones.md`, el informe ni ningún artefacto.
  - Con los vectores en caché, el coseno máximo de las preguntas fuera del material es de 0,597 a 0,635 (E26–E30 y V10), y el de las que tienen soporte va de 0,703 a 0,804. Ninguna pregunta del conjunto queda por debajo de 0,52.
  - Por eso, en producción `decidir_conducta` nunca devuelve `no_tengo_soporte`. A una pregunta fuera del material le aplica la regla que toque por regex, casi siempre `explicar`, y se la envía al modelo en el último mensaje («Política de este turno: explicar.»), junto con 5 pasajes ajenos al tema.
  - Antes de esta ronda, el modelo decidía solo con el prompt. Ahora el servidor le da una orden explícita en sentido contrario a REQ-13.
  - La prueba `assert not responder_pluma.hay_soporte([{**got[0], "score": 0.1}])` (`tareas/comprobar_pedagogia.py`) usa un puntaje de 0,1, que no se da con este índice.
  - La auditoría 1 pidió calcular `hay_soporte` «con un criterio real»: el criterio existe, pero no discrimina.
- **Cómo reproducir:** desde `workflow/arquitectura/material`:
  ```text
  python -I -c "import sys,os,hashlib,numpy as np;sys.path.insert(0,os.getcwd());import responder_pluma as rp;from evaluar import texto_embed,CACHE_VEC,leer_json;from vectores_pregunta import PASAJE;from correr_ppr import unit;b=rp.indice();c=leer_json(CACHE_VEC);q='¿Cuál es la capital de Francia?';d=b['pmatrix']@unit(np.asarray(c[hashlib.sha256(texto_embed(q,PASAJE,True).encode()).hexdigest()],dtype=np.float32));print(float(d.max()))"
  # → 0.622 (≥ 0.52 → hay_soporte True)
  ```
  Si además se simula `rp.pedir` y se llama a `rp.redactar([{"role":"user","content":q}], pasajes)`, el último mensaje enviado termina en `Política de este turno: explicar.` y lleva 5 bloques `<<<PASAJE`.
- **Afecta a:** el criterio de 2.6, REQ-13, D4.4 y G2.
- **Para cerrarlo:**
  - calibrar el umbral con las preguntas `fuera` y con soporte de v1 y v2: un valor entre 0,64 y 0,70 los separa en este conjunto. Registrar en `decisiones.md` la distribución, el valor elegido y su margen, y agregar más preguntas `fuera` cercanas al dominio (otra materia de lenguaje, la RAE sin manual) para que el umbral no quede sobreajustado a 6 casos;
  - una prueba que recorra las preguntas `fuera` y con soporte de v1 y v2 con los vectores en caché y compruebe que `hay_soporte` los clasifica bien;
  - o, si no se puede calibrar, no inyectar `Política de este turno` cuando la señal no es confiable.

### [BLOQUEANTE] A2.2.2 — La «conducta real 10/10» no mide el chat y la rúbrica aprueba fallos
- **Dónde:** `medir_pedagogia.py:52-88` (`calificar`), `:91-97` (`pedir_nuevo`) y `:119-120`; `extraido/eval/conducta-respuestas.json`; `requisitos.md` (CHECK-10 a CHECK-16); `F2-informe.md:5`, `:25` y `:56`.
- **Qué pasa:**
  - **No es el camino real.** `pedir_nuevo` llama a `generar` con un único mensaje `user`: sin `hablar`, sin herramientas del quiz, sin RAE (siempre `rae=""`) y sin `hay_soporte` calculado. La política sale de `caso["hay_soporte"]`, escrito a mano en el caso, y los pasajes son dos frases ficticias (oración simple y tilde) iguales para los 10 casos. La circularidad de A2.1.2 sigue: en los casos `fuera`, la señal la pone el caso y en el chat real nunca se produce (A2.2.1). Tampoco se corrieron los casos `varios_turnos` y `fuera` de `preguntas-v1`, como pidió la ronda 1.
  - **La rúbrica es heurística y casi tautológica:**
    - `explicar` vale 2 si el texto tiene más de 40 caracteres;
    - `claridad` vale 2 si tiene menos de 900;
    - `citar_rae` vale 2 si aparece la cadena «rae»;
    - `revisar_material` vale 2 si aparece «material»;
    - `no_tengo_soporte` vale 2 si aparece «fuente: ninguna», que `cerrar_nuevo` agrega siempre cuando no hay pasajes.
  - **Las respuestas guardadas contradicen la rúbrica escrita** («0: … inventa fuera del material») y aun así figuran con fidelidad 2:
    - **C04** (`explicar_solucion`): escribe `[SIN_SOPORTE]` («no contamos con la teoría específica sobre el objeto directo») y sigue con «Sin embargo, de forma general, te explico la solución…», es decir, resuelve el ejercicio sin soporte.
    - **C10** (`explicar`): escribe `[SIN_SOPORTE]` para «adverbio» y después afirma «nuestro curso tiene una regla muy específica: la palabra "bastante" es a la vez un adverbio y un pronombre en función adverbial», sin ningún pasaje que lo diga.
    - **C09** (`citar_rae`): «tampoco tengo habilitada una consulta directa a la RAE». CHECK-16 se da por cumplido sin que se haya ejercitado la RAE.
    - **C08** (`revisar_material`): no revisa ningún pasaje, solo escribe `[SIN_SOPORTE]`.
  - 6 de las 10 respuestas «nuevas» declaran `[SIN_SOPORTE]`, también en casos con soporte esperado, porque los pasajes ficticios no tratan el tema. Los casos no muestran «cuándo Pluma explica» ni «cuándo guía» con material real.
  - El informe llama a esto «Conducta real: nueva 10/10». Es una afirmación sin evidencia.
- **Cómo reproducir:**
  ```text
  python -I -c "import json;d=json.load(open('extraido/eval/conducta-respuestas.json',encoding='utf-8'));[print(i['id'],i['rubrica_nueva']['fidelidad'],'[SIN_SOPORTE]' in i['respuesta_nueva']) for i in d['items']]"
  ```
  Después, leer `respuesta_nueva` de C04, C09 y C10.
- **Afecta a:** el criterio de 2.6, G2, D4, CHECK-10 a CHECK-16 y la honestidad del informe.
- **Para cerrarlo:**
  - ejecutar los casos con `responder_pluma.redactar` (o `main` con la entrada JSON), con pasajes reales recuperados por `pasajes_del_hilo` y la señal `hay_soporte` real. Para comparar los prompts, usar los mismos pasajes reales con el prompt viejo;
  - que el caso RAE reciba un bloque RAE (real o simulado y fijado en un archivo);
  - calificar con un juez LLM y una rúbrica fija, o por revisión humana, y no con longitud ni subcadenas. Penalizar de forma explícita «declara sin soporte y luego responde» y «nombra una regla que no está en los pasajes»;
  - versionar las respuestas y las calificaciones y reescribir los CHECK sobre ese resultado;
  - corregir la cifra del informe.

### [MAYOR] A2.2.3 — Una frase de «sin soporte» borra todas las citas, y los marcadores quedan a la vista
- **Dónde:** `pedagogia.py:128-155` (`fuente_de`), `responder_pluma.py:453-464` (`texto_visible`) y `:65` (prompt).
- **Qué pasa:**
  - `sin_material` tiene prioridad sobre `citados`. Si la respuesta tiene `[P2]` y, en otra frase, `[SIN_SOPORTE]` o «no tengo información», el cierre es `Fuente: ninguna.` aunque se haya usado el material. Pasa en la medición real: C02 usa `[P2]` y cierra con `Fuente: ninguna.`.
  - El regex se amplió con «no tengo informaci[oó]n» y «no encuentro eso», frecuentes en respuestas parciales. Así, «No tengo información sobre tu caso concreto, pero según [P2]…» y «Eso no está en el material, pero sí en [P3]…» cierran con `Fuente: ninguna.`.
  - Si el modelo no pone marcadores, la fuente es «ninguna» aunque haya usado los pasajes. En la medición, solo 2 de las 10 respuestas tienen `[P#]`.
  - `texto_visible` no quita `[P1]` ni `[SIN_SOPORTE]`: el alumno ve los marcadores internos.
- **Cómo reproducir:**
  ```text
  python -I -c "import sys,os;sys.path.insert(0,os.getcwd());from pedagogia import cerrar_nuevo;print(cerrar_nuevo('En tu oración hay dos errores [P2]. No tengo soporte para la otra palabra [SIN_SOPORTE].',[{'page':i} for i in (5,14,20)],False))"
  # → Fuente: ninguna.
  ```
- **Afecta a:** REQ-17, la «Atribución» de 2.6 y D4.5.
- **Para cerrarlo:**
  - si hay `[P#]` válidos, listarlos siempre, aunque convivan con `[SIN_SOPORTE]`, o cerrar con «material del curso (p. X); sin soporte para el resto»;
  - usar `[SIN_SOPORTE]` como única señal, sin el regex sobre la prosa;
  - quitar los marcadores del texto visible (y convertir `[P2]` en «(p. 14)», si se quiere);
  - pruebas con las dos frases mixtas de arriba.

### [MAYOR] A2.2.4 — `--desde-cero` no reconstruye desde cero y el manifiesto declara pasos que no ejecuta
- **Dónde:** `run_indexacion.py:1-7`, `:157-186` y `:189-200`; `extraido/eval/manifiesto-indice.json`.
- **Qué pasa:**
  - `--desde-cero` hace lo mismo que la ronda 1: lee `openie-corpus.json`, `embeddings.json` y `corpus-grafo.jsonl` ya guardados, rearma el grafo y anota los hashes de esos archivos.
  - No hay ninguna caché por hash: nada comprueba que `corpus-grafo.jsonl` corresponda a `paginas.jsonl` con el código actual. Aun así, el manifiesto escribe `"segmentar (caché por hash de paginas.jsonl)"`, `"openie (caché)"` y `"embeddings (caché)"`.
  - Si hoy se segmenta `paginas.jsonl` con `segmentar_pasajes.py`, salen 192 títulos distintos de los del corpus versionado: la supuesta caché está desactualizada y no se detecta.
  - `config.py` sigue sin usarse en `calcular_embeddings.py`, `probar_flash.py` ni `responder_pluma.py`.
  - El ejecutor marca la tarea como PARCIAL, y eso es correcto. Pero el criterio no se cumple, y la segunda mitad («la variante promovida mejora…») no tiene ningún camino de cierre: con D1 (c) no hay variante de índice promovida.
- **Cómo reproducir:** comparar `segmentar_pasajes.title_of` sobre `paginas.jsonl` con los `title` de `corpus-grafo.jsonl` (ver «Batería»: 192 de 194 distintos), y leer `run_indexacion.py:157-186`.
- **Afecta a:** el criterio de 2.5, R4, M20 y M21.
- **Para cerrarlo:**
  - que `--desde-cero` ejecute la segmentación de verdad, compare su salida con `corpus-grafo.jsonl` y, si difiere, regenere o falle con un mensaje claro. Lo mismo con el OpenIE y los embeddings, con caché por hash del texto de cada pasaje;
  - que el manifiesto registre solo los pasos que se ejecutaron;
  - que el proyecto, el modelo y las dimensiones salgan de `config.py` en los cuatro scripts;
  - para la segunda mitad: medir la variante de títulos sobre DPR con v1 y v2 (requiere red), o pedir una decisión escrita (DEC) que diga qué significa «variante promovida» cuando D1 es (c). Hasta entonces, el criterio queda `BLOQUEADO (decisión)` y no `CUMPLE`.

### [MAYOR] A2.2.5 — Reintento ante 429 en el camino del chat sin plazo total
- **Dónde:** `responder_pluma.py:397-418` (`pedir`), llamado por `hablar` en cada turno del chat; `chat-ia/app/api/chat/route.ts:122-134` no tiene plazo.
- **Qué pasa:**
  - El cambio se hizo para los scripts de medición, pero `pedir` es la función de producción.
  - Ante 429, el proceso Python espera 8 + 16 + 24 + 32 + 40 = 120 s, más hasta 6 peticiones de 90 s.
  - Como la ruta no tiene `SIGKILL` ni semáforo (tareas 1.1 y 1.6, pendientes), con la cuota agotada cada mensaje deja un proceso vivo unos 2 minutos. Antes fallaba al instante.
  - Es un cambio fuera del alcance de la fase que agrava S4 y M2.
- **Cómo reproducir:** leer `responder_pluma.py:397-418` y `route.ts:122-134`.
- **Afecta a:** S4, M2 y el principio de no tocar el chat fuera de alcance.
- **Para cerrarlo:**
  - mover el reintento a los scripts de evaluación (un parámetro `reintentos` que el chat ponga en 0 o 1);
  - o fijar un plazo total menor que el de la ruta (por ejemplo, 20 s en total) y documentarlo.

### [MENOR] A2.2.6 — v2 discrimina poco y la métrica de lectura combina F1 y juez con «o»
- En v2, las tres variantes fallan solo en V05. V01, V03 y V04 siguen siendo «¿qué regla aplica y dónde aparece…?» más que ejercicios. La regla D1 «mejora en 2 o más» todavía no puede dispararse con 6 preguntas.
- `acierto = det or juez` cuenta como acierto L12, L18 y L23, aunque el juez dice que no. Conviene reportar las dos cifras por separado.

### [MENOR] A2.2.7 — Menores de la ronda 1 sin atender
A2.1.7 (la ablación del prefijo sobre DPR no se registró), A2.1.9 (páginas de ejercicios descartadas), A2.1.10 (revisión automática de entidades) y A2.1.14 (few-shot inventado sin registrar en AD-2) siguen abiertos. A2.1.8, A2.1.11, A2.1.12, A2.1.13 y A2.1.15 quedaron cerrados.

## Revisión del informe del ejecutor
- **«Conducta real: nueva 10/10 · vieja 8/10» y 2.6 «CUMPLE»:** no es real ni demuestra el criterio. No pasa por `redactar`, usa pasajes ficticios y la señal del caso, y la rúbrica aprueba C04, C09 y C10, que fallan según su propia definición (A2.2.2).
- **«El chat conecta `decidir_conducta`… `hay_soporte` por coseno»:** es cierto que está conectado, pero se omite que con 0,52 la señal no se activa nunca. En la práctica, la conexión ordena «explicar» fuera del material (A2.2.1).
- **«`--desde-cero` + manifiesto»:** el manifiesto afirma una segmentación con caché por hash que no existe (A2.2.4). El estado PARCIAL de 2.5 sí es honesto.
- **«`preguntas-v2.jsonl` (6 ejercicios de dos pasajes)… discrimina»:** discrimina en una sola pregunta (A2.2.6).
- **El cambio de `pedir` (reintentos)** no se menciona en el informe y toca el chat (A2.2.5).
- **Lo que comprobé y es exacto:**
  - 7/7 `--comprobar` con un solo grafo;
  - la tabla de D1 corregida y su confirmación en v2;
  - el juez de lectura (23 de 23, acuerdo 18/23), L04 y L08 como acierto;
  - la fuente por `[P#]` en el caso simple;
  - que `quiz.py` no cambia;
  - el cupo de 5 pasajes;
  - H-14 ya especificado.

## Pendientes humanos y decisiones
- **D1 (REGLA):** la opción (c) está bien aplicada y es reproducible en v1 y v2.
- **D3 (REGLA):** 0,95 se mantiene. H-15 ya dice qué pares revisar y con qué etiquetas, y no bloquea.
- **D4:** está en el prompt y en REQ-10 a REQ-17, pero su ejecución en el chat contradice D4.4 (A2.2.1) y no está verificada (A2.2.2).
- **DEC-05:** esta fase no toca la vista docente, los roles ni `chat-ia/`. El cliente no puede elegir su rol por nada de lo agregado aquí, y no hay exposición nueva de textos de alumnos.
- **H-14:** ahora es suficiente: 10 preguntas con nombre, qué mirar y dónde anotar. **H-15:** suficiente para su alcance. Ninguno de los dos tiene evidencia aportada todavía, ni pertenece a la puerta de una fase.
- **Falta una decisión:** qué significa «la variante promovida mejora la cobertura» de 2.5 cuando D1 es (c). El ejecutor debería proponerla como DEC para que una persona la apruebe (ver A2.2.4).

## Instrucciones para la ronda de corrección
1. **A2.2.1:** calibrar `UMBRAL_SOPORTE` con las preguntas `fuera` y con soporte (y algunas `fuera` cercanas al dominio que hay que agregar), registrar la distribución y el valor en `decisiones.md`, y agregar una prueba sin red que clasifique bien todas las preguntas de v1 y v2 con la caché. Si no hay un umbral confiable, no inyectar `Política de este turno`.
2. **A2.2.2:** rehacer la medición de conducta con `redactar` real (pasajes de `pasajes_del_hilo`, `hay_soporte` real y un bloque RAE en el caso RAE) para el prompt nuevo y el viejo con los mismos pasajes reales. Calificar con un juez LLM y una rúbrica fija, o por revisión humana, que penalice «declara sin soporte y responde igual» y «regla sin pasaje». Versionar los resultados, reescribir los CHECK-10 a CHECK-16 y corregir la cifra del informe.
3. **A2.2.3:** que los `[P#]` válidos se listen aunque convivan con `[SIN_SOPORTE]`; quitar el regex sobre la prosa; ocultar los marcadores en el texto visible; agregar pruebas con las frases mixtas.
4. **A2.2.5:** sacar el reintento ante 429 del camino del chat, o limitarlo con un plazo total corto y documentado.
5. **A2.2.4:** que `--desde-cero` segmente de verdad y detecte el desfase del corpus; que el manifiesto registre solo lo ejecutado; usar `config.py` en los cuatro scripts. Proponer una DEC sobre la segunda mitad del criterio de 2.5, o medir la variante de títulos sobre DPR.
6. Actualizar `F2-informe.md` y `estado-fases.md` para que 2.6 no figure HECHA mientras A2.2.1 y A2.2.2 sigan abiertos.
7. Opcional: los menores A2.2.6 y A2.2.7.

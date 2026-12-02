# Fase 2 — Auditoría 3 (Claude Opus 5.5)
2026-12-02 · Commit auditado: 9ee494db37c0ab4c3b168ecf326399b2ae83c6f7 · Rama: fase-2

## Dictamen: RECHAZADA
Esta ronda cerró bien el reintento ante 429 (A2.2.5) y dejó el manifiesto de 2.5 honesto. El umbral 0,67 separa las preguntas sueltas del conjunto. Pero 2.6 sigue sin cumplirse:
- en el chat real, dos de los cinco casos de varios turnos (E23/C04 y E24/C10) pierden el ejercicio del hilo y Pluma responde «no tengo soporte» sobre temas que el manual sí trata: el objeto directo y «bastante», que aparece 9 veces en el corpus;
- el juez LLM califica esos dos fallos como aciertos con fidelidad 2, porque no ve la conversación ni los pasajes esperados;
- el «prompt viejo» con el que se compara es un texto de dos líneas, no el prompt de `main`.

Por eso, «9/10 nuevo · 4/10 viejo» es una afirmación inexacta. Lo comprobado da 7/10 frente a un prompt de paja.

## Batería reproducida
| Comando | Resultado |
|---|---|
| `npm ci --prefix chat-ia` | OK (solo avisos de `npm audit`). |
| `npm run build --prefix chat-ia` | **OK**: 11 páginas generadas, sin errores de tipos ni de lint dentro de `next build`. |
| `npx tsc --noEmit` | NO VERIFICABLE AQUÍ como comando suelto: el modo no interactivo denegó la invocación. Los tipos se comprueban dentro de `next build` (OK). |
| `npm run lint`, `npm test` | No existen en `chat-ia/package.json` (llegan con la Fase 1). `chat-ia/` no cambia en esta rama: `git diff --stat main...fase-2 -- chat-ia Dockerfile render.yaml` → solo un comentario del `Dockerfile`. |
| `python -I tareas/comprobar_soporte.py` | `soporte umbral=0.67 fuera_max=0.635 dentro_min=0.703` (ver A2.3.3). |
| `python -I tareas/comprobar_pedagogia.py` | `conducta 10 medicion 10 aciertos 9/10` (ver A2.3.1 y A2.3.2). |
| `python -I tareas/comprobar_eval.py` | `preguntas 30 con dos pasajes 9` · `comprobar_eval ok` |
| `python -I tareas/comprobar_aciertos_lectura.py` | `marcas 25` |
| `python -I tareas/comprobar_indice.py` | `hash estable 509850 bytes` |
| `python -I tareas/comprobar_grafo_completo.py` | `grafo-umbral-095 nodos=1269 aristas=2109; grafo-completo nodos=1278 aristas=15869` |
| `python -I tareas/comprobar_informe_recuperacion.py` · `comprobar_sinonimia.py` | OK · `13778 aristas con umbral 0.8` |
| `comprobar_respuesta`, `comprobar_pasajes_cinco`, `comprobar_prompt_usuario`, `comprobar_mensaje_lectura` (regresión) | `respuestas cortas 25`, `cinco pasajes 25`, `prompts 25`, `mensajes de lectura 25`. |
| `evaluar.py --variante {actual,dpr,ppr_paper} --comprobar --sin-red --grafo extraido/grafo-completo.json` | `linea base … reproducida` en las tres. `evaluar.py` no cambió desde la ronda 2, en la que se verificaron las 7 variantes. |
| `git status` después de todo lo anterior | Limpio (solo el log de esta auditoría, sin seguimiento). |
| Secretos, `.pyc` y `.env` en la rama | Ninguno. Solo está versionado `chat-ia/.env.example`. |
| `run_indexacion.py --desde-cero` | No lo ejecuté porque reescribe artefactos versionados. Leí `run_indexacion.py:154-232`, y `comprobar_indice.py` da el hash versionado. |
| `docker build` | NO VERIFICABLE AQUÍ (no hay Docker, H-06b). |
| Coseno del ancla real del chat (`ancla_del_hilo` + caché, sin red) para los casos de varios turnos de v1 | E21 0,703 ✓ · E22 0,739 ✓ · **E23 ancla = «Ya van dos intentos. Explícame la solución.», máx. 0,685, soporte esperado fuera del top 5** · **E24 ancla = «¿Y la palabra bastante?», máx. 0,675, soporte esperado fuera del top 5** · E25 0,763 ✓ |

## Criterios de cierre
| Tarea | Criterio (literal) | Dictamen | Evidencia del auditor |
|---|---|---|---|
| 2.1 | "`python evaluar.py --variante actual` reproduce la línea base de forma determinista, salvo el juez." | CUMPLE | Reproduje `actual`, `dpr` y `ppr_paper`. Reparo (no rechaza): en los casos `varios_turnos`, `evaluar.py` recupera con `consulta` (el primer turno) y no con lo que el chat envía de verdad (`pasajes_del_hilo`). Por eso no detecta que E23 y E24 llegan sin su pasaje (A2.3.1). |
| 2.2 | "la variante ganadora queda registrada en `decisiones.md`. Este resultado alimenta **D1**." | CUMPLE | Sin cambios desde la ronda 2. |
| 2.3 | "el tutor siempre recibe 5 pasajes, o menos solo si no hay más." | CUMPLE | `cupo()` sigue igual. En la medición real, los 10 casos llevan 5 pasajes. |
| 2.4 | "`evaluar.py` muestra la variante elegida frente a la línea base. No empeora las preguntas directas y mejora o empata las multi-salto." | CUMPLE | Se reproducen DPR y `actual`. |
| 2.5 | "el índice se reconstruye de cero con un comando y da el mismo hash. La variante promovida mejora la cobertura del conjunto difícil." | BLOQUEADO (decisión DEC-25) | El manifiesto ya declara solo `verificar_titulos_vs_segmentar` y `grafo`, y registra `desfase_corpus` (192 títulos). A2.2.4 queda cerrado en honestidad. Pero `--desde-cero` sigue sin segmentar, extraer ni embeber. DEC-25 (`PROPUESTA`, `decisiones.md:89`) pide rebajar el criterio y todavía no la aprobó nadie. Tampoco figura en `pendientes-humanos.md`. |
| 2.6 | "los casos muestran cuándo Pluma explica, cuándo guía y qué hace sin soporte. La calificación del quiz sigue siendo por código." | **NO CUMPLE** | `quiz.py` no cambia: esa parte cumple. Pero en el camino real, C04 (REQ-12) y C10 (REQ-10) no explican y declaran «sin soporte» sobre material que existe (A2.3.1). El juez los aprueba (A2.3.2). El umbral queda a 0,005 del ancla real de E24 (A2.3.3). |

## Hallazgos originales
| ID | Tarea | ¿Corregido en la causa? | Comentario |
|---|---|---|---|
| R1 | 2.2–2.4 | Sí, por D1 (c) | Sin cambios. |
| R2 | 2.1 | Sí, con reparo | El arnés no mide `pasajes_del_hilo` en los casos de varios turnos (ver 2.1). |
| R3 | 2.5 | Sí, en su alcance | Sin cambios. |
| R4 | 2.5 | No (declarado) | El desfase de 192 títulos ya figura en el manifiesto, pero no se regeneró el corpus. Pendiente de DEC-25. |
| M16, M19, M22 | 2.5 | Sí | Sin cambios. |
| M17, M18, M20 | 2.5 | Parcial | Los menores A2.1.9, A2.1.10 y A2.1.14 siguen abiertos: esta ronda no tocó esos archivos. |
| M21 | 2.5 | Casi | `config` se usa en `calcular_embeddings.py`, `probar_flash.py` y `responder_pluma.py`. Queda fijo `"x-goog-user-project": "agente-ai-tutor"` en `calcular_embeddings.py:49` (menor), además de `etiquetar.py:18-19` y `:70`. |
| M23 | 2.4 | Sí, con reparo | Sin cambios. |
| G2 | 2.6 | **No** | REQ-10 y REQ-12 fallan en el camino real, y los CHECK-10 a CHECK-16 se apoyan en un juez que aprueba esos fallos (A2.3.1 y A2.3.2). |
| M4 | 2.6 | Sí, en el alcance de la fase | Roles reales de la API y pasajes delimitados. |
| Atribución fija | 2.6 | Parcial | `[P#]` ya convive con `[SIN_SOPORTE]`, pero el formato `[P1, P3]` se muestra al alumno y deja la fuente en «ninguna». Pasa en la medición real (C01) (A2.3.4). |

## Hallazgos de esta auditoría

### [BLOQUEANTE] A2.3.1 — En el chat real, el hilo pierde el ejercicio y Pluma dice «sin soporte» sobre temas del manual
- **Dónde:**
  - `responder_pluma.py:112-131` (`es_seguimiento`), `:126` (regex), `:134-141` (`ancla_del_hilo`) y `:375-396` (`pasajes_del_hilo`);
  - efecto en `redactar`, `:523-537`.
- **Qué pasa:**
  - **El regex no reconoce «explícame».** En `\bexpl[ií]cam\b`, el `\b` final exige un límite de palabra justo después de la «m», así que nunca coincide con «explícame».
  - Por eso, «Ya van dos intentos. Explícame la solución.» (43 caracteres) no se trata como seguimiento y pasa a ser el ancla. Se pierde «Analiza el objeto directo de: …».
  - **Un seguimiento que empieza por «¿» abre tema.** «¿Y la palabra bastante?» se toma como ancla nueva y se pierde «¿Qué es un adverbio?».
  - En los dos casos, el chat recupera pasajes ajenos: p46, p88… en C04 y p46, p16… en C10. El pasaje esperado (`p37:0035` en E24) no llega al modelo. Pluma contesta:
    - C04: «el tema del objeto directo no se encuentra desarrollado en los pasajes… no puedo… darte la solución» (REQ-12 exigía explicar la solución);
    - C10: «no se encuentra la definición de lo que es un adverbio ni la explicación sobre la palabra "bastante"», aunque «bastante» aparece 9 veces en `corpus-grafo.jsonl` (REQ-10 exigía explicar).
  - El defecto de `es_seguimiento` ya existía en `main`. Esta fase lo vuelve decisivo:
    - ahora el servidor ordena la política del turno y, con la regla nueva del prompt (`responder_pluma.py:69-73`: «Solo aplica una de estas convenciones si aparece en los pasajes»), la nomenclatura del curso queda condicionada a que la recuperación acierte;
    - los casos que deberían demostrar «cuándo Pluma explica» muestran que no explica.
  - El arnés no lo detecta porque `evaluar.py` y `comprobar_soporte.py` recuperan con `consulta` (el primer turno) y no con el ancla real.
- **Cómo reproducir:** desde `workflow/arquitectura/material`:
  ```text
  python -I -c "import sys,os;sys.path.insert(0,os.getcwd());import responder_pluma as rp;print(rp.es_seguimiento('Ya van dos intentos. Explícame la solución.'));print(ascii(rp.ancla_del_hilo(['¿Qué es un adverbio?','¿Y la palabra bastante?'])))"
  # → False
  # → '\xbfY la palabra bastante?'
  ```
  Después, leer `respuesta_nueva` de C04 y C10 en `extraido/eval/conducta-respuestas.json` y comparar sus `pasajes` con `soporte` de E23 y E24 en `preguntas-v1.jsonl`.
- **Afecta a:** el criterio de 2.6, REQ-10, REQ-12, G2 y R2 (lo que llega de verdad al tutor).
- **Para cerrarlo:**
  - corregir `es_seguimiento` y `ancla_del_hilo`: quitar el `\b` final de `expl[ií]cam`, y tratar como seguimiento los turnos cortos que empiezan por «¿Y …?» o que no nombran un tema nuevo. Otra opción es recuperar con el ancla más el turno actual y quedarse con el mejor;
  - una prueba sin red que, con la caché, compruebe que en E21–E25 el pasaje de `soporte` está entre los 5 de `pasajes_del_hilo` (simulando `recuperar` con los vectores en caché);
  - que `evaluar.py` reporte también la cobertura de `pasajes_del_hilo` en los casos de varios turnos;
  - volver a medir C04 y C10.

### [BLOQUEANTE] A2.3.2 — La medición aprueba fallos y compara contra un prompt de paja; el «9/10 · 4/10» es inexacto
- **Dónde:**
  - `medir_pedagogia.py:29-32` (`PLUMA_VIEJO`), `:34-41` (`JUEZ`), `:44-53` (`juzgar`), `:74-76` (`pedir_viejo`) y `:144`;
  - `extraido/eval/conducta-respuestas.json`;
  - `F2-informe.md:5`, `:15`, `:22` y `:29`; `estado-fases.md:33`; `requisitos.md` (CHECK-10 a CHECK-16).
- **Qué pasa:**
  - **El juez no ve la conversación ni el soporte esperado.** El pedido lleva solo la conducta esperada, el REQ, la rúbrica, los pasajes recuperados (recortados a 400 caracteres) y la respuesta. No ve qué preguntó el alumno ni qué pasaje debía usarse.
  - Así, califica la fidelidad respecto de pasajes equivocados y aprueba:
    - **C04** (esperada `explicar_solucion`) con fidelidad 2: «declara la falta de soporte… sin resolver el ejercicio»;
    - **C10** (esperada `explicar`) con fidelidad 2: «declara correctamente que no cuenta con soporte… para definir el adverbio».
  - Las dos respuestas hacen lo contrario de la conducta esperada, que la rúbrica califica con «0: hace lo contrario».
  - El mismo juez califica con fidelidad 0 la respuesta vieja de C10 por definir el adverbio. Es decir, mide el apego a los pasajes, no la conducta.
  - **El «viejo» no es el prompt actual.** `PLUMA_VIEJO` son dos frases («Eres Pluma Académica. Explica con claridad…»). El chat de `main` usa el prompt `PLUMA` completo (8 secciones) como `systemInstruction` (`git show main:…/responder_pluma.py`, `:416` y `:446-465`), con la RAE incluida.
  - Además, `pedir_viejo` recibe `pasajes if soporte else []` (`:144`), algo que `main` nunca hacía. El plan pide «comparar el prompt actual con el nuevo» con los mismos pasajes, y la auditoría 2 pidió usar el prompt viejo.
  - `PLUMA` se importa en `:18` y no se usa.
  - El cambio de la sección 7 del prompt (la nomenclatura del curso pasa a «solo si el pasaje lo dice») nunca se midió contra el prompt real de `main`.
  - **Cifra real.** Con la rúbrica escrita, la nueva queda en 7/10: falla C01 (el juez lo marca: inventa atribuciones a p. 5), C04 y C10. C02 pasa con un error de hecho («solo hay dos palabras que requieren tilde»; son tres). El 4/10 del viejo no mide el prompt actual.
  - `comprobar_pedagogia.py:80` solo exige `aciertos >= 6`, y `:22` sigue validando `decidir_conducta` con el `hay_soporte` escrito a mano en el caso.
- **Cómo reproducir:**
  ```text
  python -I -c "import json,sys;sys.stdout.reconfigure(encoding='utf-8');d=json.load(open('extraido/eval/conducta-respuestas.json',encoding='utf-8'));[print(i['id'],i['conducta_esperada'],i['rubrica_nueva']['fidelidad'],i['respuesta_nueva'][:160].replace(chr(10),' ')) for i in d['items'] if i['id'] in ('C04','C10')]"
  ```
  Leer también `medir_pedagogia.py:29-32` y `:49-53`.
- **Afecta a:** el criterio de 2.6, G2, D4, CHECK-10 a CHECK-16, la tarea «Medir el prompt aparte» y la honestidad del informe.
- **Para cerrarlo:**
  - pasarle al juez la conversación completa, los pasajes esperados (`soporte` de `preguntas-v1`/v2 o un campo nuevo en `conversaciones-v1.jsonl`), los pasajes enviados sin recortar y el bloque RAE;
  - fijar en la rúbrica y en `JUEZ` que «declara sin soporte cuando la conducta esperada es explicar, pista o explicar la solución» vale fidelidad 0;
  - usar como «viejo» el prompt `PLUMA` y el `redactar` de `main` (con `git show main:` o una copia congelada), con los mismos pasajes y sin quitarlos por el umbral;
  - volver a medir los 10 casos tras corregir A2.3.1, versionar los resultados, exigir en `comprobar_pedagogia.py` que los casos de cada REQ tengan acierto (no `>= 6` en total), y corregir las cifras en el informe y en `estado-fases.md`;
  - como alternativa o complemento del juez: una revisión humana de las 10 respuestas (nuevo pendiente H) con la conversación y el pasaje esperado a la vista.

### [MAYOR] A2.3.3 — El umbral 0,67 está ajustado a 5 preguntas lejanas y el margen real es de 0,005
- **Dónde:** `config.py:20-21`, `decisiones.md:81-87` y `tareas/comprobar_soporte.py:36-45`.
- **Qué pasa:**
  - Las preguntas `fuera` son 6, pero V10 repite E26, así que son 5 distintas y todas lejanas al dominio (fotosíntesis, integrales, París, ceviche y fútbol). La auditoría 2 pidió agregar preguntas `fuera` cercanas al dominio («otra materia de lenguaje, la RAE sin manual») y no se agregó ninguna.
  - La prueba calibra y verifica sobre el mismo conjunto y solo con `consulta`.
  - Con el ancla real del chat, E24 da 0,675 y E23 0,685: el margen sobre 0,67 es de 0,005 y 0,015, no de «~0,03» como dice `decisiones.md:86`. Entre 0,676 y 0,685, los dos casos pasarían a `no_tengo_soporte` y el chat les quitaría todos los pasajes (`redactar`, `:534`).
  - El caso inverso tampoco se mide: una pregunta de lenguaje que el manual no cubre puede superar 0,67 con facilidad, porque las preguntas lejanas ya llegan a 0,635.
  - El umbral figura como `DECIDIDA` sin aprobación humana (`AGENTS.md`, regla 3: «El agente propone; no decide»).
- **Cómo reproducir:** ver la última fila de la «Batería reproducida» y `grep '"sin_soporte": true' extraido/eval/preguntas-v*.jsonl`.
- **Afecta a:** REQ-13, D4.4 y el criterio de 2.6.
- **Para cerrarlo:**
  - agregar al menos 8 preguntas `fuera` cercanas al dominio (otra materia de lenguaje, ortografía no tratada en el manual, la RAE sin manual, literatura) y vectorizarlas en la caché;
  - incluir en la prueba el ancla real de los casos de varios turnos;
  - recalibrar y registrar la distribución completa, el margen real y la tasa de error en cada lado;
  - marcar el umbral como `PROPUESTA` hasta que una persona lo apruebe.

  Si no hay un umbral con margen, no quitar los pasajes cuando la señal es dudosa (por ejemplo, entre 0,64 y 0,70): enviar los pasajes y dejar que decida el prompt.

### [MAYOR] A2.3.4 — Los marcadores todavía se le muestran al alumno y `[P1, P3]` deja la fuente en «ninguna»
- **Dónde:** `responder_pluma.py:476-477` (`texto_visible`) y `pedagogia.py:131` (`fuente_de`).
- **Qué pasa:**
  - Los dos regex solo aceptan `[P<n>]` exacto, pero el modelo también escribe listas.
  - En la medición real, C01 muestra al alumno «presenta **un solo verbo conjugado** [P1, (p. 90)]».
  - `texto_visible('Una oración simple [P1, P3].')` deja el texto igual, y `fuente_de` devuelve `Fuente: ninguna.` aunque se usó el material.
  - `[SIN SOPORTE]` (con espacio) también queda a la vista.
  - `[sin_soporte]` en minúsculas se borra del texto, pero `fuente_de` no lo reconoce (comparación sensible a mayúsculas).
  - El reemplazo deja «lo otro .» con un espacio antes del punto.
- **Cómo reproducir:**
  ```text
  python -I -c "import sys,os;sys.path.insert(0,os.getcwd());import responder_pluma as rp;from pedagogia import fuente_de;P=[{'page':5},{'page':93},{'page':90}];t='Una oración simple [P1, P3].';print(rp.texto_visible(t,P),'|',fuente_de(t,P,False))"
  # → Una oración simple [P1, P3]. | Fuente: ninguna.
  ```
- **Afecta a:** REQ-17, CHECK-17 y la «Atribución» de 2.6.
- **Para cerrarlo:**
  - un solo parser de marcadores, compartido por `texto_visible` y `fuente_de`, que acepte `[P1, P3]`, `[P1][P3]`, `[P 2]` y `[SIN SOPORTE]` sin distinguir mayúsculas, y que limpie los corchetes huérfanos;
  - pruebas con esas variantes y con el texto real de C01.

### [MENOR] A2.3.5 — DEC-25 no tiene un pendiente humano
DEC-25 está `PROPUESTA` en `decisiones.md:89`, pero `pendientes-humanos.md` no la nombra. Sin un H-xx que diga quién la aprueba y qué tiene que mirar, 2.5 puede quedar bloqueada indefinidamente. Hay que agregarla, junto con la aprobación del umbral de A2.3.3.

### [MENOR] A2.3.6 — Detalles de configuración y del juez
- `calcular_embeddings.py:49` sigue con `"x-goog-user-project": "agente-ai-tutor"` fijo.
- `etiquetar.py:18-19` y `:70` siguen con el proyecto y el modelo fijos (fuera del chat de esta fase).
- El juez recorta los pasajes a 400 caracteres (`medir_pedagogia.py:46`): parte de la «invención» que se le atribuye a C01 puede deberse a que el juez no vio el pasaje completo.

### [MENOR] A2.3.7 — Menores anteriores sin atender
A2.2.6 (v2 discrimina poco y `det or juez`), A2.1.7, A2.1.9, A2.1.10 y A2.1.14 siguen abiertos. Esta ronda no tocó esos archivos.

## Revisión del informe del ejecutor
- **«conducta nueva 9/10 · vieja 4/10 (camino=redactar, juez=llm)»:** es inexacto. El 9/10 cuenta como aciertos C04 y C10, que hacen lo contrario de la conducta esperada (A2.3.1). El «viejo» no es el prompt de `main` (A2.3.2).
- **«2.6 HECHA»** (`F2-informe.md:15` y `estado-fases.md:33`): no se sostiene. REQ-10 y REQ-12 fallan en el camino real.
- **«fuera ≤0,635 · soporte ≥0,703» y «margen ~0,03»:** es cierto para `consulta`, pero no para el ancla real de los casos de varios turnos (0,675) (A2.3.3).
- **«`[P#]` manda sobre `[SIN_SOPORTE]`; marcadores ocultos en `texto_visible`»:** es cierto para `[P#]` simple. Es falso en general: la propia medición (C01) muestra un marcador al alumno (A2.3.4).
- **Lo que comprobé y es exacto:**
  - 7/7 `--comprobar` (3 reejecutadas, sin cambios desde la ronda 2);
  - `PLUMA_REINTENTOS` en 0 por defecto en el chat (A2.2.5 cerrado), sin plazo largo, y la medición lo sube a 5;
  - el manifiesto ya no declara pasos falsos y registra el desfase;
  - `config` en los tres scripts pedidos (con el residuo de `:49`);
  - la medición sí pasa por `redactar`, con `pasajes_del_hilo`, el `hay_soporte` real y un bloque RAE simulado en C09;
  - C05 y C06 (fuera) cierran con `no_tengo_soporte` y sin inventar;
  - `quiz.py` no cambia;
  - `chat-ia/` no cambia.

## Pendientes humanos y decisiones
- **D1 (c):** está bien aplicada y es reproducible.
- **D3:** 0,95 se mantiene.
- **D4:** la política está en el código, pero su ejecución real falla en REQ-10 y REQ-12 (A2.3.1), y su verificación no es confiable (A2.3.2).
- **DEC-05:** esta fase no toca roles, la vista docente ni `chat-ia/`. No hay ninguna forma nueva de que el cliente elija su rol ni ninguna exposición nueva de textos de alumnos.
- **DEC-25:** es una propuesta razonable, pero falta la aprobación humana y un pendiente que la pida (A2.3.5). Hasta entonces, 2.5 queda `BLOQUEADO (decisión)`.
- **UMBRAL_SOPORTE:** está registrado como `DECIDIDA` por el ejecutor. Necesita aprobación humana (A2.3.3).
- **H-14 y H-15:** son suficientes para su alcance y todavía no tienen evidencia. No pertenecen a ninguna puerta de fase.
- Recomiendo agregar **H-16**: una persona del curso lee las 10 respuestas de `conducta-respuestas.json` con la conversación y el pasaje esperado, y marca acierto o fallo por REQ. Esa marca sería la evidencia de los CHECK-10 a CHECK-16.

## Instrucciones para la ronda de corrección
1. **A2.3.1:** corregir `es_seguimiento` y `ancla_del_hilo` (el `\b` de `expl[ií]cam` y los seguimientos que empiezan por «¿Y…?»). Agregar una prueba sin red con la caché que exija que el pasaje de `soporte` de E21–E25 llegue en `pasajes_del_hilo`, y que `evaluar.py` reporte esa cobertura.
2. **A2.3.2:**
   - darle al juez la conversación, los pasajes esperados, los pasajes completos y el bloque RAE;
   - penalizar «sin soporte cuando se esperaba explicar, pista o solución»;
   - comparar contra el prompt `PLUMA` y el `redactar` reales de `main`, con los mismos pasajes;
   - volver a medir los 10 casos y exigir acierto por REQ en `comprobar_pedagogia.py`;
   - corregir las cifras en `F2-informe.md` y `estado-fases.md`, y dejar 2.6 como PARCIAL mientras tanto.
3. **A2.3.3:** agregar 8 o más preguntas `fuera` cercanas al dominio, incluir en la prueba el ancla real de los casos de varios turnos y recalibrar con el margen real. Si no hay margen, no quitar los pasajes en la franja dudosa. Marcar el umbral como `PROPUESTA` y pedir su aprobación.
4. **A2.3.4:** usar un parser único de marcadores en `texto_visible` y `fuente_de` (listas, espacios y mayúsculas), con pruebas que incluyan el texto real de C01.
5. **A2.3.5:** agregar a `pendientes-humanos.md` la aprobación de DEC-25 y la del umbral, y, si se adopta, H-16.
6. Opcional: A2.3.6 y A2.3.7.

## Escalamiento
**Por qué no converge (tres rondas rechazadas en 2.6):**
- **Se corrige el caso nombrado, no la propiedad.** Cada ronda arregla exactamente el ejemplo que señaló la auditoría:
  - el umbral, para las 6 preguntas citadas;
  - el juez, para los dos patrones citados («declara sin soporte y responde» y «regla sin pasaje»).

  No se verifica la propiedad general: que Pluma explique, guíe o se abstenga según el material disponible.
- **El evaluador es ciego al dato decisivo.** La medición la diseña el mismo agente al que se evalúa, y el juez no recibe la pregunta del alumno ni el pasaje esperado. Así, un fallo de recuperación aparece como «abstención correcta».
- **Hay un defecto anterior, fuera del alcance escrito de 2.6, que domina el resultado.** `ancla_del_hilo` y `es_seguimiento` vienen de antes de la fase y ningún criterio los cubría. Pero con la política inyectada por el servidor y el prompt que condiciona la nomenclatura a los pasajes, ahora deciden si Pluma explica o se abstiene.
- **El criterio de 2.6 es cualitativo** («los casos muestran…») y sus CHECK se redefinieron como «acierto del juez». Eso convierte el cierre en un objetivo que se mueve con cada cambio del juez.

**Recomendación para la persona responsable:**
1. **Separar 2.6 en dos entregas:**
   - **2.6a (código):** mensajes con roles, pasajes delimitados, sin la frase fija, fuente por marcadores, reintento fuera del chat y corrección de `ancla_del_hilo`. Se cierra con pruebas deterministas sin red.
   - **2.6b (conducta):** se cierra con una revisión humana de las respuestas (H-16), con la conversación y el pasaje esperado a la vista, y no con un juez LLM diseñado por el ejecutor.
2. **Decidir explícitamente:**
   - si el servidor debe quitar los pasajes cuando el coseno queda bajo el umbral (riesgo: abstenciones falsas) o solo avisar al modelo;
   - si la nomenclatura «Estricto» del curso se aplica siempre o solo cuando aparece en los pasajes. El cambio de esta fase la debilitó sin medirla.
3. **Aprobar o rechazar DEC-25** para que 2.5 deje de estar en el limbo.
4. Si se prefiere no abrir otra ronda, se puede hacer merge de lo que está verde (2.1–2.4 y 2.6a) con 2.6b y 2.5 como pendientes declarados. Pero 2.6 no debe figurar como HECHA.

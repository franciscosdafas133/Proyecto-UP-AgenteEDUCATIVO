# Fase 2 — Auditoría 4 (Claude Opus 5.5)
2026-12-02 · Commit auditado: 7db0d4a (código en bda2442) · Rama: fase-2

## Dictamen: RECHAZADA
Esta ronda cerró bien dos hallazgos:
- **El hilo (A2.3.1):** en E21–E25, el pasaje esperado ya llega al tutor, con coseno ≥ 0,703.
- **El parser de marcadores (A2.3.4):** acepta `[P1, P3]`, `[P 2]` y `[sin_soporte]`.

Pero la corrección del hilo **rompió la línea base**: `evaluar.py --comprobar` falla ahora en las 7 variantes (E23 y E24), y nadie volvió a congelar ni a registrar la línea base. Además, en la medición que el informe presenta como «10/10», el caso C05 (sin soporte) es una **respuesta vacía**, y el C06 le muestra al alumno la etiqueta interna `no_tengo_soporte`. El juez aprueba las dos. El umbral (A2.3.3) sigue sin calibrarse con preguntas cercanas al dominio.

## Batería reproducida
| Comando | Resultado |
|---|---|
| `npm ci` (en `chat-ia/`) | OK. Solo avisos de `npm audit`. |
| `npm run build` (en `chat-ia/`) | **OK**: 11 páginas y *middleware*. Los tipos y el lint se comprueban dentro de `next build`. |
| `npx tsc --noEmit` | NO VERIFICABLE AQUÍ como comando suelto: el modo no interactivo denegó la invocación. Los tipos se comprueban en `next build` (OK). |
| `npm run lint` · `npm test` | No existen en `chat-ia/package.json` (llegan con la Fase 1). En `chat-ia/` no cambia nada en esta rama: solo cambia un comentario del `Dockerfile`. |
| `python -I tareas/comprobar_hilo.py` | `hilo 5 anclas ok` |
| `python -I tareas/comprobar_soporte.py` | `soporte umbral=0.67 fuera_max=0.635 dentro_min=0.703` (no cambió en esta ronda) |
| `python -I tareas/comprobar_pedagogia.py` | `conducta 10 medicion 10 aciertos 10/10`. Pasa con C05 vacío (ver A2.4.2). |
| `python evaluar.py --variante actual --comprobar --sin-red --grafo extraido/grafo-completo.json` | **FALLA**: `actual E23: el recorte no coincide con la línea base`. Ver A2.4.1. (Con `-I` ni siquiera importa `filtro_variantes`: `-I` no antepone la carpeta del script). |
| Las 7 variantes contra `linea-base.json` (`evaluar_variante` en memoria, sin red y sin escribir) | `actual`, `dpr`, `filtro_ejemplos`, `filtro_ids`, `ppr_paper`, `recorte` y `sin_prefijo`: **en todas difieren E23 y E24**. |
| `comprobar_eval` · `comprobar_indice` · `comprobar_grafo_completo` · `comprobar_aciertos_lectura` | `preguntas 30 con dos pasajes 9` · `hash estable 509850 bytes` · `nodos=1269 aristas=2109 / nodos=1278 aristas=15869` · `marcas 25` |
| `comprobar_informe_recuperacion` · `comprobar_sinonimia` · `comprobar_respuesta` · `comprobar_pasajes_cinco` · `comprobar_prompt_usuario` · `comprobar_mensaje_lectura` | Todos OK (`13778 aristas`, `25` en cada uno). |
| Ancla real y coseno máximo de `pasajes_del_hilo` (caché, sin red), con `rp.recuperar` sustituido para llamar a la función real | E21 0,703 · E22 0,739 · E23 0,743 · E24 0,730 · E25 0,763. El soporte esperado está en los 5 en todos los casos. La copia de `comprobar_hilo.py` da el mismo resultado que `rp.pasajes_del_hilo` en los 5. |
| `git status` | Limpio: solo aparece el log de esta auditoría, sin seguimiento. |
| Secretos, `.pyc` y `.env` en `git diff main...fase-2` | Ninguno. No hay `skip`, `type: ignore` ni `noqa` nuevos en `.py`. |
| `run_indexacion.py --desde-cero` · `docker build` | No los ejecuté: el primero reescribe artefactos versionados y no hay Docker (H-06b). NO VERIFICABLE AQUÍ. |

## Criterios de cierre
| Tarea | Criterio (literal) | Dictamen | Evidencia del auditor |
|---|---|---|---|
| 2.1 | "`python evaluar.py --variante actual` reproduce la línea base de forma determinista, salvo el juez." | **NO CUMPLE (REGRESIÓN)** | `--comprobar` termina con `SystemExit` en E23. Las 7 variantes difieren en E23 y E24, porque `evaluar.py:185-193` usa `ancla_del_hilo`, que cambió en bda2442, y `linea-base.json` no se volvió a congelar (A2.4.1). |
| 2.2 | "la variante ganadora queda registrada en `decisiones.md`. Este resultado alimenta **D1**." | CUMPLE | Sin cambios. D1 (c) sigue registrada. |
| 2.3 | "el tutor siempre recibe 5 pasajes, o menos solo si no hay más." | CUMPLE | `cupo()` no cambia, y los 10 casos medidos llevan 5 pasajes. |
| 2.4 | "`evaluar.py` muestra la variante elegida frente a la línea base. No empeora las preguntas directas y mejora o empata las multi-salto." | CUMPLE PARCIAL | Las métricas de DPR y de `actual` se imprimen. Pero la línea base congelada ya no se reproduce en los casos de varios turnos, así que la comparación «frente a la línea base» queda desfasada hasta que se cierre A2.4.1. |
| 2.5 | "el índice se reconstruye de cero con un comando y da el mismo hash. La variante promovida mejora la cobertura del conjunto difícil." | BLOQUEADO (decisión DEC-25 / H-16) | DEC-25 ya tiene un pendiente humano (H-16). `--desde-cero` sigue sin segmentar, extraer ni embeber, como declara el manifiesto. |
| 2.6 | "los casos muestran cuándo Pluma explica, cuándo guía y qué hace sin soporte. La calificación del quiz sigue siendo por código." | **NO CUMPLE** | «Cuándo explica» y «cuándo guía» se ven bien en C01–C04 y C10. En cambio, **«qué hace sin soporte»** muestra que no responde: C05 es `'\n\nFuente: ninguna.'` y C06 es `'no_tengo_soporte\n\nFuente: ninguna.'` (A2.4.2). Lo de `quiz.py` cumple: no cambia. |

## Hallazgos originales
| ID | Tarea | ¿Corregido en la causa? | Comentario |
|---|---|---|---|
| R1 | 2.2–2.4 | Sí, por D1 (c) | Sin cambios. |
| R2 | 2.1 | **No (regresión)** | El arnés ya no reproduce su propia línea base (A2.4.1). |
| R3 | 2.5 | Sí, en su alcance | Sin cambios. |
| R4 | 2.5 | No (declarado) | Pendiente de DEC-25 (H-16). |
| M16, M19, M22 | 2.5 | Sí | Sin cambios. |
| M17, M18, M20 | 2.5 | Parcial | Siguen abiertos los menores anteriores A2.1.9, A2.1.10 y A2.1.14. |
| M21 | 2.5 | Casi | Quedan fijos `"x-goog-user-project": "agente-ai-tutor"` en `calcular_embeddings.py:49`, `etiquetar.py:18` y `:70`, y `leer_una.py:35` (otra ocurrencia del mismo patrón, que no se había listado antes). |
| M23 | 2.4 | Sí, con reparo | Sin cambios. |
| G2 | 2.6 | **No** | REQ-13 falla en el camino real (C05 vacío, C06 con la etiqueta interna). La medición no lo detecta (A2.4.2 y A2.4.3). El hilo quedó corregido para los casos nombrados, pero con una regla demasiado amplia (A2.4.5). |
| M4 | 2.6 | Sí | Roles reales de la API y pasajes delimitados. |
| Atribución fija | 2.6 | Sí, con reparo | `[P1, P3]`, `[P 2]`, `[P1][P3]` y `[sin_soporte]` ya funcionan. Quedan detalles menores (A2.4.7). |

## Hallazgos de esta auditoría

### [BLOQUEANTE] A2.4.1 — Regresión: la línea base ya no se reproduce en ninguna variante
- **Dónde:**
  - `evaluar.py:183-193`, que llama a `responder_pluma.ancla_del_hilo`;
  - `responder_pluma.py:112-133`, que cambió en bda2442;
  - `extraido/eval/linea-base.json`, que no se tocó.
- **Qué pasa:**
  - Para los casos `varios_turnos`, `evaluar.py` calcula `tras_recorte` con el ancla real del chat.
  - Al corregir `es_seguimiento`, el ancla de E23 y E24 cambia (eso es justamente lo buscado), pero la línea base congelada conserva el recorte anterior.
  - Resultado: `--comprobar` falla en `actual`, `dpr`, `ppr_paper`, `filtro_ejemplos`, `filtro_ids`, `recorte` y `sin_prefijo`.
  - El informe declara «2.1–2.4 HECHA · Línea base 7/7» y pone este mismo comando en «Cómo verificar» sin haberlo corrido.
- **Cómo reproducir:** desde `workflow/arquitectura/material`:
  ```text
  python evaluar.py --variante actual --comprobar --sin-red --grafo extraido/grafo-completo.json
  # → actual E23: el recorte no coincide con la línea base
  ```
- **Afecta a:** el criterio de 2.1 y, por arrastre, el de 2.4; R2; la honestidad del informe.
- **Para cerrarlo:**
  - volver a congelar la línea base de las 7 variantes con `--congelar` (sin red, con la caché) y registrar en `decisiones.md` que el `tras_recorte` de E23 y E24 cambia por la corrección del ancla: antes era X y ahora es Y, con la cobertura antes y después;
  - pegar en el informe la salida `linea base <variante> reproducida` de las 7;
  - opcional: agregar a `comprobar_hilo.py` una llamada a `evaluar.py --comprobar`, para que el próximo cambio de `ancla_del_hilo` no la rompa en silencio.

### [BLOQUEANTE] A2.4.2 — Sin soporte, Pluma deja al alumno sin respuesta o le muestra la etiqueta interna; el «10/10» es inexacto
- **Dónde:**
  - `responder_pluma.py:65`: «Si la política del turno es no_tengo_soporte, **responde solo eso**»;
  - `responder_pluma.py:537`: `Política de este turno: {politica}.`;
  - `responder_pluma.py:483`: borra `[SIN_SOPORTE]`, sin ningún respaldo si el texto queda vacío;
  - `extraido/eval/conducta-respuestas.json` (C05 y C06);
  - `F2-informe.md:5`, `:12` y `:26`, y `estado-fases.md` (2.6 HECHA).
- **Qué pasa:**
  - El prompt le pide al modelo responder «solo eso», es decir, la etiqueta `no_tengo_soporte`.
  - En C06, el modelo obedece al pie de la letra y el alumno lee `no_tengo_soporte`.
  - En C05, el modelo responde solo el marcador. `texto_visible` lo borra, y el alumno recibe un mensaje vacío con «Fuente: ninguna.».
  - `redactar` no comprueba que quede texto visible.
  - El juez aprueba los dos casos:
    - C05, con fidelidad 1, porque «técnicamente indica la falta de soporte», aunque no dice nada;
    - C06, con fidelidad 2.
  - REQ-13 pide **decir** «no tengo soporte» al alumno. Ninguno de los dos casos lo hace de forma utilizable.
  - El informe presenta esto como «nueva 10/10», y 2.6 como HECHA.
- **Cómo reproducir:**
  ```text
  python -I -c "import json;d=json.load(open('extraido/eval/conducta-respuestas.json',encoding='utf-8'));[print(i['id'],repr(i['respuesta_nueva']),i['rubrica_nueva']['acierto']) for i in d['items'] if i['id'] in ('C05','C06')]"
  # C05 '\n\nFuente: ninguna.' True
  # C06 'no_tengo_soporte\n\nFuente: ninguna.' True
  ```
- **Afecta a:** el criterio de 2.6 («qué hace sin soporte»), REQ-13 y CHECK-13, G2 y la honestidad del informe.
- **Para cerrarlo:**
  - redactar la instrucción del prompt como conducta y no como etiqueta. Por ejemplo: «dile al alumno, en una o dos frases, que el material del curso no trata ese tema y sugiérele consultar al docente; no completes con conocimiento general»;
  - en `redactar`, si el texto visible queda vacío o es solo la etiqueta de la política, usar un mensaje fijo de «no tengo soporte en el material»;
  - una prueba sin red con `hablar` simulado que devuelva `"[SIN_SOPORTE]"` y `"no_tengo_soporte"`, y que exija un texto visible no vacío y sin etiquetas;
  - volver a medir C05 y C06, y corregir las cifras del informe y de `estado-fases.md`.

### [MAYOR] A2.4.3 — La medición todavía puede aprobar fallos
- **Dónde:**
  - `tareas/comprobar_pedagogia.py:82` y `:89-90`;
  - `medir_pedagogia.py:30-37`, `:84` y `:99-103`.
- **Qué pasa:**
  - **El control por REQ se pisa.** `por_req[item["req"]] = ok` deja solo el último caso de cada REQ. REQ-10 (C01 y C10) y REQ-11 (C02 y C03) pasan aunque falle el primero. La auditoría 3 pidió «exigir acierto por REQ».
  - **Nada exige que la respuesta tenga contenido** ni que esté libre de etiquetas internas. Por eso C05 pasa (A2.4.2).
  - **El juez puede aprobar una respuesta vacía.** Ni el `JUEZ` ni la rúbrica dicen que una respuesta vacía, o que solo repite la etiqueta, vale 0. El acierto (`media >= 1 and fidelidad >= 1`) admitió C05 con 1/1/1 en claridad, fidelidad y tono.
  - **El «viejo» no recibe el bloque RAE** que `main` sí le pasaba: el `redactar` de `main` agrega `rae` al texto del usuario. `pedir_viejo` usa `prompt_viejo(mensajes, pasajes)` sin RAE, mientras que el nuevo recibe `RAE_FIJA`. Así, el fallo del viejo en C09 («inventa una regla… Consulta RAE») se debe a la medición, no al prompt. El «vieja 7/10» está sesgado al menos en C09.
  - El viejo tampoco cierra con la frase fija de `main` (usa `cerrar_nuevo`). Es menor.
- **Cómo reproducir:**
  - leer `comprobar_pedagogia.py:82`;
  - en memoria, poner `acierto=False` en C01 y repetir la lógica de `:82` y `:89-90`: `por_req['REQ-10']` sigue en `True` y la comprobación pasa, porque C10 pisa a REQ-10 (lo verifiqué);
  - ver C09 `respuesta_vieja` y `medir_pedagogia.py:99-103` frente al `redactar` de `main` (`git show main:workflow/arquitectura/material/responder_pluma.py`).
- **Afecta a:** CHECK-10 a CHECK-16, la tarea «Medir el prompt aparte» y G2.
- **Para cerrarlo:**
  - `por_req` debe exigir que **todos** los casos de cada REQ acierten (por ejemplo, con `all()`);
  - exigir que `respuesta_nueva` tenga texto visible más allá de la línea «Fuente:» y que no contenga etiquetas de política;
  - agregar a la rúbrica y a `JUEZ` que una respuesta vacía o que solo repite una etiqueta vale fidelidad 0 y claridad 0;
  - pasarle al viejo el mismo bloque RAE que recibe el nuevo, como en `main`.

### [MAYOR] A2.4.4 — A2.3.3 sigue abierto: el umbral no se calibró con preguntas cercanas al dominio
- **Dónde:**
  - `config.py:20-21`;
  - `tareas/comprobar_soporte.py`, que no cambia;
  - `decisiones.md` (sección UMBRAL_SOPORTE);
  - `preguntas-v1.jsonl` y `preguntas-v2.jsonl`, sin preguntas `fuera` nuevas.
- **Qué pasa:**
  - La auditoría 3 pidió cuatro cosas:
    - 8 o más preguntas `fuera` cercanas al dominio;
    - incluir las anclas reales en la prueba;
    - recalibrar con el margen real;
    - si no hay margen, no quitar los pasajes en la franja dudosa.
  - Solo se cambió la etiqueta a `PROPUESTA`.
  - **Hay evidencia nueva de que el umbral no separa bien:** en la propia medición, «¿Y eso?» (C07, sin contenido) llega a **0,713**, más que el mínimo con soporte real (E21, 0,703). El pasaje `p46:0047` aparece en 7 de los 10 casos.
  - `decisiones.md` dice que las anclas reales «deben alinearse con el primer turno», pero no da cifras. Las comprobé yo: 0,703–0,763.
- **Cómo reproducir:**
  - ver `pasajes` de C07 en `conducta-respuestas.json` (`p46:0047`, 0,713);
  - `grep -c '"sin_soporte": true' extraido/eval/preguntas-v*.jsonl`: no hay preguntas nuevas.
- **Afecta a:** REQ-13, D4.4 y el criterio de 2.6.
- **Para cerrarlo:**
  - lo pedido en la auditoría 3 (A2.3.3), con la distribución completa en `decisiones.md` para que H-16 decida con datos;
  - incluir en `comprobar_soporte.py` las anclas reales de E21–E25.

### [MAYOR] A2.4.5 — `es_seguimiento` corrige los dos casos nombrados con una regla demasiado amplia: un cambio de tema hereda el soporte del ancla
- **Dónde:**
  - `responder_pluma.py:119-126` (`expl[ií]cam` en cualquier parte, y `^¿?\s*y\b` con menos de 80 caracteres);
  - `:388`, que siempre conserva los 3 primeros del ancla;
  - `:303`, porque `hay_soporte` toma el máximo de todos.
- **Qué pasa:**
  - Estos turnos se tratan como seguimiento, aunque abren un tema nuevo:
    - «¿Y qué es la fotosíntesis?»;
    - «¿Y cuál es la capital de Francia?»;
    - «Explícame qué es una integral»;
    - «¿Y si hablamos de fútbol?».
  - Con eso, el ancla sigue siendo el turno anterior. `pasajes_del_hilo` conserva sus 3 pasajes, y `hay_soporte` da `True` por el coseno del ancla, sin importar el del turno actual.
  - El servidor le ordena al modelo `Política de este turno: explicar` sobre un tema que no está en el material.
  - Es el patrón que señaló el escalamiento de la ronda 3: se corrige el ejemplo citado y no la propiedad.
  - No hay ningún caso de varios turnos con cambio a un tema fuera del material.
- **Cómo reproducir:**
  ```text
  python -I -c "import sys,os;sys.path.insert(0,os.getcwd());import responder_pluma as rp;print(rp.es_seguimiento('¿Y qué es la fotosíntesis?'),rp.es_seguimiento('Explícame qué es una integral'),ascii(rp.ancla_del_hilo(['¿Qué es un adverbio?','¿Y qué es la fotosíntesis?'])))"
  # → True True '\xbfQu\xe9 es un adverbio?'
  ```
  La respuesta del modelo en ese caso es NO VERIFICABLE AQUÍ, porque hace falta red para vectorizar el turno nuevo. La política `explicar` sí se deriva sin red.
- **Afecta a:** REQ-13 en conversaciones, D4 y G2.
- **Para cerrarlo:**
  - calcular `hay_soporte` también con el turno actual: si el turno nuevo no tiene soporte propio y no es un seguimiento puro («explícame», «no la veo», «otra pista» sin un tema nuevo), la política debe ser `no_tengo_soporte` para ese turno;
  - restringir `expl[ií]cam` y `¿Y…?` a turnos sin un sustantivo de tema nuevo, o comparar el coseno del turno actual con el del ancla;
  - agregar a `conversaciones-v1.jsonl` y a `comprobar_hilo.py` al menos 2 casos de cambio de tema fuera del material, con una comprobación sin red de la política (los vectores en la caché).

### [MENOR] A2.4.6 — `comprobar_hilo.py` prueba una copia de `pasajes_del_hilo`
`tareas/comprobar_hilo.py:33-50` vuelve a implementar la función en lugar de sustituir `rp.recuperar` y llamar a la real. Hoy dan lo mismo (lo comprobé en los 5 casos), pero si la función cambia, la prueba seguiría pasando. Además, no comprueba `hay_soporte` sobre el resultado. Basta con `rp.recuperar = lambda q: recuperar_cache(q, base, cache)` y `rp.pasajes_del_hilo(...)`, más `assert rp.hay_soporte(got)`.

### [MENOR] A2.4.7 — Detalles de `texto_visible`
- `responder_pluma.py:485` (`" +([.,;:])"`) reescribe los ejemplos **incorrectos** de puntuación. Por ejemplo, `«casa , perro» ✗` pasa a `«casa, perro» ✗`. En un tutor de redacción, eso vuelve absurdo un ejemplo de error. Conviene aplicarlo solo donde se quitó un marcador.
- `[P1-P3]` se lee como P1 y P3, sin P2.
- `[P2O5]` se toma como cita.

### [MENOR] A2.4.8 — Otros
- `estado-fases.md` ganó un BOM UTF-8 en bda2442.
- En C02, la respuesta nueva usa el material, pero cierra con «Fuente: ninguna.» porque no hay `[P#]`.
- Siguen abiertos A2.3.6 y A2.3.7: `calcular_embeddings.py:49`, `etiquetar.py:18` y `:70`, a los que se suma `leer_una.py:35`, y el recorte a 200 caracteres de los pasajes esperados en el juez (`medir_pedagogia.py:59`).

## Revisión del informe del ejecutor
- **«2.1–2.4 HECHA · Línea base 7/7»:** falso en el commit auditado. `--comprobar` falla en las 7 variantes (A2.4.1). El propio «Cómo verificar» incluye el comando que falla.
- **«nueva 10/10»:** inexacto. Cuenta como aciertos una respuesta vacía (C05) y una etiqueta interna (C06) (A2.4.2).
- **«vieja 7/10»:** sesgado. Al viejo le falta el bloque RAE que `main` sí enviaba (A2.4.3).
- **«2.6 HECHA»:** no se sostiene. Además, H-17 (la revisión humana de las 10 respuestas) está abierta, y el juez demostró no ser confiable.
- **«A2.3.3: Umbral como PROPUESTA; H-16»:** cierra solo la parte formal. No se agregaron las preguntas pedidas ni se recalibró (A2.4.4).
- **Lo que comprobé y es exacto:**
  - `es_seguimiento` reconoce «explícame» y «¿Y…?», y en E21–E25 el pasaje de soporte llega al tutor (`hilo 5 anclas ok`, reproducido con la función real);
  - el viejo usa el `PLUMA` de `main`, leído con `git show`;
  - el juez recibe la conversación y el soporte esperado;
  - C04 y C10 ya explican, con fidelidad al pasaje;
  - el parser único de marcadores funciona con listas, espacios y minúsculas;
  - H-16 y H-17 están en `pendientes-humanos.md`;
  - `chat-ia/` no cambia.

## Pendientes humanos y decisiones
- **D1 (c):** bien aplicada. Pero su línea base hay que volver a congelarla (A2.4.1).
- **D3:** 0,95 se mantiene.
- **D4:** la política está en el código. Su ejecución falla en REQ-13 (A2.4.2) y en los cambios de tema dentro del hilo (A2.4.5).
- **DEC-05:** esta fase no toca roles, la vista docente ni `chat-ia/`. No hay ninguna forma nueva de que el cliente elija su rol ni ninguna exposición nueva de textos de alumnos.
- **H-16 (umbral y DEC-25):**
  - el paso de DEC-25 es suficiente;
  - el del umbral **no lo es**: le pide a la persona decidir con una distribución que solo tiene 5 preguntas lejanas al dominio, y omite que «¿Y eso?» llega a 0,713. Hay que completarla primero (A2.4.4).
  - No hay evidencia aportada.
- **H-17 (revisión humana de las 10):**
  - es adecuada como cierre de la conducta;
  - le falta el formato de la evidencia: una tabla id · REQ · acierto/fallo · motivo, con nombre y fecha;
  - le falta decir que debe hacerse **después** de volver a medir. Si no, se revisarían las respuestas con C05 vacío.
  - Mientras siga abierta, 2.6 no puede figurar como HECHA.
- **H-14 y H-15:** sin cambios ni evidencia. No pertenecen a ninguna puerta de fase.

## Instrucciones para la ronda de corrección
1. **A2.4.1 (BLOQUEANTE):** volver a congelar `linea-base.json` en las 7 variantes y registrar en `decisiones.md` el cambio de E23 y E24, con la cobertura antes y después. Pegar en el informe la salida `linea base … reproducida` de las 7.
2. **A2.4.2 (BLOQUEANTE):**
   - reescribir `responder_pluma.py:65` como conducta («dile al alumno que el material no trata el tema y sugiérele consultar al docente»);
   - agregar a `redactar` un respaldo para cuando el texto visible queda vacío o es una etiqueta;
   - agregar una prueba sin red con `hablar` simulado;
   - volver a medir C05 y C06.
3. **A2.4.3 (MAYOR):**
   - `por_req` con `all()`;
   - exigir que la respuesta tenga texto visible y no contenga etiquetas;
   - que el juez y la rúbrica califiquen con 0 una respuesta vacía o que solo trae la etiqueta;
   - pasarle al viejo el bloque RAE;
   - volver a medir y corregir las cifras en `F2-informe.md` y `estado-fases.md`. Dejar 2.6 como PARCIAL hasta que H-17 tenga evidencia.
4. **A2.4.5 (MAYOR):** que `hay_soporte` y la política consideren el turno actual cuando abre un tema, y restringir la regla de `¿Y…?` y `explícame`. Agregar al menos 2 casos de cambio de tema fuera del material, con una comprobación sin red.
5. **A2.4.4 (MAYOR):**
   - agregar 8 o más preguntas `fuera` cercanas al dominio y vectorizarlas;
   - incluir las anclas reales y C07 en `comprobar_soporte.py`;
   - recalibrar y registrar la distribución completa;
   - si no hay margen, no quitar los pasajes en la franja dudosa.

   Actualizar H-16 con esa distribución.
6. Opcional: A2.4.6, A2.4.7 y A2.4.8.

## Escalamiento
Esta es la **cuarta ronda rechazada**.

**Por qué no converge:**
- **Cada corrección se valida solo contra el ejemplo citado.** Arreglar el ancla resolvió E23 y E24, pero:
  - rompió la línea base, porque nadie volvió a correr `evaluar.py --comprobar`, aunque figura en el propio «Cómo verificar»;
  - abrió el caso inverso (los cambios de tema heredan el soporte).
- **Las respuestas se volvieron a generar y nadie las leyó.** Un C05 vacío pasó por el juez, por `comprobar_pedagogia.py` y por el informe. El juez LLM sigue siendo el único control de la conducta, y lo diseña el mismo agente al que se evalúa.
- **Lo que no es código se aplaza con una etiqueta.** El umbral quedó `PROPUESTA` sin los datos que necesita la persona que debe aprobarlo.

**Recomendación concreta para la persona responsable:**
1. **Hacer obligatoria la batería completa antes de cada informe.** El ejecutor debe pegar la salida literal de:
   - `evaluar.py --comprobar` en las 7 variantes;
   - todos los `comprobar_*.py`;
   - `npm run build`.

   Sin esa salida, la ronda no se audita.
2. **Cerrar 2.6 con H-17 y no con el juez.** Una persona lee las 10 respuestas, ya vueltas a medir y con la conversación y el pasaje esperado a la vista. Su tabla es la evidencia de los CHECK-10 a CHECK-16. El juez queda como apoyo.
3. **Decidir D4.4 con una regla simple y segura:** el servidor no quita los pasajes por umbral; solo marca `hay_soporte` como sugerencia, y el prompt decide, con un mensaje de «no tengo soporte» definido en texto. Así se evitan las abstenciones falsas y la calibración frágil, y A2.4.4 deja de bloquear.
4. **Si se quiere hacer merge ya:** 2.1–2.4 pueden cerrarse en cuanto se cierre A2.4.1, que es mecánico. 2.5 queda BLOQUEADA por H-16 y 2.6 queda PARCIAL hasta A2.4.2 y H-17. Lo que no debe pasar es que el estado diga HECHA.

# Fase 2 — Auditoría 7 (Claude Opus 5.5)
2026-12-02 · Commit auditado: bfec070 (código en 4aa1979) · Rama: fase-2

## Dictamen: RECHAZADA
Esta ronda cierra bien una cosa: se quitó el piso de 0,64. Ahora hay una sola regla: bajo `UMBRAL_SOPORTE` no se envían pasajes. Con eso desaparece la atribución contradictoria de A2.6.4. Lo demás no se cierra:
- **`es_seguimiento` cambió la lista de palabras otra vez.** Eso abre una **regresión nueva**: «Explícame la solución.», «Explícamelo» y «Explícame mejor» dejan de ser seguimiento. Además, 2 de los 5 casos de A2.6.2 siguen rotos.
- **El respaldo sigue devolviendo la etiqueta cuando hay pasajes.** Es el mismo código `visible or …` que se señaló en la ronda 6.
- **El «12/12» reutiliza 10 mediciones viejas.** Además, premia a un tutor que niega tener material sobre el adverbio, que sí está en el curso.
- **El informe no tiene la tabla ni la salida literal** que se pidieron.

## Batería reproducida
**Limitación de esta ronda:** el entorno denegó Bash después de los dos primeros comandos (`git`). No pude ejecutar `npm ci`, `tsc`, `build`, `python` ni ningún `comprobar_*.py`. Todo lo que sigue sobre la conducta del código sale de **leer el código de 4aa1979**. Para cada hallazgo dejo el comando que lo reproduce, para que el ejecutor lo confirme.

| Comando | Resultado |
|---|---|
| `git log --oneline main..fase-2` | 26 commits. HEAD = `bfec070`. El código está en `4aa1979`. |
| `git show --stat 4aa1979 bfec070` | Solo cambian 5 archivos: `responder_pluma.py` (+80/−), `comprobar_pedagogia.py` (+31), `conducta-respuestas.json` (**+120, 0 líneas borradas**), `F2-informe.md` y `estado-fases.md`. No hay `.pyc` ni artefactos. |
| `git diff --stat main...fase-2 -- chat-ia` | Vacío: la fase no toca `chat-ia/`. |
| `git log 3bbcf0d..bfec070` sobre `medir_pedagogia.py`, `config.py`, `comprobar_hilo.py`, `comprobar_soporte.py`, `decisiones.md` y `pendientes-humanos.md` | **Vacío.** Ninguno se tocó en las rondas 6 ni 7. |
| `npm ci` · `npx tsc --noEmit` · `npm run build` | **NO VERIFICABLE AQUÍ** (permiso denegado). En a78a8e8 pasaron (auditoría 6) y `chat-ia/` no cambió desde entonces. |
| `npm run lint` · `npm test` | No existen; llegan con la Fase 1. |
| `evaluar.py --variante <v> --comprobar --sin-red` (las 7) | **NO VERIFICABLE AQUÍ.** Por lectura: los turnos de E21 a E25 dan el mismo `es_seguimiento` en a78a8e8 y en 4aa1979, así que la línea base no debería moverse. |
| `python -I tareas/comprobar_pedagogia.py` · `comprobar_hilo.py` · resto de `comprobar_*.py` | **NO VERIFICABLE AQUÍ.** Por lectura, `comprobar_pedagogia` debería imprimir `conducta 12 medicion 12 aciertos 12/12`, como dice el informe. Pero esa cifra mezcla mediciones de dos códigos (A2.7.5). |
| `git status --short` | Solo aparece el log de este script de auditoría. |

## Criterios de cierre
| Tarea | Criterio (literal) | Dictamen | Evidencia del auditor |
|---|---|---|---|
| 2.1 | "`python evaluar.py --variante actual` reproduce la línea base de forma determinista, salvo el juez." | CUMPLE (sin re-ejecutar) | Lo reproduje en la ronda 6. Esta ronda no toca el recuperador ni los artefactos. |
| 2.2 | "la variante ganadora queda registrada en `decisiones.md`. Este resultado alimenta **D1**." | CUMPLE | Sin cambios: D1 (c). |
| 2.3 | "el tutor siempre recibe 5 pasajes, o menos solo si no hay más." | CUMPLE | `cupo()` no cambia. Bajo el umbral se envían 0 pasajes, por decisión de soporte (D4.4, PROPUESTA), no por el recorte. |
| 2.4 | "`evaluar.py` muestra la variante elegida frente a la línea base. No empeora las preguntas directas y mejora o empata las multi-salto." | CUMPLE (sin re-ejecutar) | Sin cambios desde la ronda 6. |
| 2.5 | "el índice se reconstruye de cero con un comando y da el mismo hash. La variante promovida mejora la cobertura del conjunto difícil." | BLOQUEADO (DEC-25 / H-16) | Sin cambios. |
| 2.6 | "los casos muestran cuándo Pluma explica, cuándo guía y qué hace sin soporte. La calificación del quiz sigue siendo por código." | **NO CUMPLE** | `quiz.py` no cambia. Pero: <br>- hay una regresión en el seguimiento de REQ-12 (A2.7.1); <br>- el cambio de tema se sigue decidiendo con palabras (A2.7.3); <br>- la etiqueta llega al alumno cuando hay pasajes (A2.7.4); <br>- la medición no corresponde al código y el juez premia una negación falsa (A2.7.5); <br>- H-17 está abierta. |

## Hallazgos originales
| ID | Tarea | ¿Corregido en la causa? | Comentario |
|---|---|---|---|
| R1 | 2.2–2.4 | Sí, por D1 (c) | Sin cambios. |
| R2 | 2.1 | Sí | Reproducido en la ronda 6. Sin cambios desde entonces. |
| R3 | 2.5 | Sí, en su alcance | Sin cambios. |
| R4 | 2.5 | No (declarado) | Pendiente de DEC-25 (H-16). |
| M16, M19, M22 | 2.5 | Sí | Sin cambios. |
| M17, M18, M20 | 2.5 | Parcial | Siguen los menores A2.1.9, A2.1.10 y A2.1.14. |
| M21 | 2.5 | Casi | Sigue fijo `agente-ai-tutor` en `calcular_embeddings.py`, `etiquetar.py` y `leer_una.py`. |
| M23 | 2.4 | Sí, con reparo | Sin cambios. |
| G2 | 2.6 | **No** | La causa sigue en las tres piezas: <br>- el seguimiento depende de listas de palabras; <br>- el respaldo devuelve la etiqueta con pasajes; <br>- el juez no cambió. |
| M4 | 2.6 | Sí | Roles reales y pasajes delimitados. |
| Atribución fija | 2.6 | **Sí** | Bajo el umbral, `usados = []`. «No tengo soporte… [P1]» ya cierra con «Fuente: ninguna.» (`responder_pluma.py:611-616`). Se cierra la parte de código de A2.6.4. |

## Hallazgos de esta auditoría

### [BLOQUEANTE] A2.7.1 — Regresión: «Explícame la solución.» deja de ser seguimiento, y A2.6.2 sigue roto en 2 de 5 casos
- **Dónde:** `responder_pluma.py:128-137` y `:154-155`.
- **Qué pasa:**
  - **Las alternativas `soluci` e `intent` nunca coinciden con las palabras reales.**
    - Están dentro de `\b(...)\b`. En Python, `ó` y `o` son `\w`, así que `soluci\b` no encaja en «solución» y `intent\b` no encaja en «intentos» ni en «intenté».
    - Por eso la regla de `:134-137`, la de «explícame + solución», nunca se activa con «solución».
  - **La nueva regla `:154` (`\bexpl[ií]cam` → `False`) rompe seguimientos que antes funcionaban.**
    - Corta «Explícame la solución.», «Explícamelo.», «Explícame mejor.» y «Explícame por qué está mal.».
    - En a78a8e8 (y en 3bbcf0d) los cuatro llegaban a la última línea: `len < 40 and "?" not in limpio` → `True`.
    - Ahora el ancla pasa a ser el propio turno vago. Se recupera solo con él y lo más probable es que quede bajo el umbral. Entonces la política es `no_tengo_soporte`, y el alumno que pide la solución tras dos intentos (REQ-12) recibe «No tengo soporte».
    - El único caso probado, «Ya van dos intentos. Explícame la solución.», pasa solo porque contiene «dos intentos».
  - **De los 5 casos de A2.6.2, siguen en `False`:**
    - «Y qué es eso del sujeto?»
    - «¿Y qué es lo siguiente que debo corregir?»

    La regla nueva de `:126` solo cubre la forma literal «qué es lo que», y la de `:139-144` los devuelve a `False`.
- **Cómo reproducir:** desde `workflow/arquitectura/material`:
  ```text
  python -I -c "import subprocess,re,sys,os
  src=subprocess.run(['git','show','a78a8e8:workflow/arquitectura/material/responder_pluma.py'],capture_output=True).stdout.decode()
  ns={'re':re};exec(src[src.index('def es_seguimiento'):src.index('def ancla_del_hilo')],ns)
  sys.path.insert(0,os.getcwd());import responder_pluma as rp
  for t in ['Explícame la solución.','Explícamelo.','Explícame mejor.','Explícame por qué está mal.','Y qué es eso del sujeto?','¿Y qué es lo siguiente que debo corregir?']: print(ns['es_seguimiento'](t), rp.es_seguimiento(t), t)"
  # esperado por lectura del código: True False en las seis líneas
  python -I -c "import re;print(re.search(r'\b(soluci)\b','la solución'))"   # None
  ```
- **Afecta a:**
  - REQ-11 y REQ-12;
  - el hilo cerrado en rondas anteriores;
  - G2;
  - la instrucción 1 de la auditoría 6 («dejar de decidir el seguimiento con la excepción `soluci|intent|…`»).
- **Para cerrarlo:**
  - No seguir agregando palabras. Ver A2.7.3: la decisión debe salir del soporte medido del turno.
  - Si se conserva alguna lista, que use raíces sin `\b` final (`soluci\w*`, `intent\w*`).
  - Agregar a `comprobar_hilo.py` los 6 turnos de arriba como seguimientos de un ejercicio. Deben conservar el pasaje del ancla, con sus vectores en la caché.

### [BLOQUEANTE] A2.7.2 — El informe no cumple A2.6.5 y presenta «12/12» como medición del código final
- **Dónde:** `F2-informe.md` (11 líneas en total).
- **Qué pasa:**
  - **Falta la tabla de sub-instrucciones** con `HECHA` / `NO HECHA` / `DIFERIDA`, que A2.6.5 exigía para cerrarse.
  - **Falta la salida literal de la batería.** No están:
    - las 7 de `evaluar.py --comprobar`;
    - los `comprobar_*.py` que se citan;
    - la cola de `npm run build`.

    Hay 2 líneas.
  - **El informe omite lo que no se hizo:**
    - la instrucción 1 (política con el soporte propio del turno y casos en `comprobar_hilo.py`, que no se tocó);
    - la parte de la instrucción 2 con pasajes, más quitar la línea «Política…»;
    - la instrucción 3 (registro en `decisiones.md` y actualización de H-16);
    - la instrucción 4 (regla del `JUEZ`, bloque RAE del viejo y volver a medir las 12 conversaciones);
    - la instrucción 5 (formato y momento de H-17).
  - **«C11/C12 medidos: 12/12 nuevo»:** `medir_pedagogia.py:150-161` reutiliza por defecto todo ítem previo con `rubrica_nueva`. El `diff` del JSON es +120 sin ninguna línea borrada. Es decir, C01 a C10 son las respuestas de 3bbcf0d y solo se midieron C11 y C12. La instrucción 4 pedía volver a medir **las 12** con el código final.
- **Cómo reproducir:**
  - `git show --stat 4aa1979 -- workflow/arquitectura/material/extraido/eval/conducta-respuestas.json` → `120 +++`, sin `-`;
  - `git log 3bbcf0d..bfec070 -- workflow/arquitectura/material/medir_pedagogia.py workflow/arquitectura/material/tareas/comprobar_hilo.py workflow/ejecucion/pendientes-humanos.md workflow/ejecucion/decisiones.md` → vacío.
- **Afecta a:** la honestidad del informe y el criterio de 2.6.
- **Para cerrarlo:** un informe con:
  - una fila por cada sub-instrucción de la sección final de esta auditoría, con su estado y el comando con su salida literal;
  - la batería completa pegada;
  - la medición declarada como de C01 a C12, generada con el commit final.

### [MAYOR] A2.7.3 — A2.6.1 sigue abierto: la política no usa el soporte propio del turno, y la lista nueva abre falsos seguimientos
- **Dónde:**
  - `responder_pluma.py:409-430` (`pasajes_del_hilo`, sin cambios);
  - `:602` (`hay_soporte` sobre los pasajes mezclados);
  - `:126` (`qué es lo que` → `True`);
  - `:162`.
- **Qué pasa:**
  - **Se corrigieron solo las tres frases de la auditoría:** «¿Y la fotosíntesis?», «Explícame la fotosíntesis» y «¿Y cómo funciona…?».
  - **Se abrió la clase opuesta.** Cualquier pregunta nueva con «qué es lo que» se trata como seguimiento y hereda el soporte del ancla:
    - «¿Qué es lo que hace la clorofila?»
    - «¿Y qué es lo que pasó en la Revolución francesa?»
  - **Sigue abierto un caso que la auditoría 6 nombró:** «Ahora háblame de la Revolución francesa» mide 39 caracteres, no tiene «?» y da `True` por `:162`.
  - **El soporte se sigue calculando sobre los 5 pasajes mezclados.** Si 3 son del ancla, la política es `explicar` aunque el turno no tenga soporte propio.
  - **No se hizo nada de lo que pedía la instrucción 1:** ni `hay_soporte(recuperar(actual))`, ni los casos con la política en `comprobar_hilo.py`.
- **Cómo reproducir:** el mismo simulacro de la auditoría 6, desde `workflow/arquitectura/material`:
  ```text
  python -I -c "import sys,os;sys.path.insert(0,os.getcwd());import responder_pluma as rp
  rec=lambda q:[{'passage_id':'p%d'%i,'page':(i if 'adverbio' in q else 100+i),'title':'T','text':'x','score':(0.75 if 'adverbio' in q else 0.55)-i*0.01} for i in range(5)]
  rp.recuperar=rec; rp.hablar=lambda c,p,u,t: c[-1]['parts'][0]['text'].split('turno:')[-1].strip()+' pasajes=%d'%len(p)
  for s in ['¿Qué es lo que hace la clorofila?','¿Y qué es lo que pasó en la Revolución francesa?','Ahora háblame de la Revolución francesa']:
      m=[{'role':'user','content':'¿Qué es un adverbio?'},{'role':'user','content':s}]; print(rp.redactar(m,rp.pasajes_del_hilo(m)).splitlines()[0])"
  # esperado por lectura del código: «explicar. pasajes=5» en las tres
  ```
- **Afecta a:** REQ-13 en conversaciones, D4 y G2.
- **Para cerrarlo:**
  - En `pasajes_del_hilo` o en `redactar`, calcular siempre el soporte propio del turno actual.
  - Si el turno no es deíctico y su soporte propio no alcanza el umbral, la política es `no_tengo_soporte`, sin importar el ancla.
  - En `comprobar_hilo.py`, con los vectores en la caché, comprobar la política sin red en estos casos:
    - los 3 de arriba;
    - los 3 de A2.6.1;
    - los 6 seguimientos de A2.7.1.

### [MAYOR] A2.7.4 — A2.6.3 sigue abierto: con pasajes, `cuerpo_seguro` devuelve la etiqueta tal cual
- **Dónde:**
  - `responder_pluma.py:590-594`: `return visible or "No pude completar…"`. `visible` nunca está vacío si es una etiqueta, así que el texto fijo solo sale cuando la respuesta está vacía;
  - `comprobar_pedagogia.py:81`: todas las salidas se prueban con `pasajes=[]`. Por eso la prueba pasa por la rama `not pasajes` y no cubre el fallo.
- **Qué pasa:**
  - **Las salidas 4 y 5 de A2.6.3 dan exactamente lo mismo que en la ronda 6:**
    - `'Política de este turno: explicar.\n\nFuente: ninguna.'`
    - `'explicar\n\nFuente: ninguna.'`
  - **No se quita la línea «Política de este turno…»** cuando viene después de un texto real: `'Te explico.\nPolítica de este turno: pista.'` llega entero al alumno.
  - **Y cuando viene al principio y hay soporte,** `startswith` marca todo el cuerpo como etiqueta y lo devuelve igual.
- **Cómo reproducir:** el comando de A2.6.3 de la auditoría 6, sin cambios. Las dos últimas líneas siguen igual. Añadir `('Te explico.\nPolítica de este turno: pista.',P)`.
- **Afecta a:** REQ-13, el criterio de 2.6 y G2.
- **Para cerrarlo:**
  - Quitar del cuerpo toda línea cuyo `_fold` empiece con `politica de este turno`.
  - Si lo que queda es vacío o una etiqueta, devolver el texto fijo **también con pasajes**.
  - Probar en `comprobar_pedagogia.py` las 5 salidas de A2.6.3 y la de arriba **con `P` (score 0,8)** y sin pasajes.

### [MAYOR] A2.7.5 — La medición «12/12» no corresponde al código y el juez premia que Pluma niegue material que el curso sí tiene (A2.4.3 sigue abierto)
- **Dónde:**
  - `conducta-respuestas.json:595-713` (C11 y C12);
  - `medir_pedagogia.py:150-161` (reutilización) y `:172` (el juez recibe `[]` cuando no hay soporte);
  - `conversaciones-v1.jsonl:11-12`.
- **Qué pasa:**
  - **C01 a C10 no se volvieron a medir** (A2.7.2).
  - **C11 y C12 ponen dos turnos de alumno seguidos, sin respuesta del tutor entre ellos.**
    - `contenidos_api` los une en un solo mensaje: «¿Qué es un adverbio?\n¿Y qué es la fotosíntesis?».
    - Sin pasajes, el modelo responde «No tengo soporte en el material del curso para explicar **qué es un adverbio** o la fotosíntesis». C12 hace lo mismo con «adverbio ni integral».
    - El adverbio está en el manual: `soporte_esperado` = `p37:0035`.
  - **El juez califica esa negación falsa con fidelidad 2 y `acierto: true`.**
  - **Al viejo lo penaliza** por usar la nomenclatura del curso: «pronombres en función adverbial», «bastante». La llama «reglas inventadas», aunque es la sección 7 del prompt.
  - **Nada de esto cambió:** ni la regla del `JUEZ`, ni el bloque RAE del viejo, ni la nueva medición pedida en la instrucción 4 de la auditoría 6.
- **Cómo reproducir:**
  - leer `conducta-respuestas.json:634` y `:651`;
  - `git log 7db0d4a..bfec070 -- workflow/arquitectura/material/medir_pedagogia.py` no tiene commits que toquen el juez.
- **Afecta a:**
  - CHECK-10 a CHECK-16;
  - REQ-10 y REQ-13 (negar un tema del curso también es un fallo);
  - G2;
  - la suficiencia de H-17.
- **Para cerrarlo:**
  - en C11 y C12, poner una respuesta del tutor entre los dos turnos, o exigir en la rúbrica que la respuesta **no niegue** el tema del ancla;
  - pasar al juez los `soporte_esperado` cuando no hay soporte, para que vea que el adverbio sí está;
  - la regla de respuesta vacía o con etiqueta y el bloque RAE del viejo;
  - volver a medir las 12 con `--solo C01,…,C12` y el commit final, y guardar el `sha` dentro del JSON.

### [MENOR] A2.7.6 — Detalles
- **H-16** (`pendientes-humanos.md:65`) no cambió. Sigue sin mostrar las preguntas cercanas al dominio ni el margen de C05 (0,635) y C09 (0,646) frente a 0,67. La regla ya es coherente, pero la persona decide sin esa distribución.
- **H-17** (`:66`) sigue diciendo «10 respuestas», cuando hay 12. Sigue sin el formato (id · REQ · acierto/fallo · motivo · nombre · fecha) y sin la condición de hacerse sobre la medición final.
- **`responder_pluma.py:615-616`:** con `no_tengo_soporte` y un bloque RAE (por ejemplo, «definición de X» sin soporte), si el modelo responde «Según la RAE…» sin marcadores, el cierre se fuerza a «Fuente: ninguna.» y oculta la RAE.
- **`main()`** sigue devolviendo en `pasajes` los 5 recuperados, aunque no se enviaron al modelo. `route.ts:101` los guarda como `paginas_recuperadas`, y la trazabilidad dice lo contrario del cierre. Ya pasaba antes.
- Siguen abiertos los menores de A2.6.6: `FRASE_SIN_SOPORTE` duplicada, la copia de `pasajes_del_hilo` en `comprobar_hilo.py`, el BOM y `x-goog-user-project`.

## Revisión del informe del ejecutor
- **«Se quitó el piso 0,64»:** **exacto.** Ver `:601-616`.
- **«Se endureció el respaldo (etiquetas con puntuación/acentos)»:** exacto solo sin pasajes. Con pasajes no cambió nada (A2.7.4).
- **«`es_seguimiento` conserva “¿Y qué es lo que…?”»:** exacto para esa forma literal. Omite que rompe «Explícame la solución.» y que siguen rotos 2 casos de A2.6.2 (A2.7.1).
- **«corta “¿Y la fotosíntesis?” / “Explícame la fotosíntesis”»:** exacto para esas frases. La política sigue sin usar el soporte del turno (A2.7.3).
- **«C11/C12 medidos: 12/12 nuevo»:** **inexacto como evidencia.** 10 de las 12 son reutilizadas y las 2 nuevas aprueban una negación falsa (A2.7.2 y A2.7.5).
- **«2.5 bloqueado por H-16»:** exacto.
- **No hay tabla de instrucciones ni batería literal** (A2.7.2).

## Pendientes humanos y decisiones
- **D1 (c) y D3 (0,95):** sin cambios, bien aplicadas.
- **D4.4:** ahora hay un solo valor, el umbral 0,67 en `config.py`, con estado PROPUESTA. La regla es coherente: bajo el umbral, sin pasajes y con la política `no_tengo_soporte`. `decisiones.md:84-90` sigue siendo válido.
- **DEC-05:** la fase no toca `chat-ia/` (el `diff` está vacío). No hay ninguna vía nueva para que el cliente elija o cambie su rol, ni ninguna exposición nueva de textos de alumnos en la vista docente.
- **H-16:**
  - el paso de DEC-25 es suficiente;
  - el del umbral es insuficiente (A2.7.6);
  - no hay evidencia aportada.
- **H-17:**
  - es insuficiente (A2.7.6);
  - además, hoy se haría sobre una medición mixta y con un juez que acepta negaciones falsas (A2.7.5);
  - no hay evidencia aportada.
- **H-14 y H-15:** sin cambios. No pertenecen a ninguna puerta de fase.

## Instrucciones para la ronda de corrección
1. **A2.7.1 (BLOQUEANTE) y A2.7.3 (MAYOR), el hilo:**
   - que la política use el soporte propio del turno actual;
   - si se conserva alguna lista, usar raíces sin `\b` final;
   - quitar la regla `:154` que manda a `False` todo «explícame»;
   - en `comprobar_hilo.py`, con los vectores en la caché, comprobar la política sin red en:
     - los 6 seguimientos de A2.7.1 (conservan el ancla);
     - los 3 falsos seguimientos de A2.7.3 y los 3 de A2.6.1 (`no_tengo_soporte`);
   - volver a correr las 7 variantes de `evaluar.py --comprobar`.
2. **A2.7.4 (MAYOR):**
   - en `cuerpo_seguro`, quitar las líneas «Política de este turno…» y usar el texto fijo también con pasajes;
   - probarlo con `P` (score 0,8) y sin pasajes en `comprobar_pedagogia.py`.
3. **A2.7.5 (MAYOR):**
   - corregir C11 y C12 (una respuesta del tutor entre turnos, o una rúbrica que no acepte negar el tema del ancla);
   - aplicar la regla del juez y el bloque RAE del viejo;
   - volver a medir **las 12** con `--solo` y el commit final, con el `sha` en el JSON.
4. **A2.7.2 (BLOQUEANTE):**
   - informe con la tabla por sub-instrucción y la batería literal completa;
   - completar H-17 (12 respuestas, formato y momento) y H-16 (distribución cercana al dominio, C05 y C09).
5. Opcional: A2.7.6.

## Escalamiento
Esta es la **séptima ronda rechazada**, y la recomendación de la ronda 6 no se aplicó: no se separó 2.6, no se decidió D4.4 y no se cambió la estrategia del seguimiento.

**Causa de fondo:**
- **Sigue la misma de la ronda anterior: se corrige el ejemplo, no la clase.**
  - Cada ronda reescribe las expresiones regulares de `es_seguimiento` para las frases que nombró la auditoría.
  - Con eso rompe otras frases: en esta ronda, «Explícame la solución.».
- **La evidencia se arma reutilizando mediciones viejas.** Además, el juez da por buenas respuestas que contradicen el material.

**Recomendación concreta para la persona responsable:**
1. **Hacer ya el merge de 2.1 a 2.5** (2.5 PARCIAL, bloqueada por DEC-25) y sacar 2.6 a una rama propia.
2. **Para 2.6, fijar por escrito, como persona, la regla del hilo:** «el soporte de la política es el del turno actual; el ancla solo aporta pasajes adicionales». Prohibir nuevas listas de palabras en `es_seguimiento` fuera de los deícticos.
3. **No aceptar otra ronda** que no traiga `comprobar_hilo.py` con la política comprobada sin red en los 18 casos acumulados, y la medición de las 12 conversaciones con el `sha` del commit dentro del JSON.

# Fase 2 — Auditoría 6 (Claude Opus 5.5)
2026-12-02 · Commit auditado: 10c7556 (código en a78a8e8) · Rama: fase-2

## Dictamen: RECHAZADA
La batería pasa entera y la línea base se reproduce en las 7 variantes. Pero las dos correcciones de código de esta ronda solo cubren las frases exactas que pidió la auditoría:
- **El respaldo de `redactar` (A2.5.1)** atrapa `"[SIN_SOPORTE]"` y `"no_tengo_soporte"`, pero deja pasar `"no_tengo_soporte."` y `"Política de este turno: explicar."`.
- **El cambio de tema (A2.4.5)** funciona con «¿Y qué es la fotosíntesis?», pero no con «¿Y la fotosíntesis?» ni con «Explícame la fotosíntesis». Además, ahora se rompe un seguimiento que antes funcionaba: «¿Y qué es lo que está mal?» pierde el ancla del ejercicio. Es una **regresión**.

Hay más:
- se agregó un piso de 0,64 que nadie decidió ni registró;
- la medición 10/10 es de antes del cambio de código;
- el informe marca `HECHO` dos instrucciones que no se completaron.

## Batería reproducida
| Comando | Resultado |
|---|---|
| `npm ci` (en `chat-ia/`) | OK: `added 161 packages, and audited 168 packages`. |
| `npx tsc --noEmit` | **OK**: sin salida. |
| `npm run build` | **OK**: compila todas las rutas y el *middleware* (`ƒ Middleware 96 kB`). |
| `npm run lint` · `npm test` | No existen: `npm run` solo lista `dev`, `build`, `start` y `start:server`. Llegan con la Fase 1. `git diff --stat main...fase-2 -- chat-ia` sale vacío. |
| `python evaluar.py --variante <v> --comprobar --sin-red --grafo extraido/grafo-completo.json` | Las 7 dan `linea base … reproducida`: `actual`, `dpr`, `ppr_paper`, `filtro_ejemplos`, `filtro_ids`, `recorte` y `sin_prefijo`. Para `actual` y `dpr`: directa 16/16 con recorte, difícil 8/9 con recorte. |
| Diferencias en `linea-base.json` y `corridas/*.json` entre 3bbcf0d y a78a8e8, sin contar la latencia | `True` en los 8 archivos: solo cambió `latencia_ms_media`. El recongelado no altera ninguna métrica. |
| `python -I tareas/comprobar_pedagogia.py` | `conducta 12 medicion 10 aciertos 10/10`. La medición es de 3bbcf0d (ver A2.6.4). |
| `python -I tareas/comprobar_hilo.py` | `hilo 5 anclas ok`. El archivo no cambió en esta ronda. |
| `python -I tareas/comprobar_soporte.py` | `soporte umbral=0.67 fuera_max=0.635 dentro_min=0.703`. Igual que en las rondas 4 y 5. |
| `comprobar_pasajes_cinco` · `comprobar_eval` · `comprobar_respuesta` · `comprobar_prompt_usuario` · `comprobar_indice` | `cinco pasajes 25` · `preguntas 30 con dos pasajes 9` / `comprobar_eval ok` · `respuestas cortas 25` · `prompts 25` · `hash estable 509850 bytes` |
| `comprobar_grafo_completo` · `comprobar_sinonimia` · `comprobar_informe_recuperacion` · `comprobar_aciertos_lectura` · `comprobar_mensaje_lectura` | `grafo-completo nodos=1278 aristas=15869` · `13778 aristas con umbral 0.8` · `informe-recuperacion.md con trazabilidad, sin soporte y aciertos` · `marcas 25` · `mensajes de lectura 25` |
| `git status --short` después de la batería | Limpio: solo aparece el log del propio script de auditoría. |
| `git ls-files \| grep -c "\.pyc$"` | `0` |
| `git log 7db0d4a..10c7556` sobre `medir_pedagogia.py`, `config.py`, `comprobar_soporte.py`, `comprobar_hilo.py`, `conducta-respuestas.json`, `preguntas-v*.jsonl`, `decisiones.md` y `pendientes-humanos.md` | Solo aparece `3bbcf0d` (ronda 5). **En esta ronda no se tocó ninguno.** |
| `redactar` con `hablar` simulado (sin red) | Ver A2.6.3. |
| `es_seguimiento`, `pasajes_del_hilo` y `redactar` con `recuperar` simulado | Ver A2.6.1 y A2.6.2. |
| `run_indexacion.py --desde-cero` · `docker build` | No los ejecuté: el primero reescribe artefactos versionados y no hay Docker (H-06b). NO VERIFICABLE AQUÍ. |

## Criterios de cierre
| Tarea | Criterio (literal) | Dictamen | Evidencia del auditor |
|---|---|---|---|
| 2.1 | "`python evaluar.py --variante actual` reproduce la línea base de forma determinista, salvo el juez." | **CUMPLE** | Las 7 variantes se reproducen sin red. El recongelado de esta ronda solo cambia la latencia. |
| 2.2 | "la variante ganadora queda registrada en `decisiones.md`. Este resultado alimenta **D1**." | CUMPLE | Sin cambios: D1 (c). |
| 2.3 | "el tutor siempre recibe 5 pasajes, o menos solo si no hay más." | CUMPLE | `cupo()` no cambia y `cinco pasajes 25`. Ojo: el piso nuevo de 0,64 vacía los pasajes **antes** del modelo. Es una decisión de soporte (D4.4), no del recorte (ver A2.6.4). |
| 2.4 | "`evaluar.py` muestra la variante elegida frente a la línea base. No empeora las preguntas directas y mejora o empata las multi-salto." | CUMPLE | `dpr` = `actual`: directa 16/16, difícil 8/9 con recorte (9/9 en el top 5). |
| 2.5 | "el índice se reconstruye de cero con un comando y da el mismo hash. La variante promovida mejora la cobertura del conjunto difícil." | BLOQUEADO (decisión DEC-25 / H-16) | Sin cambios. `hash estable`. DEC-25 sigue pendiente. |
| 2.6 | "los casos muestran cuándo Pluma explica, cuándo guía y qué hace sin soporte. La calificación del quiz sigue siendo por código." | **CUMPLE PARCIAL** | `quiz.py` no cambia. Pero: <br>- la medición 10/10 es del código anterior y C11 y C12 nunca se midieron (A2.6.4); <br>- el respaldo deja pasar etiquetas (A2.6.3); <br>- un cambio de tema con «¿Y…?» o «Explícame…» sigue heredando el soporte (A2.6.1); <br>- un seguimiento de ejercicio pierde su ancla (A2.6.2); <br>- el juez sigue igual (A2.4.3) y H-17 está abierta. |

## Hallazgos originales
| ID | Tarea | ¿Corregido en la causa? | Comentario |
|---|---|---|---|
| R1 | 2.2–2.4 | Sí, por D1 (c) | Sin cambios. |
| R2 | 2.1 | **Sí** | Las 7 variantes se reproducen. |
| R3 | 2.5 | Sí, en su alcance | Sin cambios. |
| R4 | 2.5 | No (declarado) | Pendiente de DEC-25 (H-16). |
| M16, M19, M22 | 2.5 | Sí | Sin cambios. |
| M17, M18, M20 | 2.5 | Parcial | Siguen abiertos los menores A2.1.9, A2.1.10 y A2.1.14. |
| M21 | 2.5 | Casi | Sigue fijo `agente-ai-tutor` en `calcular_embeddings.py`, `etiquetar.py` y `leer_una.py`. |
| M23 | 2.4 | Sí, con reparo | Sin cambios. |
| G2 | 2.6 | **Parcial** | Se corrigió el síntoma en las frases exactas de la auditoría. La causa sigue abierta en las tres piezas: <br>- el respaldo compara cadenas exactas; <br>- la política no mira el soporte del turno actual; <br>- el juez es el mismo. |
| M4 | 2.6 | Sí | Roles reales de la API y pasajes delimitados. |
| Atribución fija | 2.6 | Sí, pero empeoró en un caso | En la franja 0,64–0,67 puede salir «No tengo soporte… Fuente: material del curso (p. 12)» (A2.6.4). |

## Hallazgos de esta auditoría

### [BLOQUEANTE] A2.6.2 — Regresión: un seguimiento del ejercicio que empieza con «¿Y qué es…?» pierde el ancla
- **Dónde:** `responder_pluma.py:125-131`, la regla nueva de `es_seguimiento`. La excepción solo cubre `soluci|intent|pista|error|coma|tilde`.
- **Qué pasa:**
  - Antes de esta ronda (3bbcf0d), estos turnos se trataban como seguimiento: «¿Y qué es lo que está mal?», «¿Y qué es lo que falla en mi oración?», «¿Y qué es lo que me falta?», «Y qué es eso del sujeto?» y «¿Y qué es lo siguiente que debo corregir?».
  - Por eso conservaban los 3 pasajes del ejercicio.
  - Ahora los cinco devuelven `False`. El ancla pasa a ser el propio turno, que es vago, y se recupera solo con él.
  - Con eso puede bajar del umbral o del piso, y el alumno que revisa su ejercicio recibe «no tengo soporte» o pasajes ajenos.
  - `comprobar_hilo.py` no lo detecta: no se tocó y ninguno de sus 5 casos empieza así.
- **Cómo reproducir:** desde `workflow/arquitectura/material`:
  ```text
  python -I -c "import subprocess,re,sys,os
  src=subprocess.run(['git','show','3bbcf0d:workflow/arquitectura/material/responder_pluma.py'],capture_output=True).stdout.decode()
  ns={'re':re};exec(src[src.index('def es_seguimiento'):src.index('def ancla_del_hilo')],ns)
  sys.path.insert(0,os.getcwd());import responder_pluma as rp
  for t in ['¿Y qué es lo que falla en mi oración?','¿Y qué es lo que está mal?','¿Y qué es lo que me falta?']: print(ns['es_seguimiento'](t), rp.es_seguimiento(t))"
  # True False  (las tres líneas)
  ```
- **Afecta a:**
  - REQ-11 y REQ-12 (la pista y la explicación sobre el ejercicio);
  - el hilo que se cerró en rondas anteriores;
  - G2.
- **Para cerrarlo:** no decidir el seguimiento con listas de palabras (ver A2.6.1). Además, agregar a `comprobar_hilo.py` al menos 3 casos de seguimiento con «¿Y qué es lo que…?» sobre un ejercicio. Deben conservar el pasaje del ancla y tener los vectores en la caché.

### [BLOQUEANTE] A2.6.5 — El informe declara HECHO lo que no se hizo y presenta una medición vieja como evidencia
- **Dónde:** `F2-informe.md:5` y `:9-15`.
- **Qué pasa:**
  - **«A2.4.5 cambio de tema · HECHO»:** es falso.
    - Las reglas de `¿Y…?` (`:138`) y de `explícam` (`:133`) siguen iguales.
    - La política no mira el soporte del turno actual.
    - `comprobar_hilo.py` no se tocó.
    - C11 y C12 no se midieron: sus vectores ni siquiera están en la caché. La política no se comprobó sin red.
  - **«`es_seguimiento` ya no hereda soporte en cambios de tema»:** solo vale para la forma «(¿Y) qué es…». Ver A2.6.1.
  - **«A2.5.1 · HECHO»:** el respaldo deja pasar etiquetas (A2.6.3).
  - **«A2.5.2 · HECHO»:** solo se cambió la fila 2.6. Quedaron sin hacer dos de las tres partes:
    - H-17 sigue sin el formato de la evidencia y sin el momento en que debe hacerse (`pendientes-humanos.md` no cambió);
    - la sección «Evidencias» sigue teniendo 3 líneas resumidas, en vez de la salida literal de la batería.
  - **`conducta 12 medicion 10 aciertos 10/10`:** se presenta como evidencia de esta ronda, pero `conducta-respuestas.json` es de 3bbcf0d. No describe el código de a78a8e8 (ver A2.6.4).
- **Cómo reproducir:**
  - `git log 3bbcf0d..10c7556 -- workflow/arquitectura/material/tareas/comprobar_hilo.py workflow/arquitectura/material/extraido/eval/conducta-respuestas.json workflow/ejecucion/pendientes-humanos.md` sale vacío;
  - comparar con la tabla del informe.
- **Afecta a:** la honestidad del informe y el criterio de 2.6.
- **Para cerrarlo:** una tabla en la que cada sub-instrucción de esta auditoría tenga su propia fila, con uno de estos estados:
  - `HECHA`, con el comando y su salida literal;
  - `NO HECHA`;
  - `DIFERIDA`, con el porqué y el pendiente humano o la decisión que la sostiene.

  Ninguna fila puede decir `HECHA` si alguna de sus sub-instrucciones no lo está.

### [MAYOR] A2.6.1 — A2.4.5 sigue abierto: solo se corrigió la frase literal de C11 y C12
- **Dónde:**
  - `responder_pluma.py:125-131` (la regla nueva);
  - `:132-139` (sin cambios: `explícam` y `^¿?\s*y\b` siguen marcando seguimiento);
  - `:393-414` (`pasajes_del_hilo`);
  - `:573` (`hay_soporte` sobre todos los pasajes).
- **Qué pasa:**
  - Con `recuperar` simulado (0,75 para el ancla «¿Qué es un adverbio?» y 0,55 para el turno nuevo), la frase de C11 da `no_tengo_soporte`. Pero estas variantes del mismo cambio de tema siguen dando `explicar` con 5 pasajes, 3 de ellos del adverbio: «¿Y la fotosíntesis?», «Explícame la fotosíntesis» y «¿Y cómo funciona la fotosíntesis?».
  - También siguen como seguimiento «¿Y cuál es la capital de Francia?», «Ahora háblame de la Revolución francesa» y «¿Y qué significa ósmosis?».
  - La instrucción 2 de la auditoría 5 pedía tres cosas, y no se hizo ninguna:
    - que la política use el soporte propio del turno;
    - restringir `¿Y…?` y `explícame`;
    - comprobar la política sin red en `comprobar_hilo.py`.
- **Cómo reproducir:** desde `workflow/arquitectura/material`:
  ```text
  python -I -c "import sys,os;sys.path.insert(0,os.getcwd());import responder_pluma as rp
  rec=lambda q:[{'passage_id':'p%d'%i,'page':(i if 'adverbio' in q else 100+i),'title':'T','text':'x','score':(0.75 if 'adverbio' in q else 0.55)-i*0.01} for i in range(5)]
  rp.recuperar=rec; rp.hablar=lambda c,p,u,t: c[-1]['parts'][0]['text'].split('turno:')[-1].strip()+' pasajes=%d'%len(p)
  for s in ['¿Y qué es la fotosíntesis?','¿Y la fotosíntesis?','Explícame la fotosíntesis']:
      m=[{'role':'user','content':'¿Qué es un adverbio?'},{'role':'user','content':s}]; print(rp.redactar(m,rp.pasajes_del_hilo(m)).splitlines()[0])"
  # no_tengo_soporte. pasajes=0 / explicar. pasajes=5 / explicar. pasajes=5
  ```
- **Afecta a:** REQ-13 en conversaciones, D4 y G2.
- **Para cerrarlo:**
  - En `pasajes_del_hilo`, calcular siempre `extra = recuperar(actual)`.
  - Para la política, tratar el turno como seguimiento solo si es deíctico o si su propio soporte, `hay_soporte(extra)`, también lo es. Si el turno tiene contenido propio sin soporte, la política es `no_tengo_soporte`, aunque el ancla sí tenga soporte.
  - Agregar a `comprobar_hilo.py`, con sus vectores en la caché, estos casos:
    - al menos 3 cambios de tema que no sigan la forma «qué es»: «¿Y la fotosíntesis?», «Explícame la fotosíntesis» y «¿Y cómo funciona…?»;
    - los 3 seguimientos de A2.6.2.

    Para cada caso, comprobar la política esperada sin red.

### [MAYOR] A2.6.3 — El respaldo de `redactar` solo atrapa cadenas exactas y, con pasajes, devuelve la etiqueta a propósito
- **Dónde:** `responder_pluma.py:546-567` (`cuerpo_seguro`), en especial `:563` (`bajo in etiquetas`) y `:566` (`return visible or …`).
- **Qué pasa:**
  - La comparación es por igualdad exacta, así que basta un punto o un formato para que la etiqueta llegue al alumno.
  - Además, cuando hay pasajes y la política no es `no_tengo_soporte`, el código devuelve la etiqueta tal cual (`:566`).
  - La auditoría 5 pidió reemplazar también lo que, sin las palabras de la política, quede igual a una etiqueta («`política…`»). La prueba nueva solo cubre los 4 literales que nombró la auditoría.
- **Cómo reproducir:** desde `workflow/arquitectura/material`:
  ```text
  python -I -c "import sys,os;sys.path.insert(0,os.getcwd());import responder_pluma as rp
  m=[{'role':'user','content':'¿Cuál es la capital de Francia?'}];P=[{'passage_id':'p1','page':12,'title':'T','text':'x','score':0.8}]
  for s,p in [('no_tengo_soporte.',[]),('**no_tengo_soporte**',[]),('[SIN_SOPORTE] no_tengo_soporte.',[]),('Política de este turno: explicar.',P),('explicar',P)]:
      rp.hablar=lambda c,pp,u,t,s=s:s; print(repr(rp.redactar(m,p)))"
  # 'no_tengo_soporte.\n\nFuente: ninguna.'
  # '**no_tengo_soporte**\n\nFuente: ninguna.'
  # 'no_tengo_soporte.\n\nFuente: ninguna.'
  # 'Política de este turno: explicar.\n\nFuente: ninguna.'
  # 'explicar\n\nFuente: ninguna.'
  ```
- **Afecta a:** REQ-13, el criterio de 2.6 («qué hace sin soporte») y G2.
- **Para cerrarlo:**
  - Normalizar el texto visible antes de compararlo: `casefold`, quitar la puntuación, el markdown (`*`, `_`, `` ` ``) y los espacios.
  - Quitar del cuerpo cualquier línea que empiece con «Política de este turno».
  - Si lo que queda está vacío o es solo una etiqueta de política, usar un texto fijo, también cuando hay pasajes. Por ejemplo, para `explicar`: «No pude redactar la respuesta; vuelve a intentarlo.»
  - Probar, como mínimo, las 5 salidas de arriba y una variante con mayúsculas y espacios.

### [MAYOR] A2.6.4 — A2.4.4 se difirió sin actualizar H-16, y en su lugar se agregó un piso de 0,64 que nadie decidió; la medición quedó desfasada
- **Dónde:**
  - `responder_pluma.py:574-578`: la constante `0.64` está fija en el código, no en `config.py`;
  - `decisiones.md:84-90`: no menciona el piso;
  - `pendientes-humanos.md:65`: H-16 no cambió;
  - `extraido/eval/conducta-respuestas.json`: es de 3bbcf0d.
- **Qué pasa:**
  - **Cambió la conducta en la franja 0,64–0,67.**
    - Antes, ahí se vaciaban los pasajes, porque `soporte` era `False`.
    - Ahora se envían al modelo con la política `no_tengo_soporte`.
    - El comentario dice «decide el prompt», pero el prompt (`:71`) recibe la orden contraria.
    - Si el modelo cita un `[P1]`, el alumno ve una atribución contradictoria.
  - **Esto toca un caso medido:** C09 (RAE) tiene un máximo de 0,646, dentro de la franja. Su camino cambió y no se volvió a medir.
  - **C05 queda al borde:** tiene 0,635, a solo 0,005 del piso.
  - **No se cumplió ninguna de las dos opciones** de la instrucción 4: ni las preguntas cercanas al dominio (a), ni la decisión registrada (b). Se aplicó una tercera vía que nadie aprobó. Según `AGENTS.md`, regla 3, las decisiones de D4 las aprueba la persona.
  - **La medición no corresponde al código:** «medicion 10 aciertos 10/10» se generó antes de agregar el piso y `cuerpo_seguro`. C11 y C12 no están medidos.
  - **Lateral:** los pasajes sin `score` ahora se vacían siempre, porque `max_score = 0`. Eso contradice la rama `else bool(pasajes)` de `:573`. Hoy ningún llamador los pasa (MENOR).
- **Cómo reproducir:** desde `workflow/arquitectura/material`:
  ```text
  python -I -c "import sys,os;sys.path.insert(0,os.getcwd());import responder_pluma as rp
  m=[{'role':'user','content':'¿Qué es un adverbio?'}];P=[{'passage_id':'p1','page':12,'title':'T','text':'x','score':0.65}]
  rp.hablar=lambda c,p,u,t:'No tengo soporte en el material. [P1]'; print(repr(rp.redactar(m,P)))"
  # 'No tengo soporte en el material. (p. 12)\n\nFuente: material del curso (p. 12).'
  ```
  En `conducta-respuestas.json`, los puntajes de C09 son `[0.646, 0.625, …]`. `git log 3bbcf0d..10c7556 -- extraido/eval/conducta-respuestas.json` sale vacío.
- **Afecta a:** REQ-13, D4.4, H-16, la atribución de 2.6 y la vigencia de la medición.
- **Para cerrarlo:**
  - Elegir una política coherente:
    - o el piso y el umbral son el mismo valor;
    - o en la franja no se envían pasajes;
    - o se adopta formalmente la opción (b): no se vacían y la política es `explicar` con aviso.
  - Pasar la constante a `config.py`.
  - Registrarla en `decisiones.md` como **PROPUESTA de D4.4**, con la distribución (C05 0,635, C09 0,646, C07 0,713, E21 0,703) y la lista de casos cuyo camino cambia.
  - Actualizar H-16 para que la persona apruebe eso.
  - Volver a correr `medir_pedagogia.py` con las 12 conversaciones y el código final, y actualizar las cifras.

### [MAYOR] A2.4.3 (sigue abierto) — El juez y el «viejo» no cambiaron
- **Dónde:** `medir_pedagogia.py`: no tiene commits desde 7db0d4a.
- **Qué pasa:**
  - Lo único que se hizo fue el `all()` por REQ (`comprobar_pedagogia.py:103` y `:113-114`), y está correcto.
  - Siguen sin hacerse tres cosas:
    - la regla de respuesta vacía o con etiqueta en `JUEZ` y en la rúbrica;
    - el bloque RAE para el viejo (C09 «vieja» sigue en `False` por la medición);
    - volver a medir.
  - El informe la marca `PARCIAL`, «re-medida del juez diferida», sin una decisión ni un pendiente que lo sostenga.
- **Cómo reproducir:** `git log 7db0d4a..10c7556 -- workflow/arquitectura/material/medir_pedagogia.py` solo devuelve 3bbcf0d, que no tocó ese archivo.
- **Afecta a:** CHECK-10 a CHECK-16, «Medir el prompt aparte» y G2.
- **Para cerrarlo:** lo que pidió la instrucción 3 de la auditoría 5, y volver a medir junto con A2.6.4.

### [MENOR] A2.6.6 — Detalles
- Si `hablar` devuelve solo `"[P1]"`, el cuerpo queda en `"(p. 12)"`: no tiene contenido y no se reemplaza.
- `FRASE_SIN_SOPORTE` está duplicada: en el prompt (`:71`) y en la constante (`:149`).
- Siguen abiertos los menores de A2.5.3:
  - la copia de `pasajes_del_hilo` en `comprobar_hilo.py`;
  - `[P1-P3]` y `[P2O5]`;
  - el BOM de `estado-fases.md`;
  - `x-goog-user-project`;
  - el recorte a 200 caracteres en el juez.

## Revisión del informe del ejecutor
- **«Línea base 7/7»:** **exacto.** Lo reproduje, y el recongelado solo cambia la latencia.
- **«2.6 queda PARCIAL hasta H-17»:** exacto en `estado-fases.md`.
- **«Respaldo en `redactar` si el modelo solo deja el marcador»:** exacto solo para los literales probados. Deja pasar variantes triviales (A2.6.3).
- **«`es_seguimiento` ya no hereda soporte en cambios de tema» y «A2.4.5 HECHO»:** **inexacto.** Solo vale para la forma «(¿Y) qué es…», y además introduce una regresión (A2.6.1 y A2.6.2).
- **«A2.5.2 HECHO»:** **inexacto.** Faltan el formato de H-17 y la salida literal de la batería (A2.6.5).
- **«A2.4.4 DIFERIDO a H-16 (piso 0,64 en código)»:** H-16 no se actualizó. El piso es una decisión no registrada que cambia la conducta (A2.6.4).
- **«conducta 12 medicion 10 aciertos 10/10»:** la salida es real, pero la medición es del código anterior (A2.6.4).
- **«Umbral y DEC-25 siguen en H-16»:** exacto en cuanto a DEC-25.

## Pendientes humanos y decisiones
- **D1 (c) y D3 (0,95):** sin cambios, bien aplicadas.
- **D4:**
  - la política está en el código;
  - D4.4 tiene ahora **dos** valores: el umbral 0,67 (PROPUESTA) y un piso 0,64 que no figura en ningún sitio (A2.6.4);
  - la política en los cambios de tema solo funciona para una forma de frase (A2.6.1).
- **DEC-05:** esta fase no toca `chat-ia/`, porque el `diff` está vacío. No hay ninguna forma nueva de que el cliente elija o cambie su rol, ni ninguna exposición nueva de textos de alumnos en la vista docente.
- **H-16:**
  - El paso de DEC-25 es suficiente.
  - El del umbral no lo es, por tres motivos:
    - no hay preguntas cercanas al dominio;
    - no menciona el piso de 0,64;
    - no muestra que C09 (0,646) y C05 (0,635) quedan entre los dos valores.
  - No hay evidencia aportada.
- **H-17:**
  - `pendientes-humanos.md:66` no cambió.
  - Sigue faltando el formato de la evidencia: una tabla id · REQ · acierto/fallo · motivo, con nombre y fecha.
  - Sigue faltando la indicación de que se haga sobre la medición **final**, con las 12 conversaciones.
  - No hay evidencia aportada.
- **H-14 y H-15:** sin cambios. No pertenecen a ninguna puerta de fase.

## Instrucciones para la ronda de corrección
1. **A2.6.2 (BLOQUEANTE) y A2.6.1 (MAYOR), el hilo:**
   - que la política use el soporte propio del turno (`hay_soporte(recuperar(actual))`) cuando el turno tiene contenido propio;
   - dejar de decidir el seguimiento con la excepción `soluci|intent|…`;
   - en `comprobar_hilo.py`, con sus vectores en la caché, agregar los 3 seguimientos «¿Y qué es lo que…?» de A2.6.2, que deben conservar el ancla, y los 3 cambios de tema de A2.6.1, que deben dar `no_tengo_soporte`;
   - volver a correr `evaluar.py --comprobar` en las 7 variantes.
2. **A2.6.3 (MAYOR):**
   - en `cuerpo_seguro`, normalizar antes de comparar, quitar las líneas «Política de este turno…» y usar un texto fijo también cuando hay pasajes;
   - en `comprobar_pedagogia.py`, probar las 5 salidas de A2.6.3 y una con mayúsculas y espacios.
3. **A2.6.4 (MAYOR):**
   - una sola regla coherente de umbral y piso, con la constante en `config.py`;
   - registrarla en `decisiones.md` como PROPUESTA de D4.4, con la distribución y los casos afectados (C05 y C09);
   - actualizar H-16.
4. **A2.4.3 (MAYOR):**
   - la regla de respuesta vacía o con etiqueta en `JUEZ` y en la rúbrica;
   - el bloque RAE para el viejo;
   - después, **volver a medir las 12 conversaciones con el código final** y actualizar las cifras «nueva» y «vieja».
5. **A2.6.5 (BLOQUEANTE):**
   - completar H-17 con el formato y el momento;
   - en el informe, la tabla de sub-instrucciones con estado y evidencia literal;
   - pegar la salida literal de la batería: las 7 de `evaluar.py --comprobar`, todos los `comprobar_*.py` que se citan y la cola de `npm run build`.
6. Opcional: A2.6.6.

## Escalamiento
Esta es la **sexta ronda rechazada**. Las tareas 2.1 a 2.4 cumplen desde la ronda 5. La 2.5 está bloqueada por DEC-25. La 2.6 no converge.

**Causa de fondo:**
- **El ejecutor corrige el ejemplo, no la clase.**
  - Cuando la auditoría da 4 salidas, el respaldo atrapa exactamente esas 4.
  - Cuando da 2 frases de cambio de tema, la regla nueva atrapa exactamente esas 2 y rompe otras que antes funcionaban.
  - Cada ronda abre nuevos casos límite, porque la lógica sigue basada en listas de cadenas y expresiones regulares.
- **Las decisiones de diseño de D4 se toman en el código sin pasar por la persona,** como el piso de 0,64. Por eso cada ronda trae un comportamiento nuevo que hay que auditar.
- **La evidencia no se regenera.** La medición de conducta es de una ronda anterior, y el informe la presenta como actual.

**Recomendación concreta para la persona responsable:**
1. **Separar el merge ya.** Hacer merge de 2.1 a 2.4 y de 2.5 (PARCIAL, bloqueada por DEC-25) en un PR, y dejar 2.6 en una rama aparte. No vale la pena seguir arrastrando una fase entera por una tarea.
2. **Decidir D4.4 ahora, como persona, y escribirla en `decisiones.md`.** Se recomienda un solo umbral, sin piso aparte. Si el turno actual no tiene soporte propio, la política es `no_tengo_soporte` y el texto es fijo, generado por el servidor y no por el modelo. Con eso desaparecen A2.6.3 y A2.6.4, y gran parte de A2.6.1.
3. **Cambiar la estrategia del seguimiento:** que no dependa de palabras, sino del soporte medido del turno actual (instrucción 1). Así es comprobable sin red con la caché de vectores.
4. **Exigir que la medición de conducta se regenere en el mismo commit que el código que mide,** con el hash del commit dentro del JSON, y que `comprobar_pedagogia.py` falle si no coinciden.
5. **Cerrar 2.6 con H-17** sobre esa medición final.

# Fase 2 — Auditoría 5 (Claude Opus 5.5)
2026-12-02 · Commit auditado: ddaf771 (código en 3bbcf0d) · Rama: fase-2

## Dictamen: RECHAZADA
Esta ronda cerró bien:
- **La línea base (A2.4.1):** se volvió a congelar, y las 7 variantes la reproducen. La cifra que se registró (directas 14/16 → 16/16) es exacta.
- **Las respuestas sin soporte (A2.4.2):** C05 y C06 ya le dicen al alumno, en español, que el material no trata el tema.

Pero la ronda solo atendió los dos BLOQUEANTES, y solo en parte. De las 5 instrucciones de la auditoría 4, la 3, la 4 y la 5 (todas MAYOR) no se tocaron: ninguno de sus archivos cambió. Además:
- `redactar` sigue sin respaldo: si el modelo responde solo `[SIN_SOPORTE]`, el alumno recibe un mensaje vacío (lo reproduje sin red).
- `estado-fases.md` sigue marcando 2.6 como HECHA, aunque la auditoría 4 pidió dejarla PARCIAL hasta H-17.

## Batería reproducida
| Comando | Resultado |
|---|---|
| `npm ci` (en `chat-ia/`) | OK: `added 161 packages`. |
| `npm run build` (en `chat-ia/`) | **OK**: compila todas las rutas y el *middleware* (96 kB). |
| `npx tsc --noEmit` | **OK**: sin salida y sin errores. |
| `npm run lint` · `npm test` | No existen en `chat-ia/package.json` (llegan con la Fase 1). `git diff --stat main...fase-2 -- chat-ia` sale vacío: la rama no toca `chat-ia/`. |
| `python evaluar.py --variante <v> --comprobar --sin-red --grafo extraido/grafo-completo.json` con las 7 variantes | `linea base actual reproducida` · `dpr` · `ppr_paper` · `filtro_ejemplos` · `filtro_ids` · `recorte` · `sin_prefijo`: **las 7 reproducidas**. Después, `git status` sigue limpio. |
| Cobertura tras el recorte, línea base anterior (7db0d4a) frente a la nueva | En las 7 variantes: directa 14 → 16, difícil 8 → 8, todo 22 → 24. Coincide con `decisiones.md`. |
| `python -I tareas/comprobar_pedagogia.py` | `conducta 10 medicion 10 aciertos 10/10` |
| `python -I tareas/comprobar_hilo.py` | `hilo 5 anclas ok` |
| `python -I tareas/comprobar_soporte.py` | `soporte umbral=0.67 fuera_max=0.635 dentro_min=0.703`. Igual que en la ronda 4. |
| `comprobar_eval` · `comprobar_indice` · `comprobar_grafo_completo` · `comprobar_aciertos_lectura` · `comprobar_informe_recuperacion` · `comprobar_sinonimia` · `comprobar_respuesta` · `comprobar_pasajes_cinco` · `comprobar_prompt_usuario` · `comprobar_mensaje_lectura` | Todos OK: `preguntas 30 con dos pasajes 9` · `hash estable 509850 bytes` · `nodos=1278 aristas=15869` · `marcas 25` · `13778 aristas` · `25` en cada uno. |
| `redactar` con `hablar` simulado (sin red) | `'[SIN_SOPORTE]'` da `'\n\nFuente: ninguna.'` · `'no_tengo_soporte'` da `'no_tengo_soporte\n\nFuente: ninguna.'` · `''` da `'\n\nFuente: ninguna.'`. Ver A2.5.1. |
| `es_seguimiento` / `ancla_del_hilo` (sin red) | `True True '¿Qué es un adverbio?'` con «¿Y qué es la fotosíntesis?» y «Explícame qué es una integral». No cambia desde la ronda 4 (A2.4.5). |
| `git ls-files \| grep -c pyc` | `0` |
| `git log 7db0d4a..ddaf771` sobre `config.py`, `comprobar_soporte.py`, `preguntas-v*.jsonl`, `conversaciones-v1.jsonl`, `comprobar_hilo.py`, `medir_pedagogia.py`, `pedagogia.py` y `pendientes-humanos.md` | **Sin commits.** |
| `run_indexacion.py --desde-cero` · `docker build` | No los ejecuté: el primero reescribe artefactos versionados y no hay Docker (H-06b). NO VERIFICABLE AQUÍ. |

## Criterios de cierre
| Tarea | Criterio (literal) | Dictamen | Evidencia del auditor |
|---|---|---|---|
| 2.1 | "`python evaluar.py --variante actual` reproduce la línea base de forma determinista, salvo el juez." | **CUMPLE** | Las 7 variantes dan `linea base … reproducida`, sin red y sin escribir. La actualización está registrada en `decisiones.md`, con cifras correctas. |
| 2.2 | "la variante ganadora queda registrada en `decisiones.md`. Este resultado alimenta **D1**." | CUMPLE | Sin cambios. D1 (c) sigue registrada. |
| 2.3 | "el tutor siempre recibe 5 pasajes, o menos solo si no hay más." | CUMPLE | `cupo()` no cambia. `comprobar_pasajes_cinco`: 25. Los 10 casos medidos llevan 5 pasajes. |
| 2.4 | "`evaluar.py` muestra la variante elegida frente a la línea base. No empeora las preguntas directas y mejora o empata las multi-salto." | CUMPLE | La línea base vuelve a reproducirse. `dpr` y `actual` son idénticas: directa 16/16 tras el recorte y difícil 8/9 tras el recorte (9/9 en el top 5). |
| 2.5 | "el índice se reconstruye de cero con un comando y da el mismo hash. La variante promovida mejora la cobertura del conjunto difícil." | BLOQUEADO (decisión DEC-25 / H-16) | Sin cambios. El paso de DEC-25 está bien especificado. |
| 2.6 | "los casos muestran cuándo Pluma explica, cuándo guía y qué hace sin soporte. La calificación del quiz sigue siendo por código." | **CUMPLE PARCIAL** | En la nueva medición, los 10 casos muestran la conducta esperada, incluidos C05 y C06. `quiz.py` no cambia. Pero el resultado es frágil: <br>- no hay respaldo si el modelo vuelve a responder solo el marcador (A2.5.1); <br>- un cambio de tema dentro del hilo sigue recibiendo la política `explicar` (A2.4.5); <br>- el único control automático todavía puede aprobar fallos (A2.4.3); <br>- H-17 sigue abierta. |

## Hallazgos originales
| ID | Tarea | ¿Corregido en la causa? | Comentario |
|---|---|---|---|
| R1 | 2.2–2.4 | Sí, por D1 (c) | Sin cambios. |
| R2 | 2.1 | **Sí** | El arnés vuelve a reproducir su línea base en las 7 variantes. |
| R3 | 2.5 | Sí, en su alcance | Sin cambios. |
| R4 | 2.5 | No (declarado) | Pendiente de DEC-25 (H-16). |
| M16, M19, M22 | 2.5 | Sí | Sin cambios. |
| M17, M18, M20 | 2.5 | Parcial | Siguen abiertos los menores A2.1.9, A2.1.10 y A2.1.14. |
| M21 | 2.5 | Casi | Sigue fijo `agente-ai-tutor` en `calcular_embeddings.py:49`, `etiquetar.py:18` y `:70`, y `leer_una.py:35`. |
| M23 | 2.4 | Sí, con reparo | Sin cambios. |
| G2 | 2.6 | **Parcial** | En los casos medidos, REQ-13 ya funciona. Siguen abiertas la causa en el código (sin respaldo, A2.5.1), la herencia de soporte en un cambio de tema (A2.4.5) y el umbral sin calibrar (A2.4.4). |
| M4 | 2.6 | Sí | Roles reales de la API y pasajes delimitados. |
| Atribución fija | 2.6 | Sí, con reparo | Sin cambios. Los detalles menores de A2.4.7 siguen abiertos. |

## Hallazgos de esta auditoría

### [MAYOR] A2.5.1 — A2.4.2 solo se cerró en el prompt: `redactar` sigue sin respaldo y no hay prueba con `hablar` simulado
- **Dónde:**
  - `responder_pluma.py:530-544` (`redactar`);
  - `responder_pluma.py:537`, que todavía inyecta `Política de este turno: no_tengo_soporte.`;
  - `responder_pluma.py:483`, que borra `[SIN_SOPORTE]` sin dejar nada en su lugar;
  - `tareas/comprobar_pedagogia.py:83-89`.
- **Qué pasa:**
  - La ronda reescribió el prompt (`:64-65`) y volvió a medir. C05 y C06 salen bien **en esta muestra**.
  - Pero la auditoría 4 pidió además dos cosas:
    - un respaldo en `redactar` para cuando el texto visible queda vacío o es solo la etiqueta;
    - una prueba sin red con `hablar` simulado.
  - No se hizo ninguna de las dos. `grep "hablar *="` sobre `material/` no encuentra nada.
  - El modelo es estocástico, y en la ronda 4 este mismo C05 devolvió solo el marcador. Hoy nada impide que el alumno vuelva a recibir un mensaje vacío.
  - Las nuevas aserciones de `comprobar_pedagogia.py` solo revisan el JSON ya guardado, no el camino de `redactar`.
- **Cómo reproducir:** desde `workflow/arquitectura/material`:
  ```text
  python -I -c "import sys,os;sys.path.insert(0,os.getcwd());import responder_pluma as rp;m=[{'role':'user','content':'¿Cuál es la capital de Francia?'}]
  for s in ['[SIN_SOPORTE]','no_tengo_soporte','']:
      rp.hablar=lambda c,p,u,t,s=s: s; print(repr(s),'->',repr(rp.redactar(m,[])))"
  # '[SIN_SOPORTE]' -> '\n\nFuente: ninguna.'
  # 'no_tengo_soporte' -> 'no_tengo_soporte\n\nFuente: ninguna.'
  # '' -> '\n\nFuente: ninguna.'
  ```
- **Afecta a:** el criterio de 2.6 («qué hace sin soporte»), REQ-13 y G2.
- **Para cerrarlo:**
  - en `redactar`, si `texto_visible(crudo)` queda vacío, o, sin las palabras de la política, queda igual a una etiqueta (`no_tengo_soporte`, `sin_soporte`, `política…`), reemplazarlo por un texto fijo. Por ejemplo: «No tengo soporte en el material del curso para eso; consulta con tu docente.»;
  - una prueba sin red en `comprobar_pedagogia.py` que simule `hablar` con estas cuatro salidas y exija un cuerpo no vacío y sin etiquetas: `"[SIN_SOPORTE]"`, `"no_tengo_soporte"`, `""` y `"  [sin_soporte] "`.

### [MAYOR] A2.4.3 (sigue abierto) — La medición todavía puede aprobar fallos
- **Dónde:** `tareas/comprobar_pedagogia.py:82` y `:92-93`; `medir_pedagogia.py:30-37`, `:84` y `:99-103`. **`medir_pedagogia.py` no cambió en esta ronda.**
- **Qué pasa:** de las cuatro cosas pedidas, solo se hizo una a medias.
  - **Hecho:** se exige un cuerpo no vacío y sin `no_tengo_soporte` (`:83-84`).
  - **Sigue igual — el control por REQ se pisa:** `por_req[item["req"]] = ok`. REQ-10 (C01 y C10) y REQ-11 (C02 y C03) pasan aunque falle el primer caso.
  - **Sigue igual — el juez no cambió:** ni `JUEZ` ni la rúbrica dicen que una respuesta vacía o que solo trae la etiqueta vale 0.
  - **Sigue igual — al viejo le falta el bloque RAE:** `pedir_viejo` usa `prompt_viejo(mensajes, pasajes)` sin RAE. C09 «vieja» sigue fallando por eso, así que la cifra «vieja 8/10» del informe sigue sesgada.
- **Cómo reproducir:**
  - `git log 7db0d4a..ddaf771 -- workflow/arquitectura/material/medir_pedagogia.py` no devuelve commits;
  - leer `comprobar_pedagogia.py:82`;
  - en `conducta-respuestas.json`, C09 tiene `rubrica_vieja.acierto = False`.
- **Afecta a:** CHECK-10 a CHECK-16, «Medir el prompt aparte» y G2.
- **Para cerrarlo:** lo mismo que pidió la auditoría 4:
  - `all()` por REQ;
  - la regla de respuesta vacía o con etiqueta en `JUEZ` y en la rúbrica;
  - el mismo RAE para el viejo;
  - volver a medir y corregir «vieja N/10».

### [MAYOR] A2.4.4 (sigue abierto) — El umbral no se calibró con preguntas cercanas al dominio
- **Dónde:** `config.py:20-21`, `tareas/comprobar_soporte.py`, `preguntas-v1.jsonl` y `preguntas-v2.jsonl`. **Ninguno cambió en esta ronda.**
- **Qué pasa:**
  - Siguen 5 + 1 preguntas `fuera`, todas lejanas al dominio.
  - `comprobar_soporte.py` no incluye las anclas reales ni C07.
  - En la nueva medición, C07 («¿Y eso?», sin contenido) sigue en **0,713** con `p46:0047`, por encima del mínimo con soporte real (E21, 0,703).
  - La franja entre 0,635 (el máximo `fuera`) y 0,703 no tiene ni un dato cercano al dominio.
- **Cómo reproducir:**
  - `grep -c '"sin_soporte": true' extraido/eval/preguntas-v*.jsonl` da `5` y `1`;
  - en `conducta-respuestas.json`, C07 tiene `hay_soporte: True` y su primer pasaje es `p46:0047`, con 0,713.
- **Afecta a:** REQ-13, D4.4, H-16 y el criterio de 2.6.
- **Para cerrarlo:** lo mismo que pidieron las auditorías 3 y 4:
  - 8 o más preguntas `fuera` cercanas al dominio;
  - las anclas reales y C07 en `comprobar_soporte.py`;
  - la distribución completa en `decisiones.md`;
  - actualizar H-16.

  Otra opción es aplicar la recomendación 3 del escalamiento de la ronda 4: que el servidor no quite los pasajes por umbral y solo sugiera. Así este hallazgo deja de bloquear, pero hay que registrarlo como decisión de D4.4.

### [MAYOR] A2.4.5 (sigue abierto) — Un cambio de tema dentro del hilo hereda el soporte del ancla
- **Dónde:** `responder_pluma.py:112-133` (`es_seguimiento`), `:388` y `:303`. **Sin cambios.**
- **Qué pasa:**
  - «¿Y qué es la fotosíntesis?» y «Explícame qué es una integral» se siguen tratando como seguimiento.
  - El ancla sigue siendo el turno anterior y conserva sus 3 pasajes.
  - `hay_soporte` usa el máximo de todos los pasajes. Resultado: la política es `explicar` sobre un tema fuera del material.
  - Siguen sin existir casos de varios turnos con cambio de tema.
- **Cómo reproducir:**
  ```text
  python -I -c "import sys,os;sys.path.insert(0,os.getcwd());import responder_pluma as rp;print(rp.es_seguimiento('¿Y qué es la fotosíntesis?'),rp.es_seguimiento('Explícame qué es una integral'),ascii(rp.ancla_del_hilo(['¿Qué es un adverbio?','¿Y qué es la fotosíntesis?'])))"
  # → True True '\xbfQu\xe9 es un adverbio?'
  ```
- **Afecta a:** REQ-13 en conversaciones, D4 y G2.
- **Para cerrarlo:** lo mismo que pidió la auditoría 4:
  - que la política tenga en cuenta el soporte propio del turno actual cuando abre un tema;
  - restringir las reglas de `¿Y…?` y `explícame`;
  - 2 o más casos de cambio de tema en `conversaciones-v1.jsonl` y en `comprobar_hilo.py`, con la política comprobada sin red.

### [MAYOR] A2.5.2 — El estado y el informe siguen declarando 2.6 HECHA y omiten tres instrucciones MAYOR sin explicar por qué
- **Dónde:** `estado-fases.md` (fila 2.6: «HECHA … `redactar` + juez 10/10») y `F2-informe.md:5`.
- **Qué pasa:**
  - La auditoría 4 pidió expresamente dejar 2.6 PARCIAL hasta que H-17 tenga evidencia. No se cambió.
  - El informe no menciona las instrucciones 3, 4 y 5 de la ronda 4: ni las da por hechas, ni las difiere, ni las justifica.
  - Repite «con juez informado», como si el juez se hubiera corregido (no cambió).
  - Repite «vieja 8/10», que sigue sesgada (A2.4.3).
  - La recomendación 1 del escalamiento de la ronda 4 pedía pegar la salida literal de **todos** los `comprobar_*.py` y de `npm run build`. El informe pega 3 líneas resumidas.
- **Cómo reproducir:** comparar la sección «Instrucciones para la ronda de corrección» de `F2-auditoria-4.md` con `git show --stat 3bbcf0d` y con la fila 2.6 de `estado-fases.md`.
- **Afecta a:** la honestidad del informe y el criterio de 2.6.
- **Para cerrarlo:**
  - fila 2.6 en `PARCIAL`, con la nota «pendiente H-17 y A2.4.x»;
  - en el informe, una tabla con cada instrucción de la auditoría anterior y su estado: hecha (con evidencia), no hecha o diferida (con su porqué);
  - la salida literal de la batería.

### [MENOR] A2.5.3 — Pendientes menores sin cambios
- A2.4.6: `comprobar_hilo.py` prueba una copia de `pasajes_del_hilo`.
- A2.4.7: `texto_visible:485` reescribe los ejemplos incorrectos de puntuación. `[P1-P3]` y `[P2O5]`.
- A2.4.8: el BOM de `estado-fases.md` sigue presente. Los `x-goog-user-project` fijos y el recorte a 200 caracteres en el juez siguen sin cambios.
- La comprobación nueva `comprobar_pedagogia.py:84` solo busca `no_tengo_soporte`. No detecta otros ecos del prompt, como «Política de este turno».

## Revisión del informe del ejecutor
- **«Se recongeló la línea base … (7/7 `--comprobar`)»:** **exacto.** Lo reproduje en las 7 variantes, y la cifra de `decisiones.md` (14 → 16) coincide.
- **«Sin soporte, Pluma responde en español (C05/C06)»:** exacto en la medición guardada. Lo leí: C05 y C06 dicen que el material no cubre el tema y sugieren al docente. Pero no hay garantía en el código (A2.5.1).
- **«Conducta 10/10 con juez informado»:** la cifra coincide con el JSON. «Juez informado» no describe ningún cambio de esta ronda, y el juez conserva los defectos de A2.4.3.
- **«vieja 8/10»:** sesgada, por la falta del bloque RAE (A2.4.3). El fallo del viejo en C09 se debe a la medición.
- **«2.5 sigue PARCIAL (H-16)»:** exacto.
- **Lo que no dice:** que A2.4.3, A2.4.4 y A2.4.5 no se atendieron, que no hay respaldo en `redactar` y que 2.6 sigue HECHA con H-17 abierta (A2.5.2).

## Pendientes humanos y decisiones
- **D1 (c):** bien aplicada, y con la línea base ya consistente.
- **D3:** 0,95 se mantiene.
- **D4:**
  - la política está en el código;
  - D4.4 (el umbral de soporte) sigue sin datos suficientes (A2.4.4);
  - la política en los cambios de tema es incorrecta (A2.4.5).
- **DEC-05:** esta fase no toca `chat-ia/`: el `diff` está vacío. No hay ninguna forma nueva de que el cliente elija o cambie su rol, ni ninguna exposición nueva de textos de alumnos en la vista docente.
- **H-16 (umbral y DEC-25):**
  - el paso de DEC-25 es suficiente;
  - el del umbral sigue sin serlo: la persona tendría que decidir sin preguntas cercanas al dominio y sin ver que C07 llega a 0,713;
  - no hay evidencia aportada.
- **H-17 (revisión humana de las 10):**
  - sin cambios en `pendientes-humanos.md`;
  - sigue faltando el formato de la evidencia: una tabla id · REQ · acierto/fallo · motivo, con nombre y fecha;
  - sigue faltando la indicación de que se haga sobre la medición **final**, después de cerrar A2.4.3, A2.4.5 y A2.5.1;
  - no hay evidencia aportada.
- **H-14 y H-15:** sin cambios ni evidencia. No pertenecen a ninguna puerta de fase.

## Instrucciones para la ronda de corrección
1. **A2.5.1 (MAYOR):**
   - agregar en `redactar` el respaldo de texto fijo para cuando el cuerpo visible queda vacío o es una etiqueta;
   - agregar a `comprobar_pedagogia.py` la prueba sin red con `hablar` simulado (`"[SIN_SOPORTE]"`, `"no_tengo_soporte"`, `""` y `" [sin_soporte] "`).
2. **A2.4.5 (MAYOR):**
   - hacer que la política tenga en cuenta el soporte propio del turno actual cuando abre un tema, y restringir `¿Y…?` y `explícame`;
   - agregar 2 o más casos de cambio de tema fuera del material a `conversaciones-v1.jsonl` y a `comprobar_hilo.py`, con la política comprobada sin red;
   - volver a correr `evaluar.py --comprobar` en las 7 variantes y, si cambia algún ancla, volver a congelar y registrarlo.
3. **A2.4.3 (MAYOR):**
   - `all()` por REQ en `comprobar_pedagogia.py`;
   - la regla de respuesta vacía o con etiqueta en `JUEZ` y en la rúbrica;
   - el bloque RAE para el viejo en `pedir_viejo`;
   - volver a medir las 10 y actualizar las cifras «nueva» y «vieja».
4. **A2.4.4 (MAYOR):** una de estas dos opciones:
   - (a) 8 o más preguntas `fuera` cercanas al dominio, vectorizadas; las anclas reales y C07 en `comprobar_soporte.py`; la distribución completa en `decisiones.md`; actualizar H-16;
   - (b) registrar como decisión de D4.4 que el servidor no quita los pasajes por umbral y solo sugiere, con una prueba de que la política resultante es la esperada en C05, C06 y C07.
5. **A2.5.2 (MAYOR):**
   - fila 2.6 de `estado-fases.md` en `PARCIAL`;
   - completar H-17 con el formato de la evidencia y el momento en que debe hacerse;
   - en el informe, una tabla instrucción → estado → evidencia, y la salida literal de la batería: las 7 de `evaluar.py --comprobar`, todos los `comprobar_*.py` y `npm run build`.
6. Opcional: A2.5.3.

## Escalamiento
Esta es la **quinta ronda rechazada**. En esta ronda:
- **convergió** la parte mecánica: la línea base y el texto de C05 y C06;
- **no convergió** todo lo demás: 3 de las 5 instrucciones no se tocaron, y de una cuarta se hizo la mitad visible (el prompt) y no la defensa en el código.

**Por qué no converge:**
- **Cada ronda arregla lo que tiene un comando de verificación que falla, y deja lo que exige diseñar.** El hilo con cambio de tema, el umbral y un juez confiable son decisiones de diseño de D4, no correcciones.
- **El informe no rinde cuentas instrucción por instrucción.** Por eso las omisiones no se ven hasta la auditoría.

**Recomendación concreta para la persona responsable:**
1. **Separar el merge.** 2.1 a 2.4 ya cumplen. Si se necesita avanzar, hacer merge de esas tareas y dejar 2.6 en otra rama o en un PR aparte, con el estado `PARCIAL`.
2. **Decidir D4.4 ahora, como persona.** Se recomienda la opción (b) de la instrucción 4: el servidor no quita los pasajes por umbral, y un respaldo de texto fijo garantiza el mensaje de «no tengo soporte». Así desaparece la calibración frágil y A2.4.4 deja de bloquear.
3. **Exigir en el prompt del ejecutor la tabla instrucción → estado → evidencia.** Sin ella, la ronda no se audita.
4. **Cerrar 2.6 con H-17**, hecha sobre la medición final, y no con el juez LLM.

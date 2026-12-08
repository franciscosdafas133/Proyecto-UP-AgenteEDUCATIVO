# Ficha del pedido (TASK-54)

El paso 1 (`comprension.py`) lee cada mensaje nuevo del alumno con el modelo, viendo los mensajes anteriores, y deja una ficha. Los demás pasos la leen en vez de tener cada uno su regla.

| Campo | Valores | Quién lo lee | Regla que reemplaza |
|---|---|---|---|
| `quiere` | revision, texto, ejercicio, concepto, intento, ayuda, temas, social, rae, otro | `pedagogia.py` (política, ayuda o intento, saludo, ejercicio, RAE), `revision.py` (qué texto revisar, temas vistos) | `pide_rae`, `es_pedido_ayuda`, `es_social`, `es_contexto`, `es_ejercicio`, `es_concepto`, `PIDE_REVISION` y el mínimo de 200 caracteres |
| `sigue_tema` | true / false | `responder_pluma.es_seguimiento`: qué mensaje ancla la búsqueda en el manual | las expresiones de `es_seguimiento` |
| `palabra` | la entrada de diccionario, solo si `quiere` es rae | `responder_pluma.palabra_para_rae`: qué palabra se manda a la RAE | la regla que tomaba la palabra después de «rae» |

- Cascada: modelo liviano (`PLUMA_MODELO_FICHA`, por defecto `gemini-3.5-flash-lite`; llamada JSON corta, mientras se busca en el manual) → reglas de siempre si el modelo falla, tarda más de 4 s o devuelve algo inválido.
- Memoria: la ficha se guarda en la sesión (`fichas`, por huella del texto, sin el texto del alumno). Cada mensaje se lee una vez.
- `PLUMA_COMPRENSION=0` la apaga. Sin sesión (scripts, pruebas) no llama al modelo.
- Fuera de la ficha: quiz, foto y práctica guiada se abren en el navegador (`chat-ia/lib/intencion.ts`) antes de llegar aquí; el quiz además tiene la función `hacer_quiz` del modelo.
- Propuesta sin aplicar (requiere aprobación): un campo `buscar` con la pregunta limpia para HippoRAG.

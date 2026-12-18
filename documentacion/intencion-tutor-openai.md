# Intención: EDÜKA con OpenAI

Escrito el 18/12/2026, para armar la arquitectura nueva a partir de estos requerimientos.

## Punto de partida

- Producción es `main`. Funciona muy bien con Gemini:
  - `gemini-3.5-flash` responde, con razonamiento «low»;
  - `gemini-3.5-flash-lite` hace la ficha;
  - `gemini-embedding-001`, de 768 dimensiones, hace los vectores.
- El chat usa **DPR**: compara la pregunta con las páginas y trae las más parecidas. No usa el grafo de HippoRAG (decisión D1, opción c).
- Flujo de producción:
  1. El alumno escribe.
  2. Si pide práctica o un quiz, la app lo atiende por su propia ruta.
  3. La ficha de comprensión anota la intención, si sigue el tema y la palabra para la RAE.
  4. DPR trae los 5 pasajes más cercanos y el mínimo de parecido decide si hay soporte.
  5. Las reglas deciden: RAE, revisión, o la frase fija si no hay soporte.
  6. PLUMA responde con método socrático, anclada al material.
  7. El cierre pone la fuente.

## Qué queremos

1. **Cambiar el ecosistema a OpenAI.**
2. **Rendir igual o mejor que con Gemini.**
3. **El menor costo posible.**
4. **Reemplazar los parches específicos por un flujo que funcione en cualquier situación**, con capas generales y robustas. Se parte de `main`, sin rehacer desde cero.
5. **Una sola ficha de comprensión** que entienda el pedido y reescriba la pregunta en una consulta clara, sin perder el tema. Todos los pasos leen la misma ficha. Tiene que cubrir:
   - «¿y eso?» y «lo anterior»;
   - un saludo;
   - la duda de una palabra;
   - la revisión de un texto;
   - una pregunta del curso.
6. **Mejorar sobre todo dos capas:** la entrada (ficha) y la búsqueda.
7. **Que la arquitectura no dependa de un proveedor.** Hoy `main` espera el índice de Gemini: con el índice large en su lugar, el chat no busca. El cambio de modelo o de índice no debe romper el tutor.
8. **Orden:** primero encontrar la arquitectura ideal, que funcione tan bien como Gemini. Después, adaptarla a OpenAI.
9. **Presupuesto:** como máximo 7 dólares de API en todo el armado de la arquitectura.
10. **Mantener lo que ya funciona:**
   - trazabilidad: la respuesta se apoya en pasajes con página;
   - no inventar: si el material no cubre el tema, frase fija;
   - PLUMA socrática;
   - cierre con la fuente;
   - práctica y quiz aparte.

## Reglas de trabajo

- Solo local: sin commit, sin PR y sin subir a GitHub hasta que Francisco lo pida.
- Las decisiones las aprueba Francisco. Quien ayuda propone y mide; no decide.
- El método de búsqueda no cambia sin aprobarlo como adaptación.
- La clave de OpenAI no se muestra ni se copia a otros archivos.

## Antecedentes medidos (18/12/2026)

Esto se midió en pruebas locales. Sirve de referencia; no es una decisión.

**Lo que hay en esta máquina**
- Índice con `text-embedding-3-large`: 3072 dimensiones, 194 pasajes, en `workflow/arquitectura/material/extraido/embeddings.json` (fuera de git).
- Clave de OpenAI en `chat-ia/.env.local`.

**Búsqueda**
- El mínimo 0,67 se calibró para Gemini. Cada modelo puntúa en su propia escala, así que hay que medirlo de nuevo para el modelo que se use.
- El envoltorio «Instruct/Query» viene de HippoRAG. OpenAI no lo necesita: el propio código de HippoRAG lo quita cuando usa OpenAI.
- Con 3-large y la pregunta sin envoltorio, en 42 preguntas del curso:
  - la página correcta queda primera en 35 (33 con envoltorio);
  - queda entre las 5 en las 42.
- En esa misma medición, el curso queda en 0,45 o más y lo de fuera en 0,33 o menos. Un mínimo cerca de 0,40 los separa.
- 3-small es peor: 29 de 42 primera y 39 de 42 entre las 5.

**Modelo que responde**
Medido con 17 conversaciones de prueba, un juez fijo (gpt-5.5) y la rúbrica del proyecto. El caso de la RAE quedó fuera porque no había clave.

| Modelo | Aciertos (de 16) | Nota (de 2) | Pone la página | $ por 1000 mensajes |
|---|---|---|---|---|
| Gemini, producción | 14 | 1,91 | 5 de 8 | — |
| gpt-5.6-luna, razonamiento low | 13–15 | 1,81–1,86 | 5 de 8 | ~0,58 |
| gpt-4o-mini | 14 | 1,83–1,88 | 0 de 8 | ~0,45 |
| gpt-5.4-mini, low | 14 | 1,88 | 4 de 8 | 2,00 |
| gpt-5.6-terra, low | 14 | 1,89 | 8 de 8 | 4,46 |
| gpt-5.4-nano | 11–12 | 1,66 | 2 de 8 | ~0,70 |

**Datos técnicos de OpenAI**
- La línea «Fuente» lista solo las páginas que el modelo marca como [P1], [P2]. DPR siempre guarda en la traza qué pasajes se enviaron, pero si el modelo no marca, el cierre dice «Fuente: ninguna».
- Los modelos GPT-5:
  - piden `max_completion_tokens` en vez de `max_tokens`;
  - no aceptan temperatura;
  - con las herramientas del quiz, solo razonan por `/v1/responses`.

**Lo que se aprendió de una versión de prueba con ficha que reescribe**
- Hubo un hueco: si la ficha no dejaba consulta en una pregunta de contenido, no se buscaba y se daba por soportada. Así se explicaban integrales o fotosíntesis. Buscar con el texto del alumno lo cerró: las preguntas de fuera rechazadas subieron de 8 a 17 de 18.
- Lo que no mejoró:
  - buscar con la pregunta reescrita y también con la original;
  - pedir más parecido cuando la ficha dice «otro»;
  - un índice con preguntas inventadas por página: la página correcta primero bajó de 36 a 30.
- Todos los modelos, también Gemini, a veces dan la solución cuando toca una pista.

# Flujo de EDÜKA con OpenAI (versión para producción)

Estado: medido el 18/12/2026 contra Gemini, con el mismo banco y el mismo juez. Rama local `arquitectura-nueva`.

## Reglas básicas

1. Entender bien lo que pide el alumno.
2. Darle lo mejor del manual.
3. Si no está en el manual, decirlo. No inventar.
4. Gastar poco: como máximo 2 llamadas al LLM por mensaje (3 si revisa un texto, como hoy).

## Modelos en producción

| Uso | Modelo |
|---|---|
| Entender (ficha) y responder (PLUMA) | `gpt-5.6-luna`. PLUMA con razonamiento «low» |
| Búsqueda | `text-embedding-3-large`, 3072 dimensiones, 194 pasajes |

El juez (`gpt-5.5`) solo se usa para medir; el tutor no lo llama.

## Flujo

```
Mensaje del alumno
│
├─ ¿Adjunto o quiz en curso? ──► camino de siempre (responder_pluma._fluir), con el mismo enchufe
├─ ¿Pide práctica? (la app) ──► ruta de práctica, como hoy
│
▼
1. ENTENDER · llamada 1 (entender.py). Esquema JSON fijo. Ve el mensaje, 4 turnos y el índice del manual.
   quiere      explicar | ejercicio | pista | solucion | intento | revisar | objeta | rae | quiz |
               social | aclarar | volcado | otro
   sigue_tema · tema · seccion (código del índice o null) · consultas (1–2, con palabras del manual)
   palabra (RAE)
   Si falla o tarda > 4 s: ficha mínima (busca con el mensaje tal cual; PLUMA lee y entiende).
│
├─ social o aclarar ──► PLUMA sin buscar, como en main (2 llamadas)
├─ volcado ──► rechazo fijo. FIN · 1 llamada
│
▼
2. BUSCAR · embeddings (flujo.buscar_ancho)
   · Puntúa 40 páginas por consulta y se queda con 8.
   · CADA EJERCICIO VA CON SU TEORÍA: si la primera página es un ejercicio, la teoría de su tema entra 2.ª
     (la de la sección que eligió la ficha, si es del mismo tema). En práctica, la teoría trae su ejercicio.
   · En un seguimiento, entran primero las páginas del tema abierto (guardadas en la sesión).
│
├─ mejor parecido < piso (0,402, calibrado y guardado con el índice) ──► frase fija. FIN · 1 llamada
│
▼
3. DECIDIR · una sola tabla (flujo.decidir): intención + soporte + intentos → política
   ejercicio, pista, intento, solucion, quiz (reto) → pista · 2.º intento → explicar_solucion · rae → citar_rae · …
   Como en main: pedir la solución no salta la pista antes del 2.º intento.
│
▼
4. INSUMOS · RAE (API, sin LLM) si quiere = rae · revisión en todos los turnos, como en main (texto a corregir
   o tildes de una respuesta corta); lee la ficha traducida a las intenciones de main (flujo.A_MAIN)
│
▼
5. PLUMA · llamada 2, streaming. Prompt de sistema y notas por turno IGUALES a main, más solo esto:
   · Recibe cada página con su etiqueta: «Teoría · …», «Ejercicio · …».
   · Usa solo las que responden y las marca [P#]; si ninguna responde, [SIN_SOPORTE] → frase fija.
   · Lo que atribuya al manual debe estar en una página enviada.
   · En una pista: no escribe la palabra u oración corregida; guía con una pregunta.
│
▼
6. CIERRE · «Fuente: …» con las páginas marcadas (responder_pluma.responder_turno, sin cambios)
```

## Resultado contra Gemini (main)

| | Gemini (main) | Este flujo |
|---|---|---|
| Juez: aciertos (16 casos, sin RAE) | 14 | **15** |
| Juez: nota media | 1,91 | **1,92** |
| Pone la página de la fuente | 5 de 8 | **7 de 8** |
| Conducta correcta (17) | — | 17 |
| Búsqueda: le llega la página correcta (25 comunes) | 25 | 24 |
| Búsqueda: le llega la teoría del tema (25 comunes) | 25 | 25 |
| Preguntas del curso rechazadas por error (210 variantes) | — | 0 |
| Preguntas de fuera rechazadas | — | 16 de 17 (la otra la lee PLUMA) |
| Llamadas al LLM por mensaje | 2 | 1,6 |
| Costo por 1000 mensajes | — | ~0,66 $ |

## Decisiones tomadas con datos

| Decisión | Por qué |
|---|---|
| La ficha no veta temas «fuera del curso» | Con veto rechazaba 13 de 210 preguntas del curso (lecturas: Hubble, Aristóteles). Sin veto, 0 |
| Cada ejercicio con su teoría, en vez de forzar la sección primero | Forzar la sección arreglaba unas preguntas y rompía otras; el par asegura las dos piezas |
| Intención «ejercicio» → pista | Sin ella, «¿cuál es el sujeto de…?» se respondía entero (C15) |
| Aviso de pista y de fidelidad en PLUMA, siempre | Antes dependían de listas de palabras. Corrigió C02; C10 sigue fallando (agrega una regla que no estaba en las páginas enviadas) |
| Sin el envoltorio Instruct/Query | Es de HippoRAG para su modelo; con OpenAI empeora (35 frente a 33 de 42) |

## Lo que cambia para el alumno respecto de main

Verificado contra `main`:

- Sin cambios: el prompt de sistema de PLUMA, `pedagogia.py`, `revision.py`, `quiz.py`, `trazabilidad.py`, `socratico.py`, `quiz_practico.py` y `foto.py`.
- Sin cambios: las notas por turno de main (reto con ejemplo del banco, texto argumentativo, «eso», «punto final», RAE y revisión).
- Saludos y aclaraciones los sigue respondiendo PLUMA.
- Lo único nuevo en la nota de cada turno:
  - las páginas son candidatas, traen su etiqueta teoría o ejercicio, y se usan solo las que responden;
  - nada se atribuye al manual si no está en una página enviada;
  - en una pista no se escribe la palabra u oración ya corregida.

La medición del 18/12 (15 de 16, nota 1,92) se hizo antes de devolver los saludos a PLUMA y las notas de main. Por eso las llamadas por mensaje suben de 1,6 a cerca de 1,7.

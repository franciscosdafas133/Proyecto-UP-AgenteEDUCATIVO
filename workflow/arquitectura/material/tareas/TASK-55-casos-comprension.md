# TASK-55 — Casos de prueba del paso 1

**Depende de:** TASK-54  
**Entrada:** las 48 frases de la sonda (scratchpad), los casos del documento «AGENTE IA TUTOR» (RAE y párrafo)  
**Salida:** `../extraido/comprension/casos.json`

## Objetivo

Tener frases de alumno con la ficha esperada escrita a mano, para medir el paso 1 antes y después.

## Qué hacer

1. Cada caso: los mensajes previos (si los hay), el mensaje del alumno y la ficha esperada.
2. Cubrir: palabra de la RAE, pedido de revisión (texto largo y corto), ayuda frente a intento, actividad pedida o solo mencionada, seguir el tema o cambiarlo.
3. Marcar 15 casos como `corto`: los que más fallan hoy. Son los de la prueba del método (TASK-57).

## Termina cuando

El usuario revisó las fichas esperadas.

## Prohibido

Casos ambiguos donde ni una persona sabría qué pide el alumno.

# TASK-57 — Prueba corta: ¿el modelo llena bien la ficha?

**Depende de:** TASK-56  
**Entrada:** los 15 casos `corto` de `../extraido/comprension/casos.json`  
**Salida:** `../informe-comprension.md` (sección «Modelo»)

## Objetivo

Decidir con pocas llamadas si el método sirve antes de construirlo.

## Qué hacer

1. Una llamada corta por caso, con razonamiento mínimo y salida JSON: el modelo recibe el mensaje y los anteriores, y devuelve la ficha.
2. Comparar con la ficha esperada, campo por campo, junto a las reglas de hoy.

## Termina cuando

El informe dice aciertos del modelo y de las reglas en los mismos 15 casos. Si el modelo acierta 13 o más, se sigue con TASK-58. Si no, se para y se revisa con el usuario.

## Prohibido

Más de 15 llamadas. Ajustar las instrucciones mirando las respuestas y volver a medir sobre los mismos casos sin decirlo en el informe.

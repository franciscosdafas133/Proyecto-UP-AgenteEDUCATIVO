# TASK-65 — No decir «según la RAE» sin haberla consultado

**Depende de:** nada  
**Entrada:** `../responder_pluma.py` (`preparar`, `cerrar`)  
**Salida:** el mismo archivo

## Objetivo

En la captura del documento, a «¿puedes consultar a la rae?» EDÜKA respondió «Según la Real Academia Española…» sin haber consultado la RAE: no se buscó ninguna palabra y el modelo respondió de memoria. El prompt ya lo prohíbe, pero el modelo no lo cumplió.

## Qué hacer

1. Si la política es citar la RAE y no llegó ficha de la RAE, avisarle al modelo que no hubo consulta: debe decirlo y pedir la palabra.
2. En el control final, si la respuesta atribuye algo a la RAE y no hubo ficha, no se muestra así.

## Termina cuando

Un caso sin ficha de la RAE no sale con «según la RAE» (prueba sin red con el modelo simulado).

## Prohibido

Tocar la API de la RAE: `consulta_rae`, `_ficha_rae`, `cargar_clave_rae`, la URL y la clave.

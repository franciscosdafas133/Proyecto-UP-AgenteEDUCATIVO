# TASK-58 — Construir el paso 1

**Depende de:** TASK-57 aprobada  
**Entrada:** cascada del PR #34 (`intencion.py`, ejemplos), `intencion.py` de main (quiz, foto, guiada)  
**Salida:** módulo del paso 1 que devuelve la ficha

## Objetivo

Que un solo paso entienda el pedido y entregue la ficha.

## Qué hacer

1. Ampliar la cascada para que devuelva la ficha completa: ejemplos primero, modelo solo si hay duda, reglas de hoy como respaldo.
2. Juntar con el `intencion.py` de main: los dos archivos tienen el mismo nombre y hoy chocan.
3. Guardar la ficha en la sesión, como la cascada guarda la intención.

## Termina cuando

`comprobar_comprension.py` sin red sale 0 (cascada, fallas y respaldo).

## Prohibido

Tocar la API de la RAE: `consulta_rae`, `_ficha_rae`, `cargar_clave_rae`, la URL y la clave. Cambiar la búsqueda HippoRAG por dentro.

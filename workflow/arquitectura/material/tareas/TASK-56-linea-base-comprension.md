# TASK-56 — Línea base: cuánto entienden las reglas de hoy

**Depende de:** TASK-55  
**Entrada:** `../extraido/comprension/casos.json`  
**Salida:** `comprobar_comprension.py`, `../informe-comprension.md`

## Objetivo

Medir sin llamar al modelo cuántos casos leen bien las reglas actuales.

## Qué hacer

1. Pasar cada caso por las reglas reales (`es_seguimiento`, `texto_en_revision`, `es_pedido_ayuda`, `decidir_conducta`, `canal_pedido`, `palabra_para_rae`).
2. Escribir en el informe aciertos por campo de la ficha y la lista de fallas.

## Termina cuando

`comprobar_comprension.py --reglas` sale 0 e imprime la cuenta. Primera medición en la sonda: 21 de 48.

## Prohibido

Cambiar las reglas en esta tarea.

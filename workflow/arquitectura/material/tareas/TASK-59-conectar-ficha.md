# TASK-59 — Que cada paso lea la ficha

**Depende de:** TASK-58  
**Entrada:** `../responder_pluma.py`, `../pedagogia.py`, `../revision.py`, `../intencion.py`  
**Salida:** cambios acotados en esos archivos

## Objetivo

Reemplazar las reglas sueltas por la ficha, una por una.

## Qué hacer

1. Seguir el tema (`es_seguimiento`): usa `sigue_tema`.
2. Revisión (`texto_en_revision`): revisa cuando `quiere` es revisión, sin mínimo de 200 caracteres.
3. Ayuda o intento (`decidir_conducta`): usa `quiere`.
4. Actividad (`canal_pedido`): usa `quiere`.
5. Palabra para la RAE (`palabra_para_rae`): usa `sobre`. Solo cambia qué palabra se manda; la consulta a la API queda igual.
6. Búsqueda en el manual: usa `buscar` en vez del mensaje tal cual. **Propuesta, requiere aprobación:** es una adaptación de la pregunta que recibe HippoRAG, no del método.

## Termina cuando

Las 45 `tareas/comprobar_*.py` dan el mismo resultado que en main y `comprobar_comprension.py` sale 0.

## Prohibido

Lo mismo que TASK-58. Cambiar el system prompt en esta tarea.

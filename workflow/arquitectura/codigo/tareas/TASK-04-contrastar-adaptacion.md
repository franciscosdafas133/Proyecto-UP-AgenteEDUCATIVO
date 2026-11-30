# TASK-04 — Contrastar funciones principales con cambios-de-adaptacion

**Estado:** hecha (entregable `../contraste-adaptacion.md`)  
**Depende de:** TASK-03  
**Enlace:** REQ-05  
**Carpeta de trabajo:** `../hipporag/src/hipporag/`

## Objetivo

Abrir las funciones que importan para el idioma y comprobar que `cambios-de-adaptacion.md` cuadra con el código **que está en esta carpeta**.

## Documentos a contrastar

- `../../cambios-de-adaptacion.md`
- `../../../flujo-de-trabajo-espanol/adaptacion-detalle.md`
- `../partes-idioma.md`

## Archivos de código a abrir (locales)

| Paso | Archivo local |
|---|---|
| 4 NER | `prompts/templates/ner.py` |
| 5 Triples | `prompts/templates/triple_extraction.py` |
| 15 Embeddings pregunta | `prompts/linking.py` |
| 18 Filtro | `prompts/filter_default_prompt.py` + `rerank.py` |
| 25 Lectura | `prompts/templates/rag_qa_musique.py` |
| 25–26 Etiquetas y split | `HippoRAG.py` (armar mensaje y `split('Answer:')`) |

## Qué hacer

1. Por cada fila de `cambios-de-adaptacion.md`: ¿existe el archivo aquí? ¿la función que lo usa es esa? ¿qué se reescribe vs qué se deja igual está bien?
2. Confirmar en código lo que el MD dice que **no** se traduce (claves JSON, marcadores `[[ ## ... ## ]]`, grafo, PPR, `text_processing`).
3. Si el MD y el código no coinciden, anotar el hueco. En esta tarea **no** se editan plantillas.

## Termina cuando

Hay una tabla de contraste con veredicto cuadra / no cuadra por cada cambio, con ruta real bajo `../hipporag/`.

## Entregable

`../contraste-adaptacion.md` (se crea al cerrar esta tarea):

| Cambio (AD / paso) | Archivo en hipporag/ | Función | ¿Cuadra? | Nota |

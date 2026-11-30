# TASK-02 — Reconocer el código y el flujo que corre

**Estado:** hecha (entregable `../reconocimiento-flujo.md`)  
**Depende de:** —  
**Enlace:** REQ-05  
**Carpeta de trabajo:** `../hipporag/`

## Objetivo

Revisar **en local** la copia de GitHub y dejar claro el recorrido que ejecuta el recuperador: de documento a grafo y de pregunta a respuesta.

## Archivos a abrir (locales)

- `../hipporag/COMMIT` y `../hipporag/ORIGEN.md`
- `../hipporag/src/hipporag/HippoRAG.py` → `index`, `rag_qa`, `retrieve`, `qa`
- `../hipporag/src/hipporag/information_extraction/openie_openai.py`
- Contraste: `../../../flujo-de-trabajo-ingles/hipporag2-flujo.png`

## Qué hacer

1. Confirmar commit `d5c8329` en `COMMIT`.
2. Seguir `index`: preproceso → hash/embedding del pasaje → OpenIE (o caché) → normalizar → embeddings entidad/hecho → aristas → sinonimia (si hay chunk nuevo) → `graph.pickle`.
3. Seguir `rag_qa` → `retrieve` → `qa`: embeddings de la pregunta → hechos → filtro → PPR o desvío DPR → corte 200 → lectura 5 → respuesta.
4. Anotar vueltas y desvíos: OpenIE guardado, sin chunk nuevo, filtro vacío, otra pregunta.
5. Contrastar con `hipporag2-flujo.png`. Si no calza, anotar el desajuste. No inventar pasos.

## Termina cuando

Existe un mapa del camino `index` → `rag_qa` con entradas, salidas y desvíos, escrito tras abrir los archivos de `../hipporag/`, y contrastado con el flujo en inglés.

## Entregable

Notas en `../reconocimiento-flujo.md` (se crea al cerrar esta tarea).

# Adaptación al español

Aquí se adapta el recuperador al español. El original en inglés no se toca: vive en `../codigo/hipporag/`.

## Contenido

```text
adaptacion-espanol/
├── README.md
├── conocimiento/          ← lo sacado de TASK-02, 03 y 04
│   ├── reconocimiento-flujo.md
│   ├── partes-idioma.md
│   ├── contraste-adaptacion.md
│   ├── cambios-de-adaptacion.md
│   └── comprobar_revision.py
└── hipporag/              ← copia de trabajo donde se editan plantillas y etiquetas
    └── src/hipporag/...
```

## Orden de trabajo

El conocimiento ya está en `conocimiento/`. Las tareas para aplicar el español sin romper el método están en `tareas/` (TASK-05 → TASK-10).

1. TASK-05 — línea base e invariantes
2. TASK-06 — NER y triples juntos
3. TASK-07 — filtro, sin tocar `rerank.py`
4. TASK-08 — solo las dos frases del encoder
5. TASK-09 — lectura, etiquetas y split a la vez
6. TASK-10 — diff contra el original en inglés

AD-1 (modelo de embeddings) y AD-3 (umbral) no entraron en este lote.

**Estado (2026-11-13):** TASK-05 → TASK-10 verificadas. AD-2 aplicado solo en `hipporag/`. Ver `no-rotura.md`.

AD-1, AD-2 y AD-3 siguen **por aprobar** en `../producto.md`. Hasta que el usuario las apruebe, esta carpeta es el lugar de trabajo, no la decisión.

## Archivos que se editarán aquí (cuando se apruebe AD-2)

| Paso | Ruta bajo `hipporag/src/hipporag/` |
|---|---|
| 4 NER | `prompts/templates/ner.py` |
| 5 Triples | `prompts/templates/triple_extraction.py` |
| 15 Embeddings pregunta | `prompts/linking.py` |
| 18 Filtro | JSON vía `rerank_dspy_file_path` (o prompt default) |
| 25–26 Lectura | `prompts/templates/rag_qa_*.py` y etiquetas en `HippoRAG.py` |

Detalle: `conocimiento/partes-idioma.md` y `conocimiento/contraste-adaptacion.md`.

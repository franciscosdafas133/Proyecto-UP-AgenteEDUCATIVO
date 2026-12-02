# Tareas — adaptar el código al español sin romper el método

Trabajan **solo** en `../hipporag/`. El original en inglés (`../../codigo/hipporag/`) no se edita.

Conocimiento ya verificado:

- `../conocimiento/reconocimiento-flujo.md`
- `../conocimiento/partes-idioma.md`
- `../conocimiento/contraste-adaptacion.md`
- `../conocimiento/cambios-de-adaptacion.md`
- Flujo: `../../../flujo-de-trabajo-espanol/hipporag2-flujo.png`

Este lote es **solo el texto (AD-2)**. No cambia el modelo de embeddings (AD-1) ni el umbral de sinonimia (AD-3): eso sí alteraría el comportamiento del recuperador.

| Orden | Archivo | Id | Estado |
|---|---|---|---|
| 1 | `TASK-05-linea-base.md` | TASK-05 | verificada |
| 2 | `TASK-06-ner-y-triples.md` | TASK-06 | verificada |
| 3 | `TASK-07-filtro.md` | TASK-07 | verificada |
| 4 | `TASK-08-embeddings-pregunta.md` | TASK-08 | verificada |
| 5 | `TASK-09-lectura.md` | TASK-09 | verificada |
| 6 | `TASK-10-no-rotura.md` | TASK-10 | verificada |

Producto: copia editable en `../hipporag/` con AD-2 aplicado. Informe: `../no-rotura.md`.

Regla de cada tarea: al terminar, el script de invariantes sigue en verde. Si una clave, un marcador o PageRank cambian, la tarea no está hecha.

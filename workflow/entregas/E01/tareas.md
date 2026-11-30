# Tareas — E01

> Depende de: plan  
> Autoridad de estado: `../../estado.json`

| Id | Título | Depende de | Condición de terminación observable |
|---|---|---|---|
| TASK-01 | Cerrar descubrimiento mínimo (áreas que aplican + 3 preguntas prioritarias) | — | Hay respuestas o 'no aplica' en ASK prioritarias y OBJ-01 revisado |
| TASK-02 | Reconocer el código y el flujo que corre en codigo/hipporag | — | Mapa del camino index→rag_qa con desvíos, contrastado con el flujo en inglés |
| TASK-03 | Reconocer cada parte significativa del código en codigo/hipporag | TASK-02 | Inventario módulo/archivo/función del camino, con marca de texto en inglés o sin idioma |
| TASK-04 | Contrastar funciones principales con cambios-de-adaptacion | TASK-03 | Tabla de contraste: cada cambio apunta a archivo/función reales, o anota el hueco |
| TASK-05 | Línea base antes de traducir | TASK-04 | invariantes en verde; src igual al original |
| TASK-06 | NER y triples en español, juntos | TASK-05 | claves y huecos intactos |
| TASK-07 | Filtro en español sin editar rerank.py | TASK-06 | marcadores intactos; rerank.py idéntico |
| TASK-08 | Solo query_to_fact y query_to_passage | TASK-07 | NVEmbedV2.py idéntico |
| TASK-09 | Lectura, etiquetas y split a la vez | TASK-08 | la misma palabra en plantilla y split; qa_top_k = 5 |
| TASK-10 | Diff de no-rotura | TASK-09 | grafo, PPR y parser iguales al original |

El detalle de TASK-02 a TASK-04 está en `../../arquitectura/codigo/tareas/`.
El detalle de TASK-05 a TASK-10 está en `../../arquitectura/adaptacion-espanol/tareas/`. Trabajan sobre `../../arquitectura/adaptacion-espanol/hipporag/`. El original en inglés no se edita.

## División de TASK-41
Criterio (`porque`): `varios_resultados_verificables`
Motivo: El qa del paper son pasos distintos y cada uno se comprueba solo

| Id | Título | Modo | Depende de | Condición observable |
|---|---|---|---|---|
| TASK-45 | Cinco pasajes de la lectura | cadena | TASK-40 | python3 workflow/arquitectura/material/tareas/comprobar_pasajes_cinco.py |
| TASK-46 | Bloque de pasajes bajo Titulo | cadena | TASK-45 | python3 workflow/arquitectura/material/tareas/comprobar_bloque_titulo.py |
| TASK-47 | Cierre con Pregunta y Pensamiento | cadena | TASK-46 | python3 workflow/arquitectura/material/tareas/comprobar_prompt_usuario.py |
| TASK-48 | Mensaje completo con la plantilla | cadena | TASK-47 | python3 workflow/arquitectura/material/tareas/comprobar_mensaje_lectura.py |
| TASK-49 | Lectura de la primera pregunta | cadena | TASK-48 | python3 workflow/arquitectura/material/tareas/comprobar_lectura_una.py |
| TASK-50 | Lectura del resto de preguntas | cadena | TASK-49 | python3 workflow/arquitectura/material/tareas/comprobar_lectura_cruda.py |
| TASK-51 | Corte de la respuesta corta | cadena | TASK-50 | python3 workflow/arquitectura/material/tareas/comprobar_respuesta.py |
| TASK-52 | Marca de acierto por la cita | cadena | TASK-51 | python3 workflow/arquitectura/material/tareas/comprobar_aciertos_lectura.py |
| TASK-53 | Informe de la respuesta corta | cadena | TASK-52 | python3 workflow/arquitectura/material/tareas/comprobar_informe_lectura_qa.py |

# Tareas — prueba de material y Flash

| Id | Qué comprueba |
|---|---|
| TASK-11 | `comprobar_extraccion.py` — 168 páginas |
| TASK-12 | `comprobar_pasajes.py` — pasajes con `source_id` |
| TASK-13 | `comprobar_muestra.py` — 20 pasajes |
| TASK-14 | `comprobar_ping.py` — Gemini Flash responde |
| TASK-15 | `comprobar_openie.py` — NER y triples en JSON |
| TASK-16 | `comprobar_informe.py` — decisión en `../informe-flash.md` |

Modelo usado: `gemini-3.5-flash` en Vertex (`locations/global`). `gemini-2.5-flash` no está disponible en el proyecto.

## Indexación, en el orden del paper

TASK-18, TASK-19 y TASK-20 quedaron obsoletas el 2026-12-02: eran demasiado grandes y las reemplaza la cadena TASK-21 en adelante. No se reabren.

| Id | Qué comprueba |
|---|---|
| TASK-17 | `comprobar_corpus_grafo.py` — 194 pasajes congelados |
| TASK-21 | `comprobar_openie_lote.py 1 40` |
| TASK-22 | `comprobar_openie_lote.py 41 80` |
| TASK-23 | `comprobar_openie_lote.py 81 120` |
| TASK-24 | `comprobar_openie_lote.py 121 160` |
| TASK-25 | `comprobar_openie_lote.py 161 194` |
| TASK-26 | `comprobar_openie_completo.py` — une los cinco lotes |
| TASK-27 | `comprobar_aristas_relacion.py` — frases y relaciones |
| TASK-28 | `comprobar_aristas_contexto.py` — pasajes y contexto |
| TASK-29 | `comprobar_embeddings.py` — vectores de pasaje, frase y triple |
| TASK-30 | `comprobar_sinonimia.py` — aristas con umbral 0,8 |
| TASK-31 | `comprobar_grafo_completo.py` — las tres aristas y los dos modelos |
| TASK-32 | `comprobar_informe_indexacion.py` — indexación cerrada; recuperación pendiente |

Cada lote de OpenIE exige al menos 70 % de triples anclados al pasaje. Si uno falla, no se corre el siguiente.

TASK-29 usa el modelo de embeddings del paper (NV-Embed-v2) salvo que AD-1 se apruebe antes de correrla. El umbral de TASK-30 se queda en 0,8 salvo que se apruebe AD-3.

## Recuperación, en el orden del paper

Depende de TASK-32.

| Id | Qué comprueba |
|---|---|
| TASK-33 | `comprobar_preguntas.py` — preguntas y pasajes de soporte |
| TASK-34 | `comprobar_vectores_pregunta.py` — vector de hecho y vector de pasaje |
| TASK-35 | `comprobar_triples_candidatos.py` — como máximo 5 triples |
| TASK-36 | `comprobar_filtro_hechos.py` — como máximo 4, sin inventar |
| TASK-37 | `comprobar_semillas.py` — hasta 5 frases; pasajes × 0,05 |
| TASK-38 | `comprobar_ppr.py` — PageRank, amortiguación 0,5 |
| TASK-39 | `comprobar_recuperacion.py` — 5 pasajes con fuente |
| TASK-40 | `comprobar_informe_recuperacion.py` — aciertos y pregunta sin soporte |

## Lectura, en el orden del paper

TASK-41 a TASK-44 quedaron obsoletas el 2026-12-02: mezclaban varios pasos de `qa`. La cadena menuda es TASK-45 → TASK-53. No se reabren.

| Id | Qué comprueba |
|---|---|
| TASK-45 | `comprobar_pasajes_cinco.py` — los 5 pasajes del ranking |
| TASK-46 | `comprobar_bloque_titulo.py` — `Título:` y el texto |
| TASK-47 | `comprobar_prompt_usuario.py` — `Pregunta:` y `Pensamiento:` |
| TASK-48 | `comprobar_mensaje_lectura.py` — plantilla `rag_qa_curso` |
| TASK-49 | `comprobar_lectura_una.py` — lectura de la primera pregunta |
| TASK-50 | `comprobar_lectura_cruda.py` — lectura de las 25 |
| TASK-51 | `comprobar_respuesta.py` — corte en `Respuesta:` |
| TASK-52 | `comprobar_aciertos_lectura.py` — la cita está en la respuesta |
| TASK-53 | `comprobar_informe_lectura_qa.py` — cuenta de aciertos |

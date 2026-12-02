# Descubrimiento

> Depende de: producto  
> Estado al 2026-12-02. Lo que sigue abierto está marcado. El resto se cierra con la decisión citada.

| Área | Estado | Qué quedó | Decisión o evidencia |
|---|---|---|---|
| Quién lo usa | Cerrada | Alumnos y docentes, con dominios distintos | DEC-05, ASK-01 |
| Datos | Cerrada | Material de Nivelación 2026-1. Textos anonimizados. Sin borrado de fin de semestre | DEC-07, DEC-13, ASK-02 |
| Otras apps y claves | Cerrada | Supabase, Vertex y la RAE. No hay WhatsApp ni pagos | ASK-03 |
| Cosas que tardan | Cerrada | La indexación es offline. El chat tiene cuota de 60 mensajes por hora. No hay cron en el plan gratuito | DEC-06, DEC-12, ASK-04 |
| Choques | Cerrada | El quiz guarda una versión para no pisar dos escrituras | migración de la fase 1, ASK-05 |
| Camino feliz | Cerrada | Entrar, aceptar el aviso, preguntar, salir. El docente abre agregados | ASK-06 |
| Cómo sabemos que está bien | Abierta | Falta el umbral numérico del conjunto de evaluación | ASK-07, fase 2 |
| Dónde se usa | Cerrada | Web en Render, además del entorno local | ASK-08 |
| Después de publicar | Cerrada | Repo privado, claves fuera de git, sin borrado automático | DEC-07, DEC-13, ASK-09 |

## Preguntas

- **ASK-01** Cerrada el 2026-12-02. La usan alumnos y docentes. El equipo no es usuario del producto.
- **ASK-02** Cerrada. El curso es Nivelación en Lenguaje (UP). El material puede estar en el repo (DEC-07); los embeddings grandes no.
- **ASK-03** Cerrada. Integraciones: Supabase Auth, Vertex (Gemini y embeddings) y la API de la RAE.
- **ASK-04** Cerrada. Lo lento es indexar y, en cada arranque, cargar el índice. El chat ya no recarga el índice por pregunta (tarea 3.1).
- **ASK-05** Cerrada. `guardar_prueba` recibe la versión del estado.
- **ASK-06** Cerrada. Camino: `/login` → consentimiento → `/` → salir. Docente: `/docente`.
- **ASK-07** Abierta. El paper usa passage recall@5. El umbral de aceptación de Pluma lo fija la fase 2.
- **ASK-08** Cerrada. Se usa por internet en Render y en local.
- **ASK-09** Cerrada. No hay borrado de fin de semestre. Las claves viven en el entorno, no en git.

## Hipótesis

| Id | Texto | Estado | Procedencia |
|---|---|---|---|
| OBJ-01 | La respuesta depende de recuperar pasajes del material y de la política D4 | vigente | usuario, 2026-11-07; actualizado 2026-12-02 |

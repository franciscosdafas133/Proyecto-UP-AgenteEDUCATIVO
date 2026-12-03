# Sala docente: fundamentos y diseño del panel

> Fecha: 2026-12-03. Complementa `propuesta-analitica.md`.

## Qué dice la literatura

| Hallazgo | Fuente | Qué hicimos con eso |
|---|---|---|
| Los tableros docentes suelen informar ("awareness") pero rara vez dicen qué hacer. Es la crítica principal del campo. | Kaliisa et al. 2023 (revisión de 50 tableros); Roy Chowdhury et al. 2026 (umbrella review); Jahns et al. 2026 | El panel abre con **«Para la próxima clase»**: hasta 4 acciones concretas, cada una enlazada a su evidencia. |
| Los indicadores sirven más cuando están atados al modelo del dominio (temario), no a métricas genéricas de uso. | Ley et al. 2023 (model-based learning analytics); Kaliisa et al. 2022 (CADA) | Todo se agrupa por **tema del manual** (mapa página → tema en `chat-ia/lib/temas.ts`). |
| Mostrar al docente quién tiene dificultades en tiempo real mejora el aprendizaje, sobre todo de los alumnos más rezagados. | Holstein, McLaren y Aleven 2018 (Lumilo, 286 alumnos, experimento) | Tabla **Alumnos** ordenada por acierto, con temas difíciles y enlace a su conversación. |
| Agrupar las preguntas de los alumnos a un LLM y mostrar las frecuentes por tema es lo que más piden los docentes. | Thys et al. 2025 (INSIGHT); KCluster 2025 (arXiv:2505.06469) | Sección **Preguntas frecuentes**. Hoy agrupa por palabras en común; el siguiente paso es por significado (embeddings). |
| En tutores LLM, muchos alumnos buscan la respuesta en vez de razonar, ignoran pistas y usan el tutor de noche. | Liu et al. 2026 (L@S, 12.000 conversaciones); Lai et al. 2025; Liu et al. 2025 | Sección **Cuándo usan Pluma** (semanas y franjas). La conducta de búsqueda de ayuda queda como siguiente paso. |
| Pedir pistas antes de intentar y abusar de ellas se asocia a menos aprendizaje. | Aleven y Koedinger 2000; Baker et al. 2004; An et al. 2026 | Siguiente paso: guardar la política del tutor por turno (`pista`, `explicar`, …) para medirlo. |
| En español, los errores más frecuentes de universitarios son de acentuación (omisión de tilde, diacríticas como *más*). | Suárez Ramírez et al. 2019 y 2021; Ferreira-Cabrera et al. 2023 y 2024 | Los **errores frecuentes** salen de las prácticas: pregunta, opción elegida, opción correcta y por qué. |
| Pocos tableros tratan la privacidad como requisito. | Kaliisa et al. 2023; Cabral et al. 2025 | Funciones de solo lectura, solo docentes, sin cuentas de docentes y con las cuentas demo fuera por defecto. |

## Qué mide el panel hoy

| Sección | De dónde sale |
|---|---|
| Para la próxima clase | Reglas sobre los datos de abajo (`acciones` en `chat-ia/lib/panel.ts`) |
| Resumen | Alumnos, preguntas, acierto en prácticas, preguntas sin respaldo |
| Temas | Páginas recuperadas en cada respuesta → tema; acierto por tema en prácticas |
| Errores frecuentes | `pruebas.estado`: cada ítem guarda ahora la opción `elegida` |
| Preguntas frecuentes | Turnos del alumno agrupados por palabras en común dentro del tema |
| Vacíos del material | Respuestas con «No tengo soporte en el material del curso» |
| Cuándo usan Pluma | Hora de Lima de cada pregunta |
| Alumnos | Acierto, temas con menos de 50 % y último uso |

## Cambios de datos

- `quiz.py` guarda la opción elegida (`elegida`) y las prácticas anteriores de la sesión (`anteriores`, máximo 10). Antes una prueba nueva borraba la anterior.
- Migración `20261203100000_panel_docente.sql`: `turnos_docente(p_dias)` y `pruebas_docente()`, solo para docentes.
- Las prácticas hechas antes del cambio solo aportan el puntaje, no el detalle de errores.

## Siguientes pasos

1. **Errores en las conversaciones, no solo en las prácticas**: etiquetado con IA (tabla `etiquetas`), validado contra un docente antes de mostrarlo.
2. **Búsqueda de ayuda**: guardar la política del turno para ver quién pide la respuesta sin intentar.
3. **Preguntas frecuentes por significado**: usar los embeddings que ya calcula el recuperador.
4. **Devolver al alumno**: una vista «Tu repaso» con sus temas difíciles y prácticas sugeridas (Wise 2014: la analítica sirve al alumno si se integra en la actividad).
5. **Validar con los docentes del curso** qué acciones les sirven (diseño con el docente en todas las etapas, no solo al inicio: Kaliisa et al. 2023).

## Referencias

- Kaliisa, R. et al. (2023). A checklist to guide the planning, designing, implementation, and evaluation of learning analytics dashboards. *IJETHE*.
- Kaliisa, R. et al. (2022). CADA: a teacher-facing learning analytics dashboard. *Technology, Knowledge and Learning*.
- Roy Chowdhury, S. et al. (2026). An umbrella review on learning analytics dashboards: a focus on teachers' practices. *Ubiquity Proceedings*.
- Jahns, M. et al. (2026). Supporting self-regulated learning through learner- and teacher-facing learning analytics dashboards. *Interactive Learning Environments*.
- Ley, T. et al. (2023). Towards a partnership of teachers and intelligent learning technology. *Journal of Computer Assisted Learning*.
- Holstein, K., McLaren, B. y Aleven, V. (2018). Student learning benefits of a mixed-reality teacher awareness tool in AI-enhanced classrooms. *AIED 2018*.
- Thys, J. et al. (2025). INSIGHT: Bridging the student-teacher gap in times of large language models. arXiv:2504.17677.
- Liu, C. et al. (2026). A large-scale analysis of student behavior with pedagogically constrained LLM tutors. *L@S*.
- Lai, J. W. et al. (2025). Process-action epistemic network analysis of SRL with a Socratic chatbot. *Journal of Learning Analytics*.
- Scarlatos, A. et al. (2025). Exploring knowledge tracing in tutor-student dialogues using LLMs. *LAK*.
- Chen, Z. et al. (2024). StuGPTViz: a visual analytics approach to understand student-ChatGPT interactions. *IEEE TVCG*.
- Baker, R., Corbett, A. y Koedinger, K. (2004). Detecting student misuse of intelligent tutoring systems. *ITS 2004*.
- Wise, A. F. (2014). Designing pedagogical interventions to support student use of learning analytics. *LAK '14*.
- Suárez Ramírez, S. et al. (2021). La ortografía como factor de calidad en la educación superior. *Foro de Educación*.
- Ferreira-Cabrera, A. et al. (2024). ¿Qué sucede con la tildación diacrítica en textos académicos…? *REXE*.

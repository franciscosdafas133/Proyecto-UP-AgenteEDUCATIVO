# Propuesta: analítica de uso de Pluma Académica

> Estado: propuesta para discutir con el equipo.
> Fecha: 2026-12-01.

## Objetivo

Una vez desplegado el agente, poder ver de forma **anónima** cómo lo usan los estudiantes:

- qué preguntan con más frecuencia;
- en qué temas se equivocan y qué tipo de errores cometen;
- si logran resolver los ejercicios con las pistas o si Pluma tiene que darles la respuesta;
- qué preguntas no cubre el material del curso.

Esta información es parte central de la propuesta de valor: dar a los docentes feedback sobre las dificultades reales de los estudiantes. El diseño tiene que servir para un curso hoy (Nivelación en Lenguaje) y para muchos cursos más adelante.

## Por qué una base de datos propia y no Google Analytics

| | Google Analytics | Base de datos propia |
|---|---|---|
| Qué mide | Comportamiento en la página: visitas, clics, tiempo, dispositivo | El contenido de la conversación: preguntas, temas, errores |
| ¿Puede guardar el texto del chat? | No. Sus condiciones prohíben enviar datos que identifiquen a una persona, y un estudiante puede escribir su nombre o código | Sí, ya anonimizado y bajo nuestro control |
| ¿Sirve para saber "en qué tema se equivocan"? | No | Sí |

**Decisión propuesta:** usar una base de datos propia como fuente principal. Google Analytics queda como opcional, solo para métricas de tráfico.

## Arquitectura

```
Chat ──▶ /api/chat ──▶ responder_pluma.py
              │               └─ ya sabe qué páginas/temas del manual recuperó
              ▼
       [1. Registro]   Postgres: cada turno + pasajes recuperados + latencia + 👍/👎
              ▼
       [2. Etiquetado] trabajo nocturno con Gemini: tema, tipo de error, ¿se resolvió?
              ▼
       [3. Tablero]    por curso: temas más consultados, errores frecuentes, vacíos del material
```

### 1. Registro

- **Dónde:** Postgres administrado (Supabase o Neon). Tienen plan gratuito, se escribe fácil desde la ruta de Next.js y sirven más adelante para login por curso. Si el volumen crece mucho, se puede copiar a BigQuery, que ya está en el proyecto de Google Cloud `agente-ai-tutor`.
- **Qué se guarda por turno:** el texto anonimizado, las páginas y títulos del manual que se recuperaron, la latencia y el feedback del estudiante (👍/👎).
- **El tema sale casi gratis:** el recuperador ya sabe qué pasajes del manual usó en cada respuesta. Solo hay que cambiar `responder_pluma.py` para que devuelva JSON `{texto, pasajes}` en lugar de solo el texto. Ese mismo cambio permite mostrar las fuentes en el chat, una mejora de UX pendiente.

### 2. Etiquetado en lote

Un script nocturno lee los turnos del día y le pide a Gemini, en modo JSON, que clasifique cada uno:

| Etiqueta | Valores |
|---|---|
| Tema | Según el índice del curso (p. ej. Unidad 1 › Acentuación, Unidad 2 › Sujeto) |
| Modo | `saber` o `hacer` |
| Tipo de error | Tildes, coma entre sujeto y verbo, confundir objeto directo con indirecto, … |
| ¿Se resolvió? | El estudiante llegó solo a la respuesta, o Pluma tuvo que dársela |
| ¿Fuera del material? | La pregunta no está cubierta por el manual |

**Por qué en lote y no en vivo:**

- no agrega espera para el estudiante;
- se puede volver a etiquetar todo si cambian las categorías.

### 3. Tablero para el docente

Looker Studio o Metabase conectados a Postgres, sin programar una interfaz propia. Vistas propuestas:

- temas más consultados por semana (para ver los picos antes de los exámenes);
- errores más frecuentes y qué porcentaje se resuelve solo con las pistas;
- **preguntas que el material no cubre**, que son feedback directo para mejorar el manual;
- ejemplos de conversaciones ya anonimizadas;
- satisfacción (👍/👎) por tema.

## Modelo de datos (pensado para varios cursos)

La clave para escalar es que cada curso tenga una **lista fija de temas** (sacada de su índice o sílabo) y que todo se etiquete contra esa lista. Así los datos se pueden comparar entre secciones, semestres y cursos.

```
cursos     (id, nombre, version_material)
temas      (id, curso_id, unidad, tema, paginas)
sesiones   (id, curso_id, alumno_pseudo, seccion, inicio)
turnos     (id, sesion_id, rol, texto_anonimizado, paginas_recuperadas, latencia_ms, feedback, creado)
etiquetas  (turno_id, tema_id, modo, tipo_error, resuelto, fuera_material)
```

Cada curso nuevo aporta tres cosas:

- su propio índice del recuperador (el equivalente a `workflow/arquitectura/material/extraido/`);
- su lista de temas;
- su prompt.

El registro, el etiquetado y el tablero se reutilizan sin cambios.

## Privacidad y anonimato

Esto hay que definirlo **antes** de desplegar:

- **Identificador seudónimo:** un UUID aleatorio guardado en el navegador. Si más adelante hay login, se guarda un hash del código del alumno, nunca el código en claro.
- **Limpieza del texto antes de guardarlo:** quitar correos, DNI, teléfonos y nombres.
- **Aviso de consentimiento** visible en el chat, explicando qué se guarda y para qué.
- **Plazo de retención** definido (p. ej. borrar el texto al cerrar el semestre y conservar solo las etiquetas).
- **Marco legal:** en Perú aplica la Ley 29733 de Protección de Datos Personales. Probablemente la universidad pida pasar por su área de ética o protección de datos.

## Plan por fases

| Fase | Qué se hace | Resultado |
|---|---|---|
| 1. Registro | `responder_pluma.py` devuelve `{texto, pasajes}`; tablas en Postgres; `/api/chat` guarda cada turno; botón 👍/👎; aviso de consentimiento | Se empiezan a juntar datos desde el primer día de despliegue |
| 2. Etiquetado | Lista de temas del curso; script nocturno con Gemini que llena `etiquetas` | Cada turno queda clasificado por tema, error y resultado |
| 3. Tablero | Looker Studio o Metabase sobre las tablas | Vista por curso para docentes |
| 4. Multi-curso | Login institucional, `curso_id` en todo el flujo, un índice por curso | La misma plataforma sirve para más cursos |

## Decisiones pendientes

- [ ] Plataforma de despliegue (el Dockerfile usa el puerto 10000, que parece Render).
- [ ] ¿Login de estudiantes desde el inicio, o anónimo en el piloto?
- [ ] Supabase o Neon (o Cloud SQL, si se prefiere quedarse dentro de Google Cloud).
- [ ] Lista de tipos de error para Nivelación en Lenguaje (validar con los docentes del curso).
- [ ] Política de retención y consentimiento con la universidad.

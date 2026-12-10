# Práctica paso a paso (método socrático)

**Actualizado:** 2026-12-03 · Decisión: DEC-20 en `workflow/ejecucion/decisiones.md`.

El alumno elige un tema y EDÜKA lo guía con preguntas. La ayuda sube un escalón solo cuando hace falta. Al final, el alumno explica la idea con sus palabras y sin ver el material.

## Cómo llega el alumno

- Botón **Practicar** en la cabecera del chat: elige entre todos los temas del curso.
- Bajo una explicación del chat: «¿Lo practicamos con preguntas guiadas?», con el tema detectado en la pregunta.
- Escribiendo «… paso a paso» con un tema («practiquemos el sujeto paso a paso»).
- **Tu repaso**: botón *Paso a paso* junto a *Quiz* en los temas por reforzar.

## Recorrido de un tema

1. **Tres casos**, de menor a mayor dificultad. Cada uno tiene una pregunta principal y una **comprobación con un caso nuevo**, opcional desde TASK-67 (Graesser et al., 1995, p. 510: «¿entiendes?» no es fiable).
2. **Cierre**: explicar la regla con sus palabras y escribir un ejemplo propio, sin ver el material (práctica de recuperación; Karpicke y Blunt, 2011).

Cada respuesta se clasifica así:

| Rama | Quién decide | Qué hace EDÜKA |
|---|---|---|
| vacía, «no sé», copia del material | Reglas (sin modelo) | Pide algo; reformula y luego da ayuda; pide decirlo con sus palabras |
| completa, error conocido, parcial, vaga | Modelo liviano, solo en JSON (`partes` logradas y `error`); si tarda más de 8 s, palabras clave | Confirma con la frase del material; pregunta que choca con el error; pregunta por lo que falta y luego una frase con hueco; «Ajá, sigue» y luego reformula |

**Escalera de ayuda** (Wood et al., 1976; TASK-67): 1 pregunta indirecta con un ejemplo cotidiano · 2 pregunta más directa sobre la frase del ejercicio · 3 completar la frase · 4 la respuesta, que el alumno explica con un ejemplo suyo (basta con que se acerque). Si acierta en cualquier pista: felicitación con *Siguiente ejercicio*, *Probar otro parecido* (opcional) y *Volver al chat*.

- Los niveles 3 y 4 exigen un intento previo. Copiar el material no cuenta como intento.
- En la comprobación solo se usan los niveles 1 y 4.
- Resultado de cada idea: **comprobada** (caso nuevo resuelto antes del nivel 4), **construida** (pregunta principal), **con material** (necesitó el nivel 4), **para repasar**.

Todo el texto que ve el alumno sale de plantillas y del banco revisado, no del modelo. Una prueba recorre 1.000 secuencias al azar y comprueba que nada revela la idea ni la frase antes del nivel 3 (`tareas/comprobar_socratico.py`).

## Piezas

| Pieza | Archivo |
|---|---|
| Motor, sin estado global | `workflow/arquitectura/material/socratico.py` |
| Ruta del proceso persistente | `servidor_pluma.py` → `/v1/socratico` |
| Bancos pregenerados (borrador) | `workflow/arquitectura/material/practicas/<curso>/<tema>.json` |
| Generador de bancos | `generar_practicas.py` |
| API de la app | `chat-ia/app/api/practica/route.ts` (cupo propio de 6; no le quita lugar al chat) |
| Interfaz | `chat-ia/components/Practica.tsx` |
| Tablas | `supabase/migrations/20261204100000_practica_socratica.sql` |
| Panel docente | `chat-ia/lib/practica-panel.ts`, `components/docente/PanelPractica.tsx` |

El banco trae la clave de cada pregunta: solo lo lee el servidor, con la clave secreta. El navegador recibe la vista sin clave (`sinClave`, con su test).

## Revisar un banco (docente)

Cada archivo en `practicas/nivelacion-lenguaje/` sale con `"revision": {"estado": "borrador"}`. Hay que revisar:

- que la **pregunta** no delate la respuesta (por ejemplo, escribir la palabra ya tildada en Acentuación);
- que la **idea** y las **partes** usen la nomenclatura del manual;
- que los **errores** sean confusiones reales de los alumnos (pueden salir de exámenes y prácticas pasadas);
- que la **frase** del nivel 3 respalde la respuesta. El generador comprueba que esté literal en el material.

Después se cambia a `"estado": "aprobado"`. Para rehacer un tema: `python generar_practicas.py sujeto`.

## Otro curso

1. Un `curso.json` con la lista de temas y sus rangos de páginas.
2. El índice del material (el mismo recuperador).
3. `python generar_practicas.py --curso ruta/curso.json`.

Ni el motor ni la interfaz conocen Lenguaje.

## Exámenes y ejercicios pasados

Sirven, y son mejores que generar solo desde el manual:

- **Ítems reales del nivel de exigencia del curso.** El generador saca preguntas del manual; el examen muestra qué se evalúa y en qué formato.
- **Errores frecuentes reales.** Si hay respuestas de alumnos o claves con errores típicos, alimentan la rama «error conocido», que es la más socrática.
- **Quiz**: un banco de ítems con clave, del que `hacer_quiz` saque preguntas antes de generar. Así el quiz se parece al examen.

Formato mínimo por ítem: enunciado, respuesta correcta (o clave) y, si existe, el tema o las páginas del manual. Los bancos guardan el `origen` (`examen`, `docente`, `generado`, `archivo`). Antes de usarlos, el docente decide qué ítems no deben circular, por ejemplo los que piensa repetir.

## Mapa de conceptos (fuera del piloto)

Si se activa después, se haría así:

- **Solo en temas de clasificación**: pronombres, complementos del verbo, tipos de oración, acentuación, verbo y lecturas (mapa de ideas de un texto). No en coma, b/v o correo.
- **Mapa de referencia por tema**: conceptos, pregunta de enfoque y conexiones válidas (concepto + enlace + concepto, con su pasaje literal). Se genera como los bancos y lo revisa el docente.
- **Recuperación primero** (Karpicke y Blunt, 2011): el alumno conecta sin ver el material y después se valida cada conexión: *respaldada*, *revisa cómo la nombras*, *revisa el orden*, *sin respaldo*.
- **Validación**: primero contra la lista revisada (determinista). Si el par no está en la lista, se recupera el pasaje y el modelo debe citar una frase literal que contenga los dos conceptos; si no la hay, queda *sin respaldo*.
- **Entrada**: al terminar la práctica de un tema de clasificación, como paso opcional «Ahora conéctalo».

## Pendiente de validar

- **Clasificador frente a docente**: kappa ≥ 0,7 con unas 150 respuestas reales etiquetadas por dos docentes. Hasta entonces, el panel muestra la clasificación como no validada.
- **Revisión de los 22 bancos** por el docente.
- **Piloto exploratorio** (30 alumnos): intra-sujeto, unos temas paso a paso y otros con quiz, y un quiz diferido sin ayuda con casos nuevos. Hay que confirmar que la aprobación ética cubre esa asignación.

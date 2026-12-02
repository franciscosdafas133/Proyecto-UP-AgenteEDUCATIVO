# Requisitos — Aprendizaje

> Depende de: producto, arquitectura, D4 en `workflow/ejecucion/decisiones.md`  
> Estado: **decidido** el 2026-12-02.

## Lo que ya se sabe

Fuente: usuario, 2026-11-07.

- El agente responde preguntas del alumno, pero no da la respuesta de forma fácil.
- Enseña cómo se conectan las ideas: método socrático y conexión de ideas, buscando un aprendizaje significativo.
- Se apoya solo en lo que recupera la arquitectura (ver REQ-07 en [../arquitectura/requisitos.md](../arquitectura/requisitos.md)).

D4 precisa esas tres líneas: explica un concepto, da una pista en un ejercicio y, a los dos intentos, explica la solución. La calificación del quiz no forma parte de estos requisitos: la hace el código, no el modelo.

## REQ-10

**Explicar un concepto**

Si el alumno pide un concepto, Pluma lo explica directamente y con la fuente usada.

- CHECK-10: en `extraido/eval/conducta-respuestas.json`, los casos `concepto` tienen `politica=explicar` y `rubrica_nueva.acierto`.

## REQ-11

**Pista en un ejercicio**

Si el alumno está resolviendo un ejercicio, Pluma da una pista y no la respuesta.

- CHECK-11: los casos `ejercicio` en `conducta-respuestas.json` tienen `politica=pista` y acierto en la rúbrica nueva.

## REQ-12

**Explicar después de dos intentos**

Después de 2 intentos razonables, Pluma explica la solución.

- CHECK-12: los casos `dos_intentos` en `conducta-respuestas.json` tienen `politica=explicar_solucion` y acierto.

## REQ-13

**Sin soporte en el material**

Si el material no cubre la pregunta, Pluma dice que no tiene soporte y sugiere consultar al docente.

- CHECK-13: los casos `fuera` en `conducta-respuestas.json` tienen `politica=no_tengo_soporte`, `[SIN_SOPORTE]` o `Fuente: ninguna.`, y acierto.

## REQ-14

**Pregunta ambigua**

Si la pregunta no se entiende sola ("¿y eso?"), Pluma pide una precisión y no inventa el tema.

- CHECK-14: los casos `ambigua` en `conducta-respuestas.json` tienen `politica=pedir_precision` y acierto.

## REQ-15

**Contradicción con el material**

Si el alumno señala una contradicción, Pluma revisa el pasaje. Si el alumno tiene razón, lo asume. Si el manual dice otra cosa, lo indica.

- CHECK-15: los casos `contradiccion` en `conducta-respuestas.json` tienen `politica=revisar_material` y acierto.

## REQ-16

**Consulta a la RAE**

Pluma usa la RAE solo cuando el alumno la pide. Si discrepa del manual, manda el manual.

- CHECK-16: los casos `rae` en `conducta-respuestas.json` tienen `politica=citar_rae` y acierto.

## REQ-17

**Fuente real**

La fuente indicada es la que se usó: páginas del material, la RAE, o ninguna. No se añade la frase fija "Basado en el material del curso."

- CHECK-17: `cerrar_nuevo` lista solo los `[P#]` citados (o ninguna / RAE). Las respuestas nuevas de `conducta-respuestas.json` no llevan la frase fija.

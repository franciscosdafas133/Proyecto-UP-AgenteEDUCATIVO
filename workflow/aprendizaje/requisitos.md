# Requisitos — Aprendizaje

> Depende de: producto, arquitectura, D4 en `workflow/ejecucion/decisiones.md`  
> Estado: **decidido** el 2026-12-02.

La calificación del quiz no forma parte de estos requisitos: la hace el código, no el modelo.

## REQ-10

**Explicar un concepto**

Si el alumno pide un concepto, Pluma lo explica directamente y con la fuente usada.

- CHECK-10: en `extraido/eval/conversaciones-v1.jsonl`, los casos `concepto` dan `explicar`.

## REQ-11

**Pista en un ejercicio**

Si el alumno está resolviendo un ejercicio, Pluma da una pista y no la respuesta.

- CHECK-11: los casos `ejercicio` dan `pista`.

## REQ-12

**Explicar después de dos intentos**

Después de 2 intentos razonables, Pluma explica la solución.

- CHECK-12: los casos `dos_intentos` dan `explicar_solucion`.

## REQ-13

**Sin soporte en el material**

Si el material no cubre la pregunta, Pluma dice que no tiene soporte y sugiere consultar al docente.

- CHECK-13: los casos `fuera` dan `no_tengo_soporte`.

## REQ-14

**Pregunta ambigua**

Si la pregunta no se entiende sola ("¿y eso?"), Pluma pide una precisión y no inventa el tema.

- CHECK-14: los casos `ambigua` dan `pedir_precision`.

## REQ-15

**Contradicción con el material**

Si el alumno señala una contradicción, Pluma revisa el pasaje. Si el alumno tiene razón, lo asume. Si el manual dice otra cosa, lo indica.

- CHECK-15: los casos `contradiccion` dan `revisar_material`.

## REQ-16

**Consulta a la RAE**

Pluma usa la RAE solo cuando el alumno la pide. Si discrepa del manual, manda el manual.

- CHECK-16: los casos `rae` dan `citar_rae`.

## REQ-17

**Fuente real**

La fuente indicada es la que se usó: páginas del material, la RAE, o ninguna. No se añade la frase fija "Basado en el material del curso."

- CHECK-17: `cerrar_nuevo` no contiene esa frase fija y nombra páginas, RAE o ninguna según el caso.

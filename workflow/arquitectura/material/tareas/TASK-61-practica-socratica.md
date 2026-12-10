# TASK-61 — Práctica socrática: pistas que hacen razonar (pendiente)

**Depende de:** nada (va aparte del paso 1)  
**Entrada:** `../socratico.py`, `chat-ia/components/Practica.tsx`, `chat-ia/app/api/practica/route.ts`, documento «AGENTE IA TUTOR» (sección Método socrático)  
**Salida:** cambios en esos archivos y en los bancos de ejercicios

## Objetivo

Que el alumno razone hasta la solución en vez de copiar el material, y que pueda salir cuando quiera.

## Flujo

1. EDÜKA da una pregunta o ejercicio. El alumno responde con sus palabras.
2. Si acierta: un caso totalmente diferente (otro contexto, la misma idea) para confirmar.
3. Si falla: primero pistas en el mismo ejercicio; al llegar, el caso totalmente diferente para confirmar.
4. Escalera de pistas (reemplaza «dónde mirar», «elige la que se parece», «una frase del material» y «el material completo»):
   1. Mini explicación de la idea previa que necesita, sin la respuesta.
   2. Mini explicación más cercana: acota dónde está el problema.
   3. Completar la frase (el hueco que ya trae el banco).
   4. **Última (decisión del usuario):** EDÜKA dice la respuesta y pide explicarla con una analogía o un ejemplo propio. Se acepta si la explicación muestra que entendió, no si repite la respuesta.
5. La repregunta ante un error frecuente se mantiene.

## Casos totalmente diferentes (decisión del usuario)

- Varios ejercicios por idea en el banco, en contextos distintos.
- El caso de confirmación es uno que el alumno no ha visto.
- Una práctica nueva del mismo tema no repite los ejercicios ya hechos.

## Salir sin frustrarse (decisión del usuario)

- En cualquier momento: «Saltar este ejercicio» (queda para repasar) y «Volver al chat».
- Al terminar cada ejercicio: «Siguiente ejercicio» o «Volver al chat».
- Al volver a entrar con una práctica a medias: «Continuar» o «Empezar otra».

## Cómo se escriben las pistas

Las mini explicaciones se generan una vez con el ejercicio, en el banco, y se revisan. No se generan en cada turno.

## Termina cuando

Con la cuenta demo de alumno: ninguna pista muestra el material completo ni la respuesta antes de la última, la última pide la analogía, el caso de confirmación es distinto del ejercicio, y se puede salir desde cualquier punto.

## Prohibido

Dar la respuesta antes de la última pista. Mostrar trozos del manual sin limpiar.

# TASK-63 — Reloj del quiz independiente de la hora de la computadora

**Depende de:** nada  
**Entrada:** `chat-ia/components/QuizPractico.tsx` (línea 71), `chat-ia/app/api/quiz/route.ts`  
**Salida:** esos archivos

## Objetivo

La docente eligió 15 minutos y el reloj mostró 75; en otro quiz mostró 80. Las dos veces sobró una hora. El reloj resta la hora de fin del servidor menos la hora de la computadora del alumno: si la computadora tiene otra hora, el reloj sale mal. Con el desfase al revés, el quiz se entregaría solo al empezar.

## Qué hacer

1. Que el servidor mande también su hora actual y el navegador calcule el tiempo restante con la diferencia, no con su propio reloj.
2. La entrega automática a las 00:00 usa el mismo cálculo.

## Termina cuando

Una prueba con la hora de la computadora adelantada y atrasada una hora muestra el tiempo elegido.

## Prohibido

Cambiar el margen de entrega del servidor (`GRACIA_ENTREGA_MS`).

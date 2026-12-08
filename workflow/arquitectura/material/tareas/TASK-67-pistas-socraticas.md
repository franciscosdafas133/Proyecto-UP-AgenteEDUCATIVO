# TASK-67 — Pistas que preguntan, felicitación en cada pista y analogía que se acerca

**Depende de:** TASK-61
**Entrada:** `../socratico.py`, `../agregar_mini.py`, `chat-ia/components/Practica.tsx`, bancos de `../practicas/`
**Salida:** cambios en esos archivos

## Flujo (decisión del usuario, 2026-12-08)

1. Pregunta. El alumno responde con sus palabras.
2. **Pista 1, como Sócrates:** no explica; pregunta de forma indirecta con un ejemplo cotidiano distinto del ejercicio, para que el alumno note solo lo que no cuadra.
   Ej.: «Si digo "compré una casa y un auto nuevo", ¿qué es nuevo: solo el auto o las dos cosas? ¿Cómo lo dirías para que hable de las dos?»
3. **Pista 2:** una pregunta más directa sobre la frase del propio ejercicio, sin dar la forma correcta.
4. **Pista 3:** completar la frase.
5. **Pista 4:** la respuesta, y el alumno la explica con un ejemplo suyo.
6. **En cualquier pista, si acierta:** «¡Felicidades, terminaste este ejercicio!» con **Siguiente ejercicio**, **Probar otro parecido** (opcional; antes era obligatorio) y **Volver al chat**.

## Analogía de la pista 4

- Basta con que se acerque a la idea de la respuesta. Se juzga contra la respuesta que vio, no contra detalles que no estaban en ella.
- Tres salidas: **entendió** (se valida) · **se acerca** (se valida y se suma un detalle corto) · **no** (contradice, copia o no tiene que ver: se pide otra vez, sin dar la respuesta).

## Pista 3 y modelo (aprobado por el usuario, 2026-12-08)

- La frase para completar tiene el ___ donde está la respuesta («viej___», «car___ter»), no en la justificación. Lo comprueba `socratico.hueco_delata`; `rehacer_huecos.py` rehízo las que la traían (unas 70 de 126).
- Revisar la respuesta y el ejemplo propio usan el modelo liviano (`MODELO_FICHA`): 1 s frente a 2-28 s del pesado, con un plazo de 8 s. Acierto en `medir_clasificador.py`: 96-100 %.
- `pulir_pistas.py`: un revisor (modelo) lee cada pista como el alumno y rechaza las que regalan la respuesta o no ayudan; se rehacen hasta que pasen las reglas y el revisor. Informe: `extraido/eval/pistas-revisor.json`.
- Pendiente de la docente: 16 de 126 ítems que el revisor todavía marca (ver el informe); los bancos siguen en borrador.

## Termina cuando

«la mesa y la silla viejas, si son dos cosas va en plural» se valida en el ejercicio de «revista y libro vieja»; ninguna pista 1 o 2 trae la respuesta; la felicitación con los tres botones sale desde cualquier pista.

Prueba: `python3 tareas/comprobar_flujo_socratico.py` (sin modelo) y `--real` (modelo de la app).

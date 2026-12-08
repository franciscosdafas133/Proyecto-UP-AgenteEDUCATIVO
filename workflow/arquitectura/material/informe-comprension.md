# Informe: paso 1, entender qué pide el alumno

Casos: `extraido/comprension/casos.json` (33; 15 marcados `corto`). Prueba: `tareas/comprobar_comprension.py`.

## Línea base: reglas de hoy (TASK-56)

`python3 tareas/comprobar_comprension.py --reglas` — sin red.

| Grupo | Bien |
|---|---|
| RAE: palabra y política | 2/7 |
| Revisar el texto | 1/7 |
| Ayuda o intento | 2/9 |
| Seguir el tema o cambiar | 2/8 |
| Saludo | 1/1 |
| Temas vistos | 1/1 |
| **Total** | **9/33** |

Con la ficha correcta, Pluma hace lo esperado en 33/33 (prueba sin red `ConFichaCorrecta`).

## Modelo (TASK-57)

`python3 tareas/comprobar_comprension.py --modelo 15` — 15 llamadas, 7 de diciembre de 2026.

| | Modelo | Reglas de hoy |
|---|---|---|
| Ficha igual a la esperada | 15/15 | — |
| Pluma hace lo esperado | 15/15 | 0/15 |

Las instrucciones del modelo se escribieron antes de medir y no se ajustaron después. Las fichas esperadas las escribió Claude y falta que las revise el usuario. 15 casos validan el método; no miden el acierto en uso real.

## Final: conversaciones del documento (TASK-60)

`python3 tareas/comprobar_comprension.py --final` — paso 1 real (3 llamadas); búsqueda, RAE, revisión y respuesta con dobles. Sin `PLUMA_INDICE_URL` ni `RAE_API_KEY` en la máquina, la búsqueda y la RAE reales quedan para la prueba con la cuenta demo.

| Conversación | Sin paso 1 (main) | Con paso 1 |
|---|---|---|
| «segun la rae que significa reservar» | a la RAE va «que» | a la RAE va «reservar» |
| «¿puedes consultar a la rae?» | no se consulta la RAE | a la RAE va «reservar» |
| «Mira lo que escribí y dime qué está mal» + párrafo | no se revisa | el modelo tardó más de 6 s: decidieron las reglas y no se revisó |

## Tiempo del paso 1

El cuello de botella no era la ficha sino el modelo y la conexión (medido desde esta máquina):
- `gemini-3.5-flash` tarda 1,4 a 2,8 s aun en una respuesta de «ok» (sin tokens de razonamiento). La ficha tardaba 2,8 a 4,6 s.
- Abrir la conexión con Google a veces tarda 3 s en vez de 0,1 s; pasa en cualquier llamada.

Cambio: la ficha usa `gemini-3.5-flash-lite` (`PLUMA_MODELO_FICHA`) y el plazo baja a 4 s. Los mismos 15 casos: **15/15 bien, mediana 1,27 s** (mín. 1,06 s, máx. 4,21 s, la vez que la conexión tardó). Como corre a la vez que la búsqueda en el manual, casi no suma tiempo; si pasa de 4 s, deciden las reglas.

Conexión: el tiempo extra salía del saludo TLS con Google (en 2 de 6 conexiones tardaba 3 s más en la red de la universidad). `pedir()` ahora reutiliza la conexión del hilo. `--final` dos veces: antes, 3 de 3 llamadas pasaban de 4 s y decidían las reglas (12,6 s); después, 3/3 fichas bien en las dos corridas (4,7 s y 4,9 s en total, con el arranque del proceso). Una llamada con la conexión ya abierta: 0,93 s.

# Tareas: la IA decide, el código vigila

Diseño en `decision.md`. Rama `experimento/ia-decide`. No se toca `produccion-enero` ni Render.

Regla de todas las tareas: el método de enseñanza no cambia. Cambia quién entiende la conversación: deja de hacerlo un menú de etiquetas y pasa a hacerlo la IA.

| Id | Tarea | Qué queda listo |
|---|---|---|
| T1 | **Interruptor.** `PLUMA_FLUJO=agente` manda el chat al flujo nuevo (`agente.py`). Adjuntos, fotos y quiz siguen por el camino actual. Con `nuevo` todo queda igual. | El flujo actual sigue intacto y el nuevo se prende con una variable. |
| T2 | **Instrucción de EDÜKA.** Una sola instrucción con quién es, cómo enseña (el método acordado, completo), cómo leer al alumno (apuro, frustración, insistencia, charla) y que todo sale del manual con su página. Se arma con las partes del prompt actual de PLUMA; no se inventan reglas nuevas. | La IA sabe qué hacer sin etiquetas. |
| T3 | **Herramientas.** `buscar_manual(consulta)` (usa la búsqueda actual: `buscar_ancho` + `emparejar`, con el piso), `pedir_reto(tema)` (saca el reto del banco aprobado) y `consultar_rae(palabra)`. La IA decide cuándo usarlas; puede buscar más de una vez. | La IA busca lo que necesita, no lo que adivinó una etiqueta. |
| T4 | **Estado del ejercicio en el código.** El código guarda el ejercicio abierto, su clave o su página, los intentos y las ayudas ya dadas (se reusan `tarea_abierta`, `clave_del_reto` y el juez). Al final de cada turno la IA anota con `registrar_turno` qué pasó (intento correcto, parcial o incorrecto; ayuda; teoría; charla). El código cuenta y, en el turno siguiente, le dice en qué ayuda va y si ya toca explicar la solución. | Los intentos se cuentan en el código, no a ojo. |
| T5 | **Guardia antes de enviar.** Si hay un ejercicio abierto y todavía no toca la solución, el juez revisa la respuesta antes de que salga. Si la trae, se rehace una vez con el aviso; si vuelve a traerla, sale una pista fija. Solo en esos turnos se espera la respuesta completa antes de mostrarla; los demás van en streaming. | No se filtra la solución antes de tiempo. |
| T6 | **Cierre igual que hoy.** «Fuente:» con las páginas enviadas y citadas, filtro de salida (`filtro_salida.py`) y frase fija si no hay material. Sin cambios. | Citas y seguridad como en producción. |
| T7 | **Localhost.** La misma app (`chat-ia`, `npm run dev`) con el proceso Python en `PLUMA_FLUJO=agente`. Un comando para levantar todo. | Se prueba con la interfaz de siempre en la máquina. |
| T8 | **Pruebas.** Los 22 casos de la guía con `nuevo` y con `agente`, y una segunda tanda con los mismos casos escritos de otras formas (cortado, jerga, inglés, «sí», charla) más los mensajes reales de las probadoras. Tabla: aciertos, reglas rotas, tiempo y costo por turno. | Se sabe si el flujo nuevo gana. |

Orden: T1 → T2 → T3 → T4 → T5 → T6 → T7, y T8 al final. Después de T7 se puede probar a mano en localhost mientras corre T8.

## Estado (23/12/2026)

- T1–T7 hechos. Código en `workflow/arquitectura/material/agente.py`; pruebas sin red en `tareas/comprobar_agente.py` (15, pasan). Localhost: `scripts/agente-local.sh` (puerto 3001).
- Caso A2 con el modelo real: recuerda el ejercicio, responde «¿ti lleva tilde?» e «y fe?» como dudas sin contarlas como intento, no pide aclaración dos veces y la guardia rehízo dos respuestas que daban la solución.
- Pendiente: el juez (el mismo de producción) marcó «parcial» la respuesta correcta del A2 y el tutor siguió pidiendo una tilde que no hacía falta.
- Guía completa (22 casos) con el modelo real, después de los arreglos: pasan 18. Con observaciones: A2 (la guardia volvió evasiva la respuesta a «¿ti lleva tilde?»), B2 (la pista trajo una página que no es la del tema), E3 (el banco no devolvió retos de gerundio y el tutor improvisó una pregunta), F3 (ante la objeción guía en vez de explicar la regla; choca con el método, contradicción 6 del informe).
- Arreglos generales tras la guía: qué es preguntar y qué es trabarse; el caso entre comillas sin ejercicio abierto es un ejercicio (con red de seguridad en el código); el juez «no es un intento» no cuenta; no felicitar un error; buscar antes de explicar; no responder lo ajeno al curso; la revisión de un texto pasa al flujo nuevo y se queda allí mientras espera el tema (`revision._es_texto` acepta un texto corto si se pidió revisarlo).
- Errores del caso (D3): el flujo nuevo tampoco tenía cómo impedir que el tutor señalara un error que el caso no tiene (el «lo que ve el modelo, respaldado por el manual» de TASK-64 solo corría sobre textos del alumno). El agente lo aplica al caso de un ejercicio: herramienta `comprobar_caso` (dos detecciones en paralelo + `revision.verificar` + respaldo del tema + página de la regla de T60); si la IA abre un ejercicio sin pedirlo, el código lo pide igual. La lista va a la IA, al juez y a la guardia, que además frena errores, temas o cantidades fuera de la lista. «Ninguno comprobado» no se presenta como «está bien» (el detector a veces no ve un error).
- Objeción (F3, REQ-15): acción `objeta` → `revisar_material`; no cuenta como intento, se explica la regla con su página y queda como explicado.
- Si la IA no logra una pista sin la solución tras dos intentos, sale una pista con el tema y la página de los errores comprobados.
- Guía completa tras estos cambios: D3 sin errores inventados en 3 de 3 corridas; F3 explica la regla en 3 de 3; 0,18 USD por guía; 7,5 s de promedio por turno.
- Fuera del agente por ahora: la nota de tildes de una respuesta corta (T68/T69) y los niveles de los retos (el banco no tiene niveles).

Pendiente: el modelo que razona y su esfuerzo (tiempo y costo por turno). Se mide en T8.

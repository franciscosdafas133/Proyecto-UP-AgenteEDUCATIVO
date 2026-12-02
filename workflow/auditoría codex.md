# Auditoría Codex de Pluma Académica

**Fecha de revisión:** 2 de diciembre de 2026 · **Rama:** `francisco`, con cambios locales sobre `59d863a`.

Este documento convierte la revisión del repositorio y las comprobaciones locales en un plan de corrección. Pluma ya busca en el manual y usa instrucciones pedagógicas para explicar o dar pistas. El grafo participa cuando el filtro conserva hechos relevantes. La prioridad es estabilizar la aplicación y medir qué cambios mejoran lo que recibe el estudiante.

## Orden de trabajo

| Prioridad | Cuándo | Trabajo |
|---|---|---|
| **P0** | Ahora, antes del próximo despliegue | Corregir el rol docente y comprobar TypeScript, la compilación y la clasificación de sesiones. |
| **P1** | Antes de incorporar alumnos | Confirmar identidad y permisos, proteger los datos, limitar el chat, arreglar la cancelación y comprobar el despliegue. |
| **P2** | Para mejorar la calidad | Medir el sistema actual. Comparar recuperación densa con el grafo, ajustar el filtro de hechos y los datos del índice, y evaluar las respuestas del tutor. |
| **P3** | Para operar y mantener el proyecto | Optimizar el servicio con métricas, automatizar las comprobaciones y ordenar los artefactos y la documentación. |

## 1. API del chat y estado del quiz

- **P0 · Rol docente (S5).** En [la ruta del chat](../chat-ia/app/api/chat/route.ts#L36), pedir `consentimiento_en, rol` al cargar el perfil. Las dos ramas que crean sesiones leen `rol`; la consulta actual solo devuelve la fecha. `tsc` arrojó dos errores TS2339 y pasó al ensayar en memoria esa corrección de una línea. Revisar las sesiones existentes que puedan estar mal clasificadas y corregirlas únicamente si se puede identificar su origen con certeza.
- **P1 · Entrada, límites y proceso Python (S4).** Validar el cuerpo antes de consultar el curso o lanzar Python. Aceptar un historial acotado de mensajes con roles admitidos, texto válido y al menos un turno del estudiante. Fijar límites de tamaño, cuota por usuario y concurrencia por instancia. Aplicar un plazo total al proceso, manejar su error de arranque y limpiarlo al cancelar. Python tiene plazos para llamadas HTTP individuales y reintentos; eso deja pendiente un plazo para la petición completa.
- **P1 · Errores y persistencia (M2, M3).** Dar mensajes comprensibles al alumno y conservar los detalles técnicos en logs del servidor sin copiar el contenido de las conversaciones. Revisar los errores que Supabase devuelve al guardar turnos y estado del quiz. Separar un fallo de analítica de un fallo al guardar el progreso del quiz, de modo que la aplicación pueda indicar correctamente si se guardó. El flujo actual espera la salida completa de Python antes de mostrarla en fragmentos.
- **P1 · Estado del quiz.** Verificar que leer, guardar y calificar una prueba está ligado al dueño de la sesión. Mantener la calificación en Python. Reservar el archivo de estado compartido para ejecuciones locales y evitar que dos peticiones para la misma sesión sobrescriban avances.

**Comprobación de cierre.** TypeScript y compilación pasan. Una sesión de docente nueva queda fuera de las métricas. Entradas inválidas, cancelaciones, respuestas lentas y fallos de persistencia reciben el tratamiento esperado. Dos usuarios pueden rendir pruebas a la vez sin cruzar el estado.

## 2. Autenticación, privacidad y vista docente

- **P1 · Identidad y permisos (S2, S3, M8, M9).** Revisar en Supabase si se exige confirmar el correo y qué reglas del servidor limitan el registro a dominios de la universidad. Aplicar ambos controles si el piloto usa cuentas universitarias. Conservar el chequeo de rol del servidor, validar que las redirecciones de autenticación apunten al propio sitio y definir qué rutas son públicas. Versionar las políticas RLS y los permisos de las funciones de base de datos. Verificar que el alumno solo acceda a sus datos y que el rol se asigne por un flujo autorizado.
- **P1 · Datos personales (S1, S6, M7).** El filtro actual reemplaza correos, ciertos celulares y secuencias de ocho dígitos. En pruebas con datos ficticios dejó pasar nombres, teléfonos fijos e identificadores con espacios. Reducir el texto que se conserva, ampliar la detección de datos personales y revisar qué datos se envían a Vertex. Ajustar el aviso a lo que realmente ocurre y al proceso aprobado por la universidad. Registrar la versión del aviso y la primera aceptación de cada versión. Definir retención, revocación y supresión. Comprobar la ejecución real del borrado, con registro del resultado.
- **P1 · Historial en el navegador.** El chat guarda texto completo en `localStorage` por cuenta y el cierre de sesión lo deja en el navegador. Limpiarlo al salir, preservar la separación entre cuentas y definir si se permite restaurar conversaciones en equipos compartidos.
- **P1 · Analítica docente (M15).** Calcular los agregados en la base de datos con permisos explícitos y un mínimo de alumnos por grupo acordado para el piloto. Excluir sesiones docentes, definir la semana y zona horaria, diferenciar alumnos de turnos y eliminar el truncado silencioso a 500 filas. Mantener las preguntas textuales fuera de la vista hasta que se acuerde cómo revisarlas con protección suficiente.

**Comprobación de cierre.** Revisar la configuración efectiva de Supabase y Render, ensayar los permisos con cuentas de prueba de ambos roles y verificar el aviso, el cierre de sesión y el ciclo de borrado. El repositorio muestra la configuración prevista, mientras que la configuración activa, las RLS, la ejecución del cron y la aprobación institucional siguen pendientes de evidencia externa.

## 3. Recuperador y evaluación

### Qué hace hoy

Pluma convierte la consulta en dos vectores: uno busca hechos y otro busca pasajes. Si Gemini conserva algún hecho candidato, Pluma usa sus entidades y los pasajes como puntos de partida para que PageRank reordene los resultados del grafo. Si el filtro queda vacío, devuelve pasajes por similitud de vectores. Después elimina páginas repetidas en el chat y, según el hilo, puede recuperar tanto para la pregunta inicial como para la última. La aplicación llama a [su propio recuperador](arquitectura/material/responder_pluma.py#L247). La [copia adaptada de HippoRAG](arquitectura/adaptacion-espanol/hipporag/) es una referencia separada.

### Qué corregir y en qué orden

1. **P2 · Fijar la referencia antes de cambiar el algoritmo (R2).** Reemplazar el `8/8` literal por el cálculo del informe. Sustituir la subcadena como criterio único de calidad de respuesta. Empezar con cinco ejercicios reales que requieran dos pasajes distintos y ampliar a unas treinta preguntas elegidas antes de evaluar. Incluir consultas directas, ejercicios en varios turnos y preguntas fuera del material. Registrar los pasajes esperados y cuándo el tutor debe explicar o dar una pista.
2. **P2 · Comparar recuperación densa, implementación actual y referencia oficial (R1, R2).** Mantener las mismas preguntas, corpus y, cuando se evalúe la respuesta, el mismo modelo y prompt. Medir primer puesto, recuperación a 2, 5 y 10 pasajes, cobertura de todos los apoyos requeridos, latencia y proporción de preguntas que usan el grafo. Registrar qué pasajes llegan realmente al tutor después del recorte por página. Revisar si conviene completar el cupo con el siguiente resultado y conservar los identificadores de origen.
3. **P2 · Probar primero el filtro de hechos (R1).** Comparar el prompt actual con el de referencia y sus ejemplos. La coincidencia actual admite variaciones de mayúsculas y espacios exteriores, pero descarta otros cambios en la redacción. Una opción es pedir al modelo los identificadores de candidatos y validar que pertenezcan a la lista. Medir cuántos hechos útiles se conservan y cuántos irrelevantes pasan, además de la cobertura de pasajes.
4. **P2 · Resolver la fidelidad a HippoRAG 2 (R1, M23).** El código actual usa puntajes de hechos sin la normalización del oficial, no reduce el peso de una entidad según el número de pasajes donde aparece y ejecuta PageRank con 40 iteraciones fijas. Comparar estos cambios con la versión oficial adaptada. Si el proyecto mantiene su regla de fidelidad, integrar el recuperador de referencia o registrar y someter a aprobación las desviaciones. Evaluar el prefijo `Instruct:/Query:` con Gemini por separado de un cambio de modelo.

**Evidencia de partida.** Reejecuté PPR con los vectores y filtros guardados y reproduje el orden de los cinco primeros pasajes en las 34 preguntas. Ambos métodos recuperaron todos los pasajes esperados a cinco en los conjuntos con soporte, **8/8 y 23/23**. El orden del top 5 cambió en **10 de 34** consultas y su composición en **6**. El grafo pasó de **6/8 a 7/8** con algún apoyo en el primer puesto del conjunto inicial. En lectura empató **19/23** al primer puesto y el filtro llevó **17 de 25** consultas a recuperación densa. El **5/23** de respuestas mide coincidencia textual con una cita. [Comparación de lectura](arquitectura/material/comparar_lectura.py), [métrica de respuesta](arquitectura/material/marcar_aciertos.py), [HippoRAG 2, sección 3](https://arxiv.org/html/2502.14802v2#S3).

## 4. Corpus, nodos, aristas y embeddings

- **P2 · Títulos y segmentación (R4, M20).** Comparar títulos reales y cuerpo solo frente al formato actual. Los títulos genéricos se repiten en **192 de 194** pasajes y entran tanto en embeddings como en OpenIE. Registrar por qué se excluye cada página. Se reprodujo la omisión de **15 páginas** por la regla del índice o los mínimos de palabras. Revisar tablas, cortes y páginas con texto insuficiente. El **69 %** corresponde a pasajes sin puntuación final de frase, una señal para revisar una muestra. Evaluar OCR si quedan páginas relevantes sin texto extraíble.
- **P2 · Entidades y hechos (M16–M19).** Normalizar las claves en Unicode y conservar la etiqueta original y la procedencia. Revisar entidades largas, duplicados y términos genéricos con ejemplos del manual. Conservar pronombres cuando son el contenido de la lección. El filtro actual solo cuenta caracteres ASCII y tiene un mínimo de longitud, lo que afecta a palabras breves. Evaluar los ejemplos del prompt de OpenIE y comprobar el anclaje de cada hecho en su pasaje. Consolidar relaciones repetidas manteniendo el predicado y la evidencia de cada aparición antes de decidir su peso.
- **P2 · Sinonimia (R3).** Validar una muestra de relaciones válidas y dudosas, observar la distribución de similitud del modelo y probar umbrales con el conjunto de evaluación. Medir el efecto de los nodos con muchas conexiones y, si se cambia el modo de embeddings de entidades, regenerarlos y evaluar esa variante aparte. El grafo tiene **1.278 nodos y 15.869 aristas**, de las cuales **13.778** son de sinonimia (**86,8 %**), con mediana **0,8147**. Hay pares claramente dudosos, pero la proporción por sí sola no mide la calidad ni identifica la causa.
- **P3 · Índice reproducible (M21, M22, G5).** Ordenar los pasos de extracción, segmentación, OpenIE, embeddings y grafo en un comando documentado. Guardar versión del corpus, modelo, dimensiones, parámetros y hash de cada entrada para invalidar la caché. Limpiar las duplicaciones de `vectores_pregunta.py` y centralizar la configuración de proyecto y modelos. Conservar una sola representación definitiva de los 2.082 vectores. Si se mueve fuera de Git, fijar versión y hash para que el despliegue pueda reconstruirse.

**Comprobación de cierre.** Cada versión del índice se puede reconstruir, cada arista apunta a nodos existentes y cada resultado se remonta al manual. Promover una variante cuando mejora la cobertura del conjunto difícil sin empeorar las preguntas directas de forma material. Los artefactos actuales contienen 194 pasajes con IDs únicos y vectores de 768 dimensiones finitos, con correspondencia entre IDs de pasajes, entidades y hechos.

## 5. Prompt del tutor y calidad de respuesta

- **P1 · Historial y límites del contexto (M4).** Mantener separadas las instrucciones del tutor, los pasajes y los mensajes del diálogo. Usar roles reales de la API y conservar como mensajes previos del asistente solo los turnos emitidos por el servidor. Diseñar esa persistencia conforme a la política de retención. Los textos de analítica ya redactados pueden haber perdido detalles necesarios para reconstruir una conversación.
- **P2 · Especificar el comportamiento pedagógico (G2).** Convertir las reglas del prompt en requisitos verificables: dar explicación directa cuando se pide un concepto, guiar con una pista al revisar un caso, explicar después de intentos razonables y reconocer falta de soporte. Definir criterios para preguntas ambiguas, contradicciones con el manual y consultas a la RAE. La lógica actual añade «Basado en el material del curso» a toda respuesta redactada. Hacer que la atribución refleje la fuente que realmente se usó.
- **P2 · Medir por separado el efecto del prompt.** Con los mismos pasajes, comparar la versión actual con los cambios de instrucciones. Evaluar fidelidad al manual, utilidad de la pista, claridad, tono y manejo de preguntas fuera del material. Revisar conversaciones completas para probar la progresión de pistas. Tratar la configuración de ejemplos y del dataset de la copia adaptada como parte de la comparación de fidelidad.

**Comprobación de cierre.** Los casos de prueba muestran cuándo Pluma explica, cuándo guía y qué hace si no tiene apoyo. Cada respuesta señala su fuente cuando corresponde, y el quiz conserva la calificación por código. [Prompt y construcción del diálogo](arquitectura/material/responder_pluma.py#L446).

## 6. Frontend

- **P1 · Cancelación y contenido parcial (M10, M11).** Hacer que solo la petición dueña del controlador limpie su estado. Marcar los mensajes interrumpidos, impedir que se reenvíen como respuestas completas y vaciar el decodificador al terminar. Probar la secuencia detener, cambiar de conversación y regenerar mientras hay una respuesta en curso.
- **P1 · Carga del historial y errores (M12, M14).** Validar la forma de los datos recuperados del navegador antes de ponerlos en el estado. Recuperarse ante datos dañados, conservar conversaciones antiguas válidas y ofrecer un mensaje de error apto para el alumno.
- **P1 · Accesibilidad del flujo principal (M13).** Dar nombres accesibles al campo y a los botones de icono, asegurar foco visible al operar con teclado, devolver el foco al cerrar el menú móvil y anunciar el estado de las respuestas sin leer cada fragmento. Añadir confirmación o posibilidad de deshacer al eliminar conversaciones.
- **P3 · Ajustes de interfaz.** Actualizar el título de la app, revisar el consentimiento que corresponde al docente, retirar la propiedad `docente` si el chat solo la recibe en falso y manejar el fallo al copiar al portapapeles.

**Comprobación de cierre.** El flujo de entrar, preguntar, detener, regenerar, cambiar de conversación y salir funciona en móvil y con teclado. [Componente del chat](../chat-ia/components/Chat.tsx).

## 7. Docker, Render y operación

- **P1 · Despliegue reproducible (M5, M14, M26).** Construir y arrancar la imagen desde el commit candidato. Actualizar el ejemplo de variables a Supabase y a los proveedores que realmente se usan. Fijar dependencias de Python. Añadir un endpoint de salud que no dependa de una sesión Supabase y verificar aparte las dependencias necesarias para atender peticiones. Mantener las claves sensibles fuera de la imagen y confirmar la rama que realmente despliega Render.
- **P1 · Etiquetado y retención (M6, S6).** El manifiesto llama al script directamente. Confirmar si hay consumidores de `/api/etiquetar` y retirar la ruta si es redundante. Verificar el cron publicado, sus permisos y la confirmación de que el borrado se ejecutó para el semestre que corresponde.
- **P3 · Tamaño y latencia (M1, M2, M5).** Medir arranque, memoria, latencia y llamadas al modelo. Cada petición inicia Python y vuelve a cargar el índice. Si las mediciones justifican el cambio, mantener un proceso Python con el índice en memoria y ponerle límites y supervisión. Usar un Dockerfile en varias etapas, una cuenta sin privilegios y solo los archivos necesarios en ejecución. Evaluar streaming real después de resolver errores y cancelación, especialmente en el flujo del quiz.

**Comprobación de cierre.** La imagen arranca, el health check responde y la aplicación completa el flujo de login, consentimiento y chat en un entorno de prueba. El cron deja evidencia de su ejecución. [Dockerfile](../Dockerfile), [manifiesto de Render](../render.yaml).

## 8. Repositorio, CI y decisiones de arquitectura

- **P0 · Comprobación antes de desplegar.** Incorporar al flujo de entrega la verificación de TypeScript y la compilación, empezando por el arreglo de S5. La versión sin ese arreglo falla localmente.
- **P3 · CI y limpieza (G5, M24–M26).** Automatizar instalación, lint, TypeScript, compilación y validadores Python sin credenciales. De las **35 comprobaciones locales**, **33 pasaron** al ejecutar el validador de OpenIE con sus cinco rangos. Dos buscan `grafo-hechos.json` e `informe-grafo.md`, ausentes en el árbol. Actualizarlas o retirar las comprobaciones obsoletas. Excluir cachés de Python y estados locales de pruebas, retirar los binarios ya versionados y revisar los duplicados y los permisos de distribución del PDF antes de publicarlo. Añadir un escáner de secretos en CI. Verificar la protección de la rama en el alojamiento Git y acordar cómo se revisan los cambios.
- **P3 · Gobierno (G1–G4).** Actualizar README, producto y descubrimiento con las funciones que ya existen. Documentar requisitos de aprendizaje con sus pruebas. Vincular requisitos, evidencias y pendientes, y actualizar entregas y cronograma. El estado local registra **46 tareas verificadas, 6 bloqueadas y 9 preguntas activas**. AD-1 y AD-2 requieren contrastar lo implementado con lo aprobado. AD-3 sigue pendiente de calibración y el grafo usa el umbral 0,8. Registrar la decisión del equipo sobre la fidelidad a HippoRAG 2 con evidencia de la comparación.

## Primer bloque de trabajo

1. Aplicar la selección de `rol` y pasar TypeScript y la compilación.
2. Verificar las políticas de acceso y retención, y cerrar los controles del chat y de la vista docente antes del piloto.
3. Preparar los cinco ejercicios con dos pasajes de soporte y comparar recuperación densa, grafo actual y la primera mejora al filtro.
4. Usar esos resultados para decidir el siguiente cambio en el índice, el prompt o la integración oficial. Mantener una referencia del Pluma actual para reconocer mejoras y regresiones.

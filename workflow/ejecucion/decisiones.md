# Decisiones — plan de corrección de Pluma

Estado: `ABIERTA` · `PROPUESTA` · `DECIDIDA` · `REGLA` (decidida de antemano: el ejecutor la aplica con los datos, sin detenerse).
Las tomó el responsable del proyecto el 2026-12-02, salvo que se indique otra cosa.

## D1 — Fidelidad a HippoRAG 2 · `REGLA`
Se aplica al cerrar la tarea 2.2, con `evaluar.py` sobre `preguntas-v1.jsonl`:
- **Si** la mejor variante con grafo mejora la *cobertura de todos los apoyos* del conjunto difícil (multi-salto o de dos pasajes) en **2 o más preguntas** frente a DPR, **y** no empeora las preguntas directas en más de 1:
  - se queda la **opción (b)**: el recuperador propio, alineado con el oficial (normalización min-max de los hechos, peso dividido entre el número de pasajes, `igraph.personalized_pagerank`);
  - cada diferencia que quede se registra como AD, con una prueba que compare su ranking con `HippoRAG.retrieve`.
- **Si no:** **opción (c)**, simplificar el chat a DPR. El grafo queda fuera del camino del chat y se conserva solo como experimento.

El ejecutor escribe aquí el resultado (tabla, fecha y opción aplicada) y sigue.

## D2 — Política de datos · `DECIDIDA`
- **Aprobación:** el responsable declara que la política de datos está aprobada por la universidad (2026-12-02).
- **Qué ve el docente:** solo agregados, con un **k mínimo de 5** alumnos por grupo. "Preguntas sueltas" se oculta.
- **Retención:** no hay borrado automático al cerrar el semestre (DEC-13). El alumno tampoco puede borrar sus datos (DEC-14).
- **Envío a Vertex:** se envía el texto necesario para responder. Lo que se guarda es lo anonimizado.
- **Para el alumno:** el aviso describe lo que pasa de verdad y tiene versión. «No acepto» cierra la sesión. No hay opción de borrar los datos.
- `workflow/privacidad.md` documenta todo esto y queda como `APROBADO` con esta referencia.

## D3 — AD-1 y AD-3 · `REGLA`
- **AD-1 (embeddings `gemini-embedding-001`, 768 dimensiones):** **aprobada**. El prefijo `Instruct:/Query:` se evalúa por separado y se queda solo si no empeora el recall.
- **AD-3 (umbral de sinonimia):** se elige el umbral entre 0,80, 0,85, 0,90 y 0,95 que dé **mejor cobertura en el conjunto difícil**. Si empatan, se elige el **más alto**. El cambio de `task_type` de las entidades se evalúa como una variante aparte.

## D4 — Política pedagógica · `DECIDIDA`
1. Si el alumno pide un concepto, Pluma lo explica directamente, con su fuente.
2. Si el alumno está resolviendo un ejercicio, Pluma da una pista y no la respuesta.
3. Después de 2 intentos razonables del alumno, Pluma explica la solución.
4. Si el material no lo cubre, Pluma dice que no tiene soporte en el material y sugiere consultar al docente.
5. La fuente indicada es la que realmente se usó (páginas, RAE o ninguna). La frase fija "Basado en el material del curso." se elimina.

## DEC-05 — Identidad y dominios · `DECIDIDA`
- Alumnos: `@alum.up.edu.pe`. Docentes: `@up.edu.pe`. Cualquier otro dominio se rechaza **en el servidor**, con el hook *before user created*.
- **Confirmar el correo queda diferido** (riesgo aceptado: alguien puede registrarse con el correo de otra persona). Se pasa a la Fase 3 como mejora opcional.
- **El rol de docente se asigna automáticamente por dominio** (actualizado el 2026-12-02). Quien se registra con `@up.edu.pe` recibe `rol = 'docente'`; quien lo hace con `@alum.up.edu.pe`, `rol = 'alumno'`. Lo hace un trigger en la base de datos, nunca el cliente.
  - **Por qué se acepta sin confirmar el correo:** la vista docente muestra solo agregados con k ≥ 5 (D2), sin textos ni datos individuales. Alguien que se haga pasar por docente solo vería conteos.
  - **Condición obligatoria:** si una tarea futura da al docente acceso a conversaciones, textos o datos de un alumno, **antes** hay que activar la confirmación de correo (tarea 3.7). El auditor debe rechazar cualquier fase que rompa esta condición.
- Cuenta docente de prueba en staging: `prueba@up.edu.pe`.

## DEC-09 — Cuenta demo de estudiante · `DECIDIDA`
- **Cuenta:** `demo@alum.up.edu.pe`, con rol `alumno`, creada por Cursor en **staging y en producción**. Sirve para mostrar Pluma sin usar la cuenta de un alumno real.
- **Consentimiento:** se crea con el consentimiento ya aceptado (versión vigente), para que la demo entre directo al chat.
- **Fuera de las métricas:** `perfiles.es_demo = true`, y sus sesiones se guardan con `de_demo = true`. La vista docente y la analítica la excluyen, igual que las sesiones de docentes.
- **Datos:** no se borran al cerrar el semestre (DEC-13) ni los puede borrar el alumno (DEC-14). Rotar la contraseña no las toca.
- **Uso y protección:**
  - la cuota de 60 mensajes por hora también se le aplica;
  - la contraseña se guarda solo en los `.env` locales, con la clave `DEMO_ALUMNO_PASS`;
  - si la demo se comparte con muchas personas, se rota la contraseña después de cada presentación con `scripts/rotar_demo.ts`, que crea Cursor.

## DEC-06 — Parámetros · `DECIDIDA`
- Cuota del chat: **60 mensajes por hora por alumno**.
- Concurrencia: 2 procesos Python por instancia.
- k mínimo de la vista docente: **5**.
- Código de alumno UP para el anonimizador: **`000` seguido de 6 dígitos** (9 dígitos en total, por ejemplo `000123456`). Confirmado por el responsable el 2026-12-02.

## DEC-07 — Repositorio y material · `DECIDIDA`
- El repositorio es privado y el material de Nivelación **puede** versionarse en git.
- El PDF duplicado de la raíz se **borra** si su sha256 coincide con `material/fuente/material-nivelacion-2026-1.pdf`. Si no coincide, se compara el contenido y se informa antes de borrarlo.

## DEC-08 — Autonomía del ejecutor · `DECIDIDA`
- **Merge:** Cursor hace merge del PR de una fase cuando el auditor (Claude Opus 5.5) dictamina APROBADA.
- **Datos de producción:** Cursor puede corregir en producción las sesiones de docentes mal marcadas (tarea 0.5). Antes ejecuta el `select`, guarda el resultado en el informe y aplica el `update` dentro de una transacción.
- **Dónde se prueba:** todas las demás pruebas, migraciones y SQL se aplican primero en el proyecto de **staging** de Supabase y Render. A producción se pasa solo con la fase APROBADA.
- **Lo que sigue en manos de una persona:** rotar claves si gitleaks encuentra alguna y abrir el piloto a los alumnos.

## DEC-10 — Dónde está el staging · `TOMADA POR EL EJECUTOR` · 2026-12-02
- No existe un proyecto Supabase de staging ni una rama de desarrollo. `npx supabase projects list` muestra todos con `linked: false`. El único proyecto de Pluma es **pluma-academica** (`bxgwvmskmznemtfguzrk`, `sa-east-1`, `ACTIVE_HEALTHY`), el mismo URL de `render.yaml`. Ese es producción.
- Crear `pluma-staging` costaba **0 USD al mes**, pero la organización ya tiene 2 proyectos activos en el plan gratuito (CEUP y pluma-academica) y la API rechazó el alta: "2 project limit". No se pausa ninguno de esos proyectos.
- Una rama de desarrollo de Supabase costaba 0,01344 USD por hora. No se crea sin confirmación, porque el costo no es cero.
- La tarea 0.5 se ejecuta en producción, como autoriza DEC-08. Las demás migraciones se escriben en git y solo se aplican a producción cuando la fase quede APROBADA.
- Render se consultó con la sesión local. No hay servicio de staging. El único servicio es `pluma-academica`, todavía en la rama `francisco`.
- La migración `es_demo` de la tarea 0.6 se aplicó en producción antes de aprobar la fase, porque DEC-09 exige marcar ahí la cuenta demo y no hay otro proyecto. Es aditiva (`default false`). El ciclo aplicar → revertir → aplicar se hizo en esa base el 2026-12-02. El rollback está en `supabase/rollback/20261202120000_es_demo.sql`.

## DEC-11 — Un solo proyecto de Supabase · `TOMADA POR EL EJECUTOR` · 2026-12-02
- El responsable indicó que los demás proyectos quedaron pausados y que lo que haya que hacer en Supabase se hace en **este** proyecto: `pluma-academica` (`bxgwvmskmznemtfguzrk`).
- No se crea `pluma-staging`. CEUP y el resto figuran `INACTIVE`. El único `ACTIVE_HEALTHY` es Pluma.
- Las cuentas de prueba de la tarea 0.6 (`prueba@alum.up.edu.pe` y `prueba@up.edu.pe`) se crean aquí, junto con la demo.
- El 2026-12-02 se confirmó que `prueba@alum.up.edu.pe` podía hacer `PATCH {"rol":"docente"}` y la API respondía 200. No había docentes fuera de `privado.docentes_correo` (conteo 0). Se aplicaron en este proyecto, antes de aprobar la fase, `proteger_rol` (rollback `supabase/rollback/20261202133000_proteger_rol.sql`) y `cerrar_rol_cliente` (rollback `supabase/rollback/20261202141000_cerrar_rol_cliente.sql`). La segunda quita `INSERT` y `DELETE` a `authenticated` y fija el rol al insertar según la lista blanca.

## DEC-12 — Retención sin cron de pago · `SUSTITUIDA POR DEC-13` · 2026-12-02
- Render gratuito rechaza crear `pluma-etiquetar` (`invalid plan: free`). No se contrata un plan de pago.
- El borrado automático que describía esta decisión ya no aplica.

## DEC-13 — Sin borrado de fin de semestre · `DECIDIDA` · 2026-12-02
- El responsable indicó que no va a haber borrado de fin de semestre. Esta decisión manda sobre el punto de retención de D2 y sobre DEC-12.
- El texto anonimizado se conserva. No se programa ni se ejecuta `borrar_textos_semestre`.

## DEC-14 — El alumno no borra sus datos · `DECIDIDA` · 2026-12-02
- El responsable indicó que el alumno no puede borrar sus propios datos. Esta decisión manda sobre el botón «Borrar mis datos» y sobre la última frase de DEC-13.
- No hay botón ni ruta. `borrar_mis_datos()` rechaza la llamada y `authenticated` no puede ejecutarla.
- Salir y «No acepto» solo cierran la sesión y quitan la copia del navegador. El menú ya no ofrece quitar una conversación.

## DEC-16 — Demo: el docente lee las conversaciones · `DECIDIDA` · 2026-12-02
- Para esta demo no hace falta confirmar el correo. El docente tiene una sala propia, distinta del chat del alumno, donde abre las conversaciones guardadas.
- Un alumno sigue sin poder leer los turnos de otro. Solo entra quien tiene rol docente, por `conversaciones_docente` y `hilo_docente`.


## DEC-17 — Base de la fase 3 · `TOMADA POR EL EJECUTOR` · 2026-12-02
- La fase 1 no está en `main` y la fase 2 no empezó. `fase-3` incluye el arreglo `0c8b967` de la fase 1 y, desde ahí, el trabajo de esta fase. El tag `fase-3-inicio` queda en `2432ada` y no se mueve.
- El servidor persistente usa la biblioteca estándar de Python. No se añade FastAPI: `requirements-servidor.txt` exige hashes y el contrato (índice en memoria, HTTP local, timeout, health y reinicio) no depende del framework.

## DEC-18 — Archivos de más de 5 MB · `TOMADA POR EL EJECUTOR` · 2026-12-02
- `embeddings.json` y `embeddings-parcial.jsonl` salen del índice. El parcial se borra del disco: duplicaba al otro.
- El PDF del material también pasa de 5 MB. DEC-07 permite versionarlo, pero el cierre de la tarea 3.3 pide que `git ls-files` no tenga archivos de más de 5 MB. Se deja de versionar, sigue en disco y su sha256 queda en el manifiesto.

## DEC-19 — Plan de verificación · `TOMADA POR EL EJECUTOR` · 2026-12-02
- `workflow/arquitectura/verificacion.md` queda aprobado como plan de comprobación.
- ASK-07 sigue abierta: no se inventa el umbral numérico. Lo mide la fase 2.

## DEC-15 — Prueba de la imagen sin un segundo Render · `DECIDIDA` · 2026-12-02
- Docker Desktop queda instalado en la máquina del proyecto. La imagen se construye y se arranca aquí.
- No se crea un servicio de staging en Render. El único servicio web sigue siendo `pluma-academica`, y el de datos sigue siendo un solo proyecto (DEC-11).
- El criterio de staging de la tarea 1.6 se cumple con `docker build`, `docker run` y `GET /api/health` en local. El sitio público no cambia de commit hasta el merge de esta fase.
- Proteger `main` sigue en manos del dueño del repositorio (H-01b). Eso no abre el piloto.



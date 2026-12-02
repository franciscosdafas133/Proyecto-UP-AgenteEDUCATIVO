# Pendientes humanos

**Actualización del 2026-12-02:** el responsable declara que Cursor tiene acceso a todo: GitHub, Supabase (staging y producción), GCP, Docker, Render y los archivos `.env`.
Por eso los antiguos pendientes H-01 a H-09 y H-11 a H-13 ya no los hace una persona: los hace o verifica Cursor (tareas 0.0 y 0.6). Una persona interviene solo en lo que figura abajo.

## Accesos declarados (los verifica Cursor en la tarea 0.0)

| ID | Acceso | Comprobación que ejecuta Cursor |
|---|---|---|
| H-01 | GitHub CLI con permisos de administrador | `gh auth status` y `gh api repos/{owner}/{repo} --jq .permissions.admin` |
| H-02/03 | Supabase de staging, enlazado con la CLI | `npx supabase projects list` muestra staging enlazado |
| H-04 | Producción (`.env.produccion`) | Conexión de solo lectura: `select count(*) from perfiles` |
| H-05 | GCP / Vertex con alerta de presupuesto | `gcloud auth application-default print-access-token` (sin imprimir el token completo) y `gcloud billing budgets list` |
| H-06 | Docker | `docker version` |
| H-07 | Render API y servicio de staging | `GET /v1/services` con `RENDER_API_KEY` |
| H-08 | `.env.staging` | Comprueba que existan las claves esperadas, sin imprimir sus valores |

Si alguna comprobación falla, Cursor anota aquí el error exacto y continúa con lo que no dependa de ese acceso.

## Resultado de la tarea 0.0 (2026-12-02)

| ID | Resultado | Detalle |
|---|---|---|
| H-01 | PARCIAL | `gh auth status`: sesión de `JohaoM-ML`, scopes `gist`, `read:org`, `repo`. `gh api repos/franciscosdafas133/Proyecto-UP-AgenteEDUCATIVO --jq .permissions.admin` → `false`. El push del tag `fase-0-inicio` sí funcionó. Falta permiso de administrador para proteger `main` (queda para la tarea 1.7). |
| H-02/03 | FALLO | `npx supabase projects list` responde, pero dice `Cannot find project ref. Have you run supabase link?` y todos los proyectos salen `linked: false`. No hay proyecto de staging. Ver DEC-10. |
| H-04 | OK | No existe `.env.produccion`. La lectura se hizo en `pluma-academica` (`bxgwvmskmznemtfguzrk`), el proyecto de `render.yaml`: `select count(*) from perfiles` → 4 (alumno 1, docente 3). |
| H-05 | PARCIAL | `gcloud auth application-default print-access-token` obtuvo token (no se imprime). La cuenta de usuario `jr.mendozaf@up.edu.pe` no puede listar presupuestos: `gcloud billing accounts list` → `Reauthentication failed. cannot prompt during non-interactive execution.` Proyecto ADC: `researchassistant01`. |
| H-06 | FALLO | `docker` no está en el PATH. `where.exe docker` no encontró el ejecutable. |
| H-07 | FALLO | `RENDER_API_KEY` no está definida y no hay CLI de Render. No se pudo hacer `GET /v1/services`. |
| H-08 | FALLO | No existe `.env.staging` ni `.env.produccion`. En la raíz, `.env` solo tiene el nombre `RAE_API_KEY`. `chat-ia/.env.local` solo tiene `NEXT_PUBLIC_SUPABASE_URL` y `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY`. No se imprimen valores. |

### Sigue en manos de una persona

- [ ] **H-01b · Permiso de administrador en GitHub** para proteger `main` cuando llegue la tarea 1.7. La cuenta actual es `JohaoM-ML` y `permissions.admin` es `false`.
- [ ] **H-05b · Reautenticar gcloud** (`gcloud auth login`) para poder listar el presupuesto de Vertex.
- [ ] **H-06b · Instalar Docker**, si la tarea 1.6 debe demostrar `docker build` en esta máquina.
- [ ] **H-07b · Confirmar en el dashboard de Render** la rama `main`, el `healthCheckPath` y el cron, o dejar `RENDER_API_KEY` disponible sin commitearla. La tarea 0.4 deja el manifiesto en `branch: main`; el dashboard hay que confirmarlo aparte.
- [ ] **H-08b · Proyecto de staging.** El alta de `pluma-staging` fue rechazada por el límite de 2 proyectos activos del plan gratuito. Hace falta pausar un proyecto que no sea Pluma, subir de plan, o indicar otro proyecto de staging. No se pausó CEUP ni producción. Cuando exista `.env.staging` con `NEXT_PUBLIC_SUPABASE_URL` y `SUPABASE_SECRET_KEY`, correr `node --experimental-strip-types scripts/crear_cuentas.ts staging`. Faltan ahí `demo@alum.up.edu.pe`, `prueba@alum.up.edu.pe` y `prueba@up.edu.pe`, y una pregunta de prueba con la demo. En producción la demo ya existe.

## Lo que hace Cursor (antes eran pendientes humanos)

- **Cuentas** (tarea 0.6), con la Admin API de Supabase (`service_role`):
  - **Demo de estudiante:** `demo@alum.up.edu.pe`, en **staging y en producción**.
  - **Prueba de alumno:** `prueba@alum.up.edu.pe`, solo en staging.
  - **Prueba de docente:** `prueba@up.edu.pe`, solo en staging.
  - Contraseñas aleatorias de 20 caracteres, guardadas solo en `.env.staging` y `.env.produccion` (`DEMO_ALUMNO_EMAIL/PASS`, `PRUEBA_ALUMNO_EMAIL/PASS`, `PRUEBA_DOCENTE_EMAIL/PASS`). Nunca en git ni en informes.
- **Hook de dominio** (antes H-12): por la Management API de Supabase. Si la API no permite configurarlo, vuelve a ser un pendiente humano, con los pasos exactos.
- **Render** (antes H-13): Cursor confirma por API la rama `main`, el `healthCheckPath` y el estado del cron.

## Revisiones diferidas (no bloquean el avance; se hacen al final de la Fase 2)

- [ ] **H-14 · Revisar 10 preguntas** de `extraido/eval/preguntas-v1.jsonl`.
- [ ] **H-15 · Revisar 20 pares de sinonimia** etiquetados por el LLM juez.

## Nunca autónomo

- **Rotar claves** si gitleaks detecta alguna. Cursor se detiene y avisa.
- **Abrir el piloto a los alumnos.** Lo decide el responsable después de que la Fase 1 quede APROBADA.

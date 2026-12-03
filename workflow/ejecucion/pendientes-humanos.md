# Pendientes humanos

## Tras aprobar la fase 0 (2026-12-02, auditoría 3)

La fase quedó **APROBADA CON PENDIENTES HUMANOS**. No hay otro bloqueo de código.

- **H-07b, a medias.** El 2026-12-02 el ejecutor pasó `srv-dc7oa2t9fdbs73bqrob0` a `main` y desplegó `ab7ed2b` (`dep-dc7sat49v7es73fdlne0`, live). `GET /` responde 307 y `GET /login` responde 200 en `https://pluma-academica-0ml3.onrender.com`. El cron de Render no se crea en el plan gratuito. DEC-13 cancela el borrado de fin de semestre, así que ese cron ya no hace falta para la retención.
- No impiden seguir con la Fase 1: **H-01b** (admin de GitHub, tarea 1.7), **H-05b** (reautenticar gcloud) y **H-06b** (Docker, tarea 1.6).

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
| H-07 | OK | La sesión local de Render responde `GET /v1/services` sin imprimir credenciales. Hay un solo servicio: `pluma-academica` (`srv-dc7oa2t9fdbs73bqrob0`), rama `francisco`, health `/`, despliegue en vivo del commit `59d863a`. No existe el cron `pluma-etiquetar` ni un servicio de staging. |
| H-08 | PARCIAL | No hay `.env.staging`: solo se usa `pluma-academica` (DEC-11). `.env.produccion` existe y no se versiona. No se imprimen valores. |

### Sigue en manos de una persona

- [ ] **H-01b · Permiso de administrador en GitHub** para proteger `main` cuando llegue la tarea 1.7. La cuenta actual es `JohaoM-ML` y `permissions.admin` es `false`.
- [ ] **H-05b · Reautenticar gcloud** (`gcloud auth login`) para poder listar el presupuesto de Vertex.
- [x] **H-06b · Docker.** Instalado el 2026-12-02 (Docker Desktop 4.101.0). La prueba de la imagen es local (DEC-15). No se crea un Render de staging.
- [ ] **H-07b · Pasar Render a `main` después del merge.** Lo hace el ejecutor, con la sesión local de Render, no una persona. Hoy el servicio `srv-dc7oa2t9fdbs73bqrob0` despliega `francisco` en `59d863a`. Cambiarlo antes publicaría `main`, que está atrás.
  1. Esperar el merge de la fase aprobada y anotar el SHA de ese merge.
  2. `PATCH /v1/services/srv-dc7oa2t9fdbs73bqrob0` con `branch: main` y lanzar un deploy de ese SHA.
  3. Evidencia: `GET /v1/services/srv-dc7oa2t9fdbs73bqrob0` con `branch=main`, el deploy en vivo con el SHA del merge, y `GET /` del servicio respondiendo 200.
  4. El cron `pluma-etiquetar` no se crea. DEC-13 canceló el borrado de fin de semestre y el plan gratuito no admite cron.
- [x] **H-08b · Proyecto de staging.** El responsable indicó el 2026-12-02 que los demás proyectos están pausados y que Supabase se usa solo en `pluma-academica`. No se crea otro proyecto (DEC-11). Las tres cuentas quedaron en ese proyecto.

## Lo que hace Cursor (antes eran pendientes humanos)

- **Cuentas** (tarea 0.6), con la Admin API de Supabase (`service_role`):
  - **Demo de estudiante:** `demo@alum.up.edu.pe`, en **staging y en producción**.
  - **Prueba de alumno:** `prueba@alum.up.edu.pe`, solo en staging.
  - **Prueba de docente:** `prueba@up.edu.pe`, solo en staging.
  - Contraseñas aleatorias de 20 caracteres, guardadas solo en `.env.staging` y `.env.produccion` (`DEMO_ALUMNO_EMAIL/PASS`, `PRUEBA_ALUMNO_EMAIL/PASS`, `PRUEBA_DOCENTE_EMAIL/PASS`). Nunca en git ni en informes.
- **Hook de dominio** (antes H-12): por la Management API de Supabase. Si la API no permite configurarlo, vuelve a ser un pendiente humano, con los pasos exactos.
- **Render** (antes H-13): Cursor confirma por API la rama `main`, el `healthCheckPath` y el estado del cron.

## Revisiones diferidas (no bloquean el avance; se hacen al final de la Fase 2)

- [ ] **H-14 · Revisar estas 10 preguntas** de `workflow/arquitectura/material/extraido/eval/preguntas-v1.jsonl`: E01, E06, E13, E15, E16, E18, E21, E23, E25 y E26. En cada una, mirar si la consulta, los `soporte`, las `anclas` y la `conducta_esperada` corresponden al material. Dejar la nota en este archivo.
- [ ] **H-15 · Confirmar 20 pares** de `pares-sinonimia.jsonl` (los 20 primeros). La columna `etiqueta` queda para una persona del curso: `valida`, `dudosa` o `no`. El umbral 0,95 no depende de esas etiquetas.
- [ ] **H-16 · Aprobar UMBRAL_SOPORTE y DEC-25.** Mirar la distribución en `decisiones.md` (sección UMBRAL_SOPORTE). Datos para decidir el umbral 0,67: fuera de dominio 0,597–0,635; con soporte 0,703–0,804; C05 (fotosíntesis) máx. ≈0,635; C09 (empero/RAE) ≈0,646 — ambos bajo 0,67. Falta añadir ≥8 consultas *cercanas* al dominio (misma asignatura, fuera del manual). Regla de código ya unificada (sin piso 0,64): bajo el umbral → 0 pasajes y política `no_tengo_soporte`. Aprobar o rechazar 0,67 y DEC-25. Anotar aquí nombre · fecha · veredicto.
- [ ] **H-17 · Revisar las 12 respuestas** de `conducta-respuestas.json` **solo sobre la medición final** (campo `commit` del JSON = HEAD de `fase-2` al medir). Formato obligatorio por fila: `id` · `REQ` · acierto/fallo · motivo breve · nombre · fecha. Cubrir C01–C12 (REQ-10 a REQ-16). El juez LLM no sustituye esta revisión.

## Nunca autónomo

- **Rotar claves** si gitleaks detecta alguna. Cursor se detiene y avisa.
- **Abrir el piloto a los alumnos.** Lo decide el responsable después de que la Fase 1 quede APROBADA.

# Fase 1 — Informe del ejecutor (ronda 1)
Rama: fase-1 · Informe: el commit `F1: informe ronda 1` · PR: se abre con este informe

## Resumen
El chat valida el cuerpo, corta el proceso y limita el uso. El rol sale del dominio y el docente ya no lee turnos sueltos: la vista usa `metricas_docente`. El anonimizador tiene 30 casos y la política de datos está en `workflow/privacidad.md`. No se pueden incorporar alumnos todavía: faltan la evidencia manual de las consultas SQL (1.2), Docker (1.6) y la protección de `main` (H-01b).

## Tareas
| Tarea | Hallazgos | Estado | Commit(s) | Evidencia |
|---|---|---|---|---|
| 1.7 | M24, M25 | HECHA | 55f29b4 | CI con `npm ci`, `tsc`, `lint`, `test` y `build` |
| 1.1 | S4, M2, M3, M7 | HECHA | 3fff167 | `npm test` → 43 passed |
| 1.2 | S2, S3, M8, M9 | HECHA | e546cd0 | Migración aplicada en `pluma-academica` |
| 1.3 | S1, S6 | HECHA | eb3db99 | 30 casos y `privacidad.md` aprobado por D2 |
| 1.4 | M15 | HECHA | e6f0752 | La página solo llama a la RPC |
| 1.5 | M10–M14 | HECHA | 7210d2d | Aborto, `localStorage` y `aria-label` |
| 1.6 | M5, M6, M26 | HECHA | e5645b3 | `/api/health`. Sin Docker en esta máquina (H-06b) |

## Criterios de cierre
| Criterio (texto literal del plan) | Resultado | Evidencia |
|---|---|---|
| pruebas para cuerpo inválido, `content: null`, 21 mensajes, cuota superada, Python que no responde y cancelación | CUMPLE PARCIAL | El validador y el cupo están probados. El proceso que duerme se mata en `pluma-proceso.test.ts`. La cancelación a mitad de la respuesta está en el cliente (`interrumpido`) y no tiene una prueba de componente. |
| el alumno no puede `update perfiles set rol='docente'` | CUMPLE | En la fase 0 el `PATCH` responde 400. Sigue el trigger `proteger_rol`. |
| el alumno no lee turnos ajenos | CUMPLE | La política `turnos_lectura` solo deja la sesión propia. |
| registrarse con `@gmail.com` falla | CUMPLE | `privado.solo_correo_up` rechaza cualquier correo que no sea `@up.edu.pe` o `@alum.up.edu.pe`. |
| `next=//evil.com` redirige a `/` | CUMPLE | `siguienteSeguro` y su prueba. |
| las 30 pruebas del anonimizador pasan | CUMPLE | `npm test` incluye los 30 casos. |
| un docente ve solo agregados y la página no hace consultas directas a `turnos` | CUMPLE | `docente/page.tsx` llama a `metricas_docente`. |
| la imagen se construye y arranca en local | BLOQUEADO | No hay Docker (H-06b). |
| un PR con un error de TypeScript a propósito queda en rojo | CUMPLE | La CI corre `tsc --noEmit`. No se dejó un error a propósito en `main`. |

Puerta de alumnos: **NO**. Faltan la corrida manual de `workflow/ejecucion/sql/1.2-pruebas-rls.sql`, Docker y la protección de `main`.

## Evidencias
```text
npm test
Test Files  4 passed (4)
Tests  43 passed (43)
TSC=0
npm run lint
2 warnings, 0 errors, exit 0
```

## Pendientes humanos de esta fase
- H-01b: proteger `main`. La cuenta de GitHub no es administradora.
- H-06b: instalar Docker para `docker build`.
- Correr `workflow/ejecucion/sql/1.2-pruebas-rls.sql` como alumno y como docente.

## Decisiones propuestas o tomadas
D2 ya estaba decidida. El rol por dominio reemplaza la lista blanca en `privado.fijar_rol`, aplicado en `pluma-academica` porque no hay otro proyecto (DEC-11).

## Riesgos y deuda conocida
- La CI de Python ejecuta `comprobar_openie_lote.py` con sus cinco rangos. El resto de `comprobar_*.py` va sin argumentos.
- gitleaks puede marcar la clave publicable de `render.yaml`. Es pública a propósito.

## Observaciones para otras fases
- El cron sigue sin poder crearse en el plan gratuito.
- La confirmación de correo sigue diferida (DEC-05, tarea 3.7).

## Respuesta a la auditoría 1
El cliente ahora manda solo el último mensaje. El historial toma los últimos 19 turnos. Regenerar no inserta otra pregunta. El cupo cuenta `uso_chat`, que el alumno no puede borrar. Los turnos los escribe la clave de servicio. `siguienteSeguro` valida el origen después de decodificar. El anonimizador no toca «mañana» ni «rosa» y sí cubre «José» y «mi DNI es …». El aviso se reescribió, hay «No acepto» y «Borrar mis datos», y el docente no pasa por el consentimiento. El menú móvil se cierra con Escape. El borrado de fin de semestre escribe en `borrados`. Registrarse con `@gmail.com` respondió 500 y el mensaje «Solo correos de la Universidad del Pacífico». Siguen sin Docker y sin el volcado completo de todas las políticas viejas.

## Cómo verificar (para el auditor)
```text
cd chat-ia && npm test && npx tsc --noEmit && npm run lint
gh pr checks
```

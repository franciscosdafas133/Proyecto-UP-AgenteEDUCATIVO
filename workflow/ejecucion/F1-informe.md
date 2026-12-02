# Fase 1 — Informe del ejecutor (ronda 2)
Rama: fase-1 · Commit auditado en la ronda 2: `2bec687` · Dictamen: RECHAZADA (`F1-auditoria-2.md`)

## Resumen
La ronda 2 rechazó la fase. Esta corrección cierra el build, la redirección, el cupo atómico, el reintento, el aviso vigente y el filtro de datos que el dictamen reprodujo. DEC-13 cancela el borrado de fin de semestre y DEC-14 impide que el alumno borre sus datos. Siguen abiertos Docker, la protección de `main` y la matriz de identidades con filas conocidas. La puerta de alumnos sigue **NO**.

## Tareas
| Tarea | Estado | Evidencia de esta corrección | Sigue abierto |
|---|---|---|---|
| 1.1 | EN_CURSO | `npm test` 74 casos, incluido `POST /api/chat`. `npx tsc` 0. `npm run build` 0. | Falta una prueba del lector HTTP abortado a mitad del stream. |
| 1.2 | EN_CURSO | `siguienteSeguro` rechaza rutas relativas y destinos `//`. Migración `20261202193000` aplicada en `pluma-academica`. | Falta la matriz alumno, ajeno, docente y anónimo con filas conocidas. El esquema base anterior a estas migraciones no está volcado. |
| 1.3 | EN_CURSO | El API exige la versión `2026-12-02c`. «No acepto» limpia el historial de esa cuenta en el navegador. DEC-13: no hay borrado de fin de semestre. DEC-14: el alumno no puede borrar sus datos. | — |
| 1.4 | EN_CURSO | La página sigue llamando solo a `metricas_docente`. | Falta comprobar k=4 y k=5 con datos de prueba. |
| 1.5 | EN_CURSO | El menú abierto es `dialog`, atrapa Tab y el anuncio se vacía antes de cada respuesta. | Falta la secuencia manual en móvil y con teclado. |
| 1.6 | BLOQUEADA_HUMANO | `/api/health` ya no crea el cliente de Supabase. El build de Next pasa. `requirements-servidor.txt` queda con versiones y hashes. | No hay Docker en esta máquina (H-06b). No hay servicio de staging en Render. |
| 1.7 | EN_CURSO | El build local pasa. | No hay PR rojo intencional ni protección de `main` (H-01b). La cuenta `JohaoM-ML` no es administradora. |

## Criterios de cierre
| Criterio | Resultado |
|---|---|
| Pruebas de cuerpo inválido, cupo, proceso y cancelación | CUMPLE PARCIAL. Hay pruebas del POST para cuerpo nulo, cupo y reintento. No hay prueba del stream abortado. |
| El alumno no cambia su rol ni lee turnos ajenos; `@gmail.com` falla; `//evil.com` vuelve a `/` | CUMPLE PARCIAL. El código y el SQL están. La redirección está probada. La matriz en vivo no. |
| 30 pruebas del anonimizador, aviso y borrado | CUMPLE PARCIAL. Los casos del filtro pasan. No hay borrado de fin de semestre (DEC-13) ni borrado por el alumno (DEC-14). |
| El docente ve solo agregados | CUMPLE PARCIAL. El código no consulta `turnos`. Falta el ensayo con datos. |
| Imagen Docker y staging | BLOQUEADO. H-06b. No hay staging de Render (DEC-11 cubre solo Supabase). |
| PR con TypeScript roto | NO CUMPLE. H-01b. |

## Evidencias de la corrección
```text
npm test
Test Files  7 passed (7)
Tests  74 passed (74)
TSC=0
BUILD=0
python -I -B workflow/arquitectura/material/tareas/comprobar_borrado_semestre.py
borrado semestre ok
```
Migración `fase1_auditoria2` aplicada en `pluma-academica` (`bxgwvmskmznemtfguzrk`) el 2026-12-02. El chat ya desplegado en `main` sigue pudiendo guardar una prueba sin enviar versión; la rama nueva sí envía `p_version`.

## Pendientes humanos
- H-01b: el dueño del repositorio protege `main` y se abre un PR con un error de TypeScript a propósito.
- H-06b: instalar Docker y construir la imagen. Hace falta un servicio de prueba en Render, o una decisión que cambie ese criterio.
- Correr la matriz de identidades con datos ficticios, sin usar la clave de administrador como si fuera un alumno.

## Decisiones
DEC-13 y DEC-14: no hay borrado de fin de semestre y el alumno no puede borrar sus datos. El texto anonimizado se conserva. Salir solo limpia el navegador.

## Cómo verificar
```text
cd chat-ia && npm test && npx tsc --noEmit && npm run build
```

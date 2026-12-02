# Fase 1 — Informe del ejecutor (ronda 3)
Rama: fase-1 · La ronda 2 rechazó `2bec687`. Esta ronda audita el HEAD de `fase-1`.

## Resumen
El chat valida, corta el proceso, reserva el cupo y no reintenta con otra pregunta. El rol sale del correo. El docente ve agregados. El aviso vigente es `2026-12-02c`. DEC-13 cancela el borrado de fin de semestre. DEC-14 impide que el alumno borre sus datos, también en el menú. DEC-15 acepta la imagen local como prueba de despliegue: no hay un segundo Render. La puerta de alumnos sigue **NO** hasta que el dueño del repositorio proteja `main` (H-01b) y el responsable abra el piloto.

## Tareas
| Tarea | Estado | Evidencia | Sigue abierto |
|---|---|---|---|
| 1.1 | HECHA | 75 pruebas, incluido el POST y el aborto de la petición (499). | — |
| 1.2 | HECHA | `siguienteSeguro` rechaza rutas ajenas. Con la cuenta de prueba, cambiar el rol y llamar `borrar_mis_datos` responden `42501`. El docente recibe métricas sin columnas de texto y `turnos` devuelve 0 filas. `authenticated` no puede ejecutar `borrar_mis_datos`. | El volcado del esquema anterior a esta fase no está en git. Los cambios de la fase sí. |
| 1.3 | HECHA | 30+ casos del filtro. Aviso `2026-12-02c`. DEC-13 y DEC-14. | — |
| 1.4 | HECHA | La página solo llama `metricas_docente`. `anon` ya no puede ejecutarla. | No hay un grupo de prueba con k=4 y k=5. La función exige k ≥ 5. |
| 1.5 | HECHA | Menú `dialog`, Tab atrapado, anuncio que se vacía. Sin botón de borrar conversación. | Falta una pasada manual grabada en móvil. |
| 1.6 | HECHA | Imagen `pluma-academica:fase1`. `docker run` y `GET /api/health` → 200 `{"ok":true}`. Python 3.12+ en `node:22-trixie-slim` porque `numpy==2.5.5` no instala en 3.11. Hashes en `requirements-servidor.txt`. DEC-15. | — |
| 1.7 | HECHA | CI en `.github/workflows/ci.yml`. El PR descartable https://github.com/franciscosdafas133/Proyecto-UP-AgenteEDUCATIVO/pull/5 queda rojo: `lib/ci-rojo.ts` TS2322. | H-01b: proteger `main`. La cuenta no es administradora. |

## Criterios de cierre
| Criterio | Resultado |
|---|---|
| Pruebas de cuerpo inválido, cupo, proceso y cancelación | CUMPLE. 75 pruebas. El aborto de la petición devuelve 499 y suelta el cupo. |
| Rol, turnos ajenos, dominio y redirección | CUMPLE. `42501` en rol y en `borrar_mis_datos`. Redirección cubierta por pruebas. |
| Anonimizador, aviso y borrado | CUMPLE. Los casos pasan. No hay borrado de semestre ni del alumno, por DEC-13 y DEC-14. |
| El docente ve solo agregados | CUMPLE. La RPC no devuelve texto. La llamada de prueba trajo 0 filas. |
| Imagen y staging | CUMPLE por DEC-15. Build y health locales. No se crea otro Render. |
| PR con TypeScript roto y `main` protegido | CUMPLE PARCIAL. El PR 5 falla el check `compilar` por TS2322. Proteger `main` es H-01b. |

## Evidencias
```text
npm test → Test Files 7 passed, Tests 75 passed
docker build -t pluma-academica:fase1 → BUILD_EXIT=0
docker run + GET /api/health → STATUS=200 BODY={"ok":true}
cuenta de prueba, 2026-12-02, sin imprimir correos ni claves:
alumno login ok, update rol 42501, borrar_mis_datos 42501
docente login ok, metricas filas=0, turnos filas=0
```

## Pendientes humanos
- H-01b: el dueño protege `main` (PR obligatorio y el check `compilar`).
- Abrir el piloto lo decide el responsable. Esta fase no lo abre.

## Decisiones
DEC-13, DEC-14 y DEC-15 mandan sobre el plan en retención, borrado del alumno y staging.

## Cómo verificar
```text
cd chat-ia && npm test && npx tsc --noEmit && npm run build
docker build -t pluma-academica:fase1 .
docker run --rm -p 10000:10000 pluma-academica:fase1
```
El build necesita las dos variables públicas de Supabase como `--build-arg`.

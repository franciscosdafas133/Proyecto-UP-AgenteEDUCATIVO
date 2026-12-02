# Fase 0 — Informe del ejecutor (ronda 3)
Rama: fase-0 · Informe: el commit cuyo mensaje es `F0: informe ronda 3` · PR: https://github.com/franciscosdafas133/Proyecto-UP-AgenteEDUCATIVO/pull/3

## Resumen
La rama compila, no versiona cachés ni el PDF duplicado, y el pull request #3 está `MERGEABLE` frente al `main` real (`d3ccf19`). En Supabase solo se usa `pluma-academica`. La demo y las dos cuentas de prueba están ahí. Un alumno no puede cambiarse el rol por `UPDATE`, `INSERT` ni `DELETE`. El servicio de Render sigue en `francisco` hasta el merge (H-07b).

## Tareas
| Tarea | Hallazgos | Estado | Commit(s) | Evidencia |
|---|---|---|---|---|
| 0.0 | accesos | HECHA | 34f2e9f | `pendientes-humanos.md` |
| 0.1 | S5 | HECHA | ae42799 | `tsc` y `build` en `workflow/ejecucion/logs/f0-ronda3-tsc.txt` y `f0-ronda3-build.txt`. CI en `.github/workflows/ci.yml`. |
| 0.2 | G5 | HECHA | 04a6c76 | `git ls-files` cuenta 0 `.pyc`. |
| 0.3 | G5 | HECHA | 504108d | sha256 idéntico; se versiona el `.tex`. |
| 0.4 | M5, M25 | BLOQUEADA_HUMANO | 3d24cdf, a506ff3, b171bbc | El manifiesto dice `main` y el PR está limpio. El servicio vivo sigue en `francisco` (H-07b). |
| 0.5 | S5 | HECHA | 4f92b9d | `por_corregir = 0` antes y después. |
| 0.6 | DEC-09 | HECHA | 22d0c2b, f5a01f7, dbf9b93, 453a157 | Logins 200, chat 200, rol bloqueado. |

## Criterios de cierre
| Criterio (texto literal del plan) | Resultado | Evidencia |
|---|---|---|
| `npx tsc --noEmit` sin errores y `npm run build` pasa. | CUMPLE | Salidas en los logs de la ronda 3. Los dos comandos terminan con código 0. |
| `git status` limpio de `.pyc`. | CUMPLE | Cero `.pyc` en el índice. |
| `git status` sin archivos sin seguimiento ambiguos. | CUMPLE | No hay PDF suelto en la raíz. El PDF compilado de `documentacion/` está ignorado. |
| Render despliega desde `main`. | BLOQUEADO | `render.yaml` tiene `branch: main`. El servicio `srv-dc7oa2t9fdbs73bqrob0` sigue en `francisco`, commit `59d863a`. H-07b dice quién lo cambia y qué evidencia se exige después del merge. |
| La consulta devuelve 0 filas por corregir. | CUMPLE | `por_corregir = 0` antes y después del `update`. `sesiones` tenía 0 filas. |

## Evidencias

`tsc` antes del arreglo de S5:

```text
app/api/chat/route.ts(69,27): error TS2339: Property 'rol' does not exist on type '{ consentimiento_en: any; }'.
app/api/chat/route.ts(77,29): error TS2339: Property 'rol' does not exist on type '{ consentimiento_en: any; }'.
```

Ronda 3, con dependencias instaladas fuera de OneDrive:

```text
TSC_EXIT=0
BUILD_EXIT=0
```

El detalle del build está en `workflow/ejecucion/logs/f0-ronda3-build.txt`. En esta máquina `npm ci` dentro de OneDrive falla o deja `next` incompleto (`EPERM` o `TAR_ENTRY_ERROR`). La instalación que sí compiló está en `AppData\Local\pluma-ci`, enlazada como `chat-ia/node_modules`. La reproducción limpia es la CI de GitHub (`.github/workflows/ci.yml`): `npm ci`, `npx tsc --noEmit` y `npm run build`.

PDF de la raíz y `material/fuente/material-nivelacion-2026-1.pdf`:

```text
ROOT_SHA256=7B2256BCA445C5C0B475BB23CC6BC81EF1859C1AE8B74893FA81FB19F95C2789
SRC_SHA256=7B2256BCA445C5C0B475BB23CC6BC81EF1859C1AE8B74893FA81FB19F95C2789
MATCH=True
bytes=9757596
```

Sesiones de docentes mal marcadas:

```text
antes: por_corregir = 0
update returning: []
después: por_corregir = 0
```

No hubo volcado: `npx supabase db dump` exige Docker y no está instalado. El archivo vacío se borró.

Cuentas en `pluma-academica` (DEC-11). No hay otro proyecto activo.

```text
login demo@alum.up.edu.pe 200
demo rol=alumno es_demo=true consentimiento=true
login prueba@alum.up.edu.pe 200
prueba_alumno rol=alumno es_demo=false
login prueba@up.edu.pe 200
prueba_docente rol=docente es_demo=false
```

Pregunta con la demo, contra `next start` en el puerto 3210:

```text
GET_LOGIN=200
auth 200
chat 200 chars 222
¡Hola! Qué alegría saludarte. Según nuestro manual, las palabras agudas son aquellas cuya última sílaba es acentuada. ¿Te gustaría poner en práctica esto con un pequeño reto de nivel 1? Basado en el material del curso.
```

El 500 anterior de `/login` ocurrió con `node_modules` a medias. Con el build bueno, `/login` responde 200.

Rol. Políticas de `perfiles`: `perfiles_propio` (`SELECT`) y `perfiles_consentimiento` (`UPDATE`). No hay política de `INSERT` ni de `DELETE`. Docentes cuyo correo no está en `privado.docentes_correo`: 0.

Antes de quitar los grants, el alumno de prueba hizo:

```text
delete 200 []
post 403 {"code":"42501","message":"new row violates row-level security policy for table \"perfiles\""}
```

El `DELETE` no borró la fila: el perfil siguió en `alumno`. Después de `cerrar_rol_cliente` (`453a157`), `authenticated` solo tiene `SELECT` y `UPDATE`, y el mismo alumno obtuvo:

```text
patch 400 {"code":"P0001","message":"rol no se puede cambiar desde la cuenta"}
delete 403 {"code":"42501","message":"permission denied for table perfiles"}
post 403 {"code":"42501","message":"permission denied for table perfiles"}
```

`origin/main` es `d3ccf19`: el PR #2 revirtió el primer merge de `francisco` (`91e0b28`). El merge `b171bbc` incorpora esa historia y conserva el árbol de la fase. `git merge-base --is-ancestor origin/main HEAD` sale 0. El PR #3 quedó `MERGEABLE` / `CLEAN`.

En la ronda 2 se amplió `auditar.sh` para que el auditor pueda escribir en `workflow/ejecucion/` aunque la ruta tenga espacios. No cambia el criterio del dictamen.

## Pendientes humanos de esta fase
- H-07b: lo hace el ejecutor después del merge, con la sesión de Render. Los pasos y la evidencia están en `pendientes-humanos.md`.
- H-01b, H-05b y H-06b siguen abiertos y no bloquean esta fase.
- H-08b está cerrado: solo se usa `pluma-academica`.

## Decisiones propuestas o tomadas
DEC-10 y DEC-11. DEC-11 registra que `proteger_rol` y `cerrar_rol_cliente` ya están aplicadas en `pluma-academica`, con su rollback, porque un alumno pudo recibir 200 al pedir el rol docente.

## Riesgos y deuda conocida
- El commit `04a6c76` perdió tildes en el mensaje. Ya estaba en el remoto.
- Next 15.5.4 avisa de un problema de seguridad al instalar. No se cambia la versión en esta fase.
- Mientras no se haga el merge, el servicio vivo sigue en el commit `59d863a`.

## Observaciones para otras fases
- La tarea 1.2 debe quitar al docente el `select` de `turnos` antes o junto con el rol por dominio. Hoy la RLS se lo permite (A0.2.5). El rol docente de la base actual sale de `privado.docentes_correo`, no del dominio.
- `de_docente` lo escribe la aplicación. Queda para 1.2 (A0.1.7).
- La CI de esta ronda solo compila `chat-ia`. Lint, pruebas, Python y gitleaks siguen en la tarea 1.7.
- Los embeddings grandes siguen en git (tarea 3.3).

## Respuesta a la auditoría 2

| Hallazgo | Qué hice | Commit | Evidencia |
|---|---|---|---|
| A0.2.1 | Reescribí este informe. 0.4 queda `BLOQUEADA_HUMANO`. 0.6 incluye `453a157`. No queda la frase de «Preguntas sueltas». | este informe | El cuerpo de arriba es el único relato. |
| A0.2.2 | `authenticated` tenía `INSERT` y `DELETE` aunque la RLS ya frenaba el alta. Se revocaron y un trigger fija el rol al insertar. Docentes fuera de la lista: 0. | 453a157 | Las salidas 400 y 403 de arriba. |
| A0.2.3 | Detuve los procesos `next`. Reinstalé las dependencias fuera de OneDrive. Agregué `.github/workflows/ci.yml`. | 453a157 | `TSC_EXIT=0` y `BUILD_EXIT=0` en los logs. El check de GitHub es la reproducción limpia. |
| A0.2.4 | H-07b ahora dice quién lo hace, la llamada y la evidencia, y deja el cron para después del merge. | este informe | `pendientes-humanos.md` |
| A0.2.5 | Anotado en la fila 1.2 de `estado-fases.md`. Sin cambio de código. | este informe | |
| A0.2.6 | `rotar_demo.ts` restaura la contraseña anterior si `fetch` lanza. | 453a157 | |
| A0.2.7 | DEC-11 registra las dos migraciones, el `PATCH` 200 y los rollback. | este informe | |
| A0.2.8 | La nota de 0.6 distingue `UPDATE` (400) de `INSERT` y `DELETE` (403). | este informe | |

## Después del merge (H-07b)

El PR #3 se integró en `main` como `ab7ed2b`. El servicio `srv-dc7oa2t9fdbs73bqrob0` quedó en la rama `main`. El deploy `dep-dc7sat49v7es73fdlne0` está `live` con ese commit. `GET /` responde 307 y `GET /login` responde 200.

El cron `pluma-etiquetar` no se creó. La API de Render rechaza el plan gratuito: `invalid plan: free`. La tarea 0.4 sigue `BLOQUEADA_HUMANO` solo por ese cron.

## Cómo verificar (para el auditor)
```text
git merge-base --is-ancestor origin/main HEAD
gh pr view 3 --json mergeable,mergeStateStatus
gh pr checks 3
git ls-files | grep -c '\.pyc$'
```

En `pluma-academica`:

```sql
select policyname, cmd from pg_policies
where schemaname = 'public' and tablename = 'perfiles' order by 1;

select privilege_type from information_schema.role_table_grants
where table_schema = 'public' and table_name = 'perfiles' and grantee = 'authenticated'
order by 1;

select count(*) from public.perfiles p
join auth.users u on u.id = p.user_id
where p.rol = 'docente'
  and lower(u.email) not in (select lower(email) from privado.docentes_correo);
```

Lo esperado: solo políticas `SELECT` y `UPDATE`; grants `SELECT` y `UPDATE`; el conteo 0.

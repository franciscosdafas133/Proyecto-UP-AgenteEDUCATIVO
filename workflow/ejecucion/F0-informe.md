# Fase 0 — Informe del ejecutor (ronda 2)
Rama: fase-0 · Commit del informe: 29fa7e9 · PR: https://github.com/franciscosdafas133/Proyecto-UP-AgenteEDUCATIVO/pull/3

## Resumen
La rama compila y el repositorio deja de versionar cachés y el PDF duplicado. `render.yaml` apunta a `main`. En Supabase solo se usó `pluma-academica` (`bxgwvmskmznemtfguzrk`), como pidió el responsable el 2026-12-02 (DEC-11): los demás proyectos están pausados y no se creó otro. La demo y las dos cuentas de prueba están ahí, con inicio de sesión 200. No se pudo confirmar el dashboard de Render ni hacer una pregunta de chat: el servidor local responde 500 en `/login`.

## Tareas
| Tarea | Hallazgos | Estado | Commit(s) | Evidencia |
|---|---|---|---|---|
| 0.0 | accesos | HECHA | 34f2e9f | Tabla de `pendientes-humanos.md` |
| 0.1 | S5 | HECHA | ae42799 | `tsc` de 2 errores TS2339 a 0; `npm run build` correcto |
| 0.2 | G5 | HECHA | 04a6c76 | `git ls-files` con 0 `.pyc` (antes había 6) |
| 0.3 | G5 | HECHA | 504108d | sha256 idéntico; se borró el PDF de la raíz y se versionó el `.tex` |
| 0.4 | M5, M25 | HECHA | 3d24cdf | `branch: main` en los dos servicios. El dashboard queda en H-07b |
| 0.5 | S5 | HECHA | 4f92b9d | Select antes y después: 0 filas |
| 0.6 | DEC-09 | HECHA | 22d0c2b, f5a01f7 | Tres logins 200 y el `select` de rol y `es_demo` |

## Criterios de cierre
| Criterio (texto literal del plan) | Resultado | Evidencia |
|---|---|---|
| `npx tsc --noEmit` sin errores y `npm run build` pasa. | CUMPLE | Antes: dos TS2339 en `route.ts:69` y `:77`. Después: `tsc` con código 0 y `next build` compiló 11 páginas. |
| `git status` limpio de `.pyc`. | CUMPLE | `git ls-files` cuenta 0 archivos `.pyc`. Se sacaron 6 del índice. |
| `git status` sin archivos sin seguimiento ambiguos. | CUMPLE | El PDF de la raíz se borró. `documentacion/pluma-academica.tex` está versionado y el PDF compilado está ignorado. |
| Render despliega desde `main`. | BLOQUEADO | El manifiesto dice `branch: main`. El servicio en vivo sigue en `francisco`, commit `59d863a`, health `/`. No se cambia todavía: `main` está atrás y el despliegue volvería a una versión vieja (H-07b). |
| La consulta devuelve 0 filas por corregir. | CUMPLE | `por_corregir = 0` antes y después del `update`. La tabla `sesiones` tenía 0 filas. |

La tarea 0.6 no está en la tabla del plan; la pide el prompt de ejecución y DEC-09. Quedó hecha en `pluma-academica` (DEC-11). La pregunta de chat con la demo no se envió: `http://127.0.0.1:3000/login` respondió 500.

## Evidencias

`npx tsc --noEmit` antes del arreglo:

```text
app/api/chat/route.ts(69,27): error TS2339: Property 'rol' does not exist on type '{ consentimiento_en: any; }'.
app/api/chat/route.ts(77,29): error TS2339: Property 'rol' does not exist on type '{ consentimiento_en: any; }'.
```

Después, `tsc` salió con código 0. `npm run build` (Next.js 15.5.4) compiló y generó 11 páginas.

PDF de la raíz y `workflow/arquitectura/material/fuente/material-nivelacion-2026-1.pdf`:

```text
ROOT_SHA256=7B2256BCA445C5C0B475BB23CC6BC81EF1859C1AE8B74893FA81FB19F95C2789
SRC_SHA256=7B2256BCA445C5C0B475BB23CC6BC81EF1859C1AE8B74893FA81FB19F95C2789
MATCH=True
bytes=9757596
```

Sesiones de docentes mal marcadas, en `pluma-academica`:

```text
antes: por_corregir = 0
update returning: []
después: por_corregir = 0
```

`npx supabase db dump` no pudo respaldar: `docker: command not found`. No había filas que copiar.

Cuentas, por la Admin API y luego por SQL:

```text
login demo@alum.up.edu.pe 200
demo rol=alumno es_demo=true consentimiento=true
login prueba@alum.up.edu.pe 200
prueba_alumno rol=alumno es_demo=false consentimiento=false
login prueba@up.edu.pe 200
prueba_docente rol=docente es_demo=false consentimiento=false
```

La migración `es_demo` se aplicó, se revirtió (0 columnas) y se volvió a aplicar (2 columnas) en `pluma-academica`. Un `update` de `es_demo` con rol `authenticated` falla con `es_demo no se puede cambiar desde la cuenta`. La marca de la demo sigue en `true`.

`npm ci` falló en esta máquina con `EPERM` al borrar `lightningcss.win32-x64-msvc.node`, porque `next dev` tiene el archivo abierto. `npm install` restauró los paquetes y `node_modules\.bin\tsc --noEmit` volvió a salir con código 0. No hay script `lint` ni `test`: llegan en la tarea 1.7.

Cambios previos de `chat-ia/` que entraron en 0.4, además de `route.ts` (ese archivo va en 0.1): el login lee `rol` y manda al docente a `/docente`; la portada redirige al docente y pasa `usuarioId` al chat; el historial del navegador queda separado por cuenta; la vista docente excluye `de_docente` y, desde 0.6, también `de_demo`.

## Pendientes humanos de esta fase
- H-07b: el servicio vivo sigue en `francisco`. Se pasa a `main` después del merge. No hay cron publicado.
- H-01b: la cuenta de GitHub no es administradora (`permissions.admin = false`). Hace falta para proteger `main` en la tarea 1.7.
- H-05b: `gcloud auth login`, porque el listado de presupuestos pide reautenticación. El token de ADC sí se obtuvo y no se imprimió.
- H-06b: no hay Docker. Por eso no hubo volcado ni `docker build`.
- H-08b: cerrado. No se crea otro proyecto de Supabase (DEC-11).

## Decisiones propuestas o tomadas
DEC-10 y DEC-11. No hay proyecto de staging. El responsable pidió usar `pluma-academica` para lo que haya que hacer en Supabase. Las cuentas de prueba se crearon ahí.

## Riesgos y deuda conocida
- El mensaje del commit 04a6c76 perdió tildes (`cach?s`, `?ndice`) por la codificación del mensaje. No se reescribió porque ya estaba en el remoto.
- `npm ci` no es reproducible en esta máquina mientras `next dev` mantiene abierto el binario nativo.
- Next 15.5.4 avisa de un aviso de seguridad al instalar. No se cambió la versión: es de otra fase.
- La vista docente todavía muestra «Preguntas sueltas». Ocultarla es la tarea 1.4.

## Observaciones para otras fases
- El rol docente de la base actual no sale del dominio. Lo asigna `privado.solo_correo_up` si el correo está en `privado.docentes_correo`. DEC-05 pide asignarlo por dominio. Eso es la tarea 1.2. `prueba@up.edu.pe` está en esa lista para que el trigger actual le dé el rol.
- `de_docente` lo manda el cliente al crear la sesión. `de_demo` no: lo copia el trigger `sesiones_de_demo` desde el perfil.
- Siguen en git los embeddings grandes (tarea 3.3) y las comprobaciones que buscan `grafo-hechos.json` (tarea 1.7).

## Respuesta a la auditoría 1

| Hallazgo | Qué hice | Commit | Evidencia |
|---|---|---|---|
| A0.1.1 | La vista docente ya no pide ni muestra texto. Solo conteos por tema, por error y cuántas preguntas caen fuera del material. | a506ff3 | `grep` de `texto_anonimizado`, `recorte`, `vacios` y `ejemplos` en `docente/page.tsx` no devuelve nada. |
| A0.1.2 | `origin/main` es `d3ccf19`: el PR #2 revirtió el primer merge de `francisco` (`91e0b28`). Integré esa historia en `fase-0` y conservé el árbol de la fase, porque aceptar el revert borraría la aplicación. | b171bbc | `git merge-base --is-ancestor origin/main HEAD` sale 0. `gh pr view 3` quedó `MERGEABLE` / `CLEAN`. |
| A0.1.3 | Con el JWT de `prueba@alum.up.edu.pe` el `PATCH` de `rol` pasó la primera vez (200). Lo revertí a `alumno` y agregué el trigger `proteger_rol`. | dbf9b93 | El segundo `PATCH` responde 400: `rol no se puede cambiar desde la cuenta`. El `select` sigue en `alumno`. |
| A0.1.4 | El 500 de `/login` venía de `node_modules` a medias mientras corría `next dev`, no de un cambio de código. Con `next start` en el puerto 3210, `GET /login` responde 200. La demo preguntó por la palabra aguda y recibió texto. | — | `chat 200`, 222 caracteres. |
| A0.1.5 | `npm ci` dentro de OneDrive dejó `next` incompleto. La instalación limpia se hizo en `AppData\Local\pluma-ci` y se enlazó. | — | `tsc` código 0 y `npm run build` código 0. |
| A0.1.6 | Sangría de `de_demo` en el reintento de `route.ts`. | 265ca5a | |
| A0.1.8 | El volcado de 0 bytes se borró. No hubo filas que respaldar. | — | |
| A0.1.9 | H-08 ya dice que `.env.produccion` existe y no se versiona. | 265ca5a | |
| A0.1.10 | La migración `es_demo` usa `add column if not exists`. | 265ca5a | |
| A0.1.11 | `rotar_demo.ts` guarda la contraseña nueva antes de llamar a Supabase y restaura la anterior si la API falla. | 265ca5a | |
| A0.1.7 | Sin cambio. Queda para la tarea 1.2, como pidió la auditoría. | — | |

## Cómo verificar (para el auditor)
```text
git diff --stat fase-0-inicio..HEAD
git ls-files | grep -c '\.pyc$'
cd chat-ia && node_modules/.bin/tsc --noEmit
cd chat-ia && npm run build
```
En `pluma-academica`, sin listar otros correos:

```sql
select case lower(u.email)
    when 'demo@alum.up.edu.pe' then 'demo'
    when 'prueba@alum.up.edu.pe' then 'prueba_alumno'
    when 'prueba@up.edu.pe' then 'prueba_docente'
  end as cuenta, p.rol, p.es_demo
from auth.users u
join public.perfiles p on p.user_id = u.id
where lower(u.email) in (
  'demo@alum.up.edu.pe', 'prueba@alum.up.edu.pe', 'prueba@up.edu.pe'
)
order by 1;
```

El resultado esperado es demo/alumno/true, prueba_alumno/alumno/false y prueba_docente/docente/false.

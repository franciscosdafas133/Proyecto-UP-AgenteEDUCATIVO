# Cómo revertir

El código y las migraciones quedan en git. El registro por tarea recoge los cambios externos, los respaldos y las reversiones disponibles.

## Marcas (tags)

| Tag | Significa |
|---|---|
| `fase-N-inicio` | El estado justo antes de empezar la fase N |
| `fase-N-aprobada` | `main` justo después del merge de la fase N aprobada |
| `proyecto-concluido` | El estado final aprobado por la auditoría final |

`git tag -l "fase-*"` las lista. `git log --oneline fase-1-inicio..fase-1-aprobada` muestra todo lo que hizo la fase 1.

## Revertir sin perder historia (recomendado)

Estos comandos crean commits nuevos que deshacen los anteriores. No borran nada, así que también se pueden revertir.

```bash
# Una tarea suelta: buscar sus commits por el prefijo del mensaje
git log --oneline --grep "^1.3"
git revert <sha1> <sha2> ...

# Una fase completa ya mergeada (el merge se hizo con --merge, así que existe el commit de merge)
git log --oneline --merges main          # buscar "Merge pull request ... fase-1"
git revert -m 1 <sha-del-merge>

# Todo lo hecho desde una marca, en un solo commit
git revert --no-commit fase-1-inicio..HEAD && git commit -m "Revertir todo desde fase-1-inicio"
```

Después: `git push`. Render vuelve a desplegar `main`.

## Volver atrás de golpe (borra historia: solo si estás seguro)

```bash
git switch main
git reset --hard fase-1-inicio
git push --force-with-lease origin main
```

## Base de datos (Supabase)

- **Despliegue de la app.** Puedes volver a un commit que sea compatible con el esquema, los permisos y las RPC vigentes. Esto permite retirar las pantallas y rutas de quiz práctico y foto manuscrita y conservar los intentos y métricas existentes en Supabase.
- **Scripts disponibles.** Consulta `supabase/rollback/` para confirmar que existe el SQL de la versión exacta. Antes de ejecutarlo, revisa las dependencias de migraciones posteriores y el efecto sobre los datos. Si deshaces varias migraciones compatibles, ejecuta sus scripts en orden inverso.
- **Corrección hacia adelante.** `20261202100000_base.sql`, `20261205100000_quiz_practico.sql`, `20261205110000_foto_manuscrita.sql` y `20261206100000_base_y_guardado.sql` carecen de script de reversión. Si falla el esquema, los permisos o una RPC, prepara una migración posterior que corrija el problema y conserve los datos. El chat anterior al cambio de guardado depende del permiso de escritura retirado a los clientes. Si hay que recuperar ese chat, usa una versión que mantenga la escritura por el servidor.
- **Respaldo.** Confirma que tienes un respaldo recuperable y prueba la corrección en una base descartable antes de tocar producción. `workflow/ejecucion/sql/` conserva los scripts de restauración de cambios puntuales que se registraron.

## Render y GCP

- **Render:** desplegar un commit anterior desde el panel ("Manual Deploy → Deploy a specific commit") o con la API. Los valores de configuración anteriores están anotados en el informe de la fase.
- **GCP:** los cambios de configuración (presupuesto, permisos) están anotados en el informe con su valor anterior.

---

## Registro por tarea

(El ejecutor añade una fila al cerrar cada tarea.)

| Tarea | Commit(s) | Migración → reversión | Datos / respaldo | Externo (Render, GCP) |
|---|---|---|---|---|
| 0.0 | 34f2e9f | — | — | No se creó proyecto ni se cambió Render o GCP. |
| 0.1 | ae42799 | — | — | — |
| 0.2 | 04a6c76 | — | Los `.pyc` siguen en disco; solo salen del índice. `git checkout ae42799 -- workflow/arquitectura/material/__pycache__` los vuelve a versionar. | — |
| 0.3 | 504108d | — | El PDF de la raíz no estaba en git. Era idéntico a `workflow/arquitectura/material/fuente/material-nivelacion-2026-1.pdf` (sha256 `7B2256BCA445C5C0B475BB23CC6BC81EF1859C1AE8B74893FA81FB19F95C2789`, 9757596 bytes). Para restaurarlo, copiar ese archivo a la raíz. | — |
| 0.4 | 3d24cdf | — | — | En `render.yaml`, las dos ramas vuelven a `francisco`. En el dashboard el valor sigue siendo `francisco`; no se modificó el servicio. |
| 0.5 | 4f92b9d | — | `workflow/ejecucion/sql/0.5-restaurar.sql`: 0 IDs. El volcado `npx supabase db dump --remote=bxgwvmskmznemtfguzrk` falló porque no hay Docker (`docker: command not found`). La tabla `sesiones` tenía 0 filas antes y después. | — |
| 0.6 | 22d0c2b, f5a01f7, dbf9b93, 453a157 | `20261202120000_es_demo.sql`, `20261202133000_proteger_rol.sql` y `20261202141000_cerrar_rol_cliente.sql`, cada una con su archivo en `supabase/rollback/` | Cuentas en `pluma-academica`. Restaurar cuentas con `workflow/ejecucion/sql/0.6-restaurar-cuentas.sql`. El `revoke` se deshace con el rollback de `cerrar_rol_cliente`. | — |
| 2.1 | 43e9099 | — | `extraido/eval/linea-base.json` y las cachés de vectores y filtro. Borrar esos archivos deshace la medición, no el índice. | Llamadas de lectura a Vertex para embeber las 30 preguntas y filtrar hechos. No se cambió ningún recurso de GCP. |
| 2.2 | ddbc311 | — | Corridas de los tres filtros en `extraido/eval/corridas/`. | — |
| 2.3 | 86ece54 | — | — | — |
| 2.4 | 86ece54 | — | El chat vuelve a usar el grafo si `PLUMA_CAMINO=grafo`. | — |
| 2.5 | 3e52487 | — | `grafo-umbral-095.json` es el experimento. `grafo-completo.json` no cambió, para que la línea base se reproduzca. | Reembed de entidades con `SEMANTIC_SIMILARITY`. Esos vectores no se versionan. |
| 2.6 | 2677f5a | — | — | — |

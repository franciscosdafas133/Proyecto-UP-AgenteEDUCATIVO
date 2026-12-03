# Supabase: activar el panel de la sala docente

**Proyecto:** `pluma-academica` · **Dónde:** Supabase → SQL Editor · **Tiempo:** unos 10 minutos.
**Qué agrega:** dos funciones de solo lectura para docentes (`turnos_docente` y `pruebas_docente`). No crea tablas, no borra nada y no cambia permisos de los alumnos.

## 1. Aplicar la migración

1. Abre `supabase/migrations/20261203100000_panel_docente.sql`.
2. Copia todo el archivo, pégalo en un **New query** del SQL Editor y pulsa **Run**.
3. Esperado: `Success. No rows returned`.

## 2. Comprobar que las funciones existen y quién puede usarlas

```sql
select p.proname, r.rolname, has_function_privilege(r.oid, p.oid, 'execute') as puede
from pg_proc p
cross join pg_roles r
where p.pronamespace = 'public'::regnamespace
  and p.proname in ('turnos_docente', 'pruebas_docente')
  and r.rolname in ('anon', 'authenticated')
order by 1, 2;
```

Esperado: 4 filas. `anon` → `false`; `authenticated` → `true`.

## 3. Probar como docente y como alumno

El SQL Editor corre como administrador, sin sesión. Para probar con la identidad de una cuenta, cada bloque se ejecuta **completo** (selecciona todo el bloque y pulsa **Run**). Termina en `rollback`, así que no deja cambios.

**Como docente** (`prueba@up.edu.pe`):

```sql
begin;
select set_config('request.jwt.claims',
  json_build_object('sub', (select id from auth.users where email = 'prueba@up.edu.pe'), 'role', 'authenticated')::text,
  true);
set local role authenticated;
select count(*) as turnos from public.turnos_docente(120);
select count(*) as pruebas from public.pruebas_docente();
rollback;
```

Esperado: dos números (pueden ser 0 si no hay prácticas). **No** debe salir `no docente`.

**Como alumno** (`prueba@alum.up.edu.pe` o cualquier cuenta de alumno):

```sql
begin;
select set_config('request.jwt.claims',
  json_build_object('sub', (select id from auth.users where email = 'prueba@alum.up.edu.pe'), 'role', 'authenticated')::text,
  true);
set local role authenticated;
select count(*) from public.turnos_docente(120);
rollback;
```

Esperado: error `no docente`. Si devuelve un número, **detente** y avísame: un alumno estaría leyendo datos de otros.

## 4. Comprobar en la app

1. Entra a la sala docente con `prueba@up.edu.pe`.
2. Esperado: abre la pestaña **Panel** sin el aviso «No se pudieron leer las métricas».
3. Si no hay alumnos reales todavía, marca **Incluir cuentas demo en las métricas** para ver datos.

> En local esto funciona en cuanto apliques la migración. En producción (Render), el panel aparece después del deploy de la rama con estos cambios.

## 5. Después del deploy: comprobar que las prácticas guardan los errores

Haz una práctica corta con la cuenta demo (p. ej. «hazme un quiz de 2 preguntas sobre tildes») y respóndela. Luego:

```sql
select p.actualizado,
       p.estado->>'tema' as tema,
       jsonb_path_query_array(p.estado, '$.preguntas[*].elegida') as elegidas,
       jsonb_array_length(coalesce(p.estado->'anteriores', '[]'::jsonb)) as anteriores
from public.pruebas p
order by p.actualizado desc
limit 3;
```

Esperado: en la práctica más reciente, `elegidas` muestra las letras que contestaste (p. ej. `["A", "C"]`). Si sale `[]`, el servidor de Python todavía no tiene la versión nueva de `quiz.py`.

## Si algo sale mal

Ejecuta `supabase/rollback/20261203100000_panel_docente.sql` en el SQL Editor. Solo borra las dos funciones nuevas. La sala docente vuelve a mostrar el aviso, y la pestaña **Conversaciones** sigue funcionando.

## Qué me pasas cuando termines

- Resultado de los pasos 2 y 3: copia las salidas o dime «todo como lo esperado».
- Si hiciste el paso 5, las filas que devolvió.

## Resultado (2026-12-03, Cursor)

| Paso | Resultado |
|---|---|
| 1. Migración | ✅ Aplicada en `pluma-academica` (`bxgwvmskmznemtfguzrk`) como `panel_docente` |
| 2. Privilegios | ✅ 4 filas: `anon` → false; `authenticated` → true en ambas funciones |
| 3. Docente | ✅ `turnos_docente(120)` → 42; `pruebas_docente()` → 3; sin error `no docente` |
| 3. Alumno | ✅ `ERROR: no docente` (P0001) |
| 4. App | ⏳ Código del Panel en `correcciones` (no en `main`). `localhost:3000` corre `next start` con build viejo (solo Conversaciones). Tras `npm run build` + deploy de la rama, abrir `/docente` con demo activada |
| 5. `elegida` | ⏳ Las 3 prácticas recientes tienen `elegidas: []` y `anteriores: 0` (falta el `quiz.py` nuevo en el runtime que guarda) |

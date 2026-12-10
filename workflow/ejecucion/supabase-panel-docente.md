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

## 6. Antes del merge: revisar el Panel con datos reales

El Panel todavía no está en producción, pero tu `.env.local` apunta a la misma base de Supabase. Se puede ver con los datos reales levantando la rama en local. No hace falta deploy ni tocar la base: todo es lectura.

### 6.1 Levantar la rama en local

1. Detén el `next start` que ya corre en `localhost:3000` (Ctrl+C en su terminal): tiene el build viejo.
2. En PowerShell, desde la raíz del repo:

   ```powershell
   git switch panel-docente
   cd chat-ia
   $env:NODE_PATH = "$PWD\node_modules"
   npm run build
   npm start
   ```

3. Abre http://localhost:3000/docente y entra con `prueba@up.edu.pe`.

### 6.2 Números de referencia (SQL Editor)

Ejecútalas como administrador, sin el bloque de identidad del paso 3. Cada una separa las cuentas demo (`de_demo = true`) de las reales.

**Alumnos y preguntas (últimos 120 días)**

```sql
select s.de_demo,
       count(distinct s.user_id) as alumnos,
       count(*) as mensajes_de_alumno
from public.turnos t
join public.sesiones s on s.id = t.sesion_id
where t.rol = 'user'
  and s.de_docente = false
  and t.creado >= now() - interval '120 days'
group by s.de_demo;
```

**Prácticas respondidas y aciertos (incluye las anteriores)**

```sql
with p as (
  select s.de_demo, p.estado
  from public.pruebas p
  join public.sesiones s on s.id = p.sesion_id
  where s.de_docente = false
), todas as (
  select de_demo, estado from p
  union all
  select p.de_demo, a from p, jsonb_array_elements(coalesce(p.estado->'anteriores', '[]'::jsonb)) a
)
select de_demo,
       count(*) as practicas,
       sum(least((estado->>'indice')::int, jsonb_array_length(estado->'preguntas'))) as respondidas,
       sum((estado->>'aciertos')::int) as aciertos
from todas
where jsonb_typeof(estado->'preguntas') = 'array'
  and coalesce((estado->>'indice')::int, 0) > 0
group by de_demo;
```

**Respuestas sin respaldo en el manual**

```sql
select s.de_demo, count(*) as sin_soporte
from public.turnos t
join public.sesiones s on s.id = t.sesion_id
where t.rol = 'assistant'
  and s.de_docente = false
  and t.texto_anonimizado ilike '%no tengo soporte%'
  and t.creado >= now() - interval '120 days'
group by s.de_demo;
```

### 6.3 Qué revisar en el Panel

Míralo dos veces: sin «Incluir cuentas demo» (compáralo con las filas `de_demo = false`) y con la casilla marcada (compáralo con la suma de ambas filas).

| Qué mirar | Esperado |
|---|---|
| Aviso «No se pudieron leer las métricas» | No aparece |
| Tile **Alumnos** | Igual o mayor que `alumnos`: también cuenta a quien solo hizo prácticas |
| Tile **Preguntas** | Igual o **menor** que `mensajes_de_alumno`: el panel no cuenta respuestas del quiz («B», «la segunda») ni saludos («hola», «gracias») |
| Tile **Acierto en prácticas** | `aciertos` de `respondidas`, igual que la consulta |
| Tile **Sin respaldo en el manual** | Igual o algo menor que `sin_soporte` |
| **Temas** | Los temas son los que sabes que se preguntaron. «Sin tema del manual» no debería dominar la lista |
| **Errores frecuentes** | Puede decir que las prácticas anteriores solo guardaron el puntaje: es lo esperado hasta el deploy |
| **Preguntas frecuentes** | Los grupos juntan preguntas que de verdad se parecen |
| **Vacíos del material** | Son preguntas que el manual no cubre |
| **Cuándo usan EDÜKA** | Las semanas y franjas cuadran con cuándo se usó |
| **Alumnos** | Al pulsar un correo se abre la conversación de ese alumno |
| Enlace **Conversaciones** de un tema | Abre la lista filtrada por ese tema, y «Quitar el filtro de tema» la restaura |
| Aspecto | Nada se sale de su caja ni se superpone |

Al terminar, vuelve a tu rama de trabajo con `git switch <tu-rama>`.

## Si algo sale mal

Ejecuta `supabase/rollback/20261203100000_panel_docente.sql` en el SQL Editor. Solo borra las dos funciones nuevas. La sala docente vuelve a mostrar el aviso, y la pestaña **Conversaciones** sigue funcionando.

## Qué me pasas cuando termines

- Resultado de los pasos 2 y 3: copia las salidas o dime «todo como lo esperado».
- Si hiciste el paso 5, las filas que devolvió.
- Paso 6: las salidas de las tres consultas, los cuatro tiles (con y sin demo) y qué filas de la tabla 6.3 no salieron como lo esperado. No pegues textos ni correos de alumnos: describe el problema, por ejemplo «la pregunta sobre X cayó en el tema Y».

## Resultado (2026-12-03, Cursor)

| Paso | Resultado |
|---|---|
| 1. Migración | ✅ Aplicada en `pluma-academica` (`bxgwvmskmznemtfguzrk`) como `panel_docente` |
| 2. Privilegios | ✅ 4 filas: `anon` → false; `authenticated` → true en ambas funciones |
| 3. Docente | ✅ `turnos_docente(120)` → 42; `pruebas_docente()` → 3; sin error `no docente` |
| 3. Alumno | ✅ `ERROR: no docente` (P0001) |
| 4. App | ✅ Panel visto en local (`panel-docente`, `npm run build` + `npm start`) con `prueba@up.edu.pe`. Sin aviso de métricas |
| 5. `elegida` | ⏳ Las 3 prácticas recientes tienen `elegidas: []` y `anteriores: 0` (falta el `quiz.py` nuevo en el runtime que guarda) |
| 6. Revisión con datos reales | ✅ Hecha abajo (sin deploy, solo lectura) |

### Paso 6.2 — Consultas de referencia

| Consulta | `de_demo = false` | `de_demo = true` |
|---|---|---|
| Alumnos / mensajes_de_alumno | 1 / 3 | 1 / 18 |
| Prácticas (índice > 0) | (vacío) | (vacío) |
| Sin respaldo | (vacío) | 1 |

### Paso 6.3 — Tiles del Panel vs SQL

| Vista | Alumnos | Preguntas | Acierto | Sin respaldo |
|---|---|---|---|---|
| Sin demo | 1 (= SQL) | 3 (= mensajes) | — · 0 de 0 | 0 |
| Con demo | 2 (= 1+1) | 21 (= 3+18) | — · 0 de 0 | 1 (= SQL) |

### Checklist 6.3

| Qué mirar | Resultado |
|---|---|
| Aviso de métricas | ✅ No aparece |
| Tile Alumnos | ✅ Cuadra con SQL |
| Tile Preguntas | ✅ Igual a `mensajes_de_alumno` (aquí no hubo saludos/quiz que filtrar) |
| Tile Acierto | ✅ Sin prácticas respondidas → — |
| Tile Sin respaldo | ✅ 0 sin demo / 1 con demo |
| Temas | ⚠️ No domina «Sin tema», pero «dame la apikey» y «Cuantas consultas…» cayeron en *Oración…* (tema de páginas de otra respuesta de la sesión) |
| Errores frecuentes | ✅ «Ningún alumno ha hecho prácticas todavía» (esperado) |
| Preguntas frecuentes | ✅ Agrupa bien «oración simple» (7×, 2 alumnos). Off-topic aparecen como ítems sueltos |
| Vacíos | ✅ Solo la pregunta fuera de dominio («drogas…») |
| Cuándo usan EDÜKA | ✅ Semana 30 nov. = 21; madrugada 100 % (hora Lima de las pruebas) |
| Alumnos → conversación | ✅ Abre el hilo (`?vista=conversaciones&sesion=…`) |
| Filtro por tema | ✅ `tema=acentuacion` → 5 conversaciones + «Quitar el filtro» restaura la lista |
| Aspecto | ⚠️ Plural «1 conversaciones» en el tile Preguntas (corregido en código). Encoding viejo `?Qu?` en un preview guardado |

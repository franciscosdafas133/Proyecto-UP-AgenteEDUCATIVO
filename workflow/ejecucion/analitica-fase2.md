# Analítica fase 2: lo que hay que hacer fuera del código

**Rama:** `analitica-fase2` · **Migración:** `20261203130000_analitica_fase2.sql`
**Qué trae:**
- política del tutor por respuesta y 👍/👎 del alumno;
- errores en las conversaciones etiquetados por IA, que el docente confirma o descarta;
- preguntas frecuentes agrupadas por significado;
- la página **Tu repaso** para el alumno (`/repaso`).

El orden importa: primero Supabase, luego GitHub y al final el deploy. Si el deploy sale antes que la migración, nada se rompe (el chat guarda el turno sin la política), pero las funciones nuevas no hacen nada hasta aplicarla.

## 1. Supabase: aplicar la migración

1. SQL Editor → **New query** → pega todo `supabase/migrations/20261203130000_analitica_fase2.sql` → **Run**.
2. Esperado: `Success. No rows returned`.
3. Comprueba los permisos:

```sql
select p.proname, r.rolname, has_function_privilege(r.oid, p.oid, 'execute') as puede
from pg_proc p
cross join pg_roles r
where p.pronamespace = 'public'::regnamespace
  and p.proname in ('valorar_respuesta', 'validar_etiqueta', 'turnos_docente', 'mis_pruebas', 'mis_errores')
  and r.rolname in ('anon', 'authenticated')
order by 1, 2;
```

Esperado: 10 filas. `anon` → `false`; `authenticated` → `true`.

4. Un alumno no debe poder validar etiquetas. El bloque termina en `rollback`, así que no deja cambios:

```sql
begin;
select set_config('request.jwt.claims',
  json_build_object('sub', (select id from auth.users where email = 'prueba@alum.up.edu.pe'), 'role', 'authenticated')::text,
  true);
set local role authenticated;
select public.validar_etiqueta('00000000-0000-4000-8000-000000000000', true);
rollback;
```

Esperado: `ERROR: no docente`.

**Si algo sale mal:** `supabase/rollback/20261203130000_analitica_fase2.sql` quita las funciones nuevas y restaura `turnos_docente`. Las columnas nuevas se quedan, para no perder datos.

## 2. GitHub: secretos para el etiquetado

El etiquetado corre cada 3 horas en GitHub Actions (`.github/workflows/etiquetar.yml`), porque el plan gratuito de Render no crea el cron.

1. GitHub → repositorio → **Settings → Secrets and variables → Actions → New repository secret**.
2. Crea dos secretos, con los mismos valores que tiene Render en *Environment*:
   - `SUPABASE_SECRET_KEY`
   - `GCP_SA_JSON` (el JSON completo de la cuenta de servicio)
3. Después del merge: **Actions → Etiquetar turnos → Run workflow**, para la primera corrida.
4. Esperado, en el log del paso *Etiquetar*: `etiquetar: N etiquetados, M con error, 0 fallidos…`. Si dice «Faltan los secretos…», revisa el punto 2.

> Esto manda a Vertex el texto anonimizado de los alumnos, igual que el chat. El aviso de consentimiento ya dice que el texto va a Vertex y que el docente lo lee en su panel; decide si quieres que mencione también el etiquetado. Cambiar el aviso obliga a todos a aceptarlo de nuevo.

## 3. Después del deploy: comprobar

**Chat (cuenta demo):**
1. Haz una pregunta y marca 👍 en la respuesta.
2. Escribe un ejercicio con un error, por ejemplo: `Revisa: Los libros de Vargas Llosa, son muy buenos.`
3. Consulta:

```sql
select t.rol, t.politica, t.valoracion, left(t.texto_anonimizado, 50) as texto
from public.turnos t
join public.sesiones s on s.id = t.sesion_id
where s.de_demo = true
order by t.creado desc
limit 6;
```

Esperado: las respuestas de EDÜKA (`assistant`) tienen `politica` (`explicar`, `pista`…), y la pregunta que valoraste (`user`) tiene `valoracion = 1`.

**Etiquetado (tras correr el workflow):**

```sql
select e.tipo_error, e.detalle, e.resuelto, jsonb_array_length(e.vector) as dim, left(t.texto_anonimizado, 50) as texto
from public.etiquetas e
join public.turnos t on t.id = e.turno_id
order by t.creado desc
limit 5;
```

Esperado: `dim = 256` en las preguntas. El ejercicio de la coma, con `tipo_error = Puntuación`.

**Panel docente** (`prueba@up.edu.pe`, con «Incluir cuentas demo»):
- **Errores en las conversaciones**: aparece el caso de la coma en «Por revisar». Pulsa **Es un error** y comprueba que pasa a «Confirmado por ti».
- **Cómo piden ayuda** y **Valoración de las respuestas**: muestran datos.
- **Preguntas frecuentes**: agrupa por significado. El umbral (0,86) es una primera estimación; si junta preguntas distintas o separa iguales, avísame.

**Tu repaso** (cuenta demo, botón **Mi repaso** en la cabecera del chat):
- Muestra tus prácticas por tema y las preguntas que fallaste.
- **Practicar** abre el chat con el pedido del quiz.
- **Errores que revisó tu docente** muestra el caso que confirmaste.

## 4. Qué me pasas

- Resultado de los puntos 1.3 y 1.4.
- Si el workflow de etiquetado corrió bien (la línea final del log).
- Lo que no cuadró en el punto 3.

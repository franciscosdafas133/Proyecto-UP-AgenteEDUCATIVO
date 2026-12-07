-- Métricas del panel docente: ventanas, omisiones del quiz y fallos de lectura.
-- Aditiva: no borra filas. El orquestador la aplica; este cambio no toca producción.
-- Reemplaza funciones de lectura. Los permisos se vuelven a conceder al final.
-- Va después de las secciones: cada métrica tiene su variante por sección (p_seccion) y la
-- firma sin sección, que lee todas las secciones propias del docente.

create or replace function public.turnos_docente(p_seccion uuid, p_dias integer default 120)
returns table (
  turno_id uuid,
  sesion_id uuid,
  alumno text,
  de_demo boolean,
  rol text,
  texto text,
  paginas jsonb,
  creado timestamptz,
  politica text,
  valoracion smallint,
  tipo_error text,
  detalle text,
  resuelto boolean,
  fuera_material boolean,
  vector jsonb,
  validado boolean
)
language plpgsql
stable security definer
set search_path to ''
as $cuerpo$
begin
  if not privado.es_docente() then
    raise exception 'no docente';
  end if;
  return query
  select t.id,
         s.id,
         coalesce(u.email, 'alumno')::text,
         s.de_demo,
         t.rol::text,
         t.texto_anonimizado,
         t.paginas_recuperadas,
         t.creado,
         t.politica,
         t.valoracion,
         e.tipo_error,
         e.detalle,
         e.resuelto,
         e.fuera_material,
         e.vector,
         e.validado
  from public.turnos t
  join public.sesiones s on s.id = t.sesion_id
  left join auth.users u on u.id = s.user_id
  left join public.etiquetas e on e.turno_id = t.id
  where s.de_docente = false
    and privado.docente_ve_alumno(s.user_id, s.curso_id, p_seccion)
    and t.creado >= now() - make_interval(days => greatest(1, least(coalesce(p_dias, 120), 400)))
  order by s.id, t.creado, t.id;
end;
$cuerpo$;

create or replace function public.practicas_docente(p_seccion uuid, p_dias integer default 120)
returns table (
  practica_id uuid,
  alumno text,
  de_demo boolean,
  tema text,
  terminado boolean,
  creado timestamptz,
  fase text,
  caso integer,
  accion text,
  rama text,
  nivel integer,
  resultado text,
  revelo boolean,
  clasificador text,
  texto text,
  ms integer
)
language plpgsql
stable security definer
set search_path to ''
as $cuerpo$
begin
  if not privado.es_docente() then
    raise exception 'no docente';
  end if;
  return query
  select p.id,
         coalesce(u.email, 'alumno')::text,
         p.de_demo,
         p.tema,
         p.terminado,
         e.creado,
         e.fase,
         e.caso,
         e.accion,
         e.rama,
         e.nivel,
         e.resultado,
         e.revelo,
         e.clasificador,
         e.texto_anonimizado,
         e.ms
  from public.practica_eventos e
  join public.practicas p on p.id = e.practica_id
  left join auth.users u on u.id = p.user_id
  where p.de_docente = false
    and privado.docente_ve_alumno(p.user_id, p.curso_id, p_seccion)
    and e.creado >= now() - make_interval(days => greatest(1, least(coalesce(p_dias, 120), 400)))
  order by p.id, e.creado, e.id;
end;
$cuerpo$;

drop function if exists public.pruebas_docente();
drop function if exists public.pruebas_docente(uuid);

create function public.pruebas_docente(p_seccion uuid, p_dias integer default 120)
returns table (
  sesion_id uuid,
  alumno text,
  de_demo boolean,
  estado jsonb,
  actualizado timestamptz
)
language plpgsql
stable security definer
set search_path to ''
as $cuerpo$
begin
  if not privado.es_docente() then
    raise exception 'no docente';
  end if;
  return query
  select s.id,
         coalesce(u.email, 'alumno')::text,
         s.de_demo,
         p.estado,
         p.actualizado
  from public.pruebas p
  join public.sesiones s on s.id = p.sesion_id
  left join auth.users u on u.id = s.user_id
  where s.de_docente = false
    and privado.docente_ve_alumno(s.user_id, s.curso_id, p_seccion)
    and (
      p.actualizado >= now() - make_interval(days => greatest(1, least(coalesce(p_dias, 120), 400)))
      -- Intento de anteriores sin fecha ni actualizado propios, y con respuestas.
      -- Una práctica de enero que sí trae fecha no entra por aquí: el cliente la deja fuera del resumen.
      or exists (
        select 1
        from jsonb_array_elements(
          case
            when jsonb_typeof(p.estado->'anteriores') = 'array' then p.estado->'anteriores'
            else '[]'::jsonb
          end
        ) as intento
        where jsonb_typeof(intento) = 'object'
          and coalesce(nullif(btrim(case when jsonb_typeof(intento->'fecha') = 'string' then intento->>'fecha' else '' end), ''), '') = ''
          and coalesce(nullif(btrim(case when jsonb_typeof(intento->'actualizado') = 'string' then intento->>'actualizado' else '' end), ''), '') = ''
          and (
            exists (
              select 1
              from jsonb_array_elements(
                case
                  when jsonb_typeof(intento->'preguntas') = 'array' then intento->'preguntas'
                  else '[]'::jsonb
                end
              ) as pregunta
              where jsonb_typeof(pregunta) = 'object'
                and jsonb_typeof(pregunta->'elegida') = 'string'
            )
            or (
              case
                when jsonb_typeof(intento->'indice') = 'number' then (intento->>'indice')::numeric > 0
                else false
              end
              and exists (
                select 1
                from jsonb_array_elements(
                  case
                    when jsonb_typeof(intento->'preguntas') = 'array' then intento->'preguntas'
                    else '[]'::jsonb
                  end
                ) as pregunta
                where jsonb_typeof(pregunta) = 'object'
              )
            )
          )
      )
    )
  order by p.actualizado desc, p.sesion_id;
end;
$cuerpo$;

create function public.pruebas_docente(p_dias integer default 120)
returns table (
  sesion_id uuid,
  alumno text,
  de_demo boolean,
  estado jsonb,
  actualizado timestamptz
)
language sql stable security invoker set search_path to ''
as $$
  select * from public.pruebas_docente(null::uuid, p_dias);
$$;

drop function if exists public.quiz_practico_docente(integer);
drop function if exists public.quiz_practico_docente(uuid, integer);

create function public.quiz_practico_docente(p_seccion uuid, p_dias integer default 120, p_incluir_demo boolean default false)
returns table (
  tema text,
  formato text,
  tipo_error text,
  presentados bigint,
  respondidos bigint,
  omitidos bigint,
  con_descuento bigint,
  puntos numeric,
  maximo numeric
)
language plpgsql
stable security definer
set search_path to ''
as $cuerpo$
begin
  if not privado.es_docente() then
    raise exception 'Solo docentes' using errcode = '42501';
  end if;
  return query
  select r->>'tema',
         r->>'formato',
         r->>'tipoError',
         count(*),
         count(*) filter (where not o.omitido),
         count(*) filter (where o.omitido),
         count(*) filter (
           where not o.omitido
             and (r->>'puntos')::numeric < (r->>'maximo')::numeric
         ),
         sum((r->>'puntos')::numeric),
         sum((r->>'maximo')::numeric)
  from public.quiz_intentos q
  cross join lateral jsonb_array_elements(coalesce(q.estado->'resultados', '[]'::jsonb)) r
  cross join lateral (
    select case
      -- Clave ausente: jsonb_typeof devuelve null. No es la frase de redacción.
      when jsonb_typeof(q.estado->'respuestas'->(r->>'id')) is null then true
      when jsonb_typeof(q.estado->'respuestas'->(r->>'id')) = 'object' then
        coalesce((
          select bool_and(btrim(coalesce(campo.valor, '')) = '')
          from jsonb_each_text(q.estado->'respuestas'->(r->>'id')) as campo(clave, valor)
        ), true)
      else coalesce(r->>'explicacion', '') = 'La respuesta está en blanco.'
    end as omitido
  ) o
  where q.terminado
    and (p_incluir_demo or not q.de_prueba)
    and privado.docente_ve_alumno(q.user_id, q.curso_id, p_seccion)
    and q.actualizado >= now() - make_interval(days => greatest(1, least(coalesce(p_dias, 120), 400)))
  group by 1, 2, 3;
end;
$cuerpo$;

create function public.quiz_practico_docente(p_dias integer default 120, p_incluir_demo boolean default false)
returns table (
  tema text,
  formato text,
  tipo_error text,
  presentados bigint,
  respondidos bigint,
  omitidos bigint,
  con_descuento bigint,
  puntos numeric,
  maximo numeric
)
language sql stable security invoker set search_path to ''
as $$
  select * from public.quiz_practico_docente(null::uuid, p_dias, p_incluir_demo);
$$;

drop function if exists public.fotos_docente();
drop function if exists public.fotos_docente(uuid);

create function public.fotos_docente(p_seccion uuid, p_dias integer default 7, p_incluir_demo boolean default false)
returns table (estado text, total bigint)
language plpgsql
stable security definer
set search_path to ''
as $cuerpo$
begin
  if not privado.es_docente() then
    raise exception 'Solo docentes' using errcode = '42501';
  end if;
  return query
  select f.estado, count(*)
  from public.foto_metricas f
  where f.creado >= now() - make_interval(days => greatest(1, least(coalesce(p_dias, 7), 365)))
    and (p_incluir_demo or not f.de_prueba)
    and privado.docente_ve_alumno(f.user_id, f.curso_id, p_seccion)
  group by 1;
end;
$cuerpo$;

create function public.fotos_docente(p_dias integer default 7, p_incluir_demo boolean default false)
returns table (estado text, total bigint)
language sql stable security invoker set search_path to ''
as $$
  select * from public.fotos_docente(null::uuid, p_dias, p_incluir_demo);
$$;

drop function if exists public.foto_errores_docente(integer);
drop function if exists public.foto_errores_docente(uuid, integer);

create function public.foto_errores_docente(p_seccion uuid, p_dias integer default 7, p_incluir_demo boolean default false)
returns table (tema text, tipo text, total bigint)
language plpgsql
stable security definer
set search_path to ''
as $cuerpo$
begin
  if not privado.es_docente() then
    raise exception 'Solo docentes' using errcode = '42501';
  end if;
  return query
  select e->>'tema', e->>'tipo', count(*)
  from public.foto_metricas f
  cross join lateral jsonb_array_elements(f.errores) e
  where f.creado >= now() - make_interval(days => greatest(1, least(coalesce(p_dias, 7), 365)))
    and (p_incluir_demo or not f.de_prueba)
    and privado.docente_ve_alumno(f.user_id, f.curso_id, p_seccion)
  group by 1, 2;
end;
$cuerpo$;

create function public.foto_errores_docente(p_dias integer default 7, p_incluir_demo boolean default false)
returns table (tema text, tipo text, total bigint)
language sql stable security invoker set search_path to ''
as $$
  select * from public.foto_errores_docente(null::uuid, p_dias, p_incluir_demo);
$$;

create function public.activos_quiz_docente(p_seccion uuid, p_dias integer default 7, p_incluir_demo boolean default false)
returns table (alumno text)
language plpgsql
stable security definer
set search_path to ''
as $cuerpo$
begin
  if not privado.es_docente() then
    raise exception 'no docente';
  end if;
  return query
  select distinct coalesce(u.email, 'alumno')::text
  from public.quiz_intentos q
  left join auth.users u on u.id = q.user_id
  where q.actualizado >= now() - make_interval(days => greatest(1, least(coalesce(p_dias, 7), 30)))
    and (p_incluir_demo or not q.de_prueba)
    and privado.docente_ve_alumno(q.user_id, q.curso_id, p_seccion);
end;
$cuerpo$;

create function public.activos_quiz_docente(p_dias integer default 7, p_incluir_demo boolean default false)
returns table (alumno text)
language sql stable security invoker set search_path to ''
as $$
  select * from public.activos_quiz_docente(null::uuid, p_dias, p_incluir_demo);
$$;

do $do$
declare
  nombre text;
begin
  select c.conname into nombre
  from pg_constraint c
  join pg_class t on t.oid = c.conrelid
  join pg_namespace n on n.oid = t.relnamespace
  where n.nspname = 'public'
    and t.relname = 'foto_metricas'
    and c.contype = 'c'
    and pg_get_constraintdef(c.oid) ilike '%estado%';
  if nombre is not null then
    execute format('alter table public.foto_metricas drop constraint %I', nombre);
  end if;
end
$do$;

alter table public.foto_metricas
  add constraint foto_metricas_estado_check
  check (estado in ('pendiente', 'primera', 'corregida', 'ilegible', 'fallo_lectura'));

revoke all on function public.turnos_docente(uuid, integer) from public, anon;
revoke all on function public.practicas_docente(uuid, integer) from public, anon;
revoke all on function public.pruebas_docente(uuid, integer) from public, anon;
revoke all on function public.pruebas_docente(integer) from public, anon;
revoke all on function public.quiz_practico_docente(uuid, integer, boolean) from public, anon;
revoke all on function public.quiz_practico_docente(integer, boolean) from public, anon;
revoke all on function public.fotos_docente(uuid, integer, boolean) from public, anon;
revoke all on function public.fotos_docente(integer, boolean) from public, anon;
revoke all on function public.foto_errores_docente(uuid, integer, boolean) from public, anon;
revoke all on function public.foto_errores_docente(integer, boolean) from public, anon;
revoke all on function public.activos_quiz_docente(uuid, integer, boolean) from public, anon;
revoke all on function public.activos_quiz_docente(integer, boolean) from public, anon;
grant execute on function public.turnos_docente(uuid, integer) to authenticated;
grant execute on function public.practicas_docente(uuid, integer) to authenticated;
grant execute on function public.pruebas_docente(uuid, integer) to authenticated;
grant execute on function public.pruebas_docente(integer) to authenticated;
grant execute on function public.quiz_practico_docente(uuid, integer, boolean) to authenticated;
grant execute on function public.quiz_practico_docente(integer, boolean) to authenticated;
grant execute on function public.fotos_docente(uuid, integer, boolean) to authenticated;
grant execute on function public.fotos_docente(integer, boolean) to authenticated;
grant execute on function public.foto_errores_docente(uuid, integer, boolean) to authenticated;
grant execute on function public.foto_errores_docente(integer, boolean) to authenticated;
grant execute on function public.activos_quiz_docente(uuid, integer, boolean) to authenticated;
grant execute on function public.activos_quiz_docente(integer, boolean) to authenticated;

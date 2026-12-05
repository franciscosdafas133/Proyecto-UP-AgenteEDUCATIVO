create table public.quiz_intentos (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  curso_id uuid not null references public.cursos(id),
  titulo text not null,
  estado jsonb not null,
  version integer not null default 1,
  terminado boolean not null default false,
  de_prueba boolean not null default false,
  creado timestamptz not null default now(),
  actualizado timestamptz not null default now()
);
create index quiz_intentos_usuario on public.quiz_intentos (user_id, actualizado desc);
create index quiz_intentos_metricas on public.quiz_intentos (actualizado desc)
  where terminado and not de_prueba;
alter table public.quiz_intentos enable row level security;
revoke all on public.quiz_intentos from anon, authenticated;
grant select, insert, update on public.quiz_intentos to service_role;

create function public.quiz_practico_docente(p_dias integer default 7)
returns table (tema text, formato text, tipo_error text, respuestas bigint,
  con_error bigint, puntos numeric, maximo numeric)
language plpgsql stable security definer set search_path to ''
as $$
begin
  if not privado.es_docente() then
    raise exception 'Solo docentes' using errcode = '42501';
  end if;
  return query
    select r->>'tema', r->>'formato', r->>'tipoError', count(*),
      count(*) filter (where (r->>'puntos')::numeric < (r->>'maximo')::numeric),
      sum((r->>'puntos')::numeric), sum((r->>'maximo')::numeric)
    from public.quiz_intentos q
    cross join lateral jsonb_array_elements(q.estado->'resultados') r
    where q.terminado and not q.de_prueba
      and q.actualizado >= now() - make_interval(days => greatest(1, least(p_dias, 365)))
    group by 1, 2, 3;
end;
$$;
revoke all on function public.quiz_practico_docente(integer) from public, anon;
grant execute on function public.quiz_practico_docente(integer) to authenticated;

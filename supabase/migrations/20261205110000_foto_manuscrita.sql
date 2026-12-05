create table public.foto_metricas (
  id uuid primary key default gen_random_uuid(),
  comprobante text not null,
  estado text not null check (estado in ('pendiente', 'primera', 'corregida', 'ilegible')),
  errores jsonb not null default '[]',
  de_prueba boolean not null default false,
  creado timestamptz not null default now()
);
create index foto_metricas_creado on public.foto_metricas (creado desc) where not de_prueba;
alter table public.foto_metricas enable row level security;
revoke all on public.foto_metricas from anon, authenticated;
grant select, insert, update on public.foto_metricas to service_role;

create function public.fotos_docente()
returns table (estado text, total bigint)
language plpgsql stable security definer set search_path to ''
as $$
begin
  if not privado.es_docente() then
    raise exception 'Solo docentes' using errcode = '42501';
  end if;
  return query select f.estado, count(*) from public.foto_metricas f
    where f.creado >= now() - interval '7 days' and not f.de_prueba group by 1;
end;
$$;

create function public.foto_errores_docente(p_dias integer default 7)
returns table (tema text, tipo text, total bigint)
language plpgsql stable security definer set search_path to ''
as $$
begin
  if not privado.es_docente() then
    raise exception 'Solo docentes' using errcode = '42501';
  end if;
  return query select e->>'tema', e->>'tipo', count(*) from public.foto_metricas f
    cross join lateral jsonb_array_elements(f.errores) e
    where f.creado >= now() - make_interval(days => greatest(1, least(p_dias, 365)))
      and not f.de_prueba group by 1, 2;
end;
$$;

revoke all on function public.fotos_docente() from public, anon;
revoke all on function public.foto_errores_docente(integer) from public, anon;
grant execute on function public.fotos_docente() to authenticated;
grant execute on function public.foto_errores_docente(integer) to authenticated;

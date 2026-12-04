-- Práctica socrática por tema (ver workflow/aprendizaje/practica-socratica.md).
-- El banco trae la clave de cada pregunta: solo lo lee el servidor (clave secreta).
-- El alumno lee sus prácticas y eventos; el docente, todo con practicas_docente().
-- La escritura la hace el servidor; el cliente no inserta, no actualiza ni borra.

create table if not exists public.practica_bancos (
  id uuid primary key default gen_random_uuid(),
  curso_id uuid not null references public.cursos (id),
  tema text not null,
  huella text not null,
  contenido jsonb not null,
  origen text not null default 'generado' check (origen in ('generado', 'archivo', 'docente', 'examen')),
  creado timestamptz not null default now(),
  unique (curso_id, tema, huella)
);

create table if not exists public.practicas (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users (id) on delete cascade,
  curso_id uuid not null references public.cursos (id),
  tema text not null,
  banco_id uuid not null references public.practica_bancos (id),
  estado jsonb not null,
  version integer not null default 1,
  terminado boolean not null default false,
  de_docente boolean not null default false,
  de_demo boolean not null default false,
  creado timestamptz not null default now(),
  actualizado timestamptz not null default now()
);

create index if not exists practicas_user_idx on public.practicas (user_id, actualizado desc);

create table if not exists public.practica_eventos (
  id bigint generated always as identity primary key,
  practica_id uuid not null references public.practicas (id) on delete cascade,
  creado timestamptz not null default now(),
  fase text not null,
  caso integer not null default 0,
  accion text not null,
  rama text,
  nivel integer not null default 0 check (nivel between 0 and 4),
  resultado text,
  revelo boolean not null default false,
  clasificador text,
  texto_anonimizado text,
  ms integer
);

create index if not exists practica_eventos_practica_idx on public.practica_eventos (practica_id, creado);

alter table public.practica_bancos enable row level security;
alter table public.practicas enable row level security;
alter table public.practica_eventos enable row level security;

revoke all on public.practica_bancos from anon, authenticated;
revoke insert, update, delete on public.practicas from anon, authenticated;
revoke insert, update, delete on public.practica_eventos from anon, authenticated;
revoke all on public.practicas from anon;
revoke all on public.practica_eventos from anon;

drop policy if exists practicas_propias on public.practicas;
create policy practicas_propias on public.practicas
  for select to authenticated
  using (user_id = (select auth.uid()));

drop policy if exists practica_eventos_propios on public.practica_eventos;
create policy practica_eventos_propios on public.practica_eventos
  for select to authenticated
  using (exists (
    select 1 from public.practicas p
    where p.id = practica_id and p.user_id = (select auth.uid())
  ));

-- Un evento por fila, con el alumno y el tema, para el panel docente.
create or replace function public.practicas_docente(p_dias integer default 120)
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
as $$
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
    and e.creado >= now() - make_interval(days => greatest(1, least(coalesce(p_dias, 120), 400)))
  order by p.id, e.creado;
end;
$$;

revoke all on function public.practicas_docente(integer) from public, anon;
grant execute on function public.practicas_docente(integer) to authenticated;

-- Cupo por alumno y por hora para las rutas que llaman al modelo: foto, práctica y quiz.
-- Sigue el modelo de reservar_uso (chat): la cuenta la lleva la base, el alumno no la puede borrar
-- y un candado por alumno y ruta evita que dos pedidos simultáneos pasen el tope.
-- También agrega el estado 'revisando' a foto_metricas: la revisión se reclama antes de pagarla.

create table if not exists public.cupos_ruta (
  ruta text primary key,
  por_hora integer not null check (por_hora > 0)
);
alter table public.cupos_ruta enable row level security;
revoke all on table public.cupos_ruta from anon, authenticated;

insert into public.cupos_ruta (ruta, por_hora) values
  ('foto', 20),
  ('practica', 60),
  ('quiz', 30)
on conflict (ruta) do nothing;

create table if not exists public.uso_ruta (
  id bigint generated always as identity primary key,
  user_id uuid not null references auth.users (id) on delete cascade,
  ruta text not null references public.cupos_ruta (ruta),
  creado timestamptz not null default now()
);
create index if not exists uso_ruta_usuario on public.uso_ruta (user_id, ruta, creado desc);
alter table public.uso_ruta enable row level security;
revoke all on table public.uso_ruta from anon, authenticated;

create or replace function public.reservar_uso_ruta(p_ruta text)
returns boolean
language plpgsql
security definer
set search_path to ''
as $$
declare
  n integer;
  tope integer;
  quien uuid := (select auth.uid());
begin
  if quien is null then
    raise exception 'sin sesion';
  end if;
  select c.por_hora into tope from public.cupos_ruta c where c.ruta = p_ruta;
  if tope is null then
    raise exception 'ruta sin cupo' using errcode = '22023';
  end if;
  perform pg_advisory_xact_lock(2, hashtext(quien::text || ':' || p_ruta));
  -- Lo que ya salió de la ventana no cuenta: se borra para que la tabla no crezca.
  delete from public.uso_ruta
  where user_id = quien and ruta = p_ruta and creado < now() - interval '1 hour';
  select count(*)::integer into n
  from public.uso_ruta
  where user_id = quien
    and ruta = p_ruta
    and creado >= now() - interval '1 hour';
  if n >= tope then
    return false;
  end if;
  insert into public.uso_ruta (user_id, ruta) values (quien, p_ruta);
  return true;
end;
$$;

revoke all on function public.reservar_uso_ruta(text) from public, anon;
grant execute on function public.reservar_uso_ruta(text) to authenticated;

-- foto_metricas: 'revisando' marca la confirmación reclamada mientras el motor revisa.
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
  check (estado in ('pendiente', 'revisando', 'primera', 'corregida', 'ilegible', 'fallo_lectura'));

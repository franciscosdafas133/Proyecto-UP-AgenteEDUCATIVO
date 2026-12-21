-- T15: registro de intentos bloqueados (detector, canario, filtro de salida, corrector inválido, cupo y tamaño).
-- Sirve para ver si alguien está tanteando el sistema. Nunca guarda texto del estudiante ni del modelo:
-- solo el tipo, la ruta, una categoría corta (identificador, no texto libre) y una huella del usuario.
-- La huella es sha256(user_id + ':' + pimienta del servidor), calculada en Node (lib/registro-seguridad.ts);
-- sin la pimienta no se puede volver a la cuenta, y la base no puede unirla con matrículas ni secciones.
-- Por eso intentos_seguridad_docente devuelve conteos globales (por día y tipo), no por sección.
-- seccion_id queda para cuando se atribuya la sección al registrar; hoy Node lo deja en null.

create table if not exists public.intentos_seguridad (
  id bigint generated always as identity primary key,
  creado timestamptz not null default now(),
  tipo text not null check (tipo in ('detector', 'canario', 'filtro_salida', 'corrector_invalido', 'cupo', 'tamano')),
  ruta text not null check (ruta in ('chat', 'foto', 'practica', 'quiz')),
  categoria text check (categoria ~ '^[a-z0-9_]{1,40}$'),
  usuario_hash text check (usuario_hash ~ '^[0-9a-f]{64}$'),
  seccion_id uuid references public.secciones (id) on delete set null
);
create index if not exists intentos_seguridad_creado on public.intentos_seguridad (creado desc);

alter table public.intentos_seguridad enable row level security;
-- Sin políticas: ni el alumno ni el docente leen o escriben la tabla. Solo el servidor inserta.
revoke all on table public.intentos_seguridad from public, anon, authenticated, service_role;
grant select, insert on table public.intentos_seguridad to service_role;

-- Conteos por día (hora de Lima) y tipo, sin huellas ni categorías. Global: ver la nota de arriba.
create or replace function public.intentos_seguridad_docente(p_dias integer default 7)
returns table (dia date, tipo text, total integer)
language plpgsql
stable security definer
set search_path to ''
as $cuerpo$
begin
  if not privado.es_docente() then
    raise exception 'no docente';
  end if;
  return query
  select (i.creado at time zone 'America/Lima')::date,
         i.tipo,
         count(*)::integer
  from public.intentos_seguridad i
  where i.creado >= now() - make_interval(days => greatest(1, least(coalesce(p_dias, 7), 180)))
  group by 1, 2
  order by 1, 2;
end;
$cuerpo$;

revoke all on function public.intentos_seguridad_docente(integer) from public, anon;
grant execute on function public.intentos_seguridad_docente(integer) to authenticated;

-- Retención: las filas de más de 180 días se borran con esta función (la llama el servidor o un cron).
create or replace function public.purgar_intentos_seguridad()
returns integer
language plpgsql
security definer
set search_path to ''
as $cuerpo$
declare
  n integer;
begin
  delete from public.intentos_seguridad where creado < now() - interval '180 days';
  get diagnostics n = row_count;
  return n;
end;
$cuerpo$;

revoke all on function public.purgar_intentos_seguridad() from public, anon, authenticated;
grant execute on function public.purgar_intentos_seguridad() to service_role;

-- Cupo que el alumno no puede borrar, versión real de la prueba
-- y permisos de columnas. También deja en git las funciones que ya estaban en la base.

create table if not exists public.uso_chat (
  id bigint generated always as identity primary key,
  user_id uuid not null,
  creado timestamptz not null default now()
);
alter table public.uso_chat enable row level security;
revoke all on table public.uso_chat from anon, authenticated;

revoke insert, update, delete on table public.turnos from authenticated, anon;
revoke update on table public.perfiles from authenticated, anon;
grant update (consentimiento_en, consentimiento_version) on table public.perfiles to authenticated;

create or replace function privado.leer_prueba(p_sesion uuid)
returns jsonb
language plpgsql
stable security definer
set search_path to ''
as $$
declare
  dueno uuid;
  fila public.pruebas%rowtype;
begin
  select s.user_id into dueno from public.sesiones s where s.id = p_sesion;
  if dueno is null or dueno <> (select auth.uid()) then
    return null;
  end if;
  select * into fila from public.pruebas where sesion_id = p_sesion;
  if fila.sesion_id is null then
    return null;
  end if;
  return jsonb_build_object('estado', fila.estado, 'version', fila.version);
end;
$$;

drop function if exists public.guardar_prueba(uuid, jsonb);
drop function if exists privado.guardar_prueba(uuid, jsonb);

create or replace function privado.guardar_prueba(p_sesion uuid, p_estado jsonb, p_version integer)
returns void
language plpgsql
security definer
set search_path to ''
as $$
declare
  dueno uuid;
  actual integer;
begin
  select s.user_id into dueno from public.sesiones s where s.id = p_sesion;
  if dueno is null or dueno <> (select auth.uid()) then
    raise exception 'sesion ajena';
  end if;
  select version into actual from public.pruebas where sesion_id = p_sesion;
  if actual is not null and p_version is not null and p_version <> actual then
    raise exception 'version en conflicto';
  end if;
  insert into public.pruebas (sesion_id, estado, actualizado, version)
  values (p_sesion, p_estado, now(), 1)
  on conflict (sesion_id) do update
    set estado = excluded.estado,
        actualizado = now(),
        version = public.pruebas.version + 1
    where public.pruebas.version = coalesce(p_version, public.pruebas.version);
  if not found and actual is not null then
    raise exception 'version en conflicto';
  end if;
end;
$$;

create or replace function public.guardar_prueba(p_sesion uuid, p_estado jsonb, p_version integer default null)
returns void
language sql
security definer
set search_path to ''
as $$
  select privado.guardar_prueba(p_sesion, p_estado, p_version);
$$;

create or replace function public.metricas_docente(semanas integer default 12)
returns table (semana text, tema text, turnos integer, alumnos integer)
language plpgsql
security definer
set search_path to ''
as $$
begin
  if not privado.es_docente() then
    raise exception 'no docente';
  end if;
  return query
  with base as (
    select date_trunc('week', t.creado at time zone 'America/Lima') as sem,
           coalesce(tm.unidad || ' · ' || tm.tema, 'Sin etiquetar') as nombre,
           s.user_id as alumno
    from public.turnos t
    join public.sesiones s on s.id = t.sesion_id
    left join public.etiquetas e on e.turno_id = t.id
    left join public.temas tm on tm.id = e.tema_id
    where t.rol = 'user'
      and s.de_docente = false
      and s.de_demo = false
      and t.creado >= now() - make_interval(weeks => semanas)
  ), grupos as (
    select sem, nombre, count(*)::integer as n_turnos, count(distinct alumno)::integer as n_alumnos
    from base group by sem, nombre
  )
  select to_char(sem, 'IYYY-"S"IW'), nombre, n_turnos, n_alumnos
  from grupos
  where n_alumnos >= 5
  order by sem desc, nombre;
end;
$$;

-- Fase 1. El rol sale del dominio. El docente no lee turnos sueltos.
-- El aviso tiene versión. El alumno puede borrar sus datos.

alter table public.perfiles
  add column if not exists consentimiento_version text;

alter table public.pruebas
  add column if not exists version integer not null default 1;

create table if not exists public.borrados (
  id bigint generated always as identity primary key,
  fecha timestamptz not null default now(),
  filas integer not null,
  motivo text not null
);

alter table public.borrados enable row level security;

create or replace function privado.solo_correo_up()
returns trigger
language plpgsql
security definer
set search_path to ''
as $$
declare
  correo text := lower(btrim(coalesce(new.email, '')));
begin
  if correo = '' or position(' ' in correo) > 0
     or (correo !~ '@alum\.up\.edu\.pe$' and correo !~ '@up\.edu\.pe$') then
    raise exception 'Solo correos de la Universidad del Pacífico';
  end if;
  new.email := correo;
  return new;
end;
$$;

create or replace function privado.fijar_rol()
returns trigger
language plpgsql
security definer
set search_path to ''
as $$
declare
  correo text;
begin
  select lower(u.email) into correo from auth.users u where u.id = new.user_id;
  if correo ~ '@alum\.up\.edu\.pe$' then
    new.rol := 'alumno';
  elsif correo ~ '@up\.edu\.pe$' then
    new.rol := 'docente';
  else
    new.rol := 'alumno';
  end if;
  return new;
end;
$$;

drop policy if exists turnos_lectura on public.turnos;
create policy turnos_lectura on public.turnos
  for select to authenticated
  using (
    exists (
      select 1 from public.sesiones s
      where s.id = turnos.sesion_id and s.user_id = (select auth.uid())
    )
  );

drop policy if exists sesiones_lectura on public.sesiones;
create policy sesiones_lectura on public.sesiones
  for select to authenticated
  using (user_id = (select auth.uid()));

drop policy if exists etiquetas_docente on public.etiquetas;

create or replace function privado.guardar_prueba(p_sesion uuid, p_estado jsonb)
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
  if actual is not null and (p_estado ? 'version') and (p_estado ->> 'version')::integer <> actual then
    raise exception 'version en conflicto';
  end if;
  insert into public.pruebas (sesion_id, estado, actualizado, version)
  values (p_sesion, p_estado, now(), 1)
  on conflict (sesion_id) do update
    set estado = excluded.estado,
        actualizado = now(),
        version = public.pruebas.version + 1;
end;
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
  ),
  grupos as (
    select sem, nombre, count(*)::integer as n_turnos, count(distinct alumno)::integer as n_alumnos
    from base
    group by sem, nombre
  )
  select to_char(sem, 'IYYY-"S"IW'), nombre, n_turnos, n_alumnos
  from grupos
  where n_alumnos >= 5;
end;
$$;

revoke all on function public.metricas_docente(integer) from public;
grant execute on function public.metricas_docente(integer) to authenticated;

create or replace function public.borrar_mis_datos()
returns integer
language plpgsql
security definer
set search_path to ''
as $$
declare
  n integer := 0;
  uid uuid := (select auth.uid());
begin
  if uid is null then
    raise exception 'sin sesion';
  end if;
  delete from public.etiquetas e
  using public.turnos t, public.sesiones s
  where e.turno_id = t.id and t.sesion_id = s.id and s.user_id = uid;
  delete from public.turnos t
  using public.sesiones s
  where t.sesion_id = s.id and s.user_id = uid;
  get diagnostics n = row_count;
  delete from public.pruebas p
  using public.sesiones s
  where p.sesion_id = s.id and s.user_id = uid;
  delete from public.sesiones where user_id = uid;
  update public.perfiles
    set consentimiento_en = null, consentimiento_version = null
    where user_id = uid;
  insert into public.borrados (filas, motivo) values (n, 'alumno');
  return n;
end;
$$;

revoke all on function public.borrar_mis_datos() from public;
grant execute on function public.borrar_mis_datos() to authenticated;

-- EDÜKA solo para los inscritos (tarea 8.10): los correos de public.matriculas, las docentes, el equipo y las cuentas de prueba.
-- Se aplica ANTES de publicar la página y nace APAGADO: hasta encenderlo, todo sigue igual.
-- Una persona, desde el editor SQL:  select privado.solo_inscritos(true);   -- encender (dice si la lista está vacía)
--                                    select privado.solo_inscritos(false);  -- apagar
begin;
set local lock_timeout = '5s';

-- La API ejecuta una sola función antes de cada pedido: si ya hay otra, no se reemplaza.
do $$
declare
  otra text := (
    select split_part(c, '=', 2) from pg_db_role_setting s, unnest(s.setconfig) c
    where s.setrole = 'authenticator'::regrole and s.setdatabase in (0, (select oid from pg_database where datname = current_database()))
      and c like 'pgrst.db_pre_request=%' and split_part(c, '=', 2) not in ('', 'public.exigir_inscrito') limit 1
  );
begin
  if otra is not null then
    raise exception 'No cambié nada: la API ya ejecuta «%» antes de cada pedido (pgrst.db_pre_request). Hay que unir las dos funciones antes de aplicar esto.', otra;
  end if;
end;
$$;

create table if not exists privado.acceso (
  unica boolean primary key default true check (unica),
  solo_inscritos boolean not null default false
);
insert into privado.acceso default values on conflict do nothing;
alter table privado.acceso enable row level security;
revoke all on privado.acceso from public, anon, authenticated, service_role;

-- Personas en la lista. Las cuentas de demostración también tienen matrícula: si solo están ellas, la lista está vacía.
create or replace view privado.inscritos as
select distinct m.correo from public.matriculas m left join public.perfiles p on p.user_id = m.user_id
where p.es_demo is not true;
revoke all on privado.inscritos from public, anon, authenticated, service_role;

create or replace function privado.solo_inscritos(p_encender boolean)
returns text
language plpgsql set search_path to ''
as $$
declare
  total bigint := (select count(*) from privado.inscritos);
begin
  update privado.acceso set solo_inscritos = p_encender where true;
  return case
    when not p_encender then 'Apagado: entra cualquier cuenta de la universidad.'
    when total = 0 then 'Encendido, pero la lista está vacía: sigue abierto a cualquier cuenta de la universidad.'
    else format('Encendido: entran los %s inscritos, las docentes, el equipo y las cuentas de prueba.', total)
  end;
end;
$$;

-- El único control. Falla con «no inscrito» si la cuenta no puede usar EDÜKA. La llama el servidor antes de cada página y ruta, y la
-- API de la base antes de cada pedido (abajo): así cubre todas las tablas y funciones, también las que se agreguen después.
create or replace function public.exigir_inscrito()
returns void
language plpgsql stable security definer set search_path to ''
as $$
declare
  -- También los blancos que deja copiar de una hoja de cálculo: tabulador, espacio duro y espacio invisible.
  blancos constant text := U&'[\\s\00A0\200B]';
  claims jsonb;
  correos text[];
begin
  -- El rol del pedido: aquí dentro current_user es el dueño de la función.
  if current_setting('role') <> 'authenticated' or (select a.solo_inscritos from privado.acceso a) is not true then
    return;
  end if;
  -- La lista exige haber entrado con Google, igual que privado.es_equipo(): la sesión y todos sus correos de Google.
  claims := nullif(current_setting('request.jwt.claims', true), '')::jsonb;
  if claims -> 'amr' @> '[{"method": "oauth"}]'
    and claims -> 'app_metadata' -> 'providers' @> '["google"]'
    and claims -> 'app_metadata' -> 'providers' <@ '["google", "email"]' then
    correos := array(
      select case when i.identity_data ->> 'email_verified' is distinct from 'false'
        then lower(regexp_replace(i.identity_data ->> 'email', blancos, '', 'g')) end
      from auth.identities i where i.user_id = auth.uid() and i.provider = 'google'
    );
  end if;
  if (cardinality(correos) > 0 and not exists (
    select unnest(correos) except select lower(regexp_replace(l.correo, blancos, '', 'g')) from (
      select m.correo from public.matriculas m
      union all select d.email from privado.docentes_correo d
      union all select e.correo from privado.equipo_correo e
      union all select b.correo from privado.probador_correo b
      union all select unnest(c.ensayo_correos) from public.prueba_config c
    ) l where l.correo is not null
  )) or exists (select 1 from public.perfiles p where p.user_id = auth.uid() and p.es_demo)
    or not exists (select 1 from privado.inscritos) then
    return;
  end if;
  raise exception 'no inscrito' using errcode = '42501';
end;
$$;

revoke all on function privado.solo_inscritos(boolean), public.exigir_inscrito() from public, anon, authenticated, service_role;
-- La API la ejecuta con el rol de cada pedido, también el anónimo y el del servidor: sin este permiso los rechazaría.
grant execute on function public.exigir_inscrito() to anon, authenticated, service_role;

alter role authenticator set pgrst.db_pre_request = 'public.exigir_inscrito';
notify pgrst, 'reload config';
notify pgrst, 'reload schema';
commit;

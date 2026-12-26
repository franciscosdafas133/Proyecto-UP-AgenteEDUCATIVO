-- Deshace 20261226110000_nombres_desarrollador.sql. Va antes que el rollback de 20261226100000 y que el de 20261225100000.
-- Vuelve a la función de 20261225100000: el nombre de Google y ningún código. No borra ningún dato.
begin;
set local lock_timeout = '5s';

create or replace function privado.centro_personas()
returns table (user_id uuid, alumno integer, ensayo boolean, nombre text, codigo text, correo text)
language sql stable set search_path to ''
as $$
  select c.user_id, c.numero, c.ensayo, (
    select btrim(coalesce(i.identity_data ->> 'full_name', i.identity_data ->> 'name')) from auth.identities i
    where i.user_id = c.user_id and i.provider = 'google' and btrim(coalesce(i.identity_data ->> 'full_name', i.identity_data ->> 'name')) <> ''
    limit 1
  ), null, u.email::text
  from privado.equipo_cuentas c join auth.users u on u.id = c.user_id
  union all
  select null, null, exists (select 1 from privado.equipo_correo e where e.correo = l.correo), null, null, l.correo
  from (select distinct x.correo from public.matriculas x) l
  where not exists (
    select 1 from auth.users u join public.perfiles f on f.user_id = u.id where lower(btrim(u.email)) = l.correo
  );
$$;

commit;

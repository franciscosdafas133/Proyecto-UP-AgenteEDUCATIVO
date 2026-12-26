-- El equipo ve en /desarrollador el nombre y el código de la lista de la clase, los mismos que la docente (identidad_alumno). Sin lista,
-- el nombre de Google, como hasta ahora. Va después de 20261225100000_centro_control.sql y de 20261226100000_docente_nombres.sql.
-- Al cargar la lista no hace falta ningún otro paso.
begin;
set local lock_timeout = '5s';

create or replace function privado.centro_personas()
returns table (user_id uuid, alumno integer, ensayo boolean, nombre text, codigo text, correo text)
language sql stable set search_path to ''
as $$
  select c.user_id, c.numero, c.ensayo, i.nombre, i.codigo, u.email::text
  from privado.equipo_cuentas c join auth.users u on u.id = c.user_id
  left join lateral privado.identidad_alumno(u.email) i on i.user_id = c.user_id
  union all
  select null, null, exists (select 1 from privado.equipo_correo e where e.correo = l.correo), i.nombre, i.codigo, l.correo
  from (select distinct x.correo from public.matriculas x) l cross join lateral privado.identidad_alumno(l.correo) i
  where not exists (
    select 1 from auth.users u join public.perfiles f on f.user_id = u.id where lower(btrim(u.email)) = l.correo
  );
$$;

commit;

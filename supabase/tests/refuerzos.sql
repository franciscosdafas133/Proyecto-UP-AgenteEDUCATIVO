-- «Marcar como trabajado»: la docente solo lee y escribe los de sus secciones; un alumno, un anónimo y otra docente, nada.
-- Ejecutar con un rol de administración en una base de pruebas, tras las migraciones. Cuentas inventadas.
begin;

create function pg_temp.comprobar(condicion boolean, caso text)
returns void language plpgsql as $$
begin
  if condicion is distinct from true then
    raise exception 'Fallo: %', caso;
  end if;
end;
$$;

-- La orden tiene que fallar con ese mensaje. Otro error, o ninguno, es un fallo de la prueba.
create function pg_temp.rechaza(orden text, mensaje text, caso text)
returns void language plpgsql as $$
begin
  begin
    execute orden;
  exception when others then
    if sqlerrm not like mensaje then
      raise exception 'Fallo: % (dio «%»)', caso, sqlerrm;
    end if;
    return;
  end;
  raise exception 'Fallo: % (no dio error)', caso;
end;
$$;

-- Cuántas filas tocó la orden.
create function pg_temp.toca(orden text) returns bigint language plpgsql as $$
declare
  n bigint;
begin
  execute orden;
  get diagnostics n = row_count;
  return n;
end;
$$;

create function pg_temp.entra(cuenta text) returns void language sql as $$
  select set_config('request.jwt.claim.sub', coalesce(md5(cuenta)::uuid::text, ''), true);
$$;

insert into auth.users (id, email)
select md5(n)::uuid, n || '@up.edu.pe' from unnest(array['rf-docente', 'rf-otra', 'rf-alumno', 'rf-equipo', 'rf-exdocente']) n;
insert into auth.identities (user_id, provider, identity_data)
values (md5('rf-equipo')::uuid, 'google', '{"email": "rf-equipo@up.edu.pe"}');
insert into privado.equipo_correo values ('rf-equipo@up.edu.pe');
update public.perfiles set rol = 'docente' where user_id in (md5('rf-docente')::uuid, md5('rf-otra')::uuid);
insert into public.cursos (id, nombre, version_material, fin_semestre) values (md5('rf-curso')::uuid, 'Curso inventado', 'x', current_date);
insert into public.secciones (id, curso_id, nombre, docente_id) values
  (md5('rf-a')::uuid, md5('rf-curso')::uuid, 'A', md5('rf-docente')::uuid),
  (md5('rf-b')::uuid, md5('rf-curso')::uuid, 'B', md5('rf-docente')::uuid),
  (md5('rf-c')::uuid, md5('rf-curso')::uuid, 'C', md5('rf-otra')::uuid),
  (md5('rf-d')::uuid, md5('rf-curso')::uuid, 'D', md5('rf-exdocente')::uuid);
insert into public.matriculas (seccion_id, correo) values (md5('rf-a')::uuid, 'rf-alumno@up.edu.pe');
-- Uno de otro día, uno de la otra docente y uno de quien ya no es docente, puestos por la administración.
insert into public.refuerzos (id, seccion_id, tema, fecha, formas) values
  (md5('rf-antes')::uuid, md5('rf-a')::uuid, 'coma', date '2026-12-01', '{explicacion}');
insert into public.refuerzos (id, seccion_id, tema, formas) values
  (md5('rf-ajeno')::uuid, md5('rf-c')::uuid, 'coma', '{tarea}'),
  (md5('rf-ex')::uuid, md5('rf-d')::uuid, 'coma', '{tarea}');

-- ---------- La docente, en sus secciones ----------
select pg_temp.entra('rf-docente');
set local role authenticated;
select pg_temp.comprobar((select array_agg(id) = array[md5('rf-antes')::uuid] from public.refuerzos), 've lo suyo y nada de otra docente');
insert into public.refuerzos (seccion_id, tema, formas) values (md5('rf-a')::uuid, 'coma', '{ejercicios,grupo}')
returning id, fecha; -- como la página: guarda y lee lo que puso la base
select pg_temp.comprobar((select count(*) = 2 and max(fecha) = (now() at time zone 'America/Lima')::date from public.refuerzos),
  'el mismo tema otro día es otro registro, con la fecha de Lima');
select pg_temp.rechaza($q$ insert into public.refuerzos (seccion_id, tema, formas) values (md5('rf-a')::uuid, 'coma', '{tarea}') $q$,
  'duplicate key%', 'dos toques el mismo día no crean dos registros');
insert into public.refuerzos (seccion_id, tema, formas) values (md5('rf-b')::uuid, 'coma', '{tarea}'), (md5('rf-a')::uuid, 'voz-pasiva', '{tarea}');

select pg_temp.rechaza(format($q$ insert into public.refuerzos (seccion_id, tema, formas) values (md5('rf-a')::uuid, %L, %L) $q$, tema, formas),
  mensaje, format('tema «%s» con formas «%s»', tema, formas))
from (values
  ('nexos', '{}', '%check constraint%'), ('nexos', '{otra}', '%check constraint%'), ('nexos', '{tarea,NULL}', '%check constraint%'),
  ('nexos', '{tarea,tarea,tarea,tarea,tarea}', '%check constraint%'), ('nexos', '{tarea,tarea}', '%check constraint%'), ('nexos', null, '%not-null constraint%'),
  ('', '{tarea}', '%check constraint%'), ('Ana Pérez', '{tarea}', '%check constraint%'), (null, '{tarea}', '%not-null constraint%')) v(tema, formas, mensaje);

-- ---------- Lo que ni ella puede ----------
select pg_temp.rechaza($q$ insert into public.refuerzos (seccion_id, tema, formas) values (md5('rf-c')::uuid, 'nexos', '{tarea}') $q$,
  '%row-level security%', 'marcar en la sección de otra docente');
select pg_temp.rechaza($q$ insert into public.refuerzos (seccion_id, tema, formas, fecha) values (md5('rf-a')::uuid, 'nexos', '{tarea}', '2027-01-01') $q$,
  'permission denied%', 'elegir la fecha');
select pg_temp.rechaza($q$ update public.refuerzos set tema = 'nexos' $q$, 'permission denied%', 'cambiar lo guardado');
select pg_temp.comprobar(pg_temp.toca($q$ delete from public.refuerzos where id = md5('rf-ajeno')::uuid $q$) = 0, 'deshacer lo de otra docente');

-- ---------- Los demás ----------
-- Sin la RLS de «secciones», que también mira el rol: así se prueba que esta tabla lo exige por su cuenta.
reset role;
alter table public.secciones disable row level security;
set local role authenticated;
do $$
declare
  cuenta text;
begin
  -- El equipo, con su cuenta, tampoco: mira la sala con la clave del servidor. Y una sección propia no basta sin el rol.
  foreach cuenta in array array['rf-otra', 'rf-alumno', 'rf-equipo', 'rf-exdocente', null] loop
    perform pg_temp.entra(cuenta);
    perform pg_temp.comprobar((select count(*) = case when cuenta = 'rf-otra' then 1 else 0 end from public.refuerzos), format('%s no ve lo de la docente', cuenta));
    perform pg_temp.comprobar(pg_temp.toca($q$ delete from public.refuerzos where id <> md5('rf-ajeno')::uuid $q$) = 0, format('%s no lo deshace', cuenta));
    perform pg_temp.rechaza(format('insert into public.refuerzos (seccion_id, tema, formas) values (md5(%L)::uuid, ''nexos'', ''{tarea}'')', s),
      '%row-level security%', format('%s no marca en %s', cuenta, s)) from unnest(array['rf-a', 'rf-d']) s;
  end loop;
end;
$$;
reset role;
alter table public.secciones enable row level security;
select pg_temp.entra('rf-docente');
do $$
declare
  rol text;
  orden text;
begin
  foreach rol in array array['anon', 'service_role'] loop
    execute format('set local role %I', rol);
    foreach orden in array array[
      $q$ insert into public.refuerzos (seccion_id, tema, formas) values (md5('rf-a')::uuid, 'nexos', '{tarea}') $q$,
      $q$ update public.refuerzos set tema = 'nexos' $q$, 'delete from public.refuerzos', 'truncate public.refuerzos'] loop
      perform pg_temp.rechaza(orden, 'permission denied%', format('%s: %s', rol, orden));
    end loop;
    if rol = 'anon' then
      perform pg_temp.rechaza('select * from public.refuerzos', 'permission denied%', 'un anónimo no lee');
    else
      perform pg_temp.comprobar((select count(*) = 6 from public.refuerzos), 'el servidor lee para el equipo y nadie borró nada');
    end if;
    reset role;
  end loop;
end;
$$;

-- ---------- Deshacer ----------
set local role authenticated;
select pg_temp.comprobar(pg_temp.toca($q$ delete from public.refuerzos where seccion_id = md5('rf-a')::uuid and tema = 'coma' $q$) = 1, 'la docente deshace solo lo de hoy');
select pg_temp.comprobar((select array_agg(id) = array[md5('rf-antes')::uuid] from public.refuerzos where seccion_id = md5('rf-a')::uuid and tema = 'coma'),
  'lo de otro día queda fijo y se sigue leyendo');
reset role;

-- El día es el de Lima a cualquier hora: las dos reglas, calculadas a las 11 p. m. del 6 de enero (en UTC ya es 7).
do $$
declare
  ahora constant text := $q$ timestamptz '2027-01-07 04:00:00+00' $q$;
  dia date;
  se_deshacen date[];
begin
  execute (select 'select ' || replace(pg_get_expr(adbin, adrelid), 'now()', ahora) from pg_attrdef
    where adrelid = 'public.refuerzos'::regclass and pg_get_expr(adbin, adrelid) like '%::date') into dia;
  perform pg_temp.comprobar(dia = '2027-01-06', 'la fecha que pone la base es la de Lima');
  execute (select 'select array_agg(fecha) from generate_series(date ''2027-01-05'', ''2027-01-08'', ''1 day'') d, date(d) fecha where '
    || replace(qual, 'now()', ahora) from pg_policies where tablename = 'refuerzos' and cmd = 'DELETE') into se_deshacen;
  perform pg_temp.comprobar(se_deshacen = array[date '2027-01-06'], 'se deshace solo lo de hoy en Lima');
end;
$$;

select pg_temp.comprobar((select relrowsecurity from pg_class where oid = 'public.refuerzos'::regclass), 'RLS activa');
select pg_temp.comprobar((select count(*) = 0 from information_schema.columns where table_schema = 'public' and table_name = 'refuerzos'
  and column_name not in ('id', 'seccion_id', 'tema', 'fecha', 'formas', 'creado')), 'sin columnas de alumnos');
rollback;

-- ---------- La vuelta atrás ----------
-- Se niega si hay refuerzos guardados. Los ERROR que salen aquí son los esperados. Estos archivos traen su propio begin/commit.
insert into auth.users (id, email) values (md5('rf-reversion')::uuid, 'rf-reversion@up.edu.pe');
insert into public.cursos (id, nombre, version_material, fin_semestre) values (md5('rf-reversion')::uuid, 'Curso inventado', 'x', current_date);
insert into public.secciones (id, curso_id, nombre, docente_id) values (md5('rf-reversion')::uuid, md5('rf-reversion')::uuid, 'R', md5('rf-reversion')::uuid);
insert into public.refuerzos (seccion_id, tema, formas) values (md5('rf-reversion')::uuid, 'coma', '{tarea}');
\set ON_ERROR_STOP off
\ir ../rollback/20261229100000_refuerzos.sql
\set ON_ERROR_STOP on
do $$
begin
  if not exists (select 1 from public.refuerzos where seccion_id = md5('rf-reversion')::uuid) then
    raise exception 'Fallo: el rollback borró refuerzos guardados';
  end if;
end;
$$;
delete from public.secciones where id = md5('rf-reversion')::uuid;
delete from public.cursos where id = md5('rf-reversion')::uuid;
delete from auth.users where id = md5('rf-reversion')::uuid;

\ir ../rollback/20261229100000_refuerzos.sql
do $$
begin
  if to_regclass('public.refuerzos') is not null then
    raise exception 'Fallo: el rollback dejó la tabla';
  end if;
end;
$$;
\ir ../migrations/20261229100000_refuerzos.sql

select 'Refuerzos: OK' as resultado;

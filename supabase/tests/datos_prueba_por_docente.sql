-- T53. Ejecutar con un rol de administración en una base de pruebas, tras las migraciones.
-- Todo se revierte al terminar.
begin;

create function pg_temp.comprobar(condicion boolean, caso text)
returns void language plpgsql as $$
begin
  if condicion is distinct from true then
    raise exception 'Fallo: %', caso;
  end if;
end;
$$;

-- Permisos: solo el servidor vacía.
select pg_temp.comprobar(not has_function_privilege('anon', 'public.vaciar_datos_prueba(uuid)', 'execute'), 'anon no vacía');
select pg_temp.comprobar(not has_function_privilege('authenticated', 'public.vaciar_datos_prueba(uuid)', 'execute'), 'el usuario no vacía');
select pg_temp.comprobar(has_function_privilege('service_role', 'public.vaciar_datos_prueba(uuid)', 'execute'), 'el servidor vacía');
select pg_temp.comprobar(not has_function_privilege('authenticated', 'public.vaciar_datos_prueba()', 'execute'), 'la versión vieja sigue solo para el servidor');

-- Dos docentes con datos de prueba, más una fila vieja sin docente.
insert into auth.users (id) values ('00000000-0000-0000-0000-00000000000a'), ('00000000-0000-0000-0000-00000000000b');
insert into public.sesiones (id) values ('10000000-0000-0000-0000-00000000000a'), ('10000000-0000-0000-0000-00000000000b'), ('10000000-0000-0000-0000-00000000000c');
insert into public.turnos (id, sesion_id) values
  ('20000000-0000-0000-0000-00000000000a', '10000000-0000-0000-0000-00000000000a'),
  ('20000000-0000-0000-0000-00000000000b', '10000000-0000-0000-0000-00000000000b');
insert into public.etiquetas (turno_id) values ('20000000-0000-0000-0000-00000000000a'), ('20000000-0000-0000-0000-00000000000b');
insert into public.practicas (id) values ('30000000-0000-0000-0000-00000000000a'), ('30000000-0000-0000-0000-00000000000b');
insert into public.alias_alumno (correo) values ('a@up.edu.pe'), ('b@up.edu.pe');
insert into public.datos_prueba (tabla, id, docente_id) values
  ('sesiones', '10000000-0000-0000-0000-00000000000a', '00000000-0000-0000-0000-00000000000a'),
  ('practicas', '30000000-0000-0000-0000-00000000000a', '00000000-0000-0000-0000-00000000000a'),
  ('alias_alumno', 'a@up.edu.pe', '00000000-0000-0000-0000-00000000000a'),
  ('sesiones', '10000000-0000-0000-0000-00000000000b', '00000000-0000-0000-0000-00000000000b'),
  ('practicas', '30000000-0000-0000-0000-00000000000b', '00000000-0000-0000-0000-00000000000b'),
  ('alias_alumno', 'b@up.edu.pe', '00000000-0000-0000-0000-00000000000b'),
  ('sesiones', '10000000-0000-0000-0000-00000000000c', null);

-- El docente A apaga su interruptor.
select public.vaciar_datos_prueba('00000000-0000-0000-0000-00000000000a');

select pg_temp.comprobar(not exists (select 1 from public.sesiones where id = '10000000-0000-0000-0000-00000000000a'), 'se borra la sesión de A');
select pg_temp.comprobar(not exists (select 1 from public.turnos where id = '20000000-0000-0000-0000-00000000000a'), 'se borra el turno de A');
select pg_temp.comprobar((select count(*) from public.etiquetas) = 1, 'se borra solo la etiqueta de A');
select pg_temp.comprobar(not exists (select 1 from public.practicas where id = '30000000-0000-0000-0000-00000000000a'), 'se borra la práctica de A');
select pg_temp.comprobar(not exists (select 1 from public.alias_alumno where correo = 'a@up.edu.pe'), 'se borra el alias de A');
select pg_temp.comprobar(not exists (select 1 from public.sesiones where id = '10000000-0000-0000-0000-00000000000c'), 'se borra la fila vieja sin docente');

select pg_temp.comprobar(exists (select 1 from public.sesiones where id = '10000000-0000-0000-0000-00000000000b'), 'la sesión de B sigue');
select pg_temp.comprobar(exists (select 1 from public.turnos where id = '20000000-0000-0000-0000-00000000000b'), 'el turno de B sigue');
select pg_temp.comprobar(exists (select 1 from public.practicas where id = '30000000-0000-0000-0000-00000000000b'), 'la práctica de B sigue');
select pg_temp.comprobar(exists (select 1 from public.alias_alumno where correo = 'b@up.edu.pe'), 'el alias de B sigue');
select pg_temp.comprobar((select count(*) from public.datos_prueba) = 3, 'el registro de B sigue entero');
select pg_temp.comprobar(not exists (select 1 from public.datos_prueba where docente_id is distinct from '00000000-0000-0000-0000-00000000000b'), 'solo queda el registro de B');

-- Sin docente no borra nada.
do $$
begin
  perform public.vaciar_datos_prueba(null);
  raise exception 'Fallo: aceptó un docente vacío';
exception when raise_exception then
  if sqlerrm like 'Fallo:%' then raise; end if;
end;
$$;

rollback;

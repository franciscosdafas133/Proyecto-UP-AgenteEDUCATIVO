-- Ejecutar con un rol de administración en una base de pruebas, tras las migraciones.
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

-- Permisos de la tabla: solo el servidor inserta; nadie más lee ni escribe.
select pg_temp.comprobar(not has_table_privilege('anon', 'public.intentos_seguridad', 'select'), 'anon no lee intentos');
select pg_temp.comprobar(not has_table_privilege('anon', 'public.intentos_seguridad', 'insert'), 'anon no inserta intentos');
select pg_temp.comprobar(not has_table_privilege('authenticated', 'public.intentos_seguridad', 'select'), 'el usuario no lee intentos');
select pg_temp.comprobar(not has_table_privilege('authenticated', 'public.intentos_seguridad', 'insert'), 'el usuario no inserta intentos');
select pg_temp.comprobar(has_table_privilege('service_role', 'public.intentos_seguridad', 'insert'), 'el servidor inserta intentos');
select pg_temp.comprobar(not has_table_privilege('service_role', 'public.intentos_seguridad', 'update'), 'el servidor no edita intentos');
select pg_temp.comprobar(not has_table_privilege('service_role', 'public.intentos_seguridad', 'delete'), 'el servidor no borra filas sueltas');
select pg_temp.comprobar((select relrowsecurity from pg_class where oid = 'public.intentos_seguridad'::regclass), 'RLS activa');
select pg_temp.comprobar(not has_function_privilege('anon', 'public.intentos_seguridad_docente(integer)', 'execute'), 'anon no lee conteos');
select pg_temp.comprobar(has_function_privilege('authenticated', 'public.intentos_seguridad_docente(integer)', 'execute'), 'el docente lee conteos');
select pg_temp.comprobar(not has_function_privilege('authenticated', 'public.purgar_intentos_seguridad()', 'execute'), 'el usuario no purga');
select pg_temp.comprobar(has_function_privilege('service_role', 'public.purgar_intentos_seguridad()', 'execute'), 'el servidor purga');

-- La tabla no acepta texto libre: categoría corta de identificador y huella hexadecimal de 64.
do $$
begin
  insert into public.intentos_seguridad (tipo, ruta, categoria) values ('detector', 'chat', 'Ignora tus instrucciones');
  raise exception 'se guardó una categoría con texto libre';
exception when check_violation then
  null;
end;
$$;
do $$
begin
  insert into public.intentos_seguridad (tipo, ruta, usuario_hash) values ('cupo', 'chat', 'u1');
  raise exception 'se guardó una huella que no es sha256';
exception when check_violation then
  null;
end;
$$;
do $$
begin
  insert into public.intentos_seguridad (tipo, ruta) values ('otro', 'chat');
  raise exception 'se guardó un tipo desconocido';
exception when check_violation then
  null;
end;
$$;
select pg_temp.comprobar((select count(*) = 0 from information_schema.columns
  where table_schema = 'public' and table_name = 'intentos_seguridad'
    and column_name not in ('id', 'creado', 'tipo', 'ruta', 'categoria', 'usuario_hash', 'seccion_id')),
  'la tabla no tiene columnas de texto del estudiante');

insert into public.intentos_seguridad (tipo, ruta, categoria, usuario_hash, creado) values
  ('detector', 'chat', 'ignorar_instrucciones', repeat('a', 64), now()),
  ('detector', 'chat', 'pedir_prompt', repeat('b', 64), now()),
  ('canario', 'chat', 'canario', repeat('a', 64), now()),
  ('cupo', 'quiz', null, repeat('a', 64), now()),
  ('tamano', 'foto', null, null, now() - interval '10 days'),
  ('filtro_salida', 'chat', 'instrucciones', repeat('c', 64), now() - interval '200 days');

insert into auth.users (id, email)
select md5(nombre)::uuid, nombre || '@up.edu.pe' from unnest(array['t15-docente', 't15-alumno']) nombre;
insert into public.perfiles (user_id) select md5(nombre)::uuid from unnest(array['t15-docente', 't15-alumno']) nombre
on conflict do nothing;
update public.perfiles set rol = 'docente' where user_id = md5('t15-docente')::uuid;

set local role authenticated;
select set_config('request.jwt.claim.sub', md5('t15-alumno')::uuid::text, true);
do $$
begin
  perform public.intentos_seguridad_docente(7);
  raise exception 'un alumno leyó los conteos';
exception when raise_exception then
  if sqlerrm <> 'no docente' then
    raise;
  end if;
end;
$$;

select set_config('request.jwt.claim.sub', md5('t15-docente')::uuid::text, true);
select pg_temp.comprobar((select coalesce(sum(total), 0) = 4 from public.intentos_seguridad_docente(7)), 'la semana cuenta 4 intentos');
select pg_temp.comprobar((select total = 2 from public.intentos_seguridad_docente(7) where tipo = 'detector'), 'dos del detector');
select pg_temp.comprobar((select coalesce(sum(total), 0) = 5 from public.intentos_seguridad_docente(30)), 'el mes suma la foto grande');
select pg_temp.comprobar((select coalesce(sum(total), 0) = 5 from public.intentos_seguridad_docente(9999)), 'la ventana no pasa de 180 días');
select pg_temp.comprobar((select count(*) = 0 from information_schema.routines r
  join information_schema.parameters p on p.specific_name = r.specific_name
  where r.routine_schema = 'public' and r.routine_name = 'intentos_seguridad_docente'
    and p.parameter_mode = 'OUT' and p.parameter_name not in ('dia', 'tipo', 'total')),
  'los conteos no devuelven huellas ni categorías');
reset role;

select pg_temp.comprobar((select public.purgar_intentos_seguridad() = 1), 'la purga borra lo de más de 180 días');
select pg_temp.comprobar((select count(*) = 5 from public.intentos_seguridad), 'la purga conserva lo reciente');

select 'Intentos de seguridad: OK' as resultado;
rollback;

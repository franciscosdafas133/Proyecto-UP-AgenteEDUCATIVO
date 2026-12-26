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

select pg_temp.comprobar(not has_function_privilege('anon', 'public.reservar_uso_ruta(text)', 'execute'), 'anon no reserva cupo');
select pg_temp.comprobar(has_function_privilege('authenticated', 'public.reservar_uso_ruta(text)', 'execute'), 'el alumno reserva cupo');
select pg_temp.comprobar(not has_table_privilege('authenticated', 'public.uso_ruta', 'delete'), 'el alumno no borra su uso');
select pg_temp.comprobar(not has_table_privilege('authenticated', 'public.cupos_ruta', 'update'), 'el alumno no cambia los topes');

insert into auth.users (id, email)
select md5(nombre)::uuid, nombre || '@alum.up.edu.pe' from unnest(array['cupo-a', 'cupo-b']) nombre;

-- Tope bajo para la prueba.
update public.cupos_ruta set por_hora = 3 where ruta = 'foto';

set local role authenticated;
select set_config('request.jwt.claim.sub', md5('cupo-a')::uuid::text, true);
select pg_temp.comprobar(public.reservar_uso_ruta('foto'), 'primera foto');
select pg_temp.comprobar(public.reservar_uso_ruta('foto'), 'segunda foto');
select pg_temp.comprobar(public.reservar_uso_ruta('foto'), 'tercera foto');
select pg_temp.comprobar(not public.reservar_uso_ruta('foto'), 'la cuarta foto supera el tope');
select pg_temp.comprobar(public.reservar_uso_ruta('quiz'), 'el cupo del quiz es aparte');
select pg_temp.comprobar(public.reservar_uso_ruta('sugerencia'), 'el cupo de sugerencia es aparte');

do $$
begin
  perform public.reservar_uso_ruta('chat');
  raise exception 'se reservó una ruta sin cupo';
exception when invalid_parameter_value then
  null;
end;
$$;

select set_config('request.jwt.claim.sub', md5('cupo-b')::uuid::text, true);
select pg_temp.comprobar(public.reservar_uso_ruta('foto'), 'otro alumno tiene su propio cupo');

reset role;
-- Lo que salió de la ventana de una hora deja de contar.
update public.uso_ruta set creado = now() - interval '2 hours' where user_id = md5('cupo-a')::uuid and ruta = 'foto';
set local role authenticated;
select set_config('request.jwt.claim.sub', md5('cupo-a')::uuid::text, true);
select pg_temp.comprobar(public.reservar_uso_ruta('foto'), 'pasada la hora vuelve a haber cupo');
reset role;
select pg_temp.comprobar((select count(*) = 1 from public.uso_ruta where user_id = md5('cupo-a')::uuid and ruta = 'foto'),
  'los usos vencidos se borran');

select pg_temp.comprobar((select count(*) = 0 from pg_constraint where conname = 'foto_metricas_estado_check'
  and pg_get_constraintdef(oid) not ilike '%revisando%'), 'foto_metricas admite revisando');

delete from auth.users where id = md5('cupo-b')::uuid;
select pg_temp.comprobar((select count(*) = 0 from public.uso_ruta where user_id = md5('cupo-b')::uuid),
  'el uso se borra con la cuenta');

select 'Cupos por ruta: OK' as resultado;
rollback;

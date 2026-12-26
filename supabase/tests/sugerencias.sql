-- Ejecutar con un rol de administración en una base de pruebas, tras las migraciones.
-- Todo se revierte al terminar.

-- ---------- Deshacer y volver a aplicar ----------
create temp table funciones_sug as
select p.oid::regprocedure::text as firma, md5(p.prosrc) as cuerpo, p.proacl::text as permisos
from pg_proc p where p.pronamespace in ('public'::regnamespace, 'privado'::regnamespace);
-- Se niega si hay sugerencias guardadas. Los ERROR que salen aquí son los esperados.
insert into auth.users (id, email) values (md5('sug-reversion')::uuid, 'sug-reversion@alum.up.edu.pe');
insert into public.sugerencias (user_id, pantalla, texto) values (md5('sug-reversion')::uuid, 'chat', 'No me borres');
\set ON_ERROR_STOP off
\ir ../rollback/20261227100000_sugerencias.sql
\set ON_ERROR_STOP on
do $$
begin
  if to_regclass('public.sugerencias') is null
    or not exists (select 1 from public.sugerencias where user_id = md5('sug-reversion')::uuid) then
    raise exception 'Fallo: el rollback borró sugerencias guardadas';
  end if;
end;
$$;
delete from auth.users where id = md5('sug-reversion')::uuid;

\ir ../rollback/20261227100000_sugerencias.sql
do $$
begin
  if to_regclass('public.sugerencias') is not null
    or exists (select 1 from public.cupos_ruta where ruta = 'sugerencia')
    or exists (select 1 from pg_proc p where p.oid = 'privado.simulado_vaciar(uuid)'::regprocedure and p.prosrc like '%sugerencias%') then
    raise exception 'Fallo: el rollback de sugerencias dejó algo';
  end if;
end;
$$;
\ir ../migrations/20261227100000_sugerencias.sql
do $$
begin
  if exists (
    select 1 from funciones_sug a full join (
      select p.oid::regprocedure::text as firma, md5(p.prosrc) as cuerpo, p.proacl::text as permisos
      from pg_proc p where p.pronamespace in ('public'::regnamespace, 'privado'::regnamespace)
    ) b using (firma) where (a.cuerpo, a.permisos) is distinct from (b.cuerpo, b.permisos)) then
    raise exception 'Fallo: al volver a aplicar sugerencias cambió alguna función';
  end if;
end;
$$;
drop table funciones_sug;

begin;

create function pg_temp.comprobar(condicion boolean, caso text)
returns void language plpgsql as $$
begin
  if condicion is distinct from true then
    raise exception 'Fallo: %', caso;
  end if;
end;
$$;

-- RLS y permisos de tabla: sin acceso para anon ni authenticated; solo service_role lee e inserta.
select pg_temp.comprobar((select relrowsecurity from pg_class where oid = 'public.sugerencias'::regclass), 'RLS activa en sugerencias');
select pg_temp.comprobar(not exists (select 1 from pg_policies where schemaname = 'public' and tablename = 'sugerencias'), 'sin políticas abiertas');
select pg_temp.comprobar(not has_table_privilege('anon', 'public.sugerencias', 'select, insert, update, delete, truncate'), 'anon sin acceso a sugerencias');
select pg_temp.comprobar(not has_table_privilege('authenticated', 'public.sugerencias', 'select, insert, update, delete, truncate'), 'authenticated sin acceso a sugerencias');
select pg_temp.comprobar(has_table_privilege('service_role', 'public.sugerencias', 'select'), 'service_role lee sugerencias');
select pg_temp.comprobar(has_table_privilege('service_role', 'public.sugerencias', 'insert'), 'service_role inserta sugerencias');
select pg_temp.comprobar(not has_table_privilege('service_role', 'public.sugerencias', 'update'), 'service_role no edita sugerencias');
select pg_temp.comprobar(not has_table_privilege('service_role', 'public.sugerencias', 'delete'), 'service_role no borra sugerencias');

-- Tope en cupos_ruta: 10 por hora para «sugerencia».
select pg_temp.comprobar((select por_hora = 10 from public.cupos_ruta where ruta = 'sugerencia'), 'tope de sugerencia es 10 por hora');

-- Cuentas de prueba: tres alumnos y una docente.
insert into auth.users (id, email)
select md5(nombre)::uuid, nombre || '@alum.up.edu.pe'
from unnest(array['sug-a', 'sug-b', 'sug-c', 'sug-docente']) nombre;

insert into public.perfiles (user_id)
select md5(nombre)::uuid from unnest(array['sug-a', 'sug-b', 'sug-c', 'sug-docente']) nombre
on conflict do nothing;
update public.perfiles set rol = 'docente' where user_id = md5('sug-docente')::uuid;

-- Datos de contexto: curso, sesión y turno del alumno A; quiz del alumno B.
insert into public.cursos (id, nombre, version_material, fin_semestre)
values (md5('sug-curso')::uuid, 'Lenguaje prueba', 'v1', current_date + 30)
on conflict (id) do nothing;

insert into public.sesiones (id, user_id, curso_id)
values (md5('sug-sesion-a')::uuid, md5('sug-a')::uuid, md5('sug-curso')::uuid);

insert into public.turnos (id, sesion_id, rol, texto_anonimizado)
values (md5('sug-turno-a')::uuid, md5('sug-sesion-a')::uuid, 'user', 'Duda sobre la coma');

insert into public.quiz_intentos (id, user_id, curso_id, titulo, estado)
values (md5('sug-quiz-b')::uuid, md5('sug-b')::uuid, md5('sug-curso')::uuid, 'Quiz de prueba', '{}'::jsonb);

-- El servidor (service_role) guarda sugerencias válidas con user_id.
set local role service_role;
insert into public.sugerencias (id, user_id, pantalla, texto, turno_id, solicitud_clave)
values (md5('sug-fila-a')::uuid, md5('sug-a')::uuid, 'chat', 'El ejemplo no coincide con el manual.', md5('sug-turno-a')::uuid, repeat('a', 64));

insert into public.sugerencias (id, user_id, pantalla, texto, quiz_id, pregunta_id, tema)
values (md5('sug-fila-b')::uuid, md5('sug-b')::uuid, 'quiz', repeat('b', 1000), md5('sug-quiz-b')::uuid, 'coma-01', 'coma');

insert into public.sugerencias (id, user_id, pantalla, texto)
values (md5('sug-fila-c')::uuid, md5('sug-c')::uuid, 'repaso', 'Sugerencia de C');

-- user_id es obligatorio.
do $$
begin
  insert into public.sugerencias (pantalla, texto) values ('chat', 'Sin dueño');
  raise exception 'se guardó sugerencia sin user_id';
exception when not_null_violation then
  null;
end;
$$;

-- Dos envíos con la misma solicitud_clave chocan por unicidad (idempotencia).
do $$
begin
  insert into public.sugerencias (user_id, pantalla, texto, solicitud_clave)
  values (md5('sug-a')::uuid, 'chat', 'Duplicada', repeat('a', 64));
  raise exception 'se permitió guardar dos veces la misma solicitud';
exception when unique_violation then
  null;
end;
$$;

-- Restricciones de largo, texto vacío, pantalla, pregunta_id y solicitud_clave.
do $$
begin
  insert into public.sugerencias (user_id, pantalla, texto) values (md5('sug-a')::uuid, 'chat', '   ');
  raise exception 'se guardó texto vacío';
exception when check_violation then
  null;
end;
$$;

do $$
begin
  insert into public.sugerencias (user_id, pantalla, texto) values (md5('sug-a')::uuid, 'chat', repeat('x', 1001));
  raise exception 'se guardó texto de más de 1000 caracteres';
exception when check_violation then
  null;
end;
$$;

do $$
begin
  insert into public.sugerencias (user_id, pantalla, texto) values (md5('sug-a')::uuid, 'docente', 'No válida');
  raise exception 'se guardó pantalla desconocida';
exception when check_violation then
  null;
end;
$$;

do $$
begin
  insert into public.sugerencias (user_id, pantalla, texto, pregunta_id) values (md5('sug-a')::uuid, 'quiz', 'Mala pregunta', '   ');
  raise exception 'se guardó pregunta_id vacía';
exception when check_violation then
  null;
end;
$$;

do $$
begin
  insert into public.sugerencias (user_id, pantalla, texto, solicitud_clave) values (md5('sug-a')::uuid, 'chat', 'Clave mala', 'no-hex');
  raise exception 'se guardó solicitud_clave inválida';
exception when check_violation then
  null;
end;
$$;

-- El equipo (service_role / admin) lee las sugerencias guardadas.
select pg_temp.comprobar((select count(*) = 3 from public.sugerencias
  where id in (md5('sug-fila-a')::uuid, md5('sug-fila-b')::uuid, md5('sug-fila-c')::uuid)), 'el equipo lee las sugerencias');
reset role;

-- Un alumno NO puede leer ni escribir sugerencias (ni la suya ni la de otro).
set local role authenticated;
select set_config('request.jwt.claim.sub', md5('sug-a')::uuid::text, true);
do $$
begin
  perform count(*) from public.sugerencias where id = md5('sug-fila-a')::uuid;
  raise exception 'un alumno leyó su sugerencia';
exception when insufficient_privilege then
  null;
end;
$$;

do $$
begin
  perform count(*) from public.sugerencias where id = md5('sug-fila-b')::uuid;
  raise exception 'un alumno leyó la sugerencia de otro';
exception when insufficient_privilege then
  null;
end;
$$;

do $$
begin
  insert into public.sugerencias (user_id, pantalla, texto) values (md5('sug-a')::uuid, 'chat', 'Directo');
  raise exception 'un alumno insertó directo en sugerencias';
exception when insufficient_privilege then
  null;
end;
$$;

-- Otro alumno tampoco lee la sugerencia de sug-a.
select set_config('request.jwt.claim.sub', md5('sug-b')::uuid::text, true);
do $$
begin
  perform count(*) from public.sugerencias where id = md5('sug-fila-a')::uuid;
  raise exception 'otro alumno leyó la sugerencia de sug-a';
exception when insufficient_privilege then
  null;
end;
$$;

-- La docente tampoco lee ni escribe la tabla directamente.
select set_config('request.jwt.claim.sub', md5('sug-docente')::uuid::text, true);
do $$
begin
  perform count(*) from public.sugerencias;
  raise exception 'la docente leyó sugerencias directamente';
exception when insufficient_privilege then
  null;
end;
$$;

do $$
begin
  insert into public.sugerencias (user_id, pantalla, texto) values (md5('sug-docente')::uuid, 'chat', 'Directo docente');
  raise exception 'la docente insertó directo en sugerencias';
exception when insufficient_privilege then
  null;
end;
$$;

-- Tope de 10 por hora para «sugerencia» vía reservar_uso_ruta.
select set_config('request.jwt.claim.sub', md5('sug-a')::uuid::text, true);
do $$
declare
  i integer;
begin
  for i in 1..10 loop
    perform pg_temp.comprobar(public.reservar_uso_ruta('sugerencia'), 'sugerencia ' || i);
  end loop;
  perform pg_temp.comprobar(not public.reservar_uso_ruta('sugerencia'), 'la 11.a sugerencia supera el tope');
end;
$$;

select set_config('request.jwt.claim.sub', md5('sug-b')::uuid::text, true);
select pg_temp.comprobar(public.reservar_uso_ruta('sugerencia'), 'otro alumno tiene su propio tope de sugerencias');
reset role;

-- anon tampoco lee ni escribe.
set local role anon;
do $$
begin
  perform count(*) from public.sugerencias;
  raise exception 'anon leyó sugerencias';
exception when insufficient_privilege then
  null;
end;
$$;

do $$
begin
  insert into public.sugerencias (user_id, pantalla, texto) values (md5('sug-a')::uuid, 'chat', 'Anon');
  raise exception 'anon insertó en sugerencias';
exception when insufficient_privilege then
  null;
end;
$$;
reset role;

-- Si se borra un quiz o turno, la sugerencia se conserva (FK a null) con su pregunta_id.
delete from public.quiz_intentos where id = md5('sug-quiz-b')::uuid;
select pg_temp.comprobar((select quiz_id is null and pregunta_id = 'coma-01'
  from public.sugerencias where id = md5('sug-fila-b')::uuid), 'borrar el quiz conserva la sugerencia y pregunta_id');

delete from public.turnos where id = md5('sug-turno-a')::uuid;
select pg_temp.comprobar((select turno_id is null
  from public.sugerencias where id = md5('sug-fila-a')::uuid), 'borrar el turno conserva la sugerencia');

-- Al borrar una cuenta, desaparecen sus sugerencias (on delete cascade) y no se tocan las de otro.
delete from auth.users where id = md5('sug-a')::uuid;
select pg_temp.comprobar((select count(*) = 0 from public.sugerencias where user_id = md5('sug-a')::uuid),
  'borrar la cuenta borra sus sugerencias');
select pg_temp.comprobar((select count(*) = 2 from public.sugerencias where id in (md5('sug-fila-b')::uuid, md5('sug-fila-c')::uuid)),
  'borrar una cuenta no toca sugerencias ajenas');

-- Al vaciar una cuenta simulada desaparecen sus sugerencias y no se tocan las de otro.
select privado.simulado_vaciar(md5('sug-b')::uuid);
select pg_temp.comprobar((select count(*) = 0 from public.sugerencias where user_id = md5('sug-b')::uuid),
  'simulado_vaciar borra sus sugerencias');
select pg_temp.comprobar((select count(*) = 1 from public.sugerencias where id = md5('sug-fila-c')::uuid),
  'simulado_vaciar no toca sugerencias ajenas');

select 'Sugerencias: OK' as resultado;
rollback;

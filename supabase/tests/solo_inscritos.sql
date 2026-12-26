-- Solo para los inscritos: quién pasa y quién no, que nace apagado, que la lista vacía no cierra y que 30 entran a la vez.
-- Ejecutar con un rol de administración en una base de pruebas, tras las migraciones. Cuentas inventadas.

-- ---------- Deshacer y volver a aplicar ----------
-- Estos archivos traen su propio begin/commit.
\ir ../rollback/20261227110000_solo_inscritos.sql
do $$
begin
  if to_regprocedure('public.exigir_inscrito()') is not null or to_regprocedure('privado.solo_inscritos(boolean)') is not null
    or to_regclass('privado.acceso') is not null or to_regclass('privado.inscritos') is not null
    or (select rolconfig::text from pg_roles where rolname = 'authenticator') like '%db_pre_request%' then
    raise exception 'Fallo: el rollback dejó algo';
  end if;
end;
$$;

-- Si la API ya ejecuta otra función antes de cada pedido, la migración se detiene y no deja nada.
-- Aquí los errores son lo esperado: su commit final deshace todo.
alter role authenticator set pgrst.db_pre_request = 'public.otra_funcion';
\set ON_ERROR_STOP off
\ir ../migrations/20261227110000_solo_inscritos.sql
\set ON_ERROR_STOP on
do $$
begin
  if to_regclass('privado.acceso') is not null
    or not exists (select 1 from pg_roles where rolname = 'authenticator' and 'pgrst.db_pre_request=public.otra_funcion' = any (rolconfig)) then
    raise exception 'Fallo: la migración pisa la función que ya ejecuta la API';
  end if;
end;
$$;
-- Un valor vacío no es otra función: se aplica.
alter role authenticator set pgrst.db_pre_request = '';

-- Volver a aplicarla no falla ni apaga lo encendido.
\ir ../migrations/20261227110000_solo_inscritos.sql
select privado.solo_inscritos(true);
\ir ../migrations/20261227110000_solo_inscritos.sql
do $$
begin
  if (select solo_inscritos from privado.acceso) is not true then
    raise exception 'Fallo: volver a aplicar la migración apagó el control';
  end if;
end;
$$;
\ir ../rollback/20261227110000_solo_inscritos.sql
\ir ../migrations/20261227110000_solo_inscritos.sql

begin;

create function pg_temp.comprobar(condicion boolean, caso text)
returns void language plpgsql as $$
begin
  if condicion is distinct from true then
    raise exception 'Fallo: %', caso;
  end if;
end;
$$;

-- Lo que hace la API con un pedido directo: toma el rol, ejecuta la función configurada en «authenticator» y después la orden.
-- «entro» y «proveedores» son lo que dice el token de cómo se abrió la sesión. Devuelve «pasa» o el error.
create function pg_temp.api(cuenta text, orden text default 'select 1', rol text default 'authenticated',
  entro text default 'oauth', proveedores text default '["google"]')
returns text language plpgsql as $$
declare
  previa text := (select split_part(c, '=', 2) from pg_roles r, unnest(r.rolconfig) c
    where r.rolname = 'authenticator' and c like 'pgrst.db_pre_request=%');
begin
  perform set_config('request.jwt.claim.sub', coalesce(md5(cuenta)::uuid::text, ''), true);
  perform set_config('request.jwt.claims', format('{"amr": [{"method": "%s", "timestamp": 1}], "app_metadata": {"providers": %s}}', entro, proveedores), true);
  execute format('set local role %I', rol);
  execute format('select %s()', previa);
  execute orden;
  reset role;
  return 'pasa';
exception when others then
  reset role;
  return sqlstate || ' ' || sqlerrm;
end;
$$;

-- Cuentas: el nombre dice por qué pasa.
insert into privado.docentes_correo values ('si-docente@up.edu.pe'), ('si-docente-sin-google@up.edu.pe'), ('si-docente-otro@up.edu.pe');
insert into auth.users (id, email)
select md5(n)::uuid, n || '@alum.up.edu.pe' from unnest(array['si-inscrito', 'si-pegado', 'si-ajeno', 'si-demo', 'si-ensayo', 'si-google', 'si-cambiado', 'si-sin-google', 'si-dos', 'si-dos-listas', 'si-sin-comprobar']) n
union all select md5(n)::uuid, n || '@up.edu.pe' from unnest(array['si-docente', 'si-docente-tarde', 'si-desarrolla', 'si-probador', 'si-docente-sin-google', 'si-docente-otro']) n;
-- Tienen Google todas menos tres: la de demostración, si-sin-google y si-docente-sin-google. El de si-docente-otro no está en la lista.
insert into auth.identities (user_id, provider, identity_data)
select id, 'google', jsonb_build_object('email', case email
  when 'si-inscrito@alum.up.edu.pe' then '  SI-Inscrito@ALUM.up.edu.pe ' when 'si-google@alum.up.edu.pe' then 'SI-Otro-Correo@alum.up.edu.pe'
  when 'si-docente-otro@up.edu.pe' then 'si-nadie@up.edu.pe' else email end)
from auth.users where email like 'si-%' and email not in ('si-docente-sin-google@up.edu.pe', 'si-demo@alum.up.edu.pe', 'si-sin-google@alum.up.edu.pe');
-- El correo de la cuenta es de alguien del equipo; el de Google, no.
update auth.users set email = 'si-desarrolla@up.edu.pe' where id = md5('si-cambiado')::uuid;
insert into auth.identities (user_id, provider, identity_data) values
  (md5('si-sin-google')::uuid, 'email', '{"email": "si-sin-google@alum.up.edu.pe", "email_verified": false}'),
  (md5('si-dos')::uuid, 'google', '{"email": "si-nadie@alum.up.edu.pe"}'),
  (md5('si-dos-listas')::uuid, 'google', '{"email": "si-desarrolla@up.edu.pe", "email_verified": true}'),
  -- Una identidad que no es de Google no prueba de quién es el correo.
  (md5('si-ajeno')::uuid, 'email', '{"email": "si-inscrito@alum.up.edu.pe"}');
update auth.identities set identity_data = identity_data || '{"email_verified": false}' where user_id = md5('si-sin-comprobar')::uuid;
update public.perfiles set es_demo = true where user_id = md5('si-demo')::uuid;
insert into public.cursos (id, nombre, version_material, fin_semestre) values (md5('si-curso')::uuid, 'Curso inventado', 'x', current_date);
insert into public.secciones (id, curso_id, nombre, docente_id) values (md5('si-a')::uuid, md5('si-curso')::uuid, 'A', md5('si-docente')::uuid);

create temp table cuentas as select unnest(array['si-inscrito', 'si-pegado', 'si-ajeno', 'si-demo', 'si-ensayo', 'si-google',
  'si-cambiado', 'si-sin-google', 'si-dos', 'si-dos-listas', 'si-sin-comprobar', 'si-docente', 'si-docente-tarde', 'si-docente-sin-google',
  'si-docente-otro', 'si-desarrolla', 'si-probador']) as cuenta;
-- Las que pasan con el control encendido si entran con Google.
create temp table pasan as select cuenta from cuentas
where cuenta not in ('si-ajeno', 'si-cambiado', 'si-sin-google', 'si-dos', 'si-sin-comprobar', 'si-docente-sin-google', 'si-docente-otro');
-- Otras sesiones: con contraseña, con un código o enlace, y con un proveedor que no es Google.
create temp table sesiones_sin_google (entro text, proveedores text);
insert into sesiones_sin_google values ('password', '["email", "google"]'), ('otp', '["email", "google"]'), ('magiclink', '["google"]'),
  ('oauth', '["email"]'), ('oauth', '["google", "github"]');

-- ---------- Apagado o con la lista vacía: igual que hoy ----------
delete from public.matriculas;
select pg_temp.comprobar((select not solo_inscritos from privado.acceso), 'nace apagado');
insert into public.matriculas (seccion_id, correo) values (md5('si-a')::uuid, 'si-inscrito@alum.up.edu.pe');
select pg_temp.comprobar((select bool_and(pg_temp.api(cuenta) = 'pasa') from cuentas), 'apagado pasan todos, aunque haya lista');
select pg_temp.comprobar((select bool_and(pg_temp.api(cuenta, entro => s.entro, proveedores => s.proveedores) = 'pasa') from cuentas, sesiones_sin_google s),
  'apagado da igual cómo entraron');

delete from public.matriculas;
insert into public.matriculas (seccion_id, correo) values (md5('si-a')::uuid, 'si-demo@alum.up.edu.pe');
select pg_temp.comprobar(privado.solo_inscritos(true) like 'Encendido, pero la lista está vacía%', 'encender avisa que la lista está vacía');
select pg_temp.comprobar((select bool_and(pg_temp.api(cuenta) = 'pasa') from cuentas), 'con solo cuentas de demostración en la lista pasan todos');

-- ---------- Encendido ----------
insert into public.matriculas (seccion_id, correo) values
  (md5('si-a')::uuid, 'si-inscrito@alum.up.edu.pe'),
  (md5('si-a')::uuid, U&'si-pegado@alum.up.edu.pe\00A0\0009'),
  (md5('si-a')::uuid, 'si-otro-correo@alum.up.edu.pe'),
  (md5('si-a')::uuid, 'si-sin-google@alum.up.edu.pe'),
  (md5('si-a')::uuid, 'si-dos@alum.up.edu.pe'),
  (md5('si-a')::uuid, 'si-dos-listas@alum.up.edu.pe'),
  (md5('si-a')::uuid, 'si-sin-comprobar@alum.up.edu.pe');
insert into privado.docentes_correo values (' SI-Docente-Tarde@up.edu.pe');
insert into privado.equipo_correo values ('si-desarrolla@up.edu.pe');
insert into privado.probador_correo values ('si-probador@up.edu.pe');
insert into public.prueba_config (momento, codigo_sal, codigo_hash, seccion_id, ensayo_correos, encuesta, encuesta_version)
values ('entrada', 'sal-inventada-0001', repeat('a', 64), md5('si-a')::uuid, array[' SI-Ensayo@alum.up.edu.pe'], '{"preguntas": []}', 'h1')
on conflict (momento) do update set ensayo_correos = excluded.ensayo_correos;
select pg_temp.comprobar(privado.solo_inscritos(true) like 'Encendido: entran los 7 inscritos%', 'encender dice cuántos hay');
do $$
declare
  c record;
begin
  for c in select cuenta, pg_temp.api(cuenta) as da from cuentas loop
    perform pg_temp.comprobar(c.da = case when c.cuenta in (select p.cuenta from pasan p) then 'pasa' else '42501 no inscrito' end, c.cuenta || ' dio «' || c.da || '»');
  end loop;
end;
$$;
-- La lista exige haber entrado con Google: con otra sesión solo pasa la cuenta de demostración.
select pg_temp.comprobar(pg_temp.api(cuenta, entro => s.entro, proveedores => s.proveedores) = case cuenta when 'si-demo' then 'pasa' else '42501 no inscrito' end,
  cuenta || ' con ' || s.entro || ' y ' || s.proveedores) from cuentas, sesiones_sin_google s;
select pg_temp.comprobar(pg_temp.api('si-inscrito', proveedores => '["email", "google"]') = 'pasa', 'con Google pasa aunque la cuenta tenga también contraseña');
-- Un token sin esos datos no da otro error: no pasa encendido y pasa apagado.
create function pg_temp.con_claims(valor text, cuenta text default 'si-inscrito') returns text language plpgsql as $$
begin
  perform set_config('request.jwt.claim.sub', md5(cuenta)::uuid::text, true);
  if valor is null then
    reset request.jwt.claims;
  else
    perform set_config('request.jwt.claims', valor, true);
  end if;
  set local role authenticated;
  perform public.exigir_inscrito();
  reset role;
  return 'pasa';
exception when others then
  reset role;
  return sqlstate || ' ' || sqlerrm;
end;
$$;
create temp table tokens (valor text);
insert into tokens values (null), (''), ('null'), ('{}'), ('{"amr": null}'), ('{"amr": []}'), ('{"amr": ["oauth"]}'), ('{"amr": [{"method": "oauth"}]}'),
  ('{"user_metadata": {"amr": [{"method": "oauth"}], "providers": ["google"]}}');
select pg_temp.comprobar(pg_temp.con_claims(valor) = '42501 no inscrito' and pg_temp.con_claims(valor, 'si-demo') = 'pasa',
  'encendido, con el token ' || coalesce(valor, 'ausente')) from tokens;
update privado.acceso set solo_inscritos = false where true;
select pg_temp.comprobar(pg_temp.con_claims(valor) = 'pasa', 'apagado, con el token ' || coalesce(valor, 'ausente')) from tokens;
update privado.acceso set solo_inscritos = true where true;
select pg_temp.comprobar(pg_temp.api(null) = '42501 no inscrito', 'un token sin cuenta no pasa');
select pg_temp.comprobar(pg_temp.api(null, rol => 'service_role') = 'pasa' and pg_temp.api(null, rol => 'anon') = 'pasa',
  'el servidor y los pedidos sin sesión siguen igual que hoy');

-- Llamando directo a la base: ninguna orden que hoy le sirve a un alumno llega a ejecutarse.
do $$
declare
  orden text;
begin
  foreach orden in array array[
    'select * from public.perfiles', 'select * from public.cursos', 'select * from public.sesiones', 'select * from public.turnos',
    'select * from public.matriculas', 'select public.reservar_uso()', $q$select public.reservar_uso_ruta('quiz')$q$,
    'select public.leer_prueba(gen_random_uuid())', 'select public.simulado_acceso()', 'select public.exigir_inscrito()',
    $q$insert into public.sesiones (id, user_id, curso_id) values (gen_random_uuid(), md5('si-ajeno')::uuid, md5('si-curso')::uuid)$q$,
    $q$update public.perfiles set consentimiento_en = now() where user_id = md5('si-ajeno')::uuid$q$
  ] loop
    perform pg_temp.comprobar(pg_temp.api('si-ajeno', orden) = '42501 no inscrito', 'quien no está puede: ' || orden);
  end loop;
end;
$$;
select pg_temp.comprobar(pg_temp.api('si-inscrito', 'select public.reservar_uso()') = 'pasa'
  and pg_temp.api('si-inscrito', $q$insert into public.sesiones (id, user_id, curso_id) values (gen_random_uuid(), md5('si-inscrito')::uuid, md5('si-curso')::uuid)$q$) = 'pasa',
  'el inscrito usa todo');

-- Nadie enciende, apaga ni lee la lista desde la API.
do $$
declare
  rol text;
  orden text;
begin
  foreach rol in array array['anon', 'authenticated', 'service_role'] loop
    foreach orden in array array['select privado.solo_inscritos(false)', 'select * from privado.acceso', 'select * from privado.inscritos',
      'update privado.acceso set solo_inscritos = false'] loop
      perform pg_temp.comprobar(pg_temp.api('si-inscrito', orden, rol) like '42501 permission denied%', rol || ' puede: ' || orden);
    end loop;
  end loop;
end;
$$;

-- Agregar el correo abre en el momento; quitarlo cierra; apagar abre a todos.
insert into public.matriculas (seccion_id, correo) values (md5('si-a')::uuid, 'si-ajeno@alum.up.edu.pe');
select pg_temp.comprobar(pg_temp.api('si-ajeno') = 'pasa', 'al agregar su correo entra');
delete from public.matriculas where correo = 'si-ajeno@alum.up.edu.pe';
select pg_temp.comprobar(pg_temp.api('si-ajeno') = '42501 no inscrito', 'al quitarlo deja de entrar');
select pg_temp.comprobar(privado.solo_inscritos(false) like 'Apagado%' and pg_temp.api('si-ajeno') = 'pasa', 'apagado entra otra vez');

rollback;

-- ---------- 30 inscritos a la vez ----------
-- Cada uno con su propia conexión: por eso estas cuentas se guardan y al final se borran.
insert into auth.users (id, email) select md5('si-' || n)::uuid, 'si-' || n || '@alum.up.edu.pe' from generate_series(1, 30) n
union all select md5('si-docente')::uuid, 'si-docente@up.edu.pe';
insert into auth.identities (user_id, provider, identity_data)
select id, 'google', jsonb_build_object('email', email) from auth.users where email like 'si-%';
insert into public.cursos (id, nombre, version_material, fin_semestre) values (md5('si-curso')::uuid, 'Curso inventado', 'x', current_date);
insert into public.secciones (id, curso_id, nombre, docente_id) values (md5('si-a')::uuid, md5('si-curso')::uuid, 'A', md5('si-docente')::uuid);
insert into public.matriculas (seccion_id, correo) select md5('si-a')::uuid, 'si-' || n || '@alum.up.edu.pe' from generate_series(1, 500) n;
select privado.solo_inscritos(true);
create table privado.si_ingresos (alumno integer, demora interval);
\! for i in $(seq 30); do psql -X -q -v ON_ERROR_STOP=1 -c "begin; select set_config('request.jwt.claim.sub', md5('si-' || $i)::uuid::text, true), set_config('request.jwt.claims', '{\"amr\": [{\"method\": \"oauth\"}], \"app_metadata\": {\"providers\": [\"google\"]}}', true); set local role authenticated; select public.exigir_inscrito(); reset role; insert into privado.si_ingresos values ($i, clock_timestamp() - now()); commit;" >/dev/null & done; wait
create temp table resultado as select count(*) as total, max(demora) as peor from privado.si_ingresos;
drop table privado.si_ingresos;
select privado.solo_inscritos(false);
delete from public.secciones where id = md5('si-a')::uuid;
delete from public.cursos where id = md5('si-curso')::uuid;
delete from auth.users where email like 'si-%';
do $$
begin
  if (select total <> 30 or peor > interval '1 second' from resultado) then
    raise exception 'Fallo: de 30 a la vez entraron % y el más lento esperó %', (select total from resultado), (select peor from resultado);
  end if;
  raise warning 'Tiempo con 30 inscritos a la vez: el más lento, %', (select peor from resultado);
end;
$$;

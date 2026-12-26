-- Vista del desarrollador: quién entra, qué lee cada quien, marcas, totales y la sala docente sin texto de alumnos.
-- Ejecutar con un rol de administración en una base de pruebas, tras las migraciones. Cuentas y textos inventados.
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

-- Deja la sesión como la de esa cuenta, con el token que daría Supabase según cómo entró.
create function pg_temp.entra(cuenta text, metodo text, proveedores text default '["google"]')
returns void language plpgsql as $$
begin
  perform set_config('request.jwt.claim.sub', md5(cuenta)::uuid::text, true);
  perform set_config('request.jwt.claims', format(
    '{"sub": "%s", "role": "authenticated", "amr": [{"method": "%s", "timestamp": 1}], "app_metadata": {"provider": "google", "providers": %s}, "user_metadata": {"amr": [{"method": "oauth"}], "providers": ["google"]}}',
    md5(cuenta)::uuid, metodo, proveedores), true);
end;
$$;

insert into auth.users (id, email)
select md5(n)::uuid, n || '@alum.up.edu.pe' from unnest(array['vd-ana', 'vd-beto', 'vd-ajeno', 'vd-demo', 'vd-1', 'vd-2', 'vd-3', 'vd-4', 'vd-suplanta', 'vd-sin-google', 'vd-solo-email', 'vd-equipo-otro', 'vd-mixta', 'vd-nulo', 'vd-dos-equipo']) n
union all select md5(n)::uuid, n || '@up.edu.pe' from unnest(array['vd-equipo', 'vd-docente', 'vd-otra']) n;
-- Cuentas que cambiaron su auth.users.email por uno de la lista sin tener esa identidad de Google.
update auth.users set email = 'vd-equipo-libre@up.edu.pe' where id = md5('vd-suplanta')::uuid;
update auth.users set email = 'vd-equipo-sin-google@up.edu.pe' where id = md5('vd-sin-google')::uuid;
update auth.users set email = 'vd-equipo-email@up.edu.pe' where id = md5('vd-solo-email')::uuid;
insert into auth.identities (user_id, provider, identity_data)
select id, 'google', jsonb_build_object('email', email)
from auth.users where id in (md5('vd-ana')::uuid, md5('vd-beto')::uuid, md5('vd-equipo')::uuid, md5('vd-docente')::uuid, md5('vd-otra')::uuid)
union all values
  (md5('vd-suplanta')::uuid, 'google', '{"email": "vd-suplanta@alum.up.edu.pe"}'::jsonb),
  (md5('vd-solo-email')::uuid, 'email', '{"email": "vd-equipo-email@up.edu.pe"}'::jsonb),
  (md5('vd-equipo-otro')::uuid, 'google', '{"email": " VD-Equipo-Otro@up.edu.pe "}'::jsonb),
  (md5('vd-mixta')::uuid, 'google', '{"email": "vd-equipo@up.edu.pe"}'::jsonb),
  (md5('vd-mixta')::uuid, 'google', '{"email": "vd-mixta@alum.up.edu.pe"}'::jsonb),
  (md5('vd-nulo')::uuid, 'google', '{"email": "vd-equipo@up.edu.pe"}'::jsonb),
  (md5('vd-nulo')::uuid, 'google', '{}'::jsonb),
  (md5('vd-dos-equipo')::uuid, 'google', '{"email": "vd-equipo@up.edu.pe"}'::jsonb),
  (md5('vd-dos-equipo')::uuid, 'google', '{"email": "vd-equipo-otro@up.edu.pe"}'::jsonb);
update public.perfiles set es_demo = true where user_id = md5('vd-demo')::uuid;
update public.perfiles set rol = 'docente' where user_id in (md5('vd-docente')::uuid, md5('vd-otra')::uuid);
insert into privado.equipo_correo (correo) values
  ('vd-equipo@up.edu.pe'), ('vd-equipo-libre@up.edu.pe'), ('vd-equipo-sin-google@up.edu.pe'),
  ('vd-equipo-email@up.edu.pe'), ('vd-equipo-otro@up.edu.pe');
select pg_temp.rechaza($q$ insert into privado.equipo_correo values (' VD-Equipo@up.edu.pe ') $q$, '%equipo_correo_correo_check%', 'la lista exige el correo en minúsculas y sin espacios');

insert into public.cursos (id, nombre, version_material, fin_semestre) values (md5('vd-curso')::uuid, 'Curso inventado', 'x', current_date);
insert into public.secciones (id, curso_id, nombre, docente_id) values
  (md5('vd-sec')::uuid, md5('vd-curso')::uuid, 'A', md5('vd-docente')::uuid),
  (md5('vd-sec-otra')::uuid, md5('vd-curso')::uuid, 'B', md5('vd-otra')::uuid);
insert into public.matriculas (seccion_id, correo) values
  (md5('vd-sec')::uuid, 'vd-ana@alum.up.edu.pe'), (md5('vd-sec')::uuid, 'vd-beto@alum.up.edu.pe'),
  (md5('vd-sec-otra')::uuid, 'vd-ajeno@alum.up.edu.pe');

insert into public.sesiones (id, curso_id, user_id)
select md5('s-' || n)::uuid, md5('vd-curso')::uuid, md5(n)::uuid from unnest(array['vd-ana', 'vd-beto', 'vd-ajeno', 'vd-demo', 'vd-equipo']) n;
insert into public.turnos (id, sesion_id, rol, texto_anonimizado, creado, version)
select md5('p-' || n)::uuid, md5('s-' || n)::uuid, 'user', 'SECRETO de ' || n, now() - interval '2 minutes', null
from unnest(array['vd-ana', 'vd-beto', 'vd-ajeno', 'vd-demo', 'vd-equipo']) n
union all
select md5('r-' || n)::uuid, md5('s-' || n)::uuid, 'assistant', 'Respuesta a ' || n, now() - interval '1 minute', 'abc1234 agente'
from unnest(array['vd-ana', 'vd-beto', 'vd-ajeno', 'vd-demo', 'vd-equipo']) n;
insert into public.etiquetas (turno_id, tipo_error, detalle) values (md5('p-vd-ana')::uuid, 'Acentuación', 'SECRETO sin tilde');
insert into public.pruebas (sesion_id, estado) values (md5('s-vd-ana')::uuid, '{"tema": "SECRETO"}');

insert into public.practica_bancos (id, curso_id, tema, huella, contenido) values (md5('vd-banco')::uuid, md5('vd-curso')::uuid, 'coma', 'vd',
  '{"casos": [{"principal": {"pregunta": "¿Uno?"}}, {"principal": {"pregunta": "¿Dos?"}}], "cierre": {"pregunta": "¿Cierre?"}}');
-- Ana terminó. Beto resolvió el primero, vio el segundo y se fue sin hacer nada en él. vd-1 se quedó en el primero con la ayuda 4.
insert into public.practicas (id, user_id, curso_id, tema, banco_id, estado, terminado)
select md5('pr-' || n)::uuid, md5(n)::uuid, md5('vd-curso')::uuid, 'coma', md5('vd-banco')::uuid, e::jsonb, t
from (values ('vd-ana', '{"caso": 1, "fase": "fin", "nivel": 0, "listo": false}', true),
  ('vd-beto', '{"caso": 1, "fase": "principal", "nivel": 0, "listo": false}', false),
  ('vd-1', '{"caso": 0, "fase": "principal", "nivel": 4, "listo": false}', false),
  ('vd-demo', '{"caso": 0, "fase": "principal", "nivel": 0, "listo": false}', false)) v(n, e, t);
insert into public.practica_eventos (practica_id, fase, caso, accion, nivel, resultado, texto_anonimizado)
select md5('pr-' || n)::uuid, f, c, a, nivel, r, 'SECRETO de práctica'
from (values ('vd-ana', 'principal', 0, 'responder', 2, 'construida'), ('vd-ana', 'principal', 1, 'saltar', 0, 'para_repasar'),
  ('vd-ana', 'cierre', 1, 'responder', 0, 'un_valor_nuevo'), ('vd-beto', 'principal', 0, 'responder', 0, 'construida'),
  ('vd-1', 'principal', 0, 'ayuda', 4, null), ('vd-demo', 'principal', 0, 'iniciar', 0, null)) v(n, f, c, a, nivel, r);

insert into public.quiz_intentos (user_id, curso_id, titulo, terminado, estado)
select md5(n)::uuid, md5('vd-curso')::uuid, 'Quiz', true, jsonb_build_object(
  'vistas', '[{"id": "q-1", "enunciado": "Pregunta inventada", "texto": "Texto"}, {"id": "q-2", "enunciado": "Abierta", "texto": ""}]'::jsonb,
  'respuestas', r::jsonb,
  'resultados', jsonb_build_array(jsonb_build_object('id', 'q-1', 'tema', 'coma', 'formato', 'eleccion', 'tipoError', 'x', 'puntos', p, 'maximo', 2),
    '{"id": "q-2", "tema": "coma", "formato": "redaccion", "tipoError": "x", "puntos": 0, "maximo": 5, "pendiente": "redaccion"}'::jsonb))
from (values ('vd-ana', '{"q-1": {"r": "SECRETO"}}', 2), ('vd-beto', '{"q-1": {"r": "b"}}', 1), ('vd-1', '{"q-1": {"r": " "}}', 0),
  ('vd-demo', '{"q-1": {"r": "a"}}', 2)) v(n, r, p);
insert into public.quiz_intentos (user_id, curso_id, titulo, terminado, estado)
values (md5('vd-2')::uuid, md5('vd-curso')::uuid, 'Sin entregar', false, '{"resultados": null, "vistas": [], "respuestas": {}}');

insert into public.prueba_config (momento, codigo_sal, codigo_hash, seccion_id, encuesta, encuesta_version) values ('entrada', 'sal-inventada-0001', repeat('a', 64), md5('vd-sec')::uuid,
  '{"preguntas": [{"id": "h1", "parte": "Hábitos", "tipo": "opcion", "consigna": "¿Lees?", "opciones": [{"id": "si", "texto": "Sí"}, {"id": "no", "texto": "No"}]}]}', 'h1');
insert into public.prueba_formas (momento, forma, version, contenido) values ('entrada', 'A', 'v', '{}');
insert into public.prueba_intentos (momento, user_id, forma, forma_version, encuesta_version, encuesta, entregado, encuesta_entregada, de_prueba)
select 'entrada', md5(n)::uuid, 'A', 'v', 'h1', e::jsonb, now(), case when f then now() end, d
from (values ('vd-ana', '{"h1": "si", "h2": ["x", "y"]}', true, false), ('vd-beto', '{"h1": "si", "h2": ["x"]}', true, false),
  ('vd-1', '{"h1": "no"}', true, false), ('vd-2', '{"h1": "si"}', true, false), ('vd-3', '{"h1": "no"}', false, false),
  ('vd-equipo', '{"h1": "no"}', true, true)) v(n, e, f, d);

-- ---------- Quién no entra ----------
create temp table lecturas (orden text);
insert into lecturas values ('select * from public.equipo_turnos()'), ('select * from public.equipo_turnos(false, md5(''s-vd-ana'')::uuid)'),
  ('select * from public.equipo_marcadas()'), ('select * from public.equipo_encuesta()'), ('select * from public.equipo_entregas()'),
  ('select * from public.equipo_practica()'), ('select * from public.equipo_quiz()'),
  ('select public.equipo_marcar(md5(''r-vd-ana'')::uuid, ''tutor'')'), ('select public.validar_etiqueta(md5(''p-vd-ana'')::uuid, true)');
-- Lo que tendría texto de un alumno para una docente: ninguna firma se puede llamar.
create temp table cerradas (orden text);
insert into cerradas
select format('select * from public.%s(%s)', p.proname, (select string_agg('null::' || format_type(a, null), ', ') from unnest(p.proargtypes) a))
from pg_proc p where p.pronamespace = 'public'::regnamespace
  and p.proname in ('turnos_docente', 'pruebas_docente', 'practicas_docente', 'conversaciones_docente', 'hilo_docente', 'sala_docente');
select pg_temp.comprobar((select count(*) = 11 from cerradas), 'están todas las firmas de la sala');
grant select on lecturas, cerradas to anon, authenticated;

set local role authenticated;
do $$
declare
  quien record;
  l record;
begin
  for quien in select * from (values
    ('vd-ana', 'oauth', '["google"]', 'un alumno'), ('vd-docente', 'oauth', '["google"]', 'una docente'),
    ('vd-otra', 'oauth', '["google"]', 'la docente de otra sección'),
    ('vd-equipo', 'password', '["email", "google"]', 'el equipo con contraseña'),
    ('vd-equipo', 'magiclink', '["google"]', 'el equipo con un enlace por correo'),
    ('vd-equipo', 'oauth', '["email"]', 'el equipo sin Google en su cuenta'),
    ('vd-equipo', 'oauth', '["google", "github"]', 'el equipo con otro proveedor'),
    ('vd-suplanta', 'oauth', '["google"]', 'correo cambiado al de la lista con otra identidad de Google'),
    ('vd-sin-google', 'oauth', '["google"]', 'correo de la lista sin identidad de Google'),
    ('vd-solo-email', 'oauth', '["google"]', 'correo de la lista solo con identidad de correo'),
    ('vd-mixta', 'oauth', '["google"]', 'dos identidades de Google, una ajena'),
    ('vd-nulo', 'oauth', '["google"]', 'una identidad de Google sin correo')) v(cuenta, metodo, proveedores, nombre) loop
    perform pg_temp.entra(quien.cuenta, quien.metodo, quien.proveedores);
    perform pg_temp.comprobar(not public.es_equipo(), quien.nombre || ' no es del equipo');
    for l in select orden from lecturas loop
      perform pg_temp.rechaza(l.orden, 'no equipo', quien.nombre || ': ' || l.orden);
    end loop;
    for l in select orden from cerradas loop
      perform pg_temp.rechaza(l.orden, 'permission denied for function%', quien.nombre || ': ' || l.orden);
    end loop;
  end loop;
  -- Un token sin esos datos tampoco pasa.
  perform set_config('request.jwt.claims', '', true);
  perform pg_temp.comprobar(not public.es_equipo(), 'sin datos en el token no hay permiso');
end;
$$;
reset role;

set local role anon;
do $$
declare
  l record;
begin
  perform pg_temp.rechaza('select public.es_equipo()', 'permission denied for function%', 'anónimo: es_equipo');
  for l in select orden from lecturas union all select orden from cerradas loop
    perform pg_temp.rechaza(l.orden, 'permission denied for function%', 'anónimo: ' || l.orden);
  end loop;
end;
$$;
reset role;

do $$
declare
  t text;
  r text;
begin
  foreach r in array array['anon', 'authenticated', 'service_role'] loop
    foreach t in array array['equipo_correo', 'equipo_alumnos', 'equipo_marcas', 'equipo_cuentas'] loop
      perform pg_temp.comprobar(not has_table_privilege(r, 'privado.' || t, 'select, insert, update, delete, truncate'), format('%s no toca privado.%s', r, t));
    end loop;
    perform pg_temp.comprobar(not has_function_privilege(r, 'privado.es_equipo()', 'execute')
      and not has_function_privilege(r, 'privado.equipo_entrar()', 'execute'), r || ' no llama a las funciones internas');
  end loop;
end;
$$;

-- Las tablas: la docente no lee nada de un alumno y el alumno solo lo suyo.
set local role authenticated;
select pg_temp.entra('vd-docente', 'oauth');
select pg_temp.comprobar((select count(*) from public.turnos) + (select count(*) from public.sesiones)
  + (select count(*) from public.practicas) + (select count(*) from public.practica_eventos)
  + (select count(*) from public.etiquetas) + (select count(*) from public.pruebas) = 0, 'la docente no lee las tablas');
select pg_temp.rechaza('select * from public.quiz_intentos', 'permission denied%', 'la docente no lee los quizzes');
select pg_temp.rechaza('select * from public.prueba_intentos', 'permission denied%', 'la docente no lee la encuesta');
-- Lo que sigue abierto para ella no trae texto de nadie.
select pg_temp.comprobar(not exists (
  select 1 from (select to_jsonb(f)::text as fila from public.quiz_practico_docente() f
    union all select to_jsonb(f)::text from public.fotos_docente() f union all select to_jsonb(f)::text from public.foto_errores_docente() f
    union all select to_jsonb(f)::text from public.activos_quiz_docente() f union all select to_jsonb(f)::text from public.metricas_docente() f
    union all select to_jsonb(f)::text from public.mis_errores() f union all select to_jsonb(f)::text from public.mis_pruebas() f) x
  where fila like '%SECRETO%'), 'ninguna lectura de la docente trae texto de un alumno');
select pg_temp.entra('vd-ana', 'oauth');
select pg_temp.comprobar((select count(*) = 2 and bool_and(texto_anonimizado like '%vd-ana') from public.turnos), 'el alumno solo lee lo propio');
select pg_temp.comprobar((select count(*) = 0 from public.mis_errores()), 'un error sin confirmar no llega a Mi repaso');
reset role;

-- ---------- La sala docente, por el servidor ----------
set local role service_role;
do $$
declare
  otra jsonb;
begin
  perform set_config('request.jwt.claims', '{"role": "service_role"}', true);
  perform pg_temp.comprobar((select count(*) = 4 and count(*) filter (where f ->> 'texto' like 'SECRETO%') = 2
    from public.sala_docente(md5('vd-docente')::uuid, 'turnos', md5('vd-sec')::uuid) f), 'el servidor lee los turnos de esa sección, con texto para calcular');
  perform pg_temp.comprobar((select count(*) = 1 from public.sala_docente(md5('vd-docente')::uuid, 'pruebas') f), 'pruebas');
  perform pg_temp.comprobar((select count(*) = 4 from public.sala_docente(md5('vd-docente')::uuid, 'practicas') f), 'práctica');
  perform pg_temp.comprobar((select count(*) = 0 from public.sala_docente(md5('vd-otra')::uuid, 'turnos', md5('vd-sec')::uuid) f), 'la sección de otra docente no devuelve nada');
  perform pg_temp.rechaza($q$ select * from public.sala_docente(md5('vd-ana')::uuid, 'turnos') $q$, 'no docente', 'a nombre de un alumno');
  perform pg_temp.rechaza($q$ select * from public.sala_docente(null, 'turnos') $q$, 'no docente', 'sin docente');
end;
$$;
reset role;

-- ---------- El equipo, con Google ----------
-- Alguien del equipo en la lista de la clase entrega como alumno: su intento no dice «de_prueba», pero su cuenta es de ensayo.
insert into public.prueba_intentos (momento, user_id, forma, forma_version, encuesta_version, entregado, de_prueba)
select 'entrada', md5('vd-equipo-otro')::uuid, forma, forma_version, encuesta_version, now(), false from public.prueba_intentos where momento = 'entrada' limit 1;
set local role authenticated;
select pg_temp.entra('vd-equipo-otro', 'oauth', '["google"]');
select pg_temp.comprobar(public.es_equipo(), 'entra si su identidad de Google está en la lista aunque auth.users.email sea otro');
select pg_temp.entra('vd-dos-equipo', 'oauth', '["google"]');
select pg_temp.comprobar(public.es_equipo(), 'entra con dos identidades de Google si ambas están en la lista');
select pg_temp.entra('vd-equipo', 'oauth', '["email", "google"]');
select pg_temp.comprobar(public.es_equipo(), 'el equipo con Google entra');
create temp table vistos as select * from public.equipo_turnos();
select pg_temp.comprobar((select count(*) = 6 and bool_and(not ensayo) from vistos), 'los ensayos no se mezclan con los alumnos');
select pg_temp.comprobar((select count(*) = 4 and bool_and(ensayo) from public.equipo_turnos(true)), 'los ensayos van aparte: demostración y equipo');
select pg_temp.comprobar((select array_agg(rol order by creado) = array['user', 'assistant'] and min(texto) = 'Respuesta a vd-ana' and max(version) = 'abc1234 agente'
  from public.equipo_turnos(false, md5('s-vd-ana')::uuid)), 'lee un hilo completo, con la versión');
select pg_temp.comprobar((select count(*) = 3 from (select distinct alumno from vistos) a), 'cada alumno tiene su número');
select pg_temp.comprobar((select bool_and(alumno is not null) and count(*) = 6 from vistos v join public.equipo_turnos() e using (turno_id, alumno)), 'el número no cambia al volver a leer');
select pg_temp.comprobar((select alumno from public.equipo_entregas() order by alumno limit 1) is not null
  and (select count(*) = 3 from public.equipo_entregas() e join (select distinct alumno from vistos) v using (alumno)) is false
  and (select count(*) = 2 from public.equipo_entregas() e join (select distinct alumno from vistos) v using (alumno)), 'el mismo número en la prueba de entrada');
select pg_temp.comprobar((select count(*) = 5 from public.equipo_entregas()) and (select count(*) = 2 from public.equipo_entregas(true)), 'quién entregó, con los ensayos aparte: por el intento o por la cuenta');
select pg_temp.comprobar((select count(*) = 0 from public.equipo_turnos(p_desde => 6)), 'se pide por tramos');
select pg_temp.comprobar(not exists (
  select 1 from (select to_jsonb(f)::text as fila from public.equipo_entregas() f union all select to_jsonb(f)::text from public.equipo_practica() f
    union all select to_jsonb(f)::text from public.equipo_quiz() f union all select to_jsonb(f)::text from public.equipo_encuesta() f
    union all select (to_jsonb(f) - 'texto' - 'detalle')::text from public.equipo_turnos() f) x
  where fila like '%@%' or fila like '%vd-ana%' or fila like '%SECRETO%' or fila like '%' || md5('vd-ana')::uuid || '%'), 'ni correo, ni cuenta, ni respuestas de una persona');

-- Encuesta: con 4 entregadas no hay totales; con 5 sí.
select pg_temp.comprobar((select respondieron = 4 and ensayos = 1 and totales is null from public.equipo_encuesta()), 'con menos de 5 encuestas no hay totales');
reset role;
update public.prueba_intentos set encuesta_entregada = now() where user_id = md5('vd-3')::uuid;
set local role authenticated;
select pg_temp.comprobar((select respondieron = 5 and totales = '{"h1": {"si": 3, "no": 2}, "h2": {"x": 2, "y": 1}}' and preguntas -> 0 ->> 'id' = 'h1'
  from public.equipo_encuesta()), 'totales por opción, sin ensayos');

-- Práctica: por ejercicio.
select pg_temp.comprobar((select jsonb_agg(to_jsonb(f) - 'banco_id' - 'tema' order by ejercicio) from public.equipo_practica() f) = '[
  {"ejercicio": 0, "es_cierre": false, "pregunta": "¿Uno?", "empezaron": 3, "terminaron": 2, "para_repasar": 0, "vieron_solucion": 1, "ayudas": {"0": 1, "2": 1, "4": 1}, "detenidos": {"principal:4": 1}},
  {"ejercicio": 1, "es_cierre": false, "pregunta": "¿Dos?", "empezaron": 2, "terminaron": 0, "para_repasar": 1, "vieron_solucion": 0, "ayudas": {"0": 2}, "detenidos": {"principal:0": 1}},
  {"ejercicio": 2, "es_cierre": true, "pregunta": "¿Cierre?", "empezaron": 1, "terminaron": 1, "para_repasar": 0, "vieron_solucion": 0, "ayudas": {"0": 1}, "detenidos": {}}
]', 'empezaron, terminaron, ayudas, solución y dónde se detienen; un resultado desconocido no rompe nada');
select pg_temp.comprobar((select count(*) = 1 and min(empezaron) = 1 from public.equipo_practica(true)), 'la práctica de ensayo va aparte');
select pg_temp.comprobar((select count(*) = 1 and min(ejercicio) = 1 from public.equipo_practica(false, 1, 1)), 'la práctica se pide por tramos');

-- Quiz: por pregunta. En blanco no es un intento y lo pendiente de corregir no cuenta.
select pg_temp.comprobar((select jsonb_agg(to_jsonb(f)) from public.equipo_quiz() f) = '[
  {"id": "q-1", "tema": "coma", "formato": "eleccion", "enunciado": "Pregunta inventada", "texto": "Texto", "intentos": 2, "omitidos": 1, "puntos": 3, "maximo": 4}]',
  'intentos y puntos por pregunta');

-- Marcas.
select public.equipo_marcar(md5('r-vd-ana')::uuid, 'manual', 'Falta la página');
select public.equipo_marcar(md5('r-vd-demo')::uuid, 'pantalla');
select pg_temp.comprobar((select count(*) = 2 and count(*) filter (where causa = 'manual' and nota = 'Falta la página' and not resuelta and not ensayo) = 1
  and count(*) filter (where ensayo) = 1 from public.equipo_marcadas()), 'lo marcado aparece en Por corregir');
select public.equipo_marcar(md5('r-vd-ana')::uuid, 'tutor', 'Listo', true);
select pg_temp.comprobar((select causa = 'tutor' and nota = 'Listo' and resuelta from public.equipo_turnos() where turno_id = md5('r-vd-ana')::uuid), 'la marca se cambia y se ve en la conversación');
select public.equipo_marcar(md5('r-vd-demo')::uuid, null);
select pg_temp.comprobar((select count(*) = 1 from public.equipo_marcadas()), 'la marca se quita');
select pg_temp.rechaza($q$ select public.equipo_marcar(md5('p-vd-ana')::uuid, 'tutor') $q$, 'sin respuesta', 'no se marca lo que escribió el alumno');
select pg_temp.rechaza($q$ select public.equipo_marcar(md5('r-vd-ana')::uuid, 'inventada') $q$, '%equipo_marcas_causa_check%', 'solo las causas de la lista');

-- Un error confirmado por el equipo llega a «Mi repaso» de ese alumno, y al deshacerlo se va.
select public.validar_etiqueta(md5('p-vd-ana')::uuid, true);
select pg_temp.rechaza($q$ select public.validar_etiqueta(md5('p-vd-beto')::uuid, true) $q$, 'sin etiqueta', 'sin etiqueta no hay nada que confirmar');
select pg_temp.entra('vd-ana', 'password', '["email"]');
select pg_temp.comprobar((select count(*) = 1 and min(tipo_error) = 'Acentuación' from public.mis_errores()), 'lo confirmado llega a Mi repaso');
select pg_temp.entra('vd-beto', 'oauth');
select pg_temp.comprobar((select count(*) = 0 from public.mis_errores()), 'y solo al de ese alumno');
select pg_temp.entra('vd-equipo', 'oauth');
select public.validar_etiqueta(md5('p-vd-ana')::uuid, null);
select pg_temp.entra('vd-ana', 'oauth');
select pg_temp.comprobar((select count(*) = 0 from public.mis_errores()), 'deshacer lo quita');

reset role;
-- Coherencia en equipo_cuentas: se decide por identidad de Google, no por auth.users.email.
select pg_temp.comprobar((select not ensayo from privado.equipo_cuentas where user_id = md5('vd-suplanta')::uuid),
  'cambiar auth.users.email no marca la cuenta como ensayo del equipo');
select pg_temp.comprobar((select not ensayo from privado.equipo_cuentas where user_id = md5('vd-sin-google')::uuid),
  'sin identidad de Google no es ensayo del equipo');
select pg_temp.comprobar((select ensayo from privado.equipo_cuentas where user_id = md5('vd-equipo-otro')::uuid),
  'con identidad de Google en la lista sí es ensayo del equipo');
rollback;

-- ---------- Deshacer y volver a aplicar ----------
-- Estos archivos traen su propio begin/commit, así que esta parte guarda y al final borra lo suyo.
create temp table funciones as
select p.oid::regprocedure::text as firma, md5(p.prosrc) as cuerpo, p.proacl::text as permisos
from pg_proc p where p.pronamespace in ('public'::regnamespace, 'privado'::regnamespace);
insert into privado.equipo_correo values ('vd-equipo@up.edu.pe');

\ir ../rollback/20261224210000_cierre_vista_desarrollador.sql
\ir ../rollback/20261224200000_vista_desarrollador.sql
do $$
begin
  if exists (select 1 from pg_proc p where p.pronamespace in ('public'::regnamespace, 'privado'::regnamespace)
    and (p.proname like '%equipo%' or p.proname = 'sala_docente')) then
    raise exception 'Fallo: el rollback dejó funciones nuevas';
  end if;
  if (select count(*) from pg_proc p where p.pronamespace = 'public'::regnamespace
    and p.proname in ('turnos_docente', 'pruebas_docente', 'practicas_docente', 'conversaciones_docente', 'hilo_docente')
    and has_function_privilege('authenticated', p.oid, 'execute') and not has_function_privilege('anon', p.oid, 'execute')) <> 10 then
    raise exception 'Fallo: el rollback no devolvió las lecturas a la sala anterior';
  end if;
  if (select prosrc from pg_proc where oid = 'public.validar_etiqueta(uuid, boolean)'::regprocedure) not like '%es_docente()%docente_ve_alumno%' then
    raise exception 'Fallo: el rollback no devolvió validar_etiqueta';
  end if;
end;
$$;

\ir ../migrations/20261224200000_vista_desarrollador.sql
-- Entre las dos migraciones, la sala ya publicada sigue leyendo.
do $$
begin
  if not has_function_privilege('authenticated', 'public.turnos_docente(uuid, integer)', 'execute') then
    raise exception 'Fallo: la primera migración cerró la sala publicada';
  end if;
end;
$$;
\ir ../migrations/20261224210000_cierre_vista_desarrollador.sql
do $$
declare
  distintas text;
begin
  select string_agg(coalesce(a.firma, b.firma), ', ') into distintas
  from funciones a full join (
    select p.oid::regprocedure::text as firma, md5(p.prosrc) as cuerpo, p.proacl::text as permisos
    from pg_proc p where p.pronamespace in ('public'::regnamespace, 'privado'::regnamespace)
  ) b using (firma) where (a.cuerpo, a.permisos) is distinct from (b.cuerpo, b.permisos);
  if distintas is not null then
    raise exception 'Fallo: al volver a aplicar cambió %', distintas;
  end if;
  if not exists (select 1 from privado.equipo_correo where correo = 'vd-equipo@up.edu.pe') then
    raise exception 'Fallo: el rollback perdió la lista del equipo';
  end if;
end;
$$;
delete from privado.equipo_correo where correo = 'vd-equipo@up.edu.pe';

-- ---------- Varias lecturas a la vez con perfiles sin número ----------
-- Usa conexiones reales para comprobar que numerar al azar con candado no se bloquea, no deja saltos
-- y no sigue el orden de md5 ni el de registro.
create extension dblink schema extensions;
insert into auth.users (id, email)
select md5('vd-c-' || n)::uuid, 'vd-c-' || n || '@alum.up.edu.pe' from generate_series(1, 50) n
union all select md5('vd-c-equipo')::uuid, 'vd-c-equipo@up.edu.pe';
insert into auth.identities (user_id, provider, identity_data)
values (md5('vd-c-equipo')::uuid, 'google', '{"email": "vd-c-equipo@up.edu.pe"}'::jsonb);
insert into privado.equipo_correo (correo) values ('vd-c-equipo@up.edu.pe');

do $$
declare
  conexion text := format('host=%L port=%s dbname=%L user=%L', split_part(current_setting('unix_socket_directories'), ',', 1),
    current_setting('port'), current_database(), current_user);
  consultas text[] := array[
    'select count(*)::text from public.equipo_turnos()',
    'select count(*)::text from public.equipo_marcadas()',
    'select count(*)::text from public.equipo_entregas()',
    'select count(*)::text from public.equipo_practica()',
    'select count(*)::text from public.equipo_quiz()'
  ];
  sesion text := format(
    'set "request.jwt.claim.sub" = %1$L; set "request.jwt.claims" = %2$L; set role authenticated',
    md5('vd-c-equipo')::uuid,
    format('{"sub": "%s", "role": "authenticated", "amr": [{"method": "oauth", "timestamp": 1}], "app_metadata": {"provider": "google", "providers": ["google"]}}',
      md5('vd-c-equipo')::uuid));
  copias constant integer := 3;
  total constant integer := array_length(consultas, 1) * copias;
  i integer;
  c integer;
  nombre text;
  dato text;
  conteo integer;
  minimo integer;
  maximo integer;
  por_numero uuid[];
  por_md5 uuid[];
  por_registro uuid[];
begin
  perform pg_advisory_lock(20270105);
  for i in 1..array_length(consultas, 1) loop
    for c in 1..copias loop
      nombre := format('vd_%s_%s', i, c);
      perform extensions.dblink_connect(nombre, conexion);
      perform extensions.dblink_exec(nombre, sesion);
      perform extensions.dblink_send_query(nombre, 'select pg_advisory_lock_shared(20270105)::text; ' || consultas[i]);
    end loop;
  end loop;
  for espera in 1..200 loop
    exit when (select count(*) from pg_locks where locktype = 'advisory' and objid = 20270105 and not granted) = total;
    perform pg_sleep(0.05);
  end loop;
  if (select count(*) from pg_locks where locktype = 'advisory' and objid = 20270105 and not granted) <> total then
    raise exception 'Fallo: no llegaron las % conexiones a la vez', total;
  end if;
  perform pg_advisory_unlock(20270105);
  for i in 1..array_length(consultas, 1) loop
    for c in 1..copias loop
      nombre := format('vd_%s_%s', i, c);
      perform * from extensions.dblink_get_result(nombre) as r (x text);
      select r.x into dato from extensions.dblink_get_result(nombre) as r (x text);
      if dato is null then
        raise exception 'Fallo: lectura concurrente % sin respuesta', nombre;
      end if;
      perform extensions.dblink_disconnect(nombre);
    end loop;
  end loop;
  select count(*), min(numero), max(numero) into conteo, minimo, maximo
  from privado.equipo_alumnos where user_id in (select id from auth.users where email like 'vd-c-%');
  if conteo <> 51 or maximo - minimo + 1 <> 51 then
    raise exception 'Fallo: quedaron % perfiles numerados entre % y % (esperaba 51 sin saltos)', conteo, minimo, maximo;
  end if;
  select
    array_agg(a.user_id order by a.numero),
    array_agg(a.user_id order by md5(a.user_id::text)),
    array_agg(a.user_id order by u.orden)
  into por_numero, por_md5, por_registro
  from privado.equipo_alumnos a
  join (select md5('vd-c-' || n)::uuid as id, n as orden from generate_series(1, 50) n) u on u.id = a.user_id;
  if por_numero = por_md5 then
    raise exception 'Fallo: los números siguieron el orden de md5';
  end if;
  if por_numero = por_registro then
    raise exception 'Fallo: los números siguieron el orden de registro';
  end if;
  -- Sin cuentas por numerar, la lectura no pide el candado.
  perform pg_advisory_lock(4, 0);
  begin
    perform extensions.dblink_connect('vd_sin_pendientes', conexion);
    perform extensions.dblink_exec('vd_sin_pendientes', sesion || '; set statement_timeout = ''2s''');
    select r.x into dato from extensions.dblink('vd_sin_pendientes', 'select count(*)::text from public.equipo_turnos()') as r (x text);
    perform extensions.dblink_disconnect('vd_sin_pendientes');
  exception when others then
    perform pg_advisory_unlock(4, 0);
    raise exception 'Fallo: tomó el candado sin cuentas por numerar (%)', sqlerrm;
  end;
  perform pg_advisory_unlock(4, 0);
end;
$$;

-- Una cuenta nueva tras las lecturas a la vez recibe el número siguiente sin salto (las transacciones que esperaron no gastaron números).
insert into auth.users (id, email) values (md5('vd-c-despues')::uuid, 'vd-c-despues@alum.up.edu.pe');
begin;
select set_config('request.jwt.claim.sub', md5('vd-c-equipo')::uuid::text, true);
select set_config('request.jwt.claims', format(
  '{"sub": "%s", "role": "authenticated", "amr": [{"method": "oauth", "timestamp": 1}], "app_metadata": {"provider": "google", "providers": ["google"]}}',
  md5('vd-c-equipo')::uuid), true);
set local role authenticated;
select count(*) from public.equipo_turnos();
reset role;
do $$
declare
  conteo integer;
  minimo integer;
  maximo integer;
begin
  select count(*), min(numero), max(numero) into conteo, minimo, maximo
  from privado.equipo_alumnos where user_id in (select id from auth.users where email like 'vd-c-%');
  if conteo <> 52 or maximo - minimo + 1 <> 52 then
    raise exception 'Fallo: tras una cuenta nueva quedaron % perfiles entre % y % (se gastaron números de más)', conteo, minimo, maximo;
  end if;
end;
$$;
commit;

delete from privado.equipo_correo where correo = 'vd-c-equipo@up.edu.pe';
delete from auth.users where email like 'vd-c-%';
drop extension dblink;
select 'Vista del desarrollador: OK' as resultado;

-- Centro de control: quién lee, qué cuenta cada número, marcas entre dos personas, el pulso y los tiempos con un curso lleno.
-- Ejecutar con un rol de administración en una base de pruebas, tras las migraciones. Cuentas, nombres y textos inventados.
begin;
-- Con la hora de Lima en la sesión no se notaría que falta pasar a la hora de Lima.
set local timezone to 'UTC';

create function pg_temp.comprobar(condicion boolean, caso text)
returns void language plpgsql as $$
begin
  if condicion is distinct from true then
    raise exception 'Fallo: %', caso;
  end if;
end;
$$;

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

create function pg_temp.entra(cuenta text, metodo text default 'oauth')
returns void language plpgsql as $$
begin
  perform set_config('request.jwt.claim.sub', md5(cuenta)::uuid::text, true);
  perform set_config('request.jwt.claims', format(
    '{"sub": "%s", "role": "authenticated", "amr": [{"method": "%s", "timestamp": 1}], "app_metadata": {"provider": "google", "providers": ["google", "email"]}}',
    md5(cuenta)::uuid, metodo), true);
end;
$$;

insert into auth.users (id, email, raw_user_meta_data)
select md5(n)::uuid, n || '@alum.up.edu.pe', '{"full_name": "Nombre que puso la cuenta"}'
from unnest(array['cc-ana', 'cc-beto', 'cc-quieta', 'cc-demo', 'cc-docente', 'cc-equipo', 'cc-equipo-2']) n;
insert into auth.identities (user_id, provider, identity_data)
select md5(n)::uuid, 'google', jsonb_build_object('email', n || '@alum.up.edu.pe', 'full_name', nombre)
from (values ('cc-ana', 'Ana Inventada'), ('cc-beto', 'Beto Ficticio'), ('cc-quieta', ' '), ('cc-docente', 'Docente Supuesta'),
  ('cc-equipo', 'Equipo Uno'), ('cc-equipo-2', 'Equipo Dos')) v(n, nombre);
insert into privado.equipo_correo (correo) values ('cc-equipo@alum.up.edu.pe'), ('cc-equipo-2@alum.up.edu.pe');
update public.perfiles set es_demo = true where user_id = md5('cc-demo')::uuid;
update public.perfiles set rol = 'docente' where user_id = md5('cc-docente')::uuid;

insert into public.cursos (id, nombre, version_material, fin_semestre) values (md5('cc-curso')::uuid, 'Curso inventado', 'x', current_date);
insert into public.secciones (id, curso_id, nombre, docente_id) values (md5('cc-sec')::uuid, md5('cc-curso')::uuid, 'A', md5('cc-docente')::uuid);
insert into public.matriculas (seccion_id, correo) values (md5('cc-sec')::uuid, 'cc-ana@alum.up.edu.pe'), (md5('cc-sec')::uuid, 'cc-no-entra@alum.up.edu.pe');

-- «be1» y «be2» son ensayos de una cuenta real: una fue de demostración y dejó de serlo, y la otra se hizo como docente.
update public.perfiles set es_demo = true where user_id = md5('cc-beto')::uuid;
insert into public.sesiones (id, curso_id, user_id) values (md5('cs-be1')::uuid, md5('cc-curso')::uuid, md5('cc-beto')::uuid);
update public.perfiles set es_demo = false where user_id = md5('cc-beto')::uuid;
-- «equipo»: una conversación común de una cuenta del equipo.
insert into public.sesiones (id, curso_id, user_id, de_docente)
select md5('cs-' || n)::uuid, md5('cc-curso')::uuid, md5(u)::uuid, n = 'be2'
from (values ('ana', 'cc-ana'), ('ana2', 'cc-ana'), ('beto', 'cc-beto'), ('be2', 'cc-beto'), ('demo', 'cc-demo'), ('equipo', 'cc-equipo')) v(n, u);
insert into public.turnos (id, sesion_id, rol, texto_anonimizado, politica, valoracion, creado)
select md5('ct-' || n)::uuid, md5('cs-' || s)::uuid, r, x, p, v, now() - a::interval
from (values
  ('a1', 'ana', 'user', 'Pregunta uno de Ana', null, -1, '3 minutes'), ('a1r', 'ana', 'assistant', 'Ese  tema no está en el material del curso.', null, null, '2 minutes'),
  ('a2', 'ana', 'user', 'Pregunta dos de Ana', null, -1, '1 minute'), ('a2r', 'ana', 'assistant', 'Con respaldo', 'explicar', null, '50 seconds'),
  ('b1', 'beto', 'user', 'Pregunta de Beto', null, 1, '40 days'), ('b1r', 'beto', 'assistant', 'No', 'no_tengo_soporte', null, '40 days'),
  ('c1', 'ana2', 'user', 'no tengo soporte, dice el alumno', null, null, '30 days'), ('c1r', 'ana2', 'assistant', 'Bien', 'pista', null, '30 days'),
  ('d1', 'demo', 'user', 'Pregunta de ensayo', null, -1, '1 minute'), ('d1r', 'demo', 'assistant', 'Ensayo', 'no_tengo_soporte', null, '1 minute'),
  ('e1', 'equipo', 'user', 'Pregunta del equipo', null, -1, '2 minutes'),
  ('x1', 'be1', 'user', 'Ensayo uno de Beto', null, -1, '3 minutes'), ('x2', 'be2', 'user', 'Ensayo dos de Beto', null, -1, '4 minutes')) t(n, s, r, x, p, v, a);
-- A las 8 p. m. de Lima ya es el día siguiente en UTC.
update public.turnos set creado = ((now() at time zone 'America/Lima')::date - 30 + time '20:00') at time zone 'America/Lima' where id = md5('ct-c1')::uuid;
insert into public.etiquetas (turno_id, tipo_error, detalle, validado) values
  (md5('ct-a1')::uuid, 'Acentuación', 'falta una tilde', null), (md5('ct-a2')::uuid, 'Coma', 'sobra', false), (md5('ct-b1')::uuid, null, null, null), (md5('ct-x1')::uuid, 'Coma', 'de un ensayo', null);

insert into public.practica_bancos (id, curso_id, tema, huella, contenido) values (md5('cc-banco')::uuid, md5('cc-curso')::uuid, 'coma', 'cc', '{"casos": [{"clave": "CLAVE"}]}');
insert into public.practicas (id, user_id, curso_id, tema, banco_id, estado) values (md5('cc-pr')::uuid, md5('cc-ana')::uuid, md5('cc-curso')::uuid, 'coma', md5('cc-banco')::uuid, '{"clave": "CLAVE"}');
insert into public.practicas (user_id, curso_id, tema, banco_id, estado, de_demo, de_docente)
select md5('cc-beto')::uuid, md5('cc-curso')::uuid, 'coma', md5('cc-banco')::uuid, '{}', d, not d from unnest(array[true, false]) d;
insert into public.practica_eventos (practica_id, fase, caso, accion, nivel, resultado, texto_anonimizado) values (md5('cc-pr')::uuid, 'principal', 0, 'responder', 1, 'construida', 'Mi respuesta');
insert into public.quiz_intentos (id, user_id, curso_id, titulo, terminado, estado) values (md5('cc-q')::uuid, md5('cc-ana')::uuid, md5('cc-curso')::uuid, 'Quiz', true,
  '{"textoCifrado": "CLAVE", "vistas": [{"id": "q-1", "enunciado": "Pregunta", "texto": "Texto"}, {"id": "q-2", "enunciado": "Abierta", "texto": ""}], "respuestas": {"q-1": {"r": "b"}},
    "resultados": [{"id": "q-1", "puntos": 1, "maximo": 2, "clave": {"r": "CLAVE"}}, {"id": "q-2", "puntos": 0, "maximo": 5, "pendiente": "redaccion"}]}'),
  (md5('cc-q2')::uuid, md5('cc-ana')::uuid, md5('cc-curso')::uuid, 'Sin entregar', false, '{"resultados": null}');
insert into public.quiz_intentos (user_id, curso_id, titulo, terminado, estado, de_prueba) values (md5('cc-beto')::uuid, md5('cc-curso')::uuid, 'Ensayo', true, '{}', true);

insert into public.prueba_config (momento, codigo_sal, codigo_hash, seccion_id, encuesta, encuesta_version) values ('entrada', 'sal-inventada-0001', repeat('a', 64), md5('cc-sec')::uuid,
  '{"preguntas": [{"id": "h1", "parte": "Hábitos", "tipo": "opcion", "consigna": "¿Lees?", "opciones": [{"id": "si", "texto": "Sí"}]}]}', 'h1');
insert into public.prueba_formas (momento, forma, version, contenido) values ('entrada', 'A', 'v', '{}');
insert into public.prueba_intentos (momento, user_id, forma, forma_version, encuesta_version, encuesta, entregado, encuesta_entregada, de_prueba)
select 'entrada', md5(n)::uuid, 'A', 'v', 'h1', e::jsonb, now(), case when f then now() end, d
from (values ('cc-ana', '{"h1": "si", "h2": ["x", "y"]}', true, false), ('cc-beto', '{"h1": "BORRADOR"}', false, false), ('cc-equipo', '{"h1": "no"}', true, true),
  ('cc-equipo-2', '{"h1": "no"}', true, false), ('cc-quieta', '{"h1": "no"}', true, true)) v(n, e, f, d);

-- ---------- Quién no entra ----------
create temp table lecturas (orden text);
insert into lecturas values ('select * from public.centro_alumnos()'), ('select public.centro_inicio()'), ('select public.centro_inicio(true)'), ('select * from public.centro_turnos()'), ('select * from public.centro_turnos(true, md5(''cs-ana'')::uuid)'),
  ('select public.centro_alumno(1)'), ('select public.centro_alumno(-1)'), ('select * from public.centro_encuesta()'), ('select * from public.centro_marcadas()'),
  ('select public.centro_marcar(md5(''ct-a1r'')::uuid, null, ''tutor'')'), ('select public.centro_marcar(md5(''ct-a1r'')::uuid, ''{}'', null)'), ('select public.centro_pulso()');
select pg_temp.comprobar((select count(distinct p.proname) from pg_proc p where p.pronamespace = 'public'::regnamespace and p.proname like 'centro\_%')
  = (select count(distinct substring(orden from 'centro_\w+')) from lecturas), 'cada función nueva está en la lista que se prueba');
grant select on lecturas to anon, authenticated, service_role;

set local role authenticated;
do $$
declare
  quien record;
  l record;
begin
  for quien in select * from (values ('cc-ana', 'oauth', 'un alumno'), ('cc-docente', 'oauth', 'una docente'), ('cc-demo', 'oauth', 'la cuenta de demostración'),
    ('cc-equipo', 'password', 'el equipo con contraseña'), ('cc-equipo', 'magiclink', 'el equipo con un enlace por correo')) v(cuenta, metodo, nombre) loop
    perform pg_temp.entra(quien.cuenta, quien.metodo);
    for l in select orden from lecturas loop
      perform pg_temp.rechaza(l.orden, 'no equipo', quien.nombre || ': ' || l.orden);
    end loop;
  end loop;
end;
$$;
reset role;
do $$
declare
  l record;
  r text;
begin
  foreach r in array array['anon', 'service_role'] loop
    execute format('set local role %I', r);
    for l in select orden from pg_temp.lecturas loop
      perform pg_temp.rechaza(l.orden, 'permission denied for%', r || ': ' || l.orden);
    end loop;
    reset role;
    perform pg_temp.comprobar(not has_function_privilege(r, 'privado.centro_personas()', 'execute')
      and not has_function_privilege(r, 'privado.centro_sin_respaldo(text, text)', 'execute'), r || ' no llama a las funciones internas');
  end loop;
  perform pg_temp.comprobar(not has_function_privilege('authenticated', 'privado.centro_personas()', 'execute'), 'authenticated no llama a la función interna');
end;
$$;

-- ---------- El equipo ----------
set local role authenticated;
select pg_temp.entra('cc-equipo');

create temp table alumnos as select * from public.centro_alumnos() where correo like 'cc-%';
select pg_temp.comprobar((select nombre = 'Ana Inventada' and not ensayo and conversaciones = 2 and mensajes = 3 and practicas = 1 and quizzes = 2 and errores = 1
  and escribio = now() - interval '1 minute' and ultima = now() from alumnos where correo like 'cc-ana@%'), 'nombre de Google y conteos; un error descartado no cuenta');
select pg_temp.comprobar((select alumno is not null and nombre is null and ultima is null and mensajes = 0 from alumnos where correo like 'cc-quieta@%'), 'quien no hizo nada también sale; sin nombre en Google no se inventa');
select pg_temp.comprobar((select conversaciones = 1 and mensajes = 1 and practicas = 0 and quizzes = 0 and errores = 0 and escribio = now() - interval '40 days' from alumnos where correo like 'cc-beto@%')
  and (select sum(mensajes) = 2 from alumnos where correo like 'cc-equipo@%' or correo like 'cc-demo@%'), 'los ensayos de una cuenta real no se suman a lo suyo; los de una cuenta de ensayo sí');
select pg_temp.comprobar((select alumno is null and not ensayo from alumnos where correo like 'cc-no-entra@%'), 'quien está en la lista y no ha entrado sale sin número');
select pg_temp.comprobar((select array_agg(correo order by correo) from alumnos where ensayo) = array['cc-demo@alum.up.edu.pe', 'cc-docente@alum.up.edu.pe', 'cc-equipo-2@alum.up.edu.pe', 'cc-equipo@alum.up.edu.pe']
  and (select count(*) = 8 from alumnos), 'ensayos señalados y nadie repetido');

select pg_temp.comprobar((select i - 'ultimos' = '{"pulgar": 1, "revisar": 1, "respaldo": 2, "marcas": 0}' from public.centro_inicio() i),
  'lo pendiente se cuenta por conversación, sin ensayos ni lo que escribió el alumno');
select pg_temp.comprobar((select jsonb_path_query_array(i, '$.ultimos[*].texto') = '["Pregunta dos de Ana", "Pregunta uno de Ana", "no tengo soporte, dice el alumno", "Pregunta de Beto"]'
  from public.centro_inicio() i), 'los últimos mensajes, del más reciente al más antiguo');
select pg_temp.comprobar((select i - 'ultimos' = '{"pulgar": 4, "revisar": 1, "respaldo": 1, "marcas": 0}'
  and jsonb_path_query_array(i, '$.ultimos[*].texto') = '["Pregunta de ensayo", "Pregunta del equipo", "Ensayo uno de Beto", "Ensayo dos de Beto"]' from public.centro_inicio(true) i),
  'los ensayos aparte: los de una cuenta de ensayo y las conversaciones de ensayo de una cuenta real');
select pg_temp.comprobar((select count(distinct sesion_id) filter (where sin_respaldo) = (public.centro_inicio() ->> 'respaldo')::integer
    and array_agg(texto order by creado desc) filter (where sin_respaldo) = array['Ese  tema no está en el material del curso.', 'No'] and count(*) = 8 and bool_and(sin_respaldo is not null)
  from public.centro_turnos()), 'cada respuesta trae si le faltó respaldo, con la misma regla que cuenta Inicio');
select pg_temp.comprobar((select array_agg(turno_id) = array[md5('ct-c1r')::uuid, md5('ct-c1')::uuid] or array_agg(turno_id) = array[md5('ct-c1')::uuid, md5('ct-c1r')::uuid]
  from public.centro_turnos(p_sesion => md5('cs-ana2')::uuid)), 'el hilo de una conversación');

create temp table ana as select public.centro_alumno((select alumno from alumnos where correo like 'cc-ana@%')) as d;
select pg_temp.comprobar((select d ->> 'nombre' = 'Ana Inventada' and jsonb_array_length(d -> 'conversaciones') = 2
  and d -> 'conversaciones' -> 0 ->> 'primera' = 'Pregunta uno de Ana' and d -> 'conversaciones' -> 0 ->> 'mensajes' = '2'
  and d -> 'conversaciones' -> 0 ->> 'ultimo_turno' = md5('ct-a2')::uuid::text from ana), 'sus conversaciones, con el último mensaje que escribió en cada una');
select pg_temp.comprobar((select d #>> '{practicas,0,eventos,0,texto}' = 'Mi respuesta' and jsonb_array_length(d -> 'quizzes') = 2 and jsonb_array_length(d -> 'errores') = 2
  and d #>> '{pruebas,0,entregado}' is not null and d #> '{pruebas,0,encuesta}' = '{"h1": "si", "h2": ["x", "y"]}' from ana), 'sus prácticas, quizzes, errores y prueba');
select pg_temp.comprobar((select jsonb_path_query_first(d, '$.quizzes[*] ? (@.terminado == true).preguntas') = '[
  {"id": "q-1", "enunciado": "Pregunta", "texto": "Texto", "respuesta": {"r": "b"}, "puntos": 1, "maximo": 2, "pendiente": false},
  {"id": "q-2", "enunciado": "Abierta", "texto": "", "respuesta": null, "puntos": 0, "maximo": 5, "pendiente": true}]' from ana), 'el quiz por pregunta');
select pg_temp.comprobar((select d::text not like '%CLAVE%' from ana), 'sin claves ni texto cifrado');
select pg_temp.comprobar((select sum((u ->> 'mensajes')::integer) = 3 and sum((u ->> 'practicas')::integer) = 1 and sum((u ->> 'quizzes')::integer) = 2
  from ana, jsonb_array_elements(d -> 'uso') u), 'su uso por día');
select pg_temp.comprobar((select u ->> 'mensajes' = '1' from ana, jsonb_array_elements(d -> 'uso') u where (u ->> 'dia')::date = (now() at time zone 'America/Lima')::date - 30), 'lo de las 8 p. m. cuenta en el día de Lima');
select pg_temp.comprobar((select d #> '{pruebas,0,encuesta}' = 'null' and d #>> '{pruebas,0,entregado}' is not null
  from public.centro_alumno((select alumno from alumnos where correo like 'cc-beto@%')) d), 'una encuesta sin entregar no se muestra');
select pg_temp.comprobar((select jsonb_array_length(d -> 'conversaciones') = 1 and d -> 'practicas' = '[]' and d -> 'quizzes' = '[]' and d -> 'errores' = '[]' and jsonb_array_length(d -> 'uso') = 1
  from public.centro_alumno((select alumno from alumnos where correo like 'cc-beto@%')) d), 'en la página de una cuenta real tampoco salen sus ensayos');
select pg_temp.comprobar((select d -> 'conversaciones' = '[]' and d -> 'uso' = '[]' and d -> 'pruebas' = '[]' and d ->> 'nombre' is null
  from public.centro_alumno((select alumno from alumnos where correo like 'cc-quieta@%')) d), 'la página de quien no hizo nada');
select pg_temp.comprobar(public.centro_alumno(-1) is null and public.centro_alumno(null) is null, 'un número que no existe no devuelve nada');

select pg_temp.comprobar((select respondieron = 1 and totales = '{"h1": {"si": 1}, "h2": {"x": 1, "y": 1}}' and jsonb_array_length(respuestas) = 1
  and respuestas -> 0 -> 'encuesta' ->> 'h1' = 'si' from public.centro_encuesta()), 'totales desde la primera entrega y respuestas de cada uno');
select pg_temp.comprobar((select respondieron = 3 and totales = '{"h1": {"no": 3}}' from public.centro_encuesta(true)), 'la encuesta de los ensayos, aparte: por la cuenta o por el intento');

-- ---------- El pulso cambia con cada cosa y solo entonces; las marcas entre dos personas ----------
create temp table pulsos (orden serial, valor text);
insert into pulsos (valor) values (public.centro_pulso());
select pg_temp.comprobar(public.centro_pulso() = valor and valor ~ '^r[0-9a-f]{32} e[0-9a-f]{32} s[0-9a-f]{32} [0-9a-f]{32}$', 'sin cambios, el mismo pulso, que no dice nada de nadie') from pulsos;

select pg_temp.comprobar(public.centro_marcar(md5('ct-a1r')::uuid, null, 'manual', 'Nota' || chr(10) || 'uno') = '{"guardada": true}', 'marca una respuesta sin marca');
select pg_temp.comprobar(exists (select 1 from pg_locks where locktype = 'advisory' and pid = pg_backend_pid() and classid = 5 and granted), 'quien marca toma el candado: la otra persona espera');
insert into pulsos (valor) values (public.centro_pulso());
select pg_temp.comprobar((select count(distinct split_part(valor, ' ', 3)) = 2 and count(distinct split_part(valor, ' ', 4)) = 1 from pulsos), 'una marca cambia la huella de las señales y no la de lo demás');
select pg_temp.entra('cc-equipo-2');
select pg_temp.comprobar(public.centro_marcar(md5('ct-a1r')::uuid, null, 'tutor', 'La mía')
  = jsonb_build_object('guardada', false, 'actual', jsonb_build_object('causa', 'manual', 'nota', 'Nota' || chr(10) || 'uno', 'resuelta', false)), 'no pisa la marca que no había visto y la devuelve');
select pg_temp.comprobar((select nota like 'Nota%' from public.centro_marcadas()), 'la nota de la otra persona sigue');
select pg_temp.comprobar(public.centro_marcar(md5('ct-a1r')::uuid, jsonb_build_object('causa', 'manual', 'nota', 'Nota' || chr(10) || 'uno', 'resuelta', false), 'tutor', 'La mía', true)
  = '{"guardada": true}', 'con la que está ahora, sí');
select pg_temp.comprobar((public.centro_marcar(md5('ct-a1r')::uuid, '{"causa": "manual", "nota": "", "resuelta": false}', null) ->> 'guardada') = 'false', 'tampoco la quita sin haberla visto');
select public.centro_marcar(md5('ct-d1r')::uuid, null, 'pantalla');
select pg_temp.comprobar((select count(*) = 1 and bool_and(resuelta and not ensayo) from public.centro_marcadas()) and (select count(*) = 1 from public.centro_marcadas(p_resueltas => true))
  and (select count(*) = 0 from public.centro_marcadas(p_resueltas => false)) and (select count(*) = 1 and bool_and(ensayo) from public.centro_marcadas(true, false)), 'por resolver, resueltas y ensayos, cada una en su lista');
select pg_temp.comprobar((select i ->> 'marcas' = '0' from public.centro_inicio() i) and (select i ->> 'marcas' = '1' from public.centro_inicio(true) i), 'Inicio cuenta solo las que faltan');
select pg_temp.comprobar(public.centro_marcar(md5('ct-d1r')::uuid, '{"causa": "pantalla", "nota": "", "resuelta": false}', null) = '{"guardada": true}'
  and (select count(*) = 0 from public.centro_marcadas(true)), 'quita la que había visto');
select pg_temp.comprobar((public.centro_marcar(md5('ct-d1r')::uuid, '{"causa": "pantalla", "nota": "", "resuelta": false}', 'otra') -> 'actual') = 'null', 'avisa que la otra persona la quitó');
select pg_temp.rechaza($q$ select public.centro_marcar(md5('ct-a1')::uuid, null, 'tutor') $q$, 'sin respuesta', 'no se marca lo que escribió el alumno');
select public.validar_etiqueta(md5('ct-a1')::uuid, true);
insert into pulsos (valor) values (public.centro_pulso());
select public.validar_etiqueta(md5('ct-a1')::uuid, null);
reset role;

do $$
declare
  o text;
  senales text;
begin
  foreach o in array array[
    -- El primer segundo de hoy en Lima. El último de ayer se comprueba después: no tiene que notarse.
    $q$ insert into public.turnos (sesion_id, rol, creado) values (md5('cs-beto')::uuid, 'assistant', date_trunc('day', now() at time zone 'America/Lima') at time zone 'America/Lima') $q$,
    $q$ insert into public.turnos (sesion_id, rol, texto_anonimizado) values (md5('cs-beto')::uuid, 'assistant', 'nuevo') $q$,
    -- Uno que empezó antes y se confirma después del último: con la hora mayor no se notaría.
    $q$ insert into public.turnos (sesion_id, rol, creado) values (md5('cs-beto')::uuid, 'assistant', greatest(now() - interval '5 seconds', date_trunc('day', now() at time zone 'America/Lima') at time zone 'America/Lima')) $q$,
    $q$ update public.turnos set creado = now() - interval '11 minutes' where sesion_id = md5('cs-ana')::uuid and rol = 'user' $q$,
    -- El mensaje pasa de los 10 minutos sin que cambie la suma de las horas.
    $q$ update public.turnos set creado = creado + case rol when 'user' then interval '-10 minutes' else interval '10 minutes' end where sesion_id = md5('cs-demo')::uuid $q$,
    $q$ update public.turnos set valoracion = 1 where id = md5('ct-a1')::uuid $q$,
    $q$ insert into public.etiquetas (turno_id, tipo_error) values (md5('ct-c1')::uuid, 'Coma') $q$,
    $q$ update public.practicas set actualizado = now() + interval '1 second' where id = md5('cc-pr')::uuid $q$,
    $q$ update public.quiz_intentos set actualizado = now() + interval '1 second' where id = md5('cc-q')::uuid $q$,
    $q$ update public.prueba_intentos set actualizado = now() + interval '1 second' where user_id = md5('cc-beto')::uuid $q$,
    $q$ insert into auth.users (id, email) values (md5('cc-nueva')::uuid, 'cc-nueva@alum.up.edu.pe') $q$] loop
    senales := split_part(public.centro_pulso(), ' ', 3);
    execute o;
    insert into pulsos (valor) values (public.centro_pulso());
    perform pg_temp.comprobar((select count(distinct valor) = 2 from (select valor from pulsos order by orden desc limit 2) x), 'el pulso cambia con: ' || o);
    -- La lista de conversaciones no se da por atrasada con una práctica, un quiz, una prueba o una cuenta nueva.
    perform pg_temp.comprobar((split_part(public.centro_pulso(), ' ', 3) <> senales) = (o ~ 'valoracion|etiquetas'),
      'los pulgares, los errores y las marcas, en su huella: ' || o);
  end loop;
  perform pg_temp.comprobar((select count(distinct valor) = 14 from pulsos), 'cada cambio dio otro pulso');
  perform pg_temp.comprobar((select count(distinct split_part(valor, ' ', 1)) = 5 and count(distinct split_part(valor, ' ', 2)) = 1 from pulsos), 'la parte de los mensajes solo cambia con los mensajes, y la de los ensayos no cambia con los reales');
  insert into public.turnos (sesion_id, rol, creado) values (md5('cs-beto')::uuid, 'assistant', date_trunc('day', now() at time zone 'America/Lima') at time zone 'America/Lima' - interval '1 second');
  perform pg_temp.comprobar(public.centro_pulso() = (select valor from pulsos order by orden desc limit 1), 'el día del pulso empieza a medianoche en Lima');
  -- Un ensayo por la conversación, otro por la cuenta, y una cuenta real que todavía no tiene número.
  foreach o in array array['be2', 'equipo', 'nueva'] loop
    if o = 'nueva' then insert into public.sesiones (id, curso_id, user_id) values (md5('cs-nueva')::uuid, md5('cc-curso')::uuid, md5('cc-nueva')::uuid); end if;
    insert into pulsos (valor) values (public.centro_pulso());
    insert into public.turnos (sesion_id, rol) values (md5('cs-' || o)::uuid, 'assistant');
    perform pg_temp.comprobar((select (split_part(valor, ' ', 1) = split_part(public.centro_pulso(), ' ', 1)) = (o <> 'nueva')
      and (split_part(valor, ' ', 2) = split_part(public.centro_pulso(), ' ', 2)) = (o = 'nueva') from pulsos order by orden desc limit 1), 'los mensajes de ensayo y los reales, cada uno en su huella: ' || o);
  end loop;
end;
$$;

-- ---------- Un curso lleno: 30 alumnos y 5000 mensajes ----------
insert into auth.users (id, email) select md5('cc-lleno-' || n)::uuid, 'cc-lleno-' || n || '@alum.up.edu.pe' from generate_series(1, 30) n;
insert into public.sesiones (id, curso_id, user_id)
select md5('cs-lleno-' || n)::uuid, md5('cc-curso')::uuid, md5('cc-lleno-' || (n % 30 + 1))::uuid from generate_series(0, 299) n;
insert into public.turnos (id, sesion_id, rol, texto_anonimizado, politica, valoracion, creado)
select md5('ct-lleno-' || n)::uuid, md5('cs-lleno-' || (n / 2 % 300))::uuid, case when n % 2 = 0 then 'user' else 'assistant' end, repeat('Texto inventado de un mensaje. ', 40),
  case when n % 2 = 1 then 'explicar' end, case when n % 40 = 0 then -1 end, now() - n * interval '8 minutes'
from generate_series(0, 4999) n;
insert into public.etiquetas (turno_id, tipo_error) select md5('ct-lleno-' || n)::uuid, 'Coma' from generate_series(0, 4998, 10) n;
analyze public.turnos, public.sesiones, public.etiquetas, public.perfiles;
set local role authenticated;
do $$
declare
  o text;
  inicio timestamptz;
  dato text;
  ms numeric;
begin
  perform pg_temp.entra('cc-equipo');
  perform public.centro_alumnos();
  foreach o in array array['centro_alumnos()', 'centro_inicio()', 'centro_alumno((select alumno from public.centro_alumnos() where correo = ''cc-lleno-1@alum.up.edu.pe''))', 'centro_pulso()',
    'centro_encuesta()', 'centro_turnos()', 'centro_turnos(p_desde => 4000)'] loop
    inicio := clock_timestamp();
    -- Leer el resultado obliga a calcularlo: sin eso, Postgres se salta una función que no escribe.
    execute 'select max(x.dato::text) from (select public.' || o || ' as dato) x' into dato;
    ms := round(extract(epoch from clock_timestamp() - inicio) * 1000, 1);
    raise warning 'Tiempo con 30 alumnos y 5000 mensajes: % ms, %', ms, o;
    perform pg_temp.comprobar(ms < 1000, o || ' tardó ' || ms || ' ms');
  end loop;
end;
$$;
reset role;
rollback;

-- ---------- Deshacer y volver a aplicar ----------
create temp table antes as
select p.oid::regprocedure::text as firma, md5(p.prosrc) as cuerpo, p.proacl::text as permisos
from pg_proc p where p.pronamespace in ('public'::regnamespace, 'privado'::regnamespace);
\ir ../rollback/20261226110000_nombres_desarrollador.sql
\ir ../rollback/20261225100000_centro_control.sql
do $$
begin
  if exists (select 1 from pg_proc p where p.pronamespace in ('public'::regnamespace, 'privado'::regnamespace) and p.proname like 'centro\_%')
    or to_regclass('public.turnos_creado') is not null then
    raise exception 'Fallo: el rollback dejó algo';
  end if;
end;
$$;
\ir ../migrations/20261225100000_centro_control.sql
\ir ../migrations/20261226110000_nombres_desarrollador.sql
do $$
begin
  if exists (
    (select * from antes except select p.oid::regprocedure::text, md5(p.prosrc), p.proacl::text from pg_proc p where p.pronamespace in ('public'::regnamespace, 'privado'::regnamespace))
  ) then
    raise exception 'Fallo: al volver a aplicar cambió una función';
  end if;
end;
$$;

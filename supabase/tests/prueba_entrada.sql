-- Prueba de entrada: permisos, lista, código, guardado, entrega, encuesta y ensayos, y una clase de 30 a la vez.
-- Ejecutar con un rol de administración en una base de pruebas, tras las migraciones. Preguntas inventadas.
-- La primera parte se revierte. La segunda usa varias conexiones de verdad, así que guarda y al final borra lo suyo.
begin;

create function pg_temp.comprobar(condicion boolean, caso text)
returns void language plpgsql as $$
begin
  if condicion is distinct from true then
    raise exception 'Fallo: %', caso;
  end if;
end;
$$;

create function pg_temp.contenido(p_forma text) returns jsonb language sql as $$
  select jsonb_build_object('forma', p_forma, 'version', 'v-' || p_forma, 'instrucciones', 'Lee con calma.',
    'preguntas', jsonb_build_array(jsonb_build_object('id', 'e01', 'tipo', 'texto', 'consigna', 'Pregunta de ' || p_forma)),
    'parrafo', jsonb_build_object('id', 'p1', 'consigna', 'Corrige.', 'texto', 'Un parrafo.'))
$$;

create function pg_temp.cargar(p_formas jsonb, p_momento text default 'entrada') returns text language sql as $$
  select privado.prueba_cargar(p_momento, md5('pe-seccion')::uuid, array[' PE-Equipo@up.edu.pe '], 'sal-inventada-0001', privado.prueba_resumen_codigo('sal-inventada-0001', 'SOL-Y-MAR-7'),
    p_formas, '{"version": "h1", "preguntas": [{"id": "h1", "parte": "Lectura", "tipo": "numero", "consigna": "¿Horas?", "opciones": null, "obligatoria": true}]}')
$$;

-- ---------- Permisos ----------
do $$
declare
  t text;
  f text;
  r text;
begin
  foreach t in array array['prueba_config', 'prueba_formas', 'prueba_intentos', 'prueba_codigos_fallidos'] loop
    foreach r in array array['anon', 'authenticated', 'service_role'] loop
      perform pg_temp.comprobar(not has_table_privilege(r, 'public.' || t, 'select, insert, update, delete, truncate')
        and not has_any_column_privilege(r, 'public.' || t, 'select, insert, update'), format('%s no toca %s', r, t));
    end loop;
    perform pg_temp.comprobar((select relrowsecurity from pg_class where oid = ('public.' || t)::regclass), 'RLS en ' || t);
    perform pg_temp.comprobar(not exists (select 1 from pg_policies where schemaname = 'public' and tablename = t),
      'sin políticas que abran ' || t);
  end loop;
  for f in select p.oid::regprocedure::text from pg_proc p join pg_namespace n on n.oid = p.pronamespace
    where p.proname like 'prueba\_%' and n.nspname in ('public', 'privado') loop
    perform pg_temp.comprobar(not has_function_privilege('anon', f, 'execute')
      and not has_function_privilege('authenticated', f, 'execute'), 'ni anónimo ni alumno ejecutan ' || f);
    perform pg_temp.comprobar(has_function_privilege('service_role', f, 'execute') = (f not like 'privado.%'),
      'el servidor solo ejecuta las funciones de la ruta: ' || f);
  end loop;
  perform pg_temp.comprobar(not exists (select 1 from pg_proc p join pg_namespace n on n.oid = p.pronamespace
    where p.proname like 'prueba\_%' and n.nspname in ('public', 'privado') and p.proconfig is distinct from array['search_path=""']),
    'todas las funciones fijan search_path');
  foreach r in array array['anon', 'authenticated', 'service_role'] loop
    perform pg_temp.comprobar(not has_sequence_privilege(r, 'public.prueba_codigos_fallidos_id_seq', 'usage, select, update'), r || ' no toca la secuencia');
    foreach t in array array['prueba_clase', 'prueba_ensayos'] loop
      perform pg_temp.comprobar(not has_table_privilege(r, 'privado.' || t, 'select'), format('%s no lee %s', r, t));
    end loop;
  end loop;
end;
$$;

-- Correos inventados; el dominio lo exige la base para crear cuentas. pe-fuera tiene cuenta y no está en la lista; pe-sin-cuenta está en la lista y nunca entró.
insert into auth.users (id, email)
select md5(n)::uuid, n || '@alum.up.edu.pe' from unnest(array['pe-a', 'pe-b', 'pe-c', 'pe-d', 'pe-fuera', 'pe-demo', 'pe-docente']) n
union all select md5('pe-equipo')::uuid, 'pe-equipo@up.edu.pe';
update public.perfiles set es_demo = true where user_id = md5('pe-demo')::uuid;
update public.perfiles set rol = 'docente' where user_id = md5('pe-docente')::uuid;
insert into public.cursos (id, nombre, version_material, fin_semestre) values (md5('pe-curso')::uuid, 'Curso inventado', 'x', current_date);
insert into public.secciones (id, curso_id, nombre, docente_id)
select md5(n)::uuid, md5('pe-curso')::uuid, n, md5('pe-docente')::uuid from unnest(array['pe-seccion', 'pe-otra']) n;
insert into public.matriculas (seccion_id, correo)
select md5('pe-seccion')::uuid, n || '@alum.up.edu.pe' from unnest(array['PE-A', 'pe-b', 'pe-c', 'pe-d', 'pe-sin-cuenta']) n
union all select md5('pe-otra')::uuid, 'pe-fuera@alum.up.edu.pe';

-- ---------- Carga ----------
select pg_temp.comprobar(public.prueba_estado(md5('pe-a')::uuid) = '{"estado": "cerrada", "guardada": false}', 'sin prueba cargada, cerrada');
select pg_temp.comprobar(public.prueba_entrar(md5('pe-a')::uuid, 'SOL-Y-MAR-7') = '{"estado": "cerrada", "guardada": false}', 'cerrada tampoco deja entrar');

create function pg_temp.rechaza(p_formas jsonb, caso text) returns void language plpgsql as $$
begin
  begin
    perform pg_temp.cargar(p_formas);
  exception when raise_exception or check_violation then
    return;
  end;
  raise exception 'Fallo: %', caso;
end;
$$;
select pg_temp.rechaza(jsonb_build_array(pg_temp.contenido('A')), 'faltaba la forma B');
select pg_temp.rechaza(jsonb_build_array(pg_temp.contenido('A'), pg_temp.contenido('B') || jsonb_build_object(k, '["x"]'::jsonb)),
  'entró «' || k || '»') from unnest(array['clave', 'porque', 'errores', 'contenido', 'unidad', 'puntos']) k;
select pg_temp.rechaza(jsonb_build_array(pg_temp.contenido('A'),
  jsonb_set(pg_temp.contenido('B'), '{preguntas,0,clave}', '["x"]')), 'entró una clave dentro de una pregunta');

select pg_temp.cargar(jsonb_build_array(pg_temp.contenido('A'), pg_temp.contenido('B')));
select pg_temp.comprobar(public.prueba_entrar(md5('pe-a')::uuid, 'SOL-Y-MAR-7') ->> 'estado' = 'cerrada', 'cargarla no la abre');
update public.prueba_config set activa = true where momento = 'entrada';
select pg_temp.comprobar((select codigo_hash !~* 'sol' and codigo_sal !~* 'sol' from public.prueba_config), 'el código no se guarda');

-- ---------- Lo que nadie puede hacer llamando directo a la base ----------
create function pg_temp.negado(p_rol text, p_sql text) returns void language plpgsql as $$
begin
  execute format('set local role %I', p_rol);
  begin
    execute p_sql;
  exception when insufficient_privilege then
    reset role;
    return;
  end;
  raise exception 'Fallo: % pudo ejecutar: %', p_rol, p_sql;
end;
$$;
select set_config('request.jwt.claim.sub', md5('pe-a')::uuid::text, true);
select pg_temp.negado(r, s) from unnest(array['anon', 'authenticated']) r, unnest(array[
  'select * from public.prueba_config', 'select * from public.prueba_formas', 'select * from public.prueba_intentos',
  'update public.prueba_intentos set entregado = null', 'delete from public.prueba_codigos_fallidos',
  format('select public.prueba_estado(%L::uuid)', md5('pe-a')::uuid),
  format('select public.prueba_entrar(%L::uuid, %L)', md5('pe-a')::uuid, 'SOL-Y-MAR-7'),
  'select * from privado.prueba_clase', 'select privado.prueba_borrar_ensayos(''entrada'', 0)',
  'select nextval(''public.prueba_codigos_fallidos_id_seq'')']) s;

-- ---------- La lista ----------
set local role service_role;
select pg_temp.comprobar(public.prueba_entrar(md5('pe-fuera')::uuid, c) = '{"estado": "fuera_de_lista", "correo": "pe-fuera@alum.up.edu.pe"}'
  and public.prueba_estado(md5('pe-fuera')::uuid) ->> 'estado' = 'fuera_de_lista', 'quien no está en la lista de esta sección no entra, ni con el código')
from unnest(array['SOL-Y-MAR-7', 'NADA']) c;
reset role;
select pg_temp.comprobar(not exists (select 1 from public.prueba_codigos_fallidos), 'fuera de la lista no gasta intentos de código');
insert into public.matriculas (seccion_id, correo)
select seccion_id, ' PE-Fuera@alum.up.edu.pe ' from public.prueba_config where momento = 'entrada';
select pg_temp.comprobar(public.prueba_estado(md5('pe-fuera')::uuid) ->> 'estado' = 'codigo', 'recién agregado, vuelve a intentar y pasa');
delete from public.matriculas where seccion_id = md5('pe-seccion')::uuid and correo = 'pe-fuera@alum.up.edu.pe';

-- ---------- Código ----------
set local role service_role;
select pg_temp.comprobar(public.prueba_estado(md5('pe-a')::uuid) = '{"estado": "codigo", "momento": "entrada"}',
  'antes del código no se ve nada de la prueba');
select pg_temp.comprobar(public.prueba_entrar(md5('pe-a')::uuid, c) = '{"estado": "codigo_incorrecto"}', 'código malo')
from unnest(array['', 'SOLYMAR', 'sol-y-mar-8', null]) c;
select pg_temp.comprobar(public.prueba_estado(md5('pe-a')::uuid) ->> 'estado' = 'codigo', 'un código malo no abre');
select pg_temp.comprobar(public.prueba_entrar(md5('pe-a')::uuid, ' sol y mar 7 ') ->> 'estado' = 'en_curso',
  'el código vale en minúsculas y con espacios');

select pg_temp.comprobar(public.prueba_entrar(md5('pe-b')::uuid, 'NADA' || n) ->> 'estado' = 'codigo_incorrecto', 'intento ' || n)
from generate_series(1, 10) n;
select pg_temp.comprobar(e ->> 'estado' = 'espera' and (e ->> 'segundos')::integer between 1 and 600,
  'pasados diez intentos espera, aunque acierte')
from public.prueba_entrar(md5('pe-b')::uuid, 'SOL-Y-MAR-7') e;
select pg_temp.comprobar(public.prueba_entrar(md5('pe-c')::uuid, 'SOL-Y-MAR-7') ->> 'estado' = 'en_curso',
  'el límite de uno no frena a los demás');
reset role;
update public.prueba_codigos_fallidos set creado = now() - interval '11 minutes' where user_id = md5('pe-b')::uuid;
select pg_temp.comprobar(public.prueba_entrar(md5('pe-b')::uuid, 'SOL-Y-MAR-7') ->> 'estado' = 'en_curso', 'después de la espera entra');

-- ---------- Forma fija y sin pistas ----------
select pg_temp.comprobar(
  public.prueba_estado(md5('pe-a')::uuid) = public.prueba_entrar(md5('pe-a')::uuid, 'cualquiera')
    and (select count(*) = 1 from public.prueba_intentos where user_id = md5('pe-a')::uuid), 'volver a entrar no crea otra ni cambia la forma');
select pg_temp.comprobar(not e -> 'forma' ?| array['forma', 'version'] and not e ?| array['forma_version', 'encuesta'],
  'no dice qué forma le tocó') from public.prueba_estado(md5('pe-a')::uuid) e;
select pg_temp.comprobar(count(distinct forma) = 2, 'entre los tres hay de las dos formas') from public.prueba_intentos;
select public.prueba_entrar(md5(n)::uuid, 'SOL-Y-MAR-7') from unnest(array['pe-demo', 'pe-docente', 'pe-equipo']) n;
select pg_temp.comprobar((select array_agg(u.email::text order by u.email) from public.prueba_intentos i join auth.users u on u.id = i.user_id where de_prueba)
  = array['pe-demo@alum.up.edu.pe', 'pe-docente@alum.up.edu.pe', 'pe-equipo@up.edu.pe'], 'demo, docente y equipo entran sin estar en la lista, como ensayo');
select pg_temp.rechaza(jsonb_build_array(pg_temp.contenido('A'), pg_temp.contenido('B')), 'se cambiaron las preguntas con pruebas empezadas');

-- ---------- Guardado y entrega ----------
create temp table yo as select i.id, i.user_id, md5('pestaña 1')::uuid as p1, md5('pestaña 2')::uuid as p2
  from public.prueba_intentos i where i.user_id = md5('pe-a')::uuid;
create function pg_temp.guardar(p_texto text, p_version integer, p_pestana integer, p_paso integer, p_entregar boolean default false,
  p_quien text default 'pe-a', p_parte text default 'prueba')
returns text language sql as $$
  select (e ->> 'estado') || coalesce(' ' || (e ->> 'version'), '') from (select public.prueba_guardar(md5(p_quien)::uuid, id, p_parte, p_version,
    case p_pestana when 1 then p1 else p2 end, p_paso,
    case p_parte when 'prueba' then jsonb_build_object('preguntas', jsonb_build_object('e01', p_texto), 'parrafo', null)
      else jsonb_build_object('h1', p_texto) end, 3, p_entregar) e from yo) x
$$;
create function pg_temp.escrito() returns text language sql as $$
  select respuestas #>> '{preguntas,e01}' from public.prueba_intentos join yo using (id)
$$;

select pg_temp.comprobar(pg_temp.guardar('ajeno', 1, 1, 1, false, 'pe-b') = 'sin_prueba'
  and public.prueba_estado(md5('pe-b')::uuid, (select id from yo)) = '{"estado": "sin_prueba"}', 'nadie lee ni guarda la prueba de otro');
select pg_temp.comprobar(pg_temp.guardar(E'  uno\n', 1, 1, 1) = 'guardado 2', 'primer guardado');
select pg_temp.comprobar(pg_temp.escrito() = E'  uno\n', 'se guarda tal como se escribió');
select pg_temp.comprobar(pg_temp.guardar('tres', 1, 1, 3) = 'guardado 3', 'la misma pestaña sigue aunque no le llegó la respuesta');
select pg_temp.comprobar(pg_temp.guardar('dos', 1, 1, 2) = 'atrasado 3', 'un guardado atrasado no pisa lo nuevo');
select pg_temp.comprobar(pg_temp.guardar('dos', 3, 1, 2) = 'atrasado 3', 'ni con la versión al día');
select pg_temp.comprobar(pg_temp.guardar('otra', 2, 2, 1) = 'conflicto 3', 'otra pestaña con una versión vieja no pisa');
select pg_temp.comprobar(pg_temp.guardar('otra', 2, 2, 1, true) = 'conflicto 3', 'ni entregando');
select pg_temp.comprobar((select e ->> 'editor' = p1::text and e ->> 'paso' = '3' from yo, lateral public.prueba_guardar(user_id, id, 'prueba', 2, p2, 1, '{}', 0) e),
  'el conflicto dice quién guardó lo último y cuál fue su paso');
select pg_temp.comprobar(pg_temp.escrito() = 'tres', 'sigue lo último');
select pg_temp.comprobar(pg_temp.guardar('cuatro', 3, 2, 2) = 'guardado 4', 'otro equipo sigue desde lo último');
select pg_temp.comprobar(pg_temp.guardar('cinco', 3, 1, 4) = 'conflicto 4', 'la primera pestaña ya no pisa');
select pg_temp.comprobar((select e -> 'pasos' = jsonb_build_object(p1, 3, p2, 2) from yo, lateral public.prueba_estado(user_id) e),
  'dice hasta qué número guardó cada pestaña, sin contar lo que no entró');
select pg_temp.comprobar((e ->> 'posicion')::integer = 3 and e #>> '{respuestas,preguntas,e01}' = 'cuatro', 'al recargar vuelve todo')
from public.prueba_estado(md5('pe-a')::uuid) e;

-- Cerrar la prueba no deja a nadie a medias.
update public.prueba_config set activa = false;
select pg_temp.comprobar(public.prueba_estado(md5('pe-a')::uuid) = '{"estado": "cerrada", "guardada": true}'
  and public.prueba_estado(md5('pe-a')::uuid, (select id from yo)) ->> 'estado' = 'en_curso', 'quien empezó puede terminar');
select pg_temp.comprobar(pg_temp.guardar('x', 4, 2, 3, false, 'pe-a', 'encuesta') = 'sin_prueba', 'la encuesta no empieza antes de entregar la prueba');
select pg_temp.comprobar(pg_temp.guardar('final', 4, 2, 3, true) = 'entregada 5', 'entrega, sin haber visto la encuesta');

create temp table entregada as select i.* from public.prueba_intentos i join yo using (id);
select pg_temp.comprobar(pg_temp.guardar('tarde', 5, 2, 9) = 'entregada'
  and pg_temp.guardar('tarde', 5, 1, 9, true) = 'entregada', 'después de entregar no entra nada');
select pg_temp.comprobar((select i = e from public.prueba_intentos i join entregada e using (id)), 'lo entregado quedó igual');

-- ---------- La encuesta va aparte, con la prueba ya cerrada ----------
select pg_temp.comprobar((select not activa from public.prueba_config), 'la prueba está cerrada');
select pg_temp.comprobar(e ->> 'estado' = 'encuesta' and e ? 'pasos' and e -> 'encuesta' ? 'preguntas' and not e -> 'encuesta' ? 'version' and not e ? 'forma'
  and e -> 'respuestas' = '{}' and e ->> 'posicion' = '0', 'entregada la prueba sigue la encuesta, desde el inicio: ni nota ni respuestas de la prueba')
from public.prueba_estado(md5('pe-a')::uuid) e;
select pg_temp.comprobar((select situacion = 'entregó' and encuesta = 'sin empezar' from privado.prueba_clase where correo = 'pe-a@alum.up.edu.pe'), 'encuesta sin empezar');
select pg_temp.comprobar(pg_temp.guardar('6', 4, 1, 1, false, 'pe-a', 'encuesta') like 'conflicto 5%'
  and pg_temp.guardar('6', 5, 1, 1, false, 'pe-b', 'encuesta') = 'sin_prueba', 'ni con una versión vieja ni la de otro');
select pg_temp.comprobar(pg_temp.guardar('7', 5, 1, 1, false, 'pe-a', 'encuesta') = 'guardado 6'
  and pg_temp.guardar('8', 5, 2, 4, false, 'pe-a', 'encuesta') = 'conflicto 6', 'la encuesta se guarda con las mismas reglas');
select pg_temp.comprobar(pg_temp.guardar('tarde', 6, 1, 2) = 'entregada' and pg_temp.guardar('tarde', 6, 1, 2, true) = 'entregada',
  'una pestaña vieja no toca la prueba entregada');
select pg_temp.comprobar(public.prueba_estado(md5('pe-a')::uuid) #>> '{respuestas,h1}' = '7', 'al recargar sigue la encuesta, con la prueba cerrada');
select pg_temp.comprobar(pg_temp.guardar('9', 6, 1, 2, true, 'pe-a', 'encuesta') = 'entregada 7'
  and pg_temp.guardar('10', 7, 1, 3, false, 'pe-a', 'encuesta') = 'entregada', 'la encuesta se entrega una vez');
select pg_temp.comprobar(public.prueba_estado(md5('pe-a')::uuid) = '{"estado": "terminada", "momento": "entrada"}', 'terminó todo');
select pg_temp.comprobar((select i.encuesta = '{"h1": "9"}' and i.encuesta_entregada is not null
  and i.respuestas = e.respuestas and i.entregado = e.entregado from public.prueba_intentos i join entregada e using (id)), 'la encuesta no cambió nada de la prueba');
select public.prueba_guardar(user_id, id, 'prueba', 1, id, 1, respuestas, 0, true) from public.prueba_intentos where user_id = md5('pe-b')::uuid;
select public.prueba_guardar(user_id, id, 'encuesta', 2, id, 2, '{"h1": "4"}', 0) from public.prueba_intentos where user_id = md5('pe-b')::uuid;
update public.prueba_config set activa = true where momento = 'entrada';

-- ---------- Consultas del equipo ----------
update auth.users set last_sign_in_at = now() where email = 'pe-d@alum.up.edu.pe';
delete from public.matriculas where correo = 'pe-c@alum.up.edu.pe';
select pg_temp.comprobar((select jsonb_object_agg(split_part(correo, '@', 1), concat_ws(', ', situacion, encuesta)) from privado.prueba_clase)
  = '{"pe-a": "entregó, entregada", "pe-b": "entregó, a medias", "pe-c": "empezó", "pe-d": "ingresó", "pe-sin-cuenta": "no entró"}',
  'cada inscrito con su situación, también quien salió de la lista, y sin ensayos');
-- El código se cambia con alumnos dentro, y a ellos no se les vuelve a pedir.
update public.prueba_config set codigo_hash = privado.prueba_resumen_codigo(codigo_sal, 'LUNA-LLENA-9') where momento = 'entrada';
select pg_temp.comprobar(public.prueba_entrar(md5('pe-d')::uuid, 'SOL-Y-MAR-7') ->> 'estado' = 'codigo_incorrecto'
  and public.prueba_estado(md5('pe-c')::uuid) ->> 'estado' = 'en_curso'
  and public.prueba_entrar(md5('pe-d')::uuid, 'luna llena 9') ->> 'estado' = 'en_curso', 'cambiar el código no saca a nadie');

-- ---------- Borrar ensayos nunca borra a un alumno ----------
create temp table alumnos as select * from public.prueba_intentos where not de_prueba;
select pg_temp.comprobar((select count(*) = 4 from alumnos) and (select count(*) = 3 and not bool_or(en_la_lista) from privado.prueba_ensayos),
  'hay alumnos y ensayos mezclados');
do $$
begin
  perform privado.prueba_borrar_ensayos('entrada', 7);
  raise exception 'Fallo: borró sin que coincidiera la cantidad';
exception when raise_exception then
  if sqlerrm not like 'No borré nada: hay 3 %' then raise; end if;
end;
$$;
select pg_temp.comprobar((select count(*) = 7 from public.prueba_intentos), 'con otra cantidad no borra nada');
-- Un alumno anotado por error entre los correos del equipo tampoco se borra.
insert into public.matriculas (seccion_id, correo) values (md5('pe-seccion')::uuid, 'pe-equipo@up.edu.pe');
select pg_temp.comprobar((select situacion = 'ensayo' from privado.prueba_clase where correo = 'pe-equipo@up.edu.pe')
  and (select en_la_lista from privado.prueba_ensayos where correo = 'pe-equipo@up.edu.pe'), 'y se nota en las consultas');
select pg_temp.comprobar(privado.prueba_borrar_ensayos('salida', 0) = 'Borré 0 ensayos.'
  and privado.prueba_borrar_ensayos('entrada', 2) = 'Borré 2 ensayos.', 'borra los ensayos');
delete from public.matriculas where correo = 'pe-equipo@up.edu.pe';
select privado.prueba_borrar_ensayos('entrada', 1);
select pg_temp.comprobar((select count(*) = 4 from public.prueba_intentos)
  and not exists (select * from alumnos except select * from public.prueba_intentos), 'los alumnos quedan enteros');

-- ---------- El reparto no mezcla ensayos y nadie tiene dos pruebas ----------
do $$
begin
  insert into public.prueba_intentos (momento, user_id, forma, forma_version, encuesta_version, de_prueba)
  select momento, user_id, forma, forma_version, encuesta_version, de_prueba from alumnos limit 1;
  raise exception 'Fallo: un alumno tuvo dos pruebas del mismo momento';
exception when unique_violation then null;
end;
$$;
delete from public.prueba_intentos;
insert into auth.users (id, email) select md5('pe-ensayo-' || n)::uuid, 'pe-ensayo-' || n || '@up.edu.pe' from generate_series(1, 6) n;
insert into public.prueba_intentos (momento, user_id, forma, forma_version, encuesta_version, de_prueba)
select 'entrada', md5('pe-ensayo-' || n)::uuid, 'A', '1', '1', true from generate_series(1, 6) n;
insert into public.matriculas (seccion_id, correo) values (md5('pe-seccion')::uuid, 'pe-c@alum.up.edu.pe');
select public.prueba_entrar(md5(n)::uuid, 'LUNA-LLENA-9') from unnest(array['pe-a', 'pe-b', 'pe-c', 'pe-d']) n;
select pg_temp.comprobar((select count(*) filter (where forma = 'A') = 2 and count(*) = 4 from public.prueba_intentos where not de_prueba),
  'seis ensayos en A no cargan a los alumnos hacia B');

-- ---------- La de salida es otra fila, no otro programa ----------
select pg_temp.cargar(jsonb_build_array(pg_temp.contenido('A'), pg_temp.contenido('B')), 'salida');
do $$
begin
  update public.prueba_config set activa = true where momento = 'salida';
  raise exception 'Fallo: dos pruebas abiertas a la vez';
exception when unique_violation then null;
end;
$$;
update public.prueba_config set activa = false where momento = 'entrada';
update public.prueba_config set activa = true where momento = 'salida';
select pg_temp.comprobar(e ->> 'estado' = 'en_curso' and e ->> 'momento' = 'salida', 'quien dio la de entrada da la de salida')
from public.prueba_entrar(md5('pe-a')::uuid, 'SOL-Y-MAR-7') e;
rollback;

-- ---------- Una clase de 30 a la vez, cada quien con su conexión ----------
create extension dblink schema extensions;
create schema prueba_clase;
create table prueba_clase.respuestas (alumno integer, copia integer, dato jsonb);

insert into auth.users (id, email)
select md5('clase-' || n)::uuid, 'clase-' || n || '@alum.up.edu.pe' from generate_series(-1, 30) n;
insert into public.cursos (id, nombre, version_material, fin_semestre) values (md5('clase-curso')::uuid, 'Curso inventado', 'x', current_date);
insert into public.secciones (id, curso_id, nombre, docente_id)
values (md5('clase-seccion')::uuid, md5('clase-curso')::uuid, 'Clase', md5('clase--1')::uuid);
insert into public.matriculas (seccion_id, correo)
select md5('clase-seccion')::uuid, 'clase-' || n || '@alum.up.edu.pe' from generate_series(0, 30) n;
select privado.prueba_cargar('entrada', md5('clase-seccion')::uuid, '{}', 'sal-inventada-0002', privado.prueba_resumen_codigo('sal-inventada-0002', 'LUNA-22'),
  '[{"forma": "A", "version": "1", "preguntas": []}, {"forma": "B", "version": "1", "preguntas": []}]', '{"version": "1", "preguntas": []}');
update public.prueba_config set activa = true where momento = 'entrada';

-- El rollback se niega aunque la única prueba sea la de un inscrito marcado por error como ensayo. Los ERROR que salen aquí son los esperados.
insert into public.prueba_intentos (momento, user_id, forma, forma_version, encuesta_version, de_prueba)
values ('entrada', md5('clase-1')::uuid, 'A', '1', '1', true);
\set ON_ERROR_STOP off
\ir ../rollback/20261224100000_prueba_entrada.sql
\set ON_ERROR_STOP on
delete from public.prueba_intentos;

-- Corre a la vez, en conexiones distintas, una orden por alumno y copia. Todas esperan la misma señal.
create function prueba_clase.a_la_vez(p_orden text, p_desde integer, p_hasta integer, p_copias integer)
returns void language plpgsql as $$
declare
  conexion text := format('host=%L port=%s dbname=%L user=%L', split_part(current_setting('unix_socket_directories'), ',', 1),
    current_setting('port'), current_database(), current_user);
  total integer := (p_hasta - p_desde + 1) * p_copias;
  n integer;
  c integer;
  dato text;
begin
  delete from prueba_clase.respuestas;
  perform pg_advisory_lock(20270104);
  for n in p_desde..p_hasta loop
    for c in 1..p_copias loop
      perform extensions.dblink_connect(format('c%s_%s', n, c), conexion);
      perform extensions.dblink_send_query(format('c%s_%s', n, c), 'select pg_advisory_lock_shared(20270104)::text; '
        || format(p_orden, md5('clase-' || n)::uuid, c));
    end loop;
  end loop;
  for espera in 1..200 loop
    exit when (select count(*) from pg_locks where locktype = 'advisory' and objid = 20270104 and not granted) = total;
    perform pg_sleep(0.05);
  end loop;
  if (select count(*) from pg_locks where locktype = 'advisory' and objid = 20270104 and not granted) <> total then
    raise exception 'Fallo: no llegaron las % conexiones a la vez', total;
  end if;
  perform pg_advisory_unlock(20270104);
  for n in p_desde..p_hasta loop
    for c in 1..p_copias loop
      perform * from extensions.dblink_get_result(format('c%s_%s', n, c)) as r (x text);
      select r.x into dato from extensions.dblink_get_result(format('c%s_%s', n, c)) as r (x text);
      insert into prueba_clase.respuestas values (n, c, dato::jsonb);
      perform extensions.dblink_disconnect(format('c%s_%s', n, c));
    end loop;
  end loop;
end;
$$;

-- El reparto espera su turno: mientras uno está entrando, el siguiente aguarda y le toca la otra forma.
do $$
declare
  conexion text := format('host=%L port=%s dbname=%L user=%L', split_part(current_setting('unix_socket_directories'), ',', 1),
    current_setting('port'), current_database(), current_user);
  entrar constant text := 'select public.prueba_entrar(%L, ''LUNA-22'')::text';
begin
  perform extensions.dblink_connect('uno', conexion), extensions.dblink_connect('dos', conexion);
  perform extensions.dblink_exec('uno', 'begin');
  perform * from extensions.dblink('uno', format(entrar, md5('clase-1')::uuid)) as r (x text);
  perform extensions.dblink_send_query('dos', format(entrar, md5('clase-2')::uuid));
  perform pg_sleep(0.5);
  if extensions.dblink_is_busy('dos') <> 1 then
    raise exception 'Fallo: el reparto no espera a quien está entrando';
  end if;
  perform extensions.dblink_exec('uno', 'commit');
  perform * from extensions.dblink_get_result('dos') as r (x text);
  perform extensions.dblink_disconnect('uno'), extensions.dblink_disconnect('dos');
end;
$$;
do $$
begin
  if (select count(distinct forma) from public.prueba_intentos) <> 2 then
    raise exception 'Fallo: a los dos les tocó la misma forma';
  end if;
end;
$$;
delete from public.prueba_intentos;

-- Dos pestañas por alumno: 60 pedidos, 30 pruebas, 15 y 15.
select prueba_clase.a_la_vez('select public.prueba_entrar(%L, ''luna 22'')::text', 1, 30, 2);
do $$
begin
  if (select count(*) from prueba_clase.respuestas where dato ->> 'estado' = 'en_curso') <> 60 then
    raise exception 'Fallo: alguien no pudo entrar';
  elsif (select count(distinct dato ->> 'id') from prueba_clase.respuestas) <> 30 or (select count(*) from public.prueba_intentos) <> 30 then
    raise exception 'Fallo: dos pestañas crearon dos pruebas';
  elsif exists (select 1 from public.prueba_intentos group by forma having count(*) <> 15) then
    raise exception 'Fallo: las formas no quedaron 15 y 15: %',
      (select string_agg(forma || '=' || n, ' ') from (select forma, count(*) n from public.prueba_intentos group by 1) x);
  end if;
end;
$$;

-- Cada quien guarda su avance a la vez, con su propia pestaña.
select prueba_clase.a_la_vez('select public.prueba_guardar(user_id, id, ''prueba'', 1, id, 1, ''{"parrafo": "avance"}'', 2)::text
  from public.prueba_intentos where user_id = %L', 1, 30, 1);
-- Y entrega desde dos pestañas a la vez: vale una, y queda lo que mandó esa.
select prueba_clase.a_la_vez('select public.prueba_guardar(user_id, id, ''prueba'', 2, gen_random_uuid(), 1,
  jsonb_build_object(''parrafo'', %1$L || ''-'' || %2$s), 2, true)::text from public.prueba_intentos where user_id = %1$L', 1, 30, 2);
do $$
begin
  if (select count(*) from prueba_clase.respuestas where dato ->> 'estado' = 'entregada') <> 60 then
    raise exception 'Fallo: alguien no recibió la confirmación de su entrega';
  elsif (select count(*) from prueba_clase.respuestas where dato ? 'version') <> 30 then
    raise exception 'Fallo: entró más de una entrega por alumno';
  elsif (select count(*) from public.prueba_intentos i join prueba_clase.respuestas r
      on r.dato ? 'version' and i.user_id = md5('clase-' || r.alumno)::uuid
    where i.entregado is not null and i.version = 3 and i.respuestas ->> 'parrafo' = i.user_id || '-' || r.copia) <> 30 then
    raise exception 'Fallo: no quedaron 30 entregas completas con lo que mandó cada quien';
  end if;
end;
$$;

-- Se cierra la prueba y los 30 responden la encuesta a la vez, cada quien la suya.
update public.prueba_config set activa = false where momento = 'entrada';
select prueba_clase.a_la_vez('select public.prueba_guardar(user_id, id, ''encuesta'', version, id, 1, jsonb_build_object(''h1'', user_id), 0, true)::text
  from public.prueba_intentos where user_id = %L', 1, 30, 1);
do $$
begin
  if (select count(*) from public.prueba_intentos where encuesta_entregada is not null and encuesta ->> 'h1' = user_id::text
      and respuestas ->> 'parrafo' like user_id || '-%') <> 30 then
    raise exception 'Fallo: no quedaron 30 encuestas con su prueba intacta';
  end if;
end;
$$;
update public.prueba_config set activa = true where momento = 'entrada';

-- Una ráfaga de códigos al azar desde una cuenta no se salta el límite.
select prueba_clase.a_la_vez('select public.prueba_entrar(%L, ''X%s'')::text', 0, 0, 40);
do $$
begin
  if (select count(*) from prueba_clase.respuestas where dato ->> 'estado' = 'codigo_incorrecto') <> 10
    or (select count(*) from prueba_clase.respuestas where dato ->> 'estado' = 'espera') <> 30 then
    raise exception 'Fallo: la ráfaga probó más de diez códigos';
  end if;
end;
$$;

delete from auth.users where email like 'clase-%@alum.up.edu.pe' and email <> 'clase--1@alum.up.edu.pe';
do $$
begin
  if exists (select 1 from public.prueba_intentos) or exists (select 1 from public.prueba_codigos_fallidos) then
    raise exception 'Fallo: borrar la cuenta no borró su prueba';
  end if;
end;
$$;
delete from public.prueba_formas;
delete from public.prueba_config;
delete from public.matriculas where seccion_id = md5('clase-seccion')::uuid;
delete from public.secciones where id = md5('clase-seccion')::uuid;
delete from public.cursos where id = md5('clase-curso')::uuid;
delete from auth.users where email = 'clase--1@alum.up.edu.pe';
drop schema prueba_clase cascade;
drop extension dblink;

select 'Prueba de entrada: OK' as resultado;

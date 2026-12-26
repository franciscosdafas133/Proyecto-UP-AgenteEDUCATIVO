-- Borrado de datos de un alumno y de todo el piloto.
-- Ejecutar con un rol de administración en una base de pruebas, tras las migraciones. Cuentas y textos inventados.
-- Todo corre dos veces: sin las tablas que pueden faltar (sugerencias y dos de Supabase) y con ellas.
-- No se comprueba el «for update» de borrado_aplicar: necesita dos conexiones a la vez y esta prueba usa una.

-- ---------- Deshacer y volver a aplicar ----------
create temp table funciones_bd as
select p.oid::regprocedure::text as firma, md5(p.prosrc) as cuerpo, p.proacl::text as permisos
from pg_proc p where p.pronamespace in ('public'::regnamespace, 'privado'::regnamespace);
\ir ../rollback/20261226210000_borrar_datos.sql
do $$
begin
  if exists (select 1 from pg_proc p where p.pronamespace = 'privado'::regnamespace
    and (p.proname like 'borrar\_%' or p.proname like 'borrado\_%')) then
    raise exception 'Fallo: el rollback dejó alguna función';
  end if;
end;
$$;
\ir ../migrations/20261226210000_borrar_datos.sql
do $$
begin
  if exists (
    select 1 from funciones_bd a full join (
      select p.oid::regprocedure::text as firma, md5(p.prosrc) as cuerpo, p.proacl::text as permisos
      from pg_proc p where p.pronamespace in ('public'::regnamespace, 'privado'::regnamespace)
    ) b using (firma) where (a.cuerpo, a.permisos) is distinct from (b.cuerpo, b.permisos)) then
    raise exception 'Fallo: al volver a aplicar cambió alguna función';
  end if;
end;
$$;
drop table funciones_bd;

begin;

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

-- Foto completa de todas las tablas de auth, public y privado para comprobar cambios exactos.
create function pg_temp.foto() returns table (tabla text, fila text) language plpgsql as $$
declare
  t record;
begin
  for t in
    select quote_ident(n.nspname) || '.' || quote_ident(c.relname) as nombre
    from pg_class c join pg_namespace n on n.oid = c.relnamespace
    where c.relkind in ('r', 'p') and n.nspname in ('auth', 'public', 'privado')
    order by 1
  loop
    return query execute format('select %L::text, to_jsonb(x)::text from %s x', t.nombre, t.nombre);
  end loop;
end;
$$;

-- Las tablas de Supabase que pueden faltar. Como en supabase/auth (migrations/00_init_auth_schema y 20230322519590_add_flow_state_table), con las columnas que se usan.
create table if not exists auth.audit_log_entries (id uuid primary key default gen_random_uuid(), payload json);
create table if not exists auth.flow_state (id uuid primary key default gen_random_uuid(), user_id uuid);

-- ---------- Cuentas y estructura de prueba ----------
insert into privado.docentes_correo (email) values ('bd-docente@up.edu.pe');
insert into privado.equipo_correo (correo) values ('bd-equipo@up.edu.pe'), ('bd-equipo-sin-cuenta@up.edu.pe');
insert into privado.probador_correo (correo) values ('bd-probador@up.edu.pe');

insert into auth.users (id, email) values
  (md5('bd-docente')::uuid, 'bd-docente@up.edu.pe'),
  (md5('bd-docente-demo')::uuid, 'bd-docente-demo@up.edu.pe'),
  (md5('bd-duena')::uuid, 'bd-duena@up.edu.pe'),
  (md5('bd-equipo')::uuid, 'bd-equipo@up.edu.pe'),
  (md5('bd-probador')::uuid, 'bd-probador@up.edu.pe'),
  (md5('bd-a1')::uuid, 'bd-a1@alum.up.edu.pe'),
  (md5('bd-a2')::uuid, 'bd-a2@alum.up.edu.pe'),
  (md5('bd-demo')::uuid, 'bd-demo@alum.up.edu.pe');

insert into auth.identities (user_id, provider, identity_data)
select id, 'google', jsonb_build_object('email', email, 'full_name', 'Persona ' || email)
from auth.users where id <> md5('bd-demo')::uuid;

-- Una sola razón para protegerlas: bd-docente-demo, por su rol; bd-duena, por su sección.
update public.perfiles set rol = 'docente', es_demo = true where user_id = md5('bd-docente-demo')::uuid;
update public.perfiles set es_demo = true where user_id = md5('bd-demo')::uuid;

insert into public.cursos (id, nombre, version_material, fin_semestre)
values (md5('bd-curso')::uuid, 'Curso borrado', '2027-0', date '2027-02-17');
insert into public.temas (id, curso_id, unidad, tema)
values (md5('bd-tema')::uuid, md5('bd-curso')::uuid, 'U1', 'Tildación');
insert into public.practica_bancos (id, curso_id, tema, huella, contenido)
values (md5('bd-banco')::uuid, md5('bd-curso')::uuid, 'tildacion', 'bd-h1', '{"casos": []}');
insert into public.secciones (id, curso_id, nombre, docente_id) values
  (md5('bd-sec')::uuid, md5('bd-curso')::uuid, 'Sección A', md5('bd-docente')::uuid),
  (md5('bd-sec-demo')::uuid, md5('bd-curso')::uuid, 'Sección Demo', md5('bd-duena')::uuid);

insert into public.prueba_config (momento, codigo_sal, codigo_hash, seccion_id, ensayo_correos, encuesta, encuesta_version) values
  ('entrada', 'sal-borrado-00001', repeat('a', 64), md5('bd-sec')::uuid,
   array['bd-equipo@up.edu.pe', ' BD-A1@Alum.UP.edu.pe ', 'bd-a2@alum.up.edu.pe', 'bd-sin-cuenta@alum.up.edu.pe'], '{"preguntas": []}', 'e1'),
  ('salida', 'sal-borrado-00002', repeat('b', 64), md5('bd-sec')::uuid,
   array['bd-docente@up.edu.pe', 'bd-a1@alum.up.edu.pe'], '{"preguntas": []}', 'e1');
insert into public.prueba_formas (momento, forma, version, contenido) values
  ('entrada', 'A', 'v1', '{"preguntas": []}'),
  ('entrada', 'B', 'v1', '{"preguntas": []}'),
  ('salida', 'A', 'v1', '{"preguntas": []}');
insert into privado.prueba_claves (momento, forma, version, preguntas, contenido) values
  ('entrada', 'A', 'v1', '{"preguntas": []}', '{"preguntas": []}');

-- Llena todas las tablas que guardan actividad de una cuenta.
create function pg_temp.llenar_cuenta(etiqueta text, correo text, seccion uuid, con_datos_prueba boolean default false)
returns void language plpgsql as $$
declare
  yo uuid := md5(etiqueta)::uuid;
  curso uuid := md5('bd-curso')::uuid;
  ses uuid := md5('ses-' || etiqueta)::uuid;
  t_u uuid := md5('tu-' || etiqueta)::uuid;
  t_a uuid := md5('ta-' || etiqueta)::uuid;
  pr uuid := md5('pr-' || etiqueta)::uuid;
  qz uuid := md5('qz-' || etiqueta)::uuid;
  fm uuid := md5('fm-' || etiqueta)::uuid;
  pi uuid := md5('pi-' || etiqueta)::uuid;
begin
  insert into public.matriculas (seccion_id, correo, nombre, codigo)
  values (seccion, correo, 'Nombre ' || etiqueta, '2027' || substr(md5(etiqueta), 1, 4))
  on conflict do nothing;
  insert into public.alias_alumno (correo, nombre, apellido, codigo)
  values (correo, 'Ana', 'Ejemplo', '000' || lpad((abs(hashtext(etiqueta)) % 1000000)::text, 6, '0'));
  insert into public.sesiones (id, curso_id, user_id) values (ses, curso, yo);
  insert into public.turnos (id, sesion_id, rol, texto_anonimizado, creado) values
    (t_u, ses, 'user', 'Pregunta de ' || etiqueta, now() - interval '2 minutes');
  insert into public.turnos (id, sesion_id, rol, texto_anonimizado, pregunta_id, creado) values
    (t_a, ses, 'assistant', 'Respuesta a ' || etiqueta, t_u, now() - interval '1 minute');
  insert into public.etiquetas (turno_id, tema_id, tipo_error) values (t_u, md5('bd-tema')::uuid, 'Acentuación');
  insert into privado.equipo_marcas (turno_id, causa, nota) values (t_a, 'tutor', 'Marca de ' || etiqueta);
  insert into public.pruebas (sesion_id, estado) values (ses, '{"nota": 1}');
  insert into public.practicas (id, user_id, curso_id, tema, banco_id, estado)
  values (pr, yo, curso, 'tildacion', md5('bd-banco')::uuid, '{}');
  insert into public.practica_eventos (practica_id, fase, accion) values (pr, 'principal', 'iniciar');
  insert into public.quiz_intentos (id, user_id, curso_id, titulo, estado) values (qz, yo, curso, 'Quiz', '{}');
  insert into public.foto_metricas (id, user_id, curso_id, comprobante, estado, errores)
  values (fm, yo, curso, 'c-' || etiqueta, 'primera', '[{"tema":"Tildación"}]');
  insert into public.uso_chat (user_id) values (yo);
  insert into public.uso_ruta (user_id, ruta) values (yo, 'foto');
  insert into public.prueba_intentos (id, momento, user_id, forma, forma_version, encuesta_version, entregado, de_prueba)
  values (pi, 'entrada', yo, 'A', 'v1', 'e1', now(), false);
  insert into privado.prueba_decisiones (intento_id, item, acierto, quien, cuando)
  values (pi, 'q1', true, md5('bd-equipo')::uuid, now());
  insert into public.prueba_codigos_fallidos (user_id) values (yo);
  insert into privado.equipo_alumnos (user_id) values (yo);
  insert into public.sugerencias (user_id, pantalla, texto, turno_id, quiz_id, practica_id)
  values (yo, 'chat', 'Sugerencia de ' || etiqueta, t_a, qz, pr);
  insert into auth.flow_state (user_id) values (yo);
  insert into auth.audit_log_entries (payload) values
    (json_build_object('action', 'login', 'actor_id', yo, 'actor_username', correo, 'actor_name', 'Nombre ' || etiqueta)),
    (json_build_object('action', 'user_deleted', 'actor_id', md5('bd-admin')::uuid, 'traits', json_build_object('user_id', yo, 'user_email', correo)));

  if con_datos_prueba then
    insert into public.datos_prueba (tabla, id, docente_id) values
      ('sesiones', ses::text, md5('bd-docente')::uuid),
      ('practicas', pr::text, md5('bd-docente')::uuid),
      ('quiz_intentos', qz::text, md5('bd-docente')::uuid),
      ('foto_metricas', fm::text, md5('bd-docente')::uuid),
      ('alias_alumno', correo, md5('bd-docente')::uuid);
  end if;
end;
$$;

-- Dos alumnos completos, un demo en simulado_cuentas, un alumno solo en lista (sin cuenta) y datos de docente/equipo.
select pg_temp.llenar_cuenta('bd-a1', 'bd-a1@alum.up.edu.pe', md5('bd-sec')::uuid, true);
select pg_temp.llenar_cuenta('bd-a2', 'bd-a2@alum.up.edu.pe', md5('bd-sec')::uuid, true);
select pg_temp.llenar_cuenta('bd-demo', 'bd-demo@alum.up.edu.pe', md5('bd-sec-demo')::uuid, false);
insert into privado.simulado_cuentas (numero, user_id, seccion_id)
values (1, md5('bd-a1')::uuid, md5('bd-sec-demo')::uuid), (2, md5('bd-demo')::uuid, md5('bd-sec-demo')::uuid),
  (3, md5('bd-a2')::uuid, md5('bd-sec-demo')::uuid);

insert into public.matriculas (seccion_id, correo, nombre, codigo)
values (md5('bd-sec')::uuid, 'bd-sin-cuenta@alum.up.edu.pe', 'Sin Cuenta', '20279999');
insert into public.alias_alumno (correo, nombre, apellido, codigo)
values ('bd-sin-cuenta@alum.up.edu.pe', 'Luis', 'Pendiente', '000999999');
insert into public.datos_prueba (tabla, id, docente_id)
values ('alias_alumno', 'bd-sin-cuenta@alum.up.edu.pe', md5('bd-docente')::uuid);

-- Actividad propia de la docente y del equipo, más filas sin cuenta (foto histórica e intentos de seguridad).
insert into public.sesiones (id, curso_id, user_id, de_docente)
values (md5('ses-doc')::uuid, md5('bd-curso')::uuid, md5('bd-docente')::uuid, true);
insert into public.turnos (sesion_id, rol, texto_anonimizado)
values (md5('ses-doc')::uuid, 'user', 'Consulta de la docente');
insert into public.foto_metricas (id, user_id, curso_id, comprobante, estado) values
  (md5('fm-doc')::uuid, md5('bd-docente')::uuid, md5('bd-curso')::uuid, 'c-doc', 'primera'),
  (md5('fm-historica')::uuid, null, null, 'c-historica', 'primera');
insert into public.datos_prueba (tabla, id, docente_id)
values ('foto_metricas', md5('fm-historica')::uuid::text, md5('bd-docente')::uuid);
insert into public.prueba_intentos (momento, user_id, forma, forma_version, encuesta_version, entregado, de_prueba)
values ('entrada', md5('bd-equipo')::uuid, 'B', 'v1', 'e1', now(), true);
insert into privado.equipo_alumnos (user_id) values (md5('bd-docente')::uuid), (md5('bd-equipo')::uuid);
insert into public.intentos_seguridad (tipo, ruta, categoria, usuario_hash, seccion_id)
values ('detector', 'chat', 'prueba', repeat('f', 64), md5('bd-sec')::uuid);
insert into public.sugerencias (user_id, pantalla, texto) values (md5('bd-docente')::uuid, 'chat', 'Sugerencia de la docente');
insert into auth.audit_log_entries (payload) values
  (json_build_object('action', 'login', 'actor_id', md5('bd-docente')::uuid, 'actor_username', 'bd-docente@up.edu.pe')),
  -- Estas dos se borran con el piloto, como dice la guía: la docente actuó sobre un alumno, y el panel sobre la docente.
  (json_build_object('action', 'user_modified', 'actor_id', md5('bd-docente')::uuid, 'actor_username', 'bd-docente@up.edu.pe',
    'traits', json_build_object('user_id', md5('bd-a2')::uuid, 'user_email', 'bd-a2@alum.up.edu.pe'))),
  (json_build_object('action', 'user_modified', 'actor_id', '00000000-0000-0000-0000-000000000000', 'actor_username', 'service_role',
    'traits', json_build_object('user_id', md5('bd-docente')::uuid, 'user_email', 'bd-docente@up.edu.pe'))),
  (json_build_object('action', 'login', 'actor_id', md5('bd-ya-borrado')::uuid, 'actor_username', 'bd-ya-borrado@alum.up.edu.pe'));
-- Una cuenta con dos correos, uno de ellos de otra persona.
insert into auth.users (id, email) values (md5('bd-doble')::uuid, 'bd-doble@alum.up.edu.pe');
insert into auth.identities (user_id, provider, identity_data) values
  (md5('bd-doble')::uuid, 'google', '{"email": "bd-otra@alum.up.edu.pe"}');


-- ---------- Permisos: solo quien administra la base ----------
-- El esquema privado ya está cerrado; se abre aquí para comprobar que cada función también lo está.
grant usage on schema privado to anon, authenticated, service_role;
do $$
declare
  f record;
  rol text;
  quien text;
begin
  for f in select p.oid, p.proname, p.proconfig, p.prosecdef from pg_proc p
    where p.pronamespace = 'privado'::regnamespace and (p.proname like 'borrar\_%' or p.proname like 'borrado\_%')
  loop
    perform pg_temp.comprobar(f.proconfig @> array['search_path=""'] and not f.prosecdef, f.proname || ' fija search_path y no presta permisos');
    foreach rol in array array['public', 'anon', 'authenticated', 'service_role'] loop
      perform pg_temp.comprobar(not has_function_privilege(rol, f.oid, 'execute'), format('%s no ejecuta %s', rol, f.proname));
    end loop;
  end loop;
  -- Intentos reales: sin sesión, la clave del servidor y, con sesión, un alumno, la docente y el equipo.
  foreach quien in array array['anon', 'service_role', 'bd-a1', 'bd-docente', 'bd-equipo'] loop
    perform set_config('request.jwt.claim.sub', case when quien like 'bd-%' then md5(quien)::uuid::text else '' end, true);
    perform set_config('role', case when quien like 'bd-%' then 'authenticated' else quien end, true);
    begin
      perform * from privado.borrar_alumno('bd-a1@alum.up.edu.pe', 'bd-a1@alum.up.edu.pe');
      raise exception 'Fallo: % pudo borrar a un alumno', quien;
    exception when insufficient_privilege then
      if sqlerrm not like '%function borrar_alumno' then raise; end if;
    end;
    begin
      perform * from privado.borrar_piloto('BORRAR DATOS DEL PILOTO', true);
      raise exception 'Fallo: % pudo borrar el piloto', quien;
    exception when insufficient_privilege then
      if sqlerrm not like '%function borrar_piloto' then raise; end if;
    end;
    perform set_config('role', 'none', true);
  end loop;
  perform set_config('request.jwt.claim.sub', '', true);
end;
$$;
revoke usage on schema privado from anon, authenticated, service_role;

-- ---------- Ninguna tabla con datos de alumnos queda fuera ----------
-- Revisa el catálogo: tablas que llegan a una cuenta por llaves, a cualquier distancia; columnas con nombre de persona,
-- correo o cuenta, y columnas uuid sin llave (una cuenta guardada sin avisar). Devuelve las que no están en la lista de borrado.
create function pg_temp.sin_cubrir() returns setof text language sql as $$
  with recursive ajenas(tabla) as (values
    -- Sin datos de alumnos. Agregar aquí solo con esa seguridad.
    ('public.cursos'::regclass), ('public.secciones'), ('privado.docentes_correo'), ('privado.equipo_correo'), ('privado.probador_correo')
  ), llegan(tabla) as (
    select 'auth.users'::regclass
    union
    select c.conrelid::regclass from llegan l join pg_constraint c on c.contype = 'f' and c.confrelid = l.tabla
    where c.conrelid::regclass not in (select tabla from ajenas)
  ), nombradas as (
    select a.attrelid::regclass as tabla
    from pg_attribute a join pg_class t on t.oid = a.attrelid
    where t.relkind in ('r', 'p') and t.relnamespace::regnamespace::text in ('public', 'privado') and a.attnum > 0 and not a.attisdropped
      and (a.attname ~* '(correo|mail|user|usuario|cuenta|alumno|estudiante|persona|nombre|apellido|codigo)'
        or (a.atttypid in ('uuid'::regtype, 'uuid[]'::regtype)
          and not exists (select 1 from pg_constraint c where c.conrelid = a.attrelid and c.contype in ('f', 'p') and a.attnum = any(c.conkey))))
  )
  select t.tabla::oid::regclass::text from (select tabla from llegan union select tabla from nombradas) t
  where t.tabla not in (select tabla from ajenas)
    and t.tabla not in (select to_regclass(g.tabla) from privado.borrado_reglas() g where to_regclass(g.tabla) is not null)
$$;
do $$
declare
  nueva text;
  faltan text;
begin
  select string_agg(t, ', ') into faltan from pg_temp.sin_cubrir() t;
  if faltan is not null then
    raise exception 'Fallo: % guarda correo o cuenta y no se borra: agrégala a privado.borrado_reglas() y a llenar_cuenta()', faltan;
  end if;
  -- Y la revisión sirve: una tabla nueva de cualquiera de estas formas la hace fallar.
  foreach nueva in array array[
    'x uuid references auth.users (id)', 'x bigint references public.practica_eventos (id)', 'correo_contacto text', 'lista_correos text[]', 'x uuid'
  ] loop
    execute format('create table privado.bd_nueva (%s)', nueva);
    perform pg_temp.comprobar((select array_agg(t) from pg_temp.sin_cubrir() t) = array['privado.bd_nueva'], 'detecta una tabla nueva con ' || nueva);
    drop table privado.bd_nueva;
  end loop;
end;
$$;

-- ---------- Correos que no se aceptan ----------
select pg_temp.rechaza(format('select * from privado.borrar_alumno(%L)', c), 'No se borró nada: escribe el correo completo%', format('se niega con «%s»', c))
from unnest(array['', '   ', null, 'bd-a1', '@alum.up.edu.pe', 'bd-a1@', 'bd-a1 @alum.up.edu.pe', 'bd-a1@alum.up.edu.pe bd-a2@alum.up.edu.pe', '%@%@%']) c;
select pg_temp.rechaza(format('select * from privado.borrar_alumno(%L, %s)', c, segundo), 'No se borró nada: no hay datos con ese correo%', 'se niega si el correo no existe')
from unnest(array['nadie@alum.up.edu.pe', '%@alum.up.edu.pe', 'bd_a1@alum.up.edu.pe']) c, unnest(array['null', quote_literal(c)]) segundo;
select pg_temp.rechaza(format('select * from privado.borrar_alumno(%L, %s)', c, segundo), 'No se borró nada: ese correo es de una docente%', format('se niega con la cuenta protegida %s', c))
from unnest(array['bd-docente@up.edu.pe', ' BD-Docente@UP.edu.pe ', 'bd-docente-demo@up.edu.pe', 'bd-duena@up.edu.pe', 'bd-equipo@up.edu.pe', 'bd-probador@up.edu.pe', 'bd-equipo-sin-cuenta@up.edu.pe']) c,
  unnest(array['null', quote_literal(c)]) segundo;
select pg_temp.rechaza(format('select * from privado.borrar_alumno(%L, %L)', c, c), 'No se borró nada: ese correo está unido a otra%', 'se niega si la cuenta tiene dos correos')
from unnest(array['bd-doble@alum.up.edu.pe', 'bd-otra@alum.up.edu.pe']) c;
select pg_temp.rechaza(format('select * from privado.borrar_alumno(%L, %L)', 'bd-a1@alum.up.edu.pe', c), 'No se borró nada: para confirmar%', 'se niega si la confirmación es otra')
from unnest(array['', 'bd-a2@alum.up.edu.pe', 'si']) c;
select pg_temp.rechaza(format('select * from privado.borrar_piloto(%L, true)', c), 'No se borró nada: la frase%', 'se niega sin la frase exacta')
from unnest(array['', 'borrar datos del piloto', 'BORRAR']) c;

-- Un alumno de la lista que también es probador: la guía dice quitarlo antes de la lista de probadores.
savepoint probador;
insert into public.matriculas (seccion_id, correo) values (md5('bd-sec')::uuid, 'bd-probador@up.edu.pe');
select pg_temp.rechaza($q$ select * from privado.borrar_alumno('bd-probador@up.edu.pe', 'bd-probador@up.edu.pe') $q$, 'No se borró nada: ese correo es de una docente%', 'se niega con un alumno probador');
delete from privado.probador_correo where correo = 'bd-probador@up.edu.pe';
select pg_temp.comprobar((select bool_and(quedan = 0) from privado.borrar_alumno('bd-probador@up.edu.pe', 'bd-probador@up.edu.pe'))
  and not exists (select 1 from pg_temp.foto() f where f.fila like '%bd-probador@%'), 'fuera de la lista de probadores sí se borra');
rollback to savepoint probador;

-- ---------- El recorrido completo ----------
create function pg_temp.fallar_borrado() returns trigger language plpgsql as $$
begin
  raise exception 'fallo provocado';
end;
$$;
create function pg_temp.omitir_borrado() returns trigger language plpgsql as $$
begin
  return null;
end;
$$;

-- El plazo se cumple a medianoche de Lima (05:00 UTC). Es la misma función, con otro nombre y la hora fija.
create trigger bd_falla before delete on auth.users for each statement execute function pg_temp.fallar_borrado();
do $$
declare
  original text := pg_get_functiondef('privado.borrar_piloto(text,boolean)'::regprocedure);
  hora text;
  extra text;
begin
  perform pg_temp.comprobar(original like '%now()%', 'borrar_piloto mira la hora con now()');
  foreach hora in array array['2027-08-17 04:59:59+00', '2027-08-17 05:00:00+00'] loop
    execute replace(replace(original, 'privado.borrar_piloto(', 'pg_temp.piloto_a_las('), 'now()', format('%L::timestamptz', hora));
    foreach extra in array array['', ', false', ', null'] loop
      perform pg_temp.rechaza(format('select * from pg_temp.piloto_a_las(%L%s)', 'BORRAR DATOS DEL PILOTO', extra),
        case when hora like '%04:59:59%' then 'No se borró nada: los datos se guardan hasta%' else 'fallo provocado' end, 'el plazo a las ' || hora);
    end loop;
  end loop;
end;
$$;
drop trigger bd_falla on auth.users;

-- Corre una orden que solo debe contar y otra que debe borrar lo mismo; devuelve cuántas filas borró.
create function pg_temp.simular_y_borrar(simular text, borrar text, caso text) returns bigint language plpgsql as $$
declare
  cambios bigint;
  total bigint;
begin
  drop table if exists antes, simulado, borrado;
  create temp table antes as select * from pg_temp.foto();
  execute 'create temp table simulado as ' || simular;
  perform pg_temp.comprobar(not exists ((select * from antes except all select * from pg_temp.foto()) union all (select * from pg_temp.foto() except all select * from antes)),
    caso || ': la simulación no cambia nada');
  perform pg_temp.comprobar((select bool_and(accion = 'simulacion' and filas = quedan) from simulado), caso || ': la simulación dice que nada se borró');

  -- Todo o nada: falla el último paso, o una tabla no suelta sus filas.
  create trigger bd_falla before delete on auth.users for each statement execute function pg_temp.fallar_borrado();
  perform pg_temp.rechaza(borrar, 'fallo provocado', caso || ': un fallo al final lo detiene');
  drop trigger bd_falla on auth.users;
  create trigger bd_omite before delete on public.alias_alumno for each row execute function pg_temp.omitir_borrado();
  perform pg_temp.rechaza(borrar, 'No se borró nada: quedaban % filas en public.alias_alumno%', caso || ': si quedan filas, se deshace');
  drop trigger bd_omite on public.alias_alumno;
  perform pg_temp.comprobar(not exists ((select * from antes except all select * from pg_temp.foto()) union all (select * from pg_temp.foto() except all select * from antes)),
    caso || ': un borrado que falla no cambia nada');

  execute 'create temp table borrado as ' || borrar;
  perform pg_temp.comprobar((select bool_and(accion = 'borrado' and quedan = 0) from borrado), caso || ': quedan cero filas');
  perform pg_temp.comprobar(not exists (select 1 from simulado s full join borrado b using (tabla) where s.filas is distinct from b.filas), caso || ': borra lo que simuló');
  -- Lo único que cambió son las filas contadas. prueba_config se corrige, no se borra.
  select count(*) into cambios from (select * from antes except all select * from pg_temp.foto()) x;
  select filas into total from borrado where tabla = 'TOTAL';
  perform pg_temp.comprobar(cambios = total, format('%s: cambiaron %s filas y dijo %s', caso, cambios, total));
  perform pg_temp.comprobar((select count(*) = (select filas from borrado where tabla = 'public.prueba_config') and bool_and(x.tabla = 'public.prueba_config')
    from (select * from pg_temp.foto() except all select * from antes) x), caso || ': no agrega ni cambia otra fila');
  return total;
end;
$$;

create function pg_temp.recorrido(caso text) returns void language plpgsql as $$
declare
  yo text := md5('bd-a1')::uuid::text;
  sin_filas text;
begin
  -- Cada tabla de la lista tiene filas del alumno: si no, borrarla no quedaría probado.
  select string_agg(tabla, ', ') into sin_filas from privado.borrar_alumno('bd-a1@alum.up.edu.pe') where filas = 0 and tabla <> 'public.intentos_seguridad';
  perform pg_temp.comprobar(sin_filas is null, format('%s: agrega a llenar_cuenta() filas de %s', caso, sin_filas));

  -- Con mayúsculas y espacios a los lados es el mismo correo.
  perform pg_temp.simular_y_borrar($q$ select * from privado.borrar_alumno('  BD-A1@Alum.UP.edu.pe ') $q$,
    $q$ select * from privado.borrar_alumno('bd-a1@alum.up.edu.pe', ' BD-A1@alum.up.edu.pe') $q$, caso || ', un alumno');
  -- Ni su correo, ni su nombre, ni su cuenta, ni lo que colgaba de ella, en ninguna tabla.
  perform pg_temp.comprobar(not exists (select 1 from pg_temp.foto() f where f.fila ilike '%bd-a1%' or f.fila like '%' || yo || '%'
    or f.fila like any (select '%' || md5(p || 'bd-a1')::uuid::text || '%' from unnest(array['ses-', 'tu-', 'ta-', 'pr-', 'qz-', 'fm-', 'pi-']) p)),
    caso || ': no queda rastro del alumno');
  perform pg_temp.comprobar((select min(filas) > 0 from privado.borrar_alumno('bd-a2@alum.up.edu.pe') where tabla <> 'public.intentos_seguridad'),
    caso || ': el otro alumno conserva filas en todas las tablas');
  perform pg_temp.comprobar((select ensayo_correos = array['bd-equipo@up.edu.pe', 'bd-a2@alum.up.edu.pe', 'bd-sin-cuenta@alum.up.edu.pe'] from public.prueba_config where momento = 'entrada'),
    caso || ': la lista de ensayo conserva a los demás, en orden');
  perform pg_temp.rechaza($q$ select * from privado.borrar_alumno('bd-a1@alum.up.edu.pe', 'bd-a1@alum.up.edu.pe') $q$, 'No se borró nada: no hay datos%', caso || ': repetirlo avisa que ya no hay datos');

  -- Un alumno de la lista que nunca entró: matrícula, nombre, lista de ensayo y marca de prueba.
  perform pg_temp.comprobar(pg_temp.simular_y_borrar($q$ select * from privado.borrar_alumno('bd-sin-cuenta@alum.up.edu.pe') $q$,
    $q$ select * from privado.borrar_alumno('bd-sin-cuenta@alum.up.edu.pe', 'bd-sin-cuenta@alum.up.edu.pe') $q$, caso || ', alumno sin cuenta') = 4,
    caso || ': borra a un alumno sin cuenta');

  perform pg_temp.simular_y_borrar('select * from privado.borrar_piloto()', $q$ select * from privado.borrar_piloto('BORRAR DATOS DEL PILOTO', true) $q$, caso || ', piloto');
  perform pg_temp.comprobar(not exists (select 1 from pg_temp.foto() f where f.fila ilike '%alum.up.edu.pe%'
    or f.fila like any (select '%' || md5(e)::uuid::text || '%' from unnest(array['bd-a2', 'bd-demo', 'bd-doble', 'bd-ya-borrado']) e)),
    caso || ': no queda rastro de ningún alumno');
  perform pg_temp.comprobar(not exists (select 1 from public.foto_metricas where user_id is null) and not exists (select 1 from public.intentos_seguridad)
    and not exists (select 1 from public.datos_prueba where id = md5('fm-historica')::uuid::text),
    caso || ': borra las fotos sin cuenta, su marca de prueba y los intentos de seguridad');
  perform pg_temp.comprobar((select filas = 0 from privado.borrar_piloto() where tabla = 'TOTAL'), caso || ': repetir la simulación del piloto da cero');
  -- Lo que se conserva. simular_y_borrar ya comprobó que no cambió nada más que lo contado.
  perform pg_temp.comprobar(
    (select count(*) = 5 from auth.users where id in (md5('bd-docente')::uuid, md5('bd-docente-demo')::uuid, md5('bd-duena')::uuid, md5('bd-equipo')::uuid, md5('bd-probador')::uuid))
    and exists (select 1 from public.cursos where id = md5('bd-curso')::uuid)
    and exists (select 1 from public.temas where id = md5('bd-tema')::uuid)
    and exists (select 1 from public.practica_bancos where id = md5('bd-banco')::uuid)
    and exists (select 1 from public.cupos_ruta)
    and (select count(*) = 2 from public.secciones where curso_id = md5('bd-curso')::uuid)
    and (select count(*) = 3 from public.prueba_formas)
    and (select count(*) = 1 from privado.prueba_claves)
    and (select ensayo_correos = array['bd-equipo@up.edu.pe'] from public.prueba_config where momento = 'entrada')
    and (select ensayo_correos = array['bd-docente@up.edu.pe'] from public.prueba_config where momento = 'salida')
    and exists (select 1 from public.turnos where sesion_id = md5('ses-doc')::uuid)
    and exists (select 1 from public.foto_metricas where comprobante = 'c-doc')
    and exists (select 1 from public.prueba_intentos where user_id = md5('bd-equipo')::uuid),
    caso || ': conserva el curso, la prueba, la docente y el equipo');
end;
$$;

savepoint completo;
drop table public.sugerencias, auth.audit_log_entries, auth.flow_state;
select pg_temp.recorrido('sin las tablas opcionales');
rollback to savepoint completo;
select pg_temp.recorrido('con las tablas opcionales');
select pg_temp.comprobar((select array_agg(user_id) = array[md5('bd-docente')::uuid] from public.sugerencias) and (select count(*) = 1 from auth.audit_log_entries), 'conserva la sugerencia y los accesos de la docente');

rollback;

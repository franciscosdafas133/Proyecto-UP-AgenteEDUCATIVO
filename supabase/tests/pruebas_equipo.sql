-- Apartado de pruebas: quién entra, qué cuentas se pueden abrir, leer y reiniciar, y que el reinicio no toca nada de nadie más.
-- Ejecutar con un rol de administración en una base de pruebas, tras las migraciones. Cuentas y textos inventados.

-- ---------- Deshacer y volver a aplicar ----------
-- Estos archivos traen su propio begin/commit. Va primero: otras pruebas vuelven a aplicar migraciones anteriores y dejan sus vistas.
insert into privado.probador_correo values ('pe-queda@up.edu.pe');
create temp table funciones as
select p.oid::regprocedure::text as firma, md5(p.prosrc) as cuerpo, p.proacl::text as permisos
from pg_proc p where p.pronamespace in ('public'::regnamespace, 'privado'::regnamespace);
\ir ../rollback/20261227100000_sugerencias.sql
\ir ../rollback/20261226200000_pruebas_equipo.sql
do $$
begin
  if exists (select 1 from pg_proc p where p.pronamespace in ('public'::regnamespace, 'privado'::regnamespace)
    and (p.proname like '%simulado%' or p.proname like '%probador%' or p.prosrc like '%probadores%'))
    or to_regclass('privado.simulados') is not null or to_regclass('privado.simulado_cuentas') is not null
    or to_regclass('privado.probadores') is not null or pg_get_viewdef('privado.equipo_cuentas'::regclass) not like '%equipo_correo%' then
    raise exception 'Fallo: el rollback dejó algo';
  end if;
end;
$$;
\ir ../migrations/20261226200000_pruebas_equipo.sql
\ir ../migrations/20261227100000_sugerencias.sql
do $$
begin
  if exists (
    select 1 from funciones a full join (
      select p.oid::regprocedure::text as firma, md5(p.prosrc) as cuerpo, p.proacl::text as permisos
      from pg_proc p where p.pronamespace in ('public'::regnamespace, 'privado'::regnamespace)
    ) b using (firma) where (a.cuerpo, a.permisos) is distinct from (b.cuerpo, b.permisos)) then
    raise exception 'Fallo: al volver a aplicar cambió alguna función';
  end if;
  if not exists (select 1 from privado.probador_correo where correo = 'pe-queda@up.edu.pe') then
    raise exception 'Fallo: el rollback perdió la lista de probadores';
  end if;
end;
$$;
delete from privado.probador_correo;
drop table funciones;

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

-- Deja la sesión como la de esa cuenta, con el token que daría Supabase según cómo entró.
create function pg_temp.entra(cuenta text, metodo text default 'oauth', proveedores text default '["google"]')
returns void language plpgsql as $$
begin
  perform set_config('request.jwt.claim.sub', md5(cuenta)::uuid::text, true);
  perform set_config('request.jwt.claims', format(
    '{"sub": "%s", "role": "authenticated", "amr": [{"method": "%s", "timestamp": 1}], "app_metadata": {"providers": %s}, "user_metadata": {"amr": [{"method": "oauth"}], "providers": ["google"]}}',
    md5(cuenta)::uuid, metodo, proveedores), true);
end;
$$;

-- Cuentas: pe-1 a pe-8 son de demostración en la sección C; las demás, personas inventadas con Google.
insert into auth.users (id, email)
select md5(n)::uuid, n || '@alum.up.edu.pe' from unnest(array['pe-1', 'pe-2', 'pe-3', 'pe-4', 'pe-5', 'pe-6', 'pe-7', 'pe-8', 'pe-real', 'pe-mixta']) n
union all select md5(n)::uuid, n || '@up.edu.pe' from unnest(array['pe-docente-c', 'pe-desarrolla', 'pe-prueba', 'pe-profe', 'pe-ajena']) n;
insert into auth.identities (user_id, provider, identity_data)
select id, 'google', jsonb_build_object('email', email) from auth.users
where id in (md5('pe-real')::uuid, md5('pe-desarrolla')::uuid, md5('pe-prueba')::uuid, md5('pe-profe')::uuid, md5('pe-ajena')::uuid)
union all values (md5('pe-mixta')::uuid, 'google', '{"email": "pe-prueba@up.edu.pe"}'::jsonb), (md5('pe-mixta')::uuid, 'google', '{}'::jsonb);
update public.perfiles set es_demo = true where user_id in (select md5('pe-' || n)::uuid from generate_series(1, 8) n);
update public.perfiles set rol = 'docente', es_demo = user_id = md5('pe-docente-c')::uuid
where user_id in (md5('pe-docente-c')::uuid, md5('pe-profe')::uuid, md5('pe-ajena')::uuid);
insert into privado.equipo_correo values ('pe-desarrolla@up.edu.pe');
insert into privado.probador_correo values ('pe-prueba@up.edu.pe'), ('pe-profe@up.edu.pe');
select pg_temp.rechaza($q$ insert into privado.probador_correo values (' PE@up.edu.pe') $q$, '%probador_correo_correo_check%', 'la lista exige el correo en minúsculas y sin espacios');

insert into public.cursos (id, nombre, version_material, fin_semestre) values (md5('pe-curso')::uuid, 'Curso inventado', 'x', current_date);
insert into public.secciones (id, curso_id, nombre, docente_id) values
  (md5('pe-c')::uuid, md5('pe-curso')::uuid, 'C', md5('pe-docente-c')::uuid),
  (md5('pe-verdadera')::uuid, md5('pe-curso')::uuid, 'V', md5('pe-profe')::uuid);
insert into public.matriculas (seccion_id, correo)
select md5('pe-c')::uuid, 'pe-' || n || '@alum.up.edu.pe' from generate_series(1, 8) n
union all values (md5('pe-verdadera')::uuid, 'pe-real@alum.up.edu.pe'), (md5('pe-verdadera')::uuid, 'pe-prueba@up.edu.pe');
insert into public.practica_bancos (id, curso_id, tema, huella, contenido) values (md5('pe-banco')::uuid, md5('pe-curso')::uuid, 'coma', 'pe', '{"casos": []}');
insert into public.prueba_config (momento, codigo_sal, codigo_hash, seccion_id, encuesta, encuesta_version)
values ('entrada', 'sal-inventada-0001', repeat('a', 64), md5('pe-verdadera')::uuid, '{"preguntas": []}', 'h1');
insert into public.prueba_formas (momento, forma, version, contenido) values ('entrada', 'A', 'v', '{}');

-- ---------- Elegir a los 6 ----------
select pg_temp.rechaza($q$ select privado.simulados_elegir(md5('pe-verdadera')::uuid) $q$, 'No cambié nada%', 'una sección con personas no sirve');
select privado.simulados_elegir(md5('pe-c')::uuid);
select pg_temp.comprobar((select array_agg(user_id order by numero) = array(select md5('pe-' || n)::uuid from generate_series(3, 8) n)
  and bool_and(docente_id = md5('pe-docente-c')::uuid) from privado.simulados), 'quedan los 6 últimos de la sección');
-- Una persona en cualquier sección de esa docente, aunque todavía no haya entrado, deja las pruebas cerradas hasta que salga.
insert into public.secciones (id, curso_id, nombre, docente_id) values (md5('pe-otra')::uuid, md5('pe-curso')::uuid, 'O', md5('pe-docente-c')::uuid);
do $$
declare
  caso record;
begin
  for caso in select * from (values ('pe-c', 'pe-real@alum.up.edu.pe'), ('pe-otra', 'pe-real@alum.up.edu.pe'), ('pe-c', 'pe-no-entro@alum.up.edu.pe')) v(seccion, correo) loop
    insert into public.matriculas (seccion_id, correo) values (md5(caso.seccion)::uuid, caso.correo);
    perform pg_temp.comprobar((select count(*) = 0 from privado.simulados), 'una persona en la sala cierra las pruebas: ' || caso.seccion || ' ' || caso.correo);
    perform pg_temp.rechaza($q$ select privado.simulados_elegir(md5('pe-c')::uuid) $q$, 'No cambié nada%no es de demostración, y quien prueba lo vería en la sala.',
      'elegir dice por qué no: ' || caso.seccion || ' ' || caso.correo);
    delete from public.matriculas where seccion_id = md5(caso.seccion)::uuid and correo = caso.correo;
  end loop;
  perform pg_temp.comprobar((select count(*) = 6 from privado.simulados), 'al salir esa persona vuelven los 6');
end;
$$;
select pg_temp.comprobar((select count(*) = 6 from public.alias_alumno a join privado.simulados s using (correo)), 'con nombre de ejemplo');

-- Una fila en cada tabla que cuelga de una cuenta.
create function pg_temp.llenar(cuenta text) returns void language plpgsql as $$
declare
  yo uuid := md5(cuenta)::uuid;
  curso uuid := md5('pe-curso')::uuid;
begin
  insert into public.sesiones (id, curso_id, user_id) values (md5('s-' || cuenta)::uuid, curso, yo);
  insert into public.turnos (id, sesion_id, rol, texto_anonimizado, creado) values
    (md5('p-' || cuenta)::uuid, md5('s-' || cuenta)::uuid, 'user', 'Pregunta de ' || cuenta, now() - interval '2 minutes'),
    (md5('r-' || cuenta)::uuid, md5('s-' || cuenta)::uuid, 'assistant', 'Respuesta a ' || cuenta, now() - interval '1 minute');
  insert into public.etiquetas (turno_id, tipo_error) values (md5('p-' || cuenta)::uuid, 'Acentuación');
  insert into privado.equipo_marcas (turno_id, causa) values (md5('r-' || cuenta)::uuid, 'tutor');
  insert into public.pruebas (sesion_id, estado) values (md5('s-' || cuenta)::uuid, '{}');
  insert into public.practicas (id, user_id, curso_id, tema, banco_id, estado) values (md5('pr-' || cuenta)::uuid, yo, curso, 'coma', md5('pe-banco')::uuid, '{}');
  insert into public.practica_eventos (practica_id, fase, accion) values (md5('pr-' || cuenta)::uuid, 'principal', 'iniciar');
  insert into public.quiz_intentos (user_id, curso_id, titulo, estado) values (yo, curso, 'Quiz', '{}');
  insert into public.foto_metricas (user_id, curso_id, comprobante, estado) values (yo, curso, 'x', 'primera');
  insert into public.prueba_intentos (id, momento, user_id, forma, forma_version, encuesta_version, entregado, de_prueba)
    values (md5('i-' || cuenta)::uuid, 'entrada', yo, 'A', 'v', 'h1', now(), true);
  insert into privado.prueba_decisiones (intento_id, item, acierto, cuando) values (md5('i-' || cuenta)::uuid, 'q', true, now());
  insert into public.prueba_codigos_fallidos (user_id) values (yo);
  insert into public.uso_chat (user_id) values (yo);
  insert into public.uso_ruta (user_id, ruta) values (yo, 'foto');
  insert into public.sugerencias (user_id, pantalla, texto) values (yo, 'chat', 'Sugerencia de ' || cuenta);
end;
$$;
-- Todas las filas de todas las tablas, para comparar antes y después.
create function pg_temp.foto() returns table (tabla text, fila text) language plpgsql as $$
declare
  t record;
begin
  for t in select c.oid::regclass::text as nombre from pg_class c
    where c.relkind in ('r', 'p') and c.relnamespace in ('public'::regnamespace, 'privado'::regnamespace) loop
    return query execute format('select %L::text, to_jsonb(x)::text from %s x', t.nombre, t.nombre);
  end loop;
end;
$$;
select pg_temp.llenar(n) from unnest(array['pe-4', 'pe-1', 'pe-real', 'pe-prueba', 'pe-docente-c']) n;
create temp table antes on commit drop as select * from pg_temp.foto();
select pg_temp.llenar('pe-3');

-- Toda llave a auth.users: o el reinicio la limpia, y entonces la prueba puso una fila, o está aquí con su motivo.
do $$
declare
  l record;
  hay boolean;
begin
  for l in select c.conrelid::regclass::text || '.' || a.attname as columna, c.conrelid::regclass::text as tabla, a.attname as campo
    from pg_constraint c join pg_attribute a on a.attrelid = c.conrelid and a.attnum = any (c.conkey)
    where c.contype = 'f' and c.confrelid = 'auth.users'::regclass and c.connamespace <> 'auth'::regnamespace loop
    continue when l.columna in (
      'perfiles.user_id', 'matriculas.user_id', -- se conservan
      'privado.simulado_cuentas.user_id', 'privado.equipo_alumnos.user_id', -- su lugar entre los 6 y su número
      'secciones.docente_id', 'datos_prueba.docente_id', 'privado.prueba_decisiones.quien'); -- nunca es un alumno
    execute format('select exists (select 1 from %s where %I = %L)', l.tabla, l.campo, md5('pe-3')::uuid) into hay;
    perform pg_temp.comprobar(hay, format('%s cuelga de una cuenta: agrégala al reinicio y a esta prueba', l.columna));
  end loop;
end;
$$;

-- ---------- Quién no entra ----------
create temp table ordenes (orden text);
insert into ordenes values ('select * from public.simulado_cuenta(1)'), ('select * from public.simulado_cuenta(0)'),
  ('select * from public.simulados_resumen()'), ('select * from public.simulado_hilo(1)'), ('select public.simulado_reiniciar(1)');
create temp table del_equipo (orden text);
insert into del_equipo values ('select * from public.equipo_turnos()'), ('select * from public.equipo_marcadas()'), ('select * from public.equipo_encuesta()'),
  ('select * from public.equipo_entregas()'), ('select * from public.equipo_practica()'), ('select * from public.equipo_quiz()'),
  ('select public.equipo_marcar(md5(''r-pe-real'')::uuid, ''tutor'')'), ('select public.validar_etiqueta(md5(''p-pe-real'')::uuid, true)'),
  ('select public.diagnostico_leer(''entrada'')'), ('select public.diagnostico_decidir(md5(''i-pe-real'')::uuid, ''[]'')'),
  ('select public.simulado_reiniciar_todos()');
grant select on ordenes, del_equipo to anon, authenticated;

set local role authenticated;
do $$
declare
  quien record;
  o record;
begin
  for quien in select * from (values
    ('pe-real', 'oauth', '["google"]', 'un alumno'), ('pe-ajena', 'oauth', '["google"]', 'una docente fuera de la lista'),
    ('pe-3', 'magiclink', '["email"]', 'un alumno simulado'), ('pe-docente-c', 'magiclink', '["email"]', 'la docente simulada'),
    ('pe-prueba', 'password', '["email", "google"]', 'un probador con contraseña'),
    ('pe-prueba', 'magiclink', '["google"]', 'un probador con un enlace por correo'),
    ('pe-prueba', 'oauth', '["google", "github"]', 'un probador con otro proveedor'),
    ('pe-desarrolla', 'password', '["email", "google"]', 'un desarrollador con contraseña'),
    ('pe-mixta', 'oauth', '["google"]', 'dos identidades de Google, una sin correo')) v(cuenta, metodo, proveedores, nombre) loop
    perform pg_temp.entra(quien.cuenta, quien.metodo, quien.proveedores);
    perform pg_temp.comprobar(public.simulado_acceso() is null, quien.nombre || ' no tiene acceso');
    for o in select orden from ordenes loop
      perform pg_temp.rechaza(o.orden, 'no probador', quien.nombre || ': ' || o.orden);
    end loop;
    perform pg_temp.rechaza('select public.simulado_reiniciar_todos()', 'no equipo', quien.nombre || ': reiniciar todas');
  end loop;
  perform set_config('request.jwt.claims', '', true);
  perform pg_temp.comprobar(public.simulado_acceso() is null, 'sin datos en el token no hay acceso');

  -- El probador y la profesora: nada de lo del desarrollador.
  foreach quien.cuenta in array array['pe-prueba', 'pe-profe'] loop
    perform pg_temp.entra(quien.cuenta);
    perform pg_temp.comprobar(public.simulado_acceso() = 'probador' and not public.es_equipo(), quien.cuenta || ' es probador y no del equipo');
    for o in select orden from del_equipo loop
      perform pg_temp.rechaza(o.orden, 'no equipo', quien.cuenta || ': ' || o.orden);
    end loop;
  end loop;
end;
$$;
reset role;
set local role anon;
do $$
declare
  o record;
begin
  for o in select orden from ordenes union all values ('select public.simulado_acceso()'), ('select public.simulado_reiniciar_todos()') loop
    perform pg_temp.rechaza(o.orden, 'permission denied for function%', 'anónimo: ' || o.orden);
  end loop;
end;
$$;
reset role;
do $$
declare
  r text;
  t text;
begin
  foreach r in array array['anon', 'authenticated', 'service_role'] loop
    foreach t in array array['probador_correo', 'simulado_cuentas', 'probadores', 'simulados', 'equipo_cuentas'] loop
      perform pg_temp.comprobar(not has_table_privilege(r, 'privado.' || t, 'select, insert, update, delete, truncate'), format('%s no toca privado.%s', r, t));
    end loop;
    foreach t in array array['simulados_elegir(uuid)', 'es_probador()', 'exigir_probador()', 'simulado_vaciar(uuid)', 'prueba_entra_como(uuid, text)'] loop
      perform pg_temp.comprobar(not has_function_privilege(r, 'privado.' || t, 'execute'), format('%s no llama a privado.%s', r, t));
    end loop;
  end loop;
end;
$$;

-- ---------- Lo que ve el probador ----------
set local role authenticated;
select pg_temp.entra('pe-prueba');
select pg_temp.comprobar((select count(*) = 6 and count(distinct nombre) >= 1 and bool_and(nombre <> '')
  and count(*) filter (where conversaciones = 1 and practicas = 1 and quizzes = 1 and prueba = 'entregada' and ultima is not null) = 2
  and count(*) filter (where conversaciones = 0 and practicas = 0 and quizzes = 0 and prueba = 'sin empezar' and ultima is null) = 4
  from public.simulados_resumen()), 'lo que hizo cada uno');
select pg_temp.comprobar((select array_agg(texto) = array['Respuesta a pe-3', 'Pregunta de pe-3'] from public.simulado_hilo(1)), 'lee su conversación');
select pg_temp.comprobar((select user_id = md5('pe-3')::uuid and nombre is not null from public.simulado_cuenta(1)), 'abre al primero');
select pg_temp.comprobar((select user_id = md5('pe-docente-c')::uuid and nombre is null from public.simulado_cuenta(0)), 'abre a la docente de esa sección');
-- Fuera de los 6 no hay nada que abrir, leer ni reiniciar.
do $$
declare
  n integer;
begin
  foreach n in array array[-1, 7, 99, null] loop
    perform pg_temp.comprobar((select count(*) = 0 from public.simulado_cuenta(n)) and (select count(*) = 0 from public.simulado_hilo(n)), 'fuera de los 6: ' || coalesce(n::text, 'nada'));
    perform pg_temp.rechaza(format('select public.simulado_reiniciar(%L)', n), 'sin alumno', 'reiniciar fuera de los 6');
  end loop;
  perform pg_temp.rechaza('select public.simulado_reiniciar(0)', 'sin alumno', 'la docente no se reinicia');
end;
$$;
reset role;

-- La sala de esa sección muestra lo que hizo.
create function pg_temp.en_la_sala() returns bigint language sql as $$
  select count(*) from unnest(array['turnos', 'pruebas', 'practicas']) q,
    public.sala_docente(md5('pe-docente-c')::uuid, q, md5('pe-c')::uuid) f where f::text like '%pe-3%';
$$;
select pg_temp.comprobar(pg_temp.en_la_sala() >= 4, 'la sala muestra lo del alumno simulado');

-- ---------- Reiniciar ----------
set local role authenticated;
select pg_temp.entra('pe-prueba');
select public.simulado_reiniciar(1);
select pg_temp.comprobar((select ultima is null and conversaciones = 0 from public.simulados_resumen() where numero = 1)
  and (select count(*) = 0 from public.simulado_hilo(1)), 'ya no queda nada en /pruebas');
reset role;
select pg_temp.comprobar(pg_temp.en_la_sala() = 0, 'ni en la sala');
-- Deja la base exactamente como antes de que usara EDÜKA: nada suyo de más y nada ajeno de menos.
select pg_temp.comprobar(not exists ((select * from antes except all select * from pg_temp.foto()) union all (select * from pg_temp.foto() except all select * from antes)),
  'el reinicio no toca ninguna fila de otra cuenta');

select pg_temp.llenar('pe-3');
set local role authenticated;
select pg_temp.entra('pe-desarrolla');
select pg_temp.comprobar(public.simulado_acceso() = 'desarrollador', 'un desarrollador también prueba');
select public.simulado_reiniciar_todos();
select pg_temp.comprobar((select count(*) = 6 and bool_and(ultima is null) from public.simulados_resumen()), 'reiniciar todas deja a los 6 como nuevos');
reset role;
select pg_temp.comprobar((select count(*) = 4 from public.sesiones where user_id in (select md5(n)::uuid from unnest(array['pe-1', 'pe-real', 'pe-prueba', 'pe-docente-c']) n)),
  'y no toca a la docente, a otros de demostración ni a personas');

-- ---------- El probador con su propia cuenta es ensayo ----------
set local role authenticated;
select pg_temp.comprobar((select count(*) = 2 and bool_and(texto like '%pe-real') from public.equipo_turnos())
  and (select count(*) = 2 from public.equipo_turnos(true) where texto like '%pe-prueba'), 'lo del probador va con los ensayos');
reset role;
select pg_temp.comprobar(privado.prueba_entra_como(md5('pe-prueba')::uuid, 'entrada') = 'ensayo'
  and privado.prueba_entra_como(md5('pe-real')::uuid, 'entrada') = 'alumno'
  and privado.prueba_entra_como(md5('pe-desarrolla')::uuid, 'entrada') is null, 'en la prueba de entrada también, sin dejar entrar a nadie más');

-- ---------- Si una cuenta deja de ser de demostración, sale sola ----------
insert into auth.identities (user_id, provider, identity_data) values (md5('pe-4')::uuid, 'google', '{"email": "pe-4@alum.up.edu.pe"}');
delete from public.matriculas where user_id = md5('pe-5')::uuid;
set local role authenticated;
select pg_temp.entra('pe-prueba');
select pg_temp.comprobar((select array_agg(numero order by numero) = array[1, 4, 5, 6] from public.simulados_resumen()), 'tiene Google o salió de la sección');
select pg_temp.rechaza('select public.simulado_reiniciar(2)', 'sin alumno', 'no se reinicia una cuenta que ya tiene Google');
reset role;
update public.perfiles set es_demo = false where user_id = md5('pe-3')::uuid;
select pg_temp.comprobar((select count(*) = 0 from privado.simulados), 'si uno de la sección ya no es de demostración, no hay nada que abrir');
update public.perfiles set es_demo = true where user_id = md5('pe-3')::uuid;
update public.perfiles set es_demo = false where user_id = md5('pe-docente-c')::uuid;
select pg_temp.comprobar((select count(*) = 0 from privado.simulados), 'sin docente de demostración no hay nada que abrir');

rollback;

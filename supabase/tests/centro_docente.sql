-- La sala docente leída por el equipo: quién puede llamarla, el alcance por sección y los mismos números que ve la docente.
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

insert into auth.users (id, email)
select md5(n)::uuid, n || '@alum.up.edu.pe' from unnest(array['cd-ana', 'cd-beto', 'cd-demo', 'cd-ajeno']) n
union all select md5(n)::uuid, n || '@up.edu.pe' from unnest(array['cd-docente', 'cd-otra', 'cd-equipo']) n;
insert into auth.identities (user_id, provider, identity_data)
values (md5('cd-equipo')::uuid, 'google', '{"email": "cd-equipo@up.edu.pe"}');
insert into privado.equipo_correo values ('cd-equipo@up.edu.pe');
update public.perfiles set es_demo = true where user_id = md5('cd-demo')::uuid;
update public.perfiles set rol = 'docente' where user_id in (md5('cd-docente')::uuid, md5('cd-otra')::uuid);

insert into public.cursos (id, nombre, version_material, fin_semestre) values (md5('cd-curso')::uuid, 'Curso inventado', 'x', current_date);
insert into public.secciones (id, curso_id, nombre, docente_id) values
  (md5('cd-a')::uuid, md5('cd-curso')::uuid, 'A', md5('cd-docente')::uuid),
  (md5('cd-b')::uuid, md5('cd-curso')::uuid, 'B', md5('cd-docente')::uuid),
  (md5('cd-c')::uuid, md5('cd-curso')::uuid, 'C', md5('cd-otra')::uuid);
insert into public.matriculas (seccion_id, correo) values
  (md5('cd-a')::uuid, 'cd-ana@alum.up.edu.pe'), (md5('cd-a')::uuid, 'cd-demo@alum.up.edu.pe'),
  (md5('cd-b')::uuid, 'cd-beto@alum.up.edu.pe'), (md5('cd-c')::uuid, 'cd-ajeno@alum.up.edu.pe');

-- Cada alumno tiene distinta cantidad: si se colara otra sección, los números no saldrían iguales. Lo de «demo» es de prueba.
insert into public.quiz_intentos (user_id, curso_id, titulo, terminado, de_prueba, actualizado, estado)
select md5(n)::uuid, md5('cd-curso')::uuid, 'Quiz', true, n = 'cd-demo', now() - make_interval(days => hace), jsonb_build_object(
  'respuestas', '{"q": {"r": "x"}}'::jsonb,
  'resultados', jsonb_build_array(jsonb_build_object('id', 'q', 'tema', 'coma', 'formato', 'eleccion', 'tipoError', n, 'puntos', 1, 'maximo', 2)))
from (values ('cd-ana', 1, 1), ('cd-ana', 20, 1), ('cd-demo', 1, 2), ('cd-beto', 1, 3), ('cd-ajeno', 1, 5)) v(n, hace, veces)
cross join lateral generate_series(1, veces);
insert into public.foto_metricas (user_id, curso_id, comprobante, estado, errores, de_prueba)
select md5(n)::uuid, md5('cd-curso')::uuid, n || i, 'corregida', jsonb_build_array(jsonb_build_object('tema', 'coma', 'tipo', n)), n = 'cd-demo'
from (values ('cd-ana', 1), ('cd-demo', 2), ('cd-beto', 3), ('cd-ajeno', 5)) v(n, veces) cross join lateral generate_series(1, veces) i;
-- Las conversaciones, pruebas y prácticas de hace 20 y 60 días separan los tres periodos.
create temp table charlas as
select md5(n || hace || i)::uuid as id, md5(n)::uuid as alumno, n, now() - make_interval(days => hace) as creado
from (values ('cd-ana', 1, 1), ('cd-ana', 20, 1), ('cd-ana', 60, 1), ('cd-demo', 1, 2),
  ('cd-beto', 1, 3), ('cd-beto', 20, 1), ('cd-beto', 60, 1), ('cd-ajeno', 1, 5)) v(n, hace, veces)
cross join lateral generate_series(1, veces) i;
insert into public.sesiones (id, curso_id, user_id, de_demo) select id, md5('cd-curso')::uuid, alumno, n = 'cd-demo' from charlas;
insert into public.turnos (id, sesion_id, rol, texto_anonimizado, creado) select id, id, 'user', 'Pregunta de ' || n, creado from charlas;
insert into public.pruebas (sesion_id, estado, actualizado) select id, jsonb_build_object('tema', n), creado from charlas;
insert into public.practica_bancos (id, curso_id, tema, huella, contenido) values (md5('cd-banco')::uuid, md5('cd-curso')::uuid, 'coma', 'cd', '{}');
insert into public.practicas (id, user_id, curso_id, tema, banco_id, estado, de_demo)
select id, alumno, md5('cd-curso')::uuid, 'coma', md5('cd-banco')::uuid, '{}', n = 'cd-demo' from charlas;
insert into public.practica_eventos (practica_id, fase, accion, texto_anonimizado, creado) select id, 'principal', 'responder', 'Respuesta de ' || n, creado from charlas;
insert into public.intentos_seguridad (tipo, ruta) values ('detector', 'chat'), ('detector', 'chat'), ('cupo', 'quiz');

-- ---------- Los mismos números que la docente lee con su sesión ----------
create temp table leido (quien text, que text, seccion text, dias integer, filas jsonb);
create temp table pedidos as
select s.seccion, d.dias from (values ('cd-a'), ('cd-b'), (null)) s(seccion) cross join (values (7), (30), (120)) d(dias);
grant all on leido, pedidos to authenticated, service_role;

create function pg_temp.lista(orden text) returns jsonb language plpgsql as $$
declare
  salida jsonb;
begin
  execute format('select coalesce(jsonb_agg(to_jsonb(f) order by to_jsonb(f)::text), ''[]'') from (%s) f', orden) into salida;
  return salida;
end;
$$;

select set_config('request.jwt.claim.sub', md5('cd-docente')::uuid::text, true);
-- Estas tres ya no las puede pedir su cuenta (20261224210000): se leen con su identidad y el rol de administración.
insert into leido
select 'docente', q, p.seccion, p.dias, pg_temp.lista(format('select * from public.%I(%L::uuid, %s)', q || '_docente', md5(p.seccion)::uuid, p.dias))
from pedidos p cross join unnest(array['turnos', 'pruebas', 'practicas']) q;
set local role authenticated;
insert into leido
select 'docente', v.que, p.seccion, p.dias, pg_temp.lista(format(v.orden, md5(p.seccion)::uuid, p.dias))
from pedidos p cross join (values
  ('quiz', 'select * from public.quiz_practico_docente(%1$L::uuid, %2$s, true)'),
  ('fotos', 'select * from public.fotos_docente(%1$L::uuid, %2$s, true)'),
  ('foto_errores', 'select * from public.foto_errores_docente(%1$L::uuid, %2$s, true)'),
  ('activos_quiz', 'select * from public.activos_quiz_docente(%1$L::uuid, %2$s, true)'),
  ('intentos', 'select * from public.intentos_seguridad_docente(%2$s)')) v(que, orden);
insert into leido
select 'docente', 'alias', p.seccion, p.dias, pg_temp.lista(format(
  'select * from public.alias_de_alumnos(array[''cd-ana@alum.up.edu.pe'', ''cd-beto@alum.up.edu.pe'', ''cd-demo@alum.up.edu.pe'', ''cd-ajeno@alum.up.edu.pe''], %L)',
  md5(p.seccion)::uuid)) from pedidos p;

-- El servidor no trae ninguna sesión: la docente llega solo como dato.
reset role;
select set_config('request.jwt.claim.sub', '', true);
set local role service_role;
insert into leido
select 'equipo', q, p.seccion, p.dias, (
  select coalesce(jsonb_agg(f order by f::text), '[]') from public.sala_docente(md5('cd-docente')::uuid, q, md5(p.seccion)::uuid, p.dias) f)
from pedidos p cross join unnest(array['turnos', 'pruebas', 'practicas', 'quiz', 'fotos', 'foto_errores', 'activos_quiz', 'intentos']) q;
insert into leido
select 'equipo', 'alias', p.seccion, p.dias, (
  select coalesce(jsonb_agg(to_jsonb(f) order by to_jsonb(f)::text), '[]') from public.sala_docente_alias(md5('cd-docente')::uuid,
    array['cd-ana@alum.up.edu.pe', 'cd-beto@alum.up.edu.pe', 'cd-demo@alum.up.edu.pe', 'cd-ajeno@alum.up.edu.pe'], md5(p.seccion)::uuid) f)
from pedidos p;

do $$
declare
  distintas text;
begin
  select string_agg(format('%s de %s en %s días', d.que, coalesce(d.seccion, 'todas'), d.dias), ', ') into distintas
  from leido d join leido e on e.quien = 'equipo' and e.que = d.que and e.dias = d.dias and e.seccion is not distinct from d.seccion
  where d.quien = 'docente' and d.filas is distinct from e.filas;
  if distintas is not null then
    raise exception 'Fallo: el equipo lee otros números: %', distintas;
  end if;
end;
$$;
select pg_temp.comprobar((select count(*) = 81 and bool_and(jsonb_array_length(filas) > 0 or (que = 'alias' and seccion = 'cd-b')) from leido where quien = 'docente'),
  'la comparación tiene datos en las nueve lecturas, las tres secciones y los tres periodos');
select pg_temp.comprobar((select bool_and(case when seccion = 'cd-b' then filas = '[]' else jsonb_array_length(filas) = 1 and filas -> 0 ->> 'correo' = 'cd-demo@alum.up.edu.pe' end)
  from leido where que = 'alias'), 'desde 20261226100000, los nombres de ejemplo son solo de la demostración');
select pg_temp.comprobar((select filas = '[{"total": 3, "estado": "corregida"}]' from leido where quien = 'equipo' and que = 'fotos' and seccion = 'cd-a' and dias = 7),
  'las fotos de la sección A: una de Ana y dos de demostración');
select pg_temp.comprobar((select sum((f ->> 'presentados')::integer) = 4 from leido, jsonb_array_elements(filas) f
  where quien = 'equipo' and que = 'quiz' and seccion = 'cd-a' and dias = 30), 'el periodo cuenta: el quiz de hace 20 días entra en 30');
select pg_temp.comprobar((select sum((f ->> 'presentados')::integer) = 3 from leido, jsonb_array_elements(filas) f
  where quien = 'equipo' and que = 'quiz' and seccion = 'cd-a' and dias = 7), 'y no entra en 7');
select pg_temp.comprobar((select count(*) = 27 and bool_and(jsonb_array_length(l.filas) = e.total) from leido l
  join (values ('cd-a', 7, 3), ('cd-a', 30, 4), ('cd-a', 120, 5), ('cd-b', 7, 3), ('cd-b', 30, 4), ('cd-b', 120, 5), (null, 7, 6), (null, 30, 8), (null, 120, 10)) e(seccion, dias, total)
    on e.seccion is not distinct from l.seccion and e.dias = l.dias
  where l.quien = 'equipo' and l.que in ('turnos', 'pruebas', 'practicas')), 'turnos, pruebas y prácticas: cada sección y periodo trae solo lo suyo');

-- ---------- La sección de otra docente sale vacía ----------
select pg_temp.comprobar((select count(*) = 0 from unnest(array['turnos', 'pruebas', 'practicas', 'quiz', 'fotos', 'foto_errores', 'activos_quiz']) q
  cross join lateral public.sala_docente(md5('cd-docente')::uuid, q, md5('cd-c')::uuid) f), 'nada de la sección de otra docente');
select pg_temp.comprobar((select count(*) = 0 from public.sala_docente_alias(md5('cd-docente')::uuid, array['cd-ajeno@alum.up.edu.pe', 'cd-ana@alum.up.edu.pe'], md5('cd-c')::uuid)),
  'ni sus nombres');
select pg_temp.comprobar((select count(*) = 0 from public.sala_docente_alias(md5('cd-docente')::uuid, array['cd-ajeno@alum.up.edu.pe'])),
  'ni sin decir la sección');

-- ---------- Quién no puede ----------
select pg_temp.rechaza(format('select * from public.sala_docente(%L, %L)', d, q), case when q in ('quiz', 'fotos', 'foto_errores') then 'Solo docentes' else 'no docente' end,
  format('%s a nombre de %s', q, coalesce(d::text, 'nadie')))
from unnest(array['turnos', 'pruebas', 'practicas', 'quiz', 'fotos', 'foto_errores', 'activos_quiz', 'intentos']) q cross join unnest(array[md5('cd-ana')::uuid, md5('cd-equipo')::uuid, null]) d;
select pg_temp.rechaza(format('select * from public.sala_docente_alias(%L, array[''cd-ana@alum.up.edu.pe''])', d), 'no docente', 'nombres a nombre de quien no es docente')
from unnest(array[md5('cd-ana')::uuid, md5('cd-equipo')::uuid, null]) d;
select pg_temp.rechaza($q$ select * from public.sala_docente(md5('cd-docente')::uuid, 'conversaciones') $q$, 'case not found', 'una lectura que no existe');
select pg_temp.comprobar((select count(*) = 2 from pg_proc
  where proconfig @> array['search_path=""'] and pronamespace = 'public'::regnamespace and proname in ('sala_docente', 'sala_docente_alias')), 'las dos funciones fijan search_path vacío');

reset role;
create function pg_temp.entra(cuenta text) returns void language sql as $$
  select set_config('request.jwt.claim.sub', md5(cuenta)::uuid::text, true), set_config('request.jwt.claims', format(
    '{"sub": "%s", "role": "authenticated", "amr": [{"method": "oauth", "timestamp": 1}], "app_metadata": {"provider": "google", "providers": ["google"]}}', md5(cuenta)::uuid), true);
$$;
do $$
declare
  cuenta text;
  rol text;
  q text;
begin
  foreach cuenta in array array['cd-docente', 'cd-ana', 'cd-equipo'] loop
    perform pg_temp.entra(cuenta);
    if cuenta = 'cd-equipo' then
      perform pg_temp.comprobar(public.es_equipo(), 'la cuenta del equipo de esta prueba sí es del equipo');
    end if;
    foreach rol in array array['authenticated', 'anon'] loop
      execute format('set local role %I', rol);
      foreach q in array array['turnos', 'quiz', 'fotos', 'foto_errores', 'activos_quiz', 'intentos'] loop
        perform pg_temp.rechaza(format('select * from public.sala_docente(md5(''cd-docente'')::uuid, %L)', q), 'permission denied for function%', format('%s llama directo a %s como %s', cuenta, q, rol));
      end loop;
      perform pg_temp.rechaza($q$ select * from public.sala_docente_alias(md5('cd-docente')::uuid, array['cd-ana@alum.up.edu.pe']) $q$, 'permission denied for function%', format('%s pide los nombres como %s', cuenta, rol));
      reset role;
    end loop;
  end loop;
end;
$$;
rollback;

-- ---------- Deshacer y volver a aplicar ----------
-- Estos archivos traen su propio begin/commit.
create temp table funciones as
select p.oid::regprocedure::text as firma, md5(p.prosrc) as cuerpo, p.proacl::text as permisos
from pg_proc p where p.pronamespace in ('public'::regnamespace, 'privado'::regnamespace);

\ir ../rollback/20261225120000_centro_docente.sql
do $$
begin
  if exists (select 1 from pg_proc where proname = 'sala_docente_alias') then
    raise exception 'Fallo: el rollback dejó sala_docente_alias';
  end if;
  if (select prosrc from pg_proc where oid = 'public.sala_docente(uuid, text, uuid, integer)'::regprocedure) like '%intentos%' then
    raise exception 'Fallo: el rollback no devolvió la sala_docente anterior';
  end if;
  if has_function_privilege('authenticated', 'public.sala_docente(uuid, text, uuid, integer)', 'execute')
    or not has_function_privilege('service_role', 'public.sala_docente(uuid, text, uuid, integer)', 'execute') then
    raise exception 'Fallo: el rollback cambió quién llama a sala_docente';
  end if;
end;
$$;

\ir ../migrations/20261225120000_centro_docente.sql
do $$
begin
  if exists (
    select 1 from funciones a full join (
      select p.oid::regprocedure::text as firma, md5(p.prosrc) as cuerpo, p.proacl::text as permisos
      from pg_proc p where p.pronamespace in ('public'::regnamespace, 'privado'::regnamespace)
    ) b using (firma) where (a.cuerpo, a.permisos) is distinct from (b.cuerpo, b.permisos)) then
    raise exception 'Fallo: al volver a aplicar cambió alguna función';
  end if;
end;
$$;

-- Deshacer en el orden equivocado crea sala_docente de nuevo: no puede quedar abierta.
\ir ../rollback/20261224210000_cierre_vista_desarrollador.sql
\ir ../rollback/20261224200000_vista_desarrollador.sql
\ir ../rollback/20261225120000_centro_docente.sql
do $$
begin
  if has_function_privilege('anon', 'public.sala_docente(uuid, text, uuid, integer)', 'execute')
    or has_function_privilege('authenticated', 'public.sala_docente(uuid, text, uuid, integer)', 'execute')
    or not has_function_privilege('service_role', 'public.sala_docente(uuid, text, uuid, integer)', 'execute') then
    raise exception 'Fallo: el rollback fuera de orden dejó sala_docente abierta';
  end if;
end;
$$;

-- vista_desarrollador.sql corre después y espera la base como la dejaron estas dos, sin la de esta prueba.
drop function public.sala_docente(uuid, text, uuid, integer);
\ir ../migrations/20261224200000_vista_desarrollador.sql
\ir ../migrations/20261224210000_cierre_vista_desarrollador.sql

select 'Centro docente: OK' as resultado;

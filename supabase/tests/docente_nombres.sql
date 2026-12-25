-- Los nombres y códigos de la sala docente: de dónde salen, quién los obtiene y cómo se carga la lista.
-- Ejecutar con un rol de administración en una base de pruebas, tras las migraciones. Cuentas, nombres y códigos inventados.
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

insert into auth.users (id, email, raw_user_meta_data)
select md5(n)::uuid, n || '@alum.up.edu.pe', '{"full_name": "Nombre Cambiado Por La Cuenta"}'::jsonb
from unnest(array['dn-lista', 'dn-google', 'dn-name', 'dn-nada', 'dn-demo', 'dn-demo2', 'dn-ajeno', 'dn-doble', 'dn-suelto']) n
union all select md5(n)::uuid, n || '@up.edu.pe', '{}' from unnest(array['dn-docente', 'dn-otra', 'dn-equipo']) n;
insert into auth.identities (user_id, provider, identity_data) values
  (md5('dn-lista')::uuid, 'google', '{"full_name": "Google De Lista"}'),
  (md5('dn-google')::uuid, 'google', '{"full_name": " José Ñahui Ramírez ", "name": "otro"}'),
  (md5('dn-name')::uuid, 'google', '{"full_name": " ", "name": "Solo Name"}'),
  (md5('dn-nada')::uuid, 'google', '{"email": "dn-nada@alum.up.edu.pe"}'),
  (md5('dn-equipo')::uuid, 'google', '{"email": "dn-equipo@up.edu.pe"}');
insert into privado.equipo_correo values ('dn-equipo@up.edu.pe');
update public.perfiles set es_demo = true where user_id in (md5('dn-demo')::uuid, md5('dn-demo2')::uuid);
update public.perfiles set rol = 'docente' where user_id in (md5('dn-docente')::uuid, md5('dn-otra')::uuid);
-- Nombres inventados antes de este cambio: el de un alumno real no puede salir más.
insert into public.alias_alumno (correo, nombre, apellido, codigo) values
  ('dn-nada@alum.up.edu.pe', 'Inventado', 'Real', '000900001'), ('dn-demo@alum.up.edu.pe', 'Ejemplo', 'De Muestra', '000900002');

insert into public.cursos (id, nombre, version_material, fin_semestre) values (md5('dn-curso')::uuid, 'Curso inventado', 'x', current_date);
insert into public.secciones (id, curso_id, nombre, docente_id) values
  (md5('dn-a')::uuid, md5('dn-curso')::uuid, 'A', md5('dn-docente')::uuid),
  (md5('dn-b')::uuid, md5('dn-curso')::uuid, 'B', md5('dn-docente')::uuid),
  (md5('dn-c')::uuid, md5('dn-curso')::uuid, 'C', md5('dn-otra')::uuid);

-- ---------- Cargar la lista ----------
create temp table salida as select * from privado.cargar_lista(null, null) with no data;
create function pg_temp.cargar(seccion text, lista text) returns void language sql as $$
  truncate salida;
  insert into salida select * from privado.cargar_lista(case when seccion like 'dn-%' then md5(seccion)::uuid::text else seccion end, lista);
$$;

-- Como sale de Excel (tabuladores), de un CSV, a mano, con mayúsculas, espacios que no se ven y tildes en dos piezas. Sin código o sin nombre también vale.
select pg_temp.cargar('dn-a', E'\n DN-Lista@alum.up.edu.pe\t20270001\tQuiroz  de la Peña, María José \r\n\n'
  || E'"dn-google@alum.up.edu.pe","20270002",""\n' || E'dn-name@alum.up.edu.pe;;\n' || U&'dn-nada@alum.up.edu.pe\00A0\000A'
  || U&'dn-demo@alum.up.edu.pe\000A' || U&'dn-nueva@alum.up.edu.pe, \200B202700-0A , Rau\0301l Nu\0301n\0303ez\000A');
select pg_temp.comprobar((select count(*) = 6 and bool_and(resultado like 'guardado%') from salida), 'se guardan las seis líneas');
select pg_temp.comprobar((select (codigo, nombre, resultado) = ('20270001', 'Quiroz de la Peña, María José', 'guardado') from salida where correo = 'dn-lista@alum.up.edu.pe'), 'Excel: la coma del nombre se queda');
select pg_temp.comprobar((select codigo = '20270002' and nombre is null and resultado = 'guardado, sin nombre' from salida where correo = 'dn-google@alum.up.edu.pe'), 'CSV con comillas y sin nombre');
select pg_temp.comprobar((select codigo is null and nombre is null and resultado = 'guardado, sin código ni nombre' from salida where correo = 'dn-name@alum.up.edu.pe'), 'solo el correo');
select pg_temp.comprobar((select (codigo, nombre) = ('202700-0A', 'Raúl Núñez') from salida where correo = 'dn-nueva@alum.up.edu.pe'), 'tildes en una pieza y sin espacios invisibles');
select pg_temp.comprobar((select user_id = md5('dn-lista')::uuid from public.matriculas where correo = 'dn-lista@alum.up.edu.pe'), 'la lista se une a la cuenta que ya existe');

-- Volver a cargar corrige sin duplicar, y lo que viene vacío no borra lo que había.
select pg_temp.cargar('dn-a', E'dn-lista@alum.up.edu.pe\t20270009\tMaría José Quiroz\ndn-nueva@alum.up.edu.pe\ndn-nada@alum.up.edu.pe\tSin Código');
select pg_temp.comprobar((select count(*) = 6 from public.matriculas where seccion_id = md5('dn-a')::uuid), 'no duplica a nadie');
select pg_temp.comprobar((select (codigo, nombre) = ('20270009', 'María José Quiroz') from public.matriculas where correo = 'dn-lista@alum.up.edu.pe'), 'corrige el código y el nombre');
select pg_temp.comprobar((select (codigo, nombre) = ('202700-0A', 'Raúl Núñez') from salida where correo = 'dn-nueva@alum.up.edu.pe'), 'un correo solo no borra lo que había');
select pg_temp.comprobar((select codigo is null and nombre = 'Sin Código' and resultado = 'guardado, sin código' from salida where correo = 'dn-nada@alum.up.edu.pe'), 'nombre sin código');
update public.matriculas set nombre = null where correo = 'dn-nada@alum.up.edu.pe';

-- Con una línea mal no se guarda ninguna, y no da error: Postgres copiaría la lista en sus registros.
select pg_temp.cargar('dn-a', E'dn-lista@alum.up.edu.pe\t1\tNo Debe Guardarse\n' || linea)
  from (values (1)) una, lateral (select E'20270003 dn-x@alum.up.edu.pe Ana\ndn-y@otra.example 20270004 Ana\ndn-z@alum.up.edu.pe Ana 20270005\n'
    || E'dn-r@alum.up.edu.pe 20270006 Ana\nDN-R@alum.up.edu.pe 20270007 Ana\ndn-s@alum.up.edu.pe 20270008 Ana\ndn-t@alum.up.edu.pe 20270008 Ana\n'
    || E'dn-u@alum.up.edu.pe 123456789012345678901 Ana\ndn-v@alum.up.edu.pe 20270010 ' || repeat('a', 201) as linea) mal;
select pg_temp.comprobar((select array_agg(linea || ': ' || substr(resultado, 20) order by linea) = array[
  '2: la línea no empieza con un correo', '3: el correo no es de la universidad', '4: el nombre lleva números o @: el orden es correo, código y nombre',
  '5: el correo está repetido', '6: el correo está repetido', '7: el código está repetido', '8: el código está repetido',
  '9: el código es demasiado largo', '10: el nombre es demasiado largo'] and bool_and(resultado like 'NO SE GUARDÓ NADA: %') from salida), 'dice qué línea está mal y por qué');
select pg_temp.comprobar((select count(*) = 6 and count(*) filter (where codigo = '1') = 0 from public.matriculas where seccion_id = md5('dn-a')::uuid), 'y no guarda ninguna');
select pg_temp.cargar('PEGA-AQUÍ-LA-SECCIÓN', 'dn-lista@alum.up.edu.pe');
select pg_temp.comprobar((select array_agg(resultado) = array['NO SE GUARDÓ NADA: esa sección no existe'] from salida), 'sección sin cambiar');
select pg_temp.cargar('dn-a', E' \n\t\n');
select pg_temp.comprobar((select array_agg(resultado) = array['NO SE GUARDÓ NADA: la lista está vacía'] from salida), 'lista vacía');

select pg_temp.cargar(' ' || upper(md5('dn-b')::uuid::text) || ' ', 'dn-doble@alum.up.edu.pe 20270011 Nombre En B');
insert into public.matriculas (seccion_id, correo) values (md5('dn-b')::uuid, 'dn-demo2@alum.up.edu.pe');
select pg_temp.cargar('dn-c', E'dn-ajeno@alum.up.edu.pe 20270012 Alumna Ajena\ndn-doble@alum.up.edu.pe 20270013 Nombre En C\ndn-google@alum.up.edu.pe 20270014 Nombre De Otra Docente');

-- ---------- Lo que obtiene la docente ----------
create temp table todos as select array_agg(email::text) as correos from auth.users where email like 'dn-%';
grant select on todos to service_role, authenticated;
create temp table sala as select ''::text as quien, * from public.sala_docente_nombres(md5('dn-docente')::uuid, '{}');
grant all on sala to service_role;
set local role service_role;
insert into sala select 'todas', f.* from todos, public.sala_docente_nombres(md5('dn-docente')::uuid, correos) f;
insert into sala select 'a', f.* from todos, public.sala_docente_nombres(md5('dn-docente')::uuid, correos, md5('dn-a')::uuid) f;
insert into sala select 'otra', f.* from todos, public.sala_docente_nombres(md5('dn-otra')::uuid, correos) f;
insert into sala select 'ajena', f.* from todos, public.sala_docente_nombres(md5('dn-docente')::uuid, correos, md5('dn-c')::uuid) f;
reset role;
select pg_temp.comprobar((select array_agg(concat_ws('|', split_part(correo, '@', 1), coalesce(nombre, '-'), coalesce(codigo, '-'), demo) order by correo) = array[
  'dn-demo|Ejemplo De Muestra|-|t', 'dn-google|José Ñahui Ramírez|20270002|f', 'dn-lista|María José Quiroz|20270009|f', 'dn-nada|-|-|f', 'dn-name|Solo Name|-|f'
] from sala where quien = 'a'), 'lista, Google, nada y demostración, cada uno con lo suyo');
select pg_temp.comprobar((select bool_and(alumno = md5(split_part(correo, '@', 1))::uuid) from sala), 'cada nombre va con su cuenta');
select pg_temp.comprobar((select count(*) = 7 from sala where quien = 'todas'), 'todas sus secciones, sin repetir ni sumar a nadie');
select pg_temp.comprobar((select (nombre, codigo) = ('Nombre En B', '20270011') from sala where quien = 'todas' and correo like 'dn-doble@%'), 'con dos docentes, cada una ve lo de su lista');
select pg_temp.comprobar((select demo and nombre ~ '^\S+ \S+$' and codigo is null from sala where quien = 'todas' and correo like 'dn-demo2@%'), 'la demostración sin nombre recibe uno de ejemplo, sin código');
select pg_temp.comprobar((select array_agg(nombre order by correo) = array['Alumna Ajena', 'Nombre En C', 'Nombre De Otra Docente'] from sala where quien = 'otra'), 'la otra docente ve solo a los suyos');
select pg_temp.comprobar((select count(*) = 0 from sala where quien = 'ajena'), 'la sección de otra docente sale vacía');
select pg_temp.comprobar((select count(*) = 2 from public.alias_alumno where correo like 'dn-demo%')
  and (select count(*) = 1 from public.alias_alumno where correo like 'dn-%' and correo not like 'dn-demo%'), 'no se inventa ningún nombre a un alumno real');

-- Un demo que está en la lista con nombre sale con ese, y sigue siendo demo. Así se ensaya la carga.
select pg_temp.cargar('dn-a', 'dn-demo@alum.up.edu.pe 20279999 Nombre De Ensayo');
select pg_temp.comprobar((select (nombre, codigo, demo) = ('Nombre De Ensayo', '20279999', true)
  from public.sala_docente_nombres(md5('dn-docente')::uuid, array['dn-demo@alum.up.edu.pe'])), 'la lista también vale para un demo');
-- Sin docente, el equipo: vale cualquier lista, y quien no está en ninguna o aún no entra también responde.
select pg_temp.comprobar((select (nombre, codigo) = ('Alumna Ajena', '20270012') from privado.identidad_alumno(' DN-Ajeno@alum.up.edu.pe ')), 'sin docente, cualquier lista');
select pg_temp.comprobar((select user_id = md5('dn-suelto')::uuid and nombre is null and codigo is null and not demo from privado.identidad_alumno('dn-suelto@alum.up.edu.pe')), 'sin lista ni Google, nada');
select pg_temp.comprobar((select user_id is null and nombre = 'Raúl Núñez' from privado.identidad_alumno('dn-nueva@alum.up.edu.pe')), 'en la lista y sin cuenta');

-- La página anterior, si aún está publicada: solo demostración.
select set_config('request.jwt.claim.sub', md5('dn-docente')::uuid::text, true);
set local role authenticated;
select pg_temp.comprobar((select count(*) = 2 and bool_and(f.correo like 'dn-demo%') from todos, public.alias_de_alumnos(correos) f), 'el nombre inventado de un alumno real ya no sale');
select pg_temp.comprobar((select count(*) = 8 and count(*) filter (where seccion_id = md5('dn-c')::uuid) = 0 from public.matriculas), 'directo en la tabla, la docente lee solo sus secciones');
reset role;

-- ---------- Quién no puede ----------
select pg_temp.rechaza(format('select * from public.sala_docente_nombres(%L, array[''dn-lista@alum.up.edu.pe''])', d), 'no docente', 'nombres a nombre de quien no es docente')
from unnest(array[md5('dn-lista')::uuid, md5('dn-equipo')::uuid, null]) d;
do $$
declare
  cuenta text;
  rol text;
  vistas bigint;
begin
  foreach cuenta in array array['dn-docente', 'dn-lista', 'dn-demo', 'dn-suelto', 'dn-equipo', 'nadie'] loop
    perform set_config('request.jwt.claim.sub', case when cuenta = 'nadie' then '' else md5(cuenta)::uuid::text end, true);
    foreach rol in array array['authenticated', 'anon'] loop
      execute format('set local role %I', rol);
      perform pg_temp.rechaza($q$ select * from public.sala_docente_nombres(md5('dn-docente')::uuid, array['dn-lista@alum.up.edu.pe']) $q$, 'permission denied for function%', format('%s pide los nombres como %s', cuenta, rol));
      perform pg_temp.rechaza($q$ select * from privado.identidad_alumno('dn-lista@alum.up.edu.pe') $q$, 'permission denied%', format('%s pide una identidad como %s', cuenta, rol));
      perform pg_temp.rechaza($q$ select * from privado.cargar_lista('x', 'y') $q$, 'permission denied%', format('%s carga una lista como %s', cuenta, rol));
      perform pg_temp.rechaza('select * from public.alias_alumno', 'permission denied%', format('%s lee los ejemplos como %s', cuenta, rol));
      perform pg_temp.rechaza('update public.matriculas set nombre = ''x''', 'permission denied%', format('%s cambia un nombre como %s', cuenta, rol));
      if rol = 'anon' then
        perform pg_temp.rechaza('select nombre, codigo from public.matriculas', 'permission denied%', format('%s lee la lista sin sesión', cuenta));
      elsif cuenta <> 'dn-docente' then
        select count(*) into vistas from public.matriculas m where m.nombre is not null or m.codigo is not null;
        perform pg_temp.comprobar(vistas = case when cuenta in ('dn-lista', 'dn-demo') then 1 else 0 end, format('%s lee en la lista más que lo suyo', cuenta));
        perform pg_temp.rechaza('select * from public.alias_de_alumnos(array[''dn-demo@alum.up.edu.pe''])', 'no docente', format('%s pide los ejemplos', cuenta));
      end if;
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

insert into public.cursos (id, nombre, version_material, fin_semestre) values (md5('dn-curso')::uuid, 'Curso inventado', 'x', current_date);
insert into auth.users (id, email) values (md5('dn-docente')::uuid, 'dn-docente@up.edu.pe');
insert into public.secciones (id, curso_id, nombre, docente_id) values (md5('dn-a')::uuid, md5('dn-curso')::uuid, 'A', md5('dn-docente')::uuid);
select privado.cargar_lista(md5('dn-a')::uuid::text, 'dn-queda@alum.up.edu.pe 20270001 Nombre Que Queda');

\ir ../rollback/20261226100000_docente_nombres.sql
do $$
begin
  if exists (select 1 from pg_proc where proname in ('sala_docente_nombres', 'identidad_alumno', 'cargar_lista')) then
    raise exception 'Fallo: el rollback dejó una función nueva';
  end if;
  if (select prosrc from pg_proc where proname = 'alias_de_alumnos') like '%es_demo%' then
    raise exception 'Fallo: el rollback no devolvió la función anterior';
  end if;
  if has_function_privilege('anon', 'public.alias_de_alumnos(text[], uuid)', 'execute')
    or not has_function_privilege('authenticated', 'public.alias_de_alumnos(text[], uuid)', 'execute') then
    raise exception 'Fallo: el rollback cambió quién llama a alias_de_alumnos';
  end if;
end;
$$;

\ir ../migrations/20261226100000_docente_nombres.sql
do $$
begin
  if (select nombre from public.matriculas where correo = 'dn-queda@alum.up.edu.pe') is distinct from 'Nombre Que Queda' then
    raise exception 'Fallo: deshacer borró la lista';
  end if;
  if exists (
    select 1 from funciones a full join (
      select p.oid::regprocedure::text as firma, md5(p.prosrc) as cuerpo, p.proacl::text as permisos
      from pg_proc p where p.pronamespace in ('public'::regnamespace, 'privado'::regnamespace)
    ) b using (firma) where (a.cuerpo, a.permisos) is distinct from (b.cuerpo, b.permisos)) then
    raise exception 'Fallo: al volver a aplicar cambió alguna función';
  end if;
end;
$$;
delete from public.secciones where id = md5('dn-a')::uuid;
delete from public.cursos where id = md5('dn-curso')::uuid;
delete from auth.users where id = md5('dn-docente')::uuid;

select 'Docente nombres: OK' as resultado;

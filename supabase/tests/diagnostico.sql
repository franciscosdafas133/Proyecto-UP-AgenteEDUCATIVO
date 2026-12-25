-- Resultados de la prueba de entrada: quién lee las claves, cómo se cargan y cómo se guarda lo que decide una persona.
-- Ejecutar con un rol de administración en una base de pruebas, tras las migraciones. Preguntas, claves y cuentas inventadas.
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

create function pg_temp.entra(cuenta text, metodo text default 'oauth')
returns void language plpgsql as $$
begin
  perform set_config('request.jwt.claim.sub', md5(cuenta)::uuid::text, true);
  perform set_config('request.jwt.claims', format(
    '{"sub": "%s", "role": "authenticated", "amr": [{"method": "%s", "timestamp": 1}], "app_metadata": {"provider": "google", "providers": ["google"]}}',
    md5(cuenta)::uuid, metodo), true);
end;
$$;

create function pg_temp.preguntas(p_forma text) returns jsonb language sql as $$
  select jsonb_build_object('instrucciones', 'Lee.', 'preguntas', jsonb_build_array(
      jsonb_build_object('id', 'e01', 'tipo', 'opcion', 'consigna', 'Marca en ' || p_forma, 'opciones', '[{"id": "a", "texto": "x"}, {"id": "b", "texto": "y"}]'::jsonb),
      jsonb_build_object('id', 'e02', 'tipo', 'texto', 'consigna', 'Escribe en ' || p_forma)),
    'parrafo', jsonb_build_object('id', 'p1', 'consigna', 'Corrige.', 'texto', 'Un arbol.'))
$$;
create function pg_temp.claves(p_marca text) returns jsonb language sql as $$
  select jsonb_build_object('preguntas', jsonb_build_array(
      jsonb_build_object('id', 'e01', 'tipo', 'opcion', 'clave', '["b"]'::jsonb, 'puntos', 1, 'porque', p_marca),
      jsonb_build_object('id', 'e02', 'tipo', 'texto', 'clave', jsonb_build_array(p_marca), 'puntos', 1, 'porque', p_marca)),
    'parrafo', jsonb_build_object('puntos', 1, 'errores', jsonb_build_array(jsonb_build_object('id', 'x1', 'fragmento', 'arbol', 'correccion', '["árbol"]'::jsonb))))
$$;
create function pg_temp.forma(p_forma text, p_marca text, p_version text default 'v1') returns jsonb language sql as $$
  select jsonb_build_object('forma', p_forma, 'version', p_version, 'preguntas', pg_temp.preguntas(p_forma), 'claves', pg_temp.claves(p_marca))
$$;

-- ---------- Permisos ----------
do $$
declare
  t text;
  r text;
begin
  foreach t in array array['prueba_claves', 'prueba_decisiones'] loop
    foreach r in array array['anon', 'authenticated', 'service_role'] loop
      perform pg_temp.comprobar(not has_table_privilege(r, 'privado.' || t, 'select, insert, update, delete, truncate')
        and not has_any_column_privilege(r, 'privado.' || t, 'select, insert, update'), format('%s no toca %s', r, t));
    end loop;
    perform pg_temp.comprobar((select relrowsecurity from pg_class where oid = ('privado.' || t)::regclass), 'RLS en ' || t);
    perform pg_temp.comprobar(not exists (select 1 from pg_policies where schemaname = 'privado' and tablename = t), 'sin políticas en ' || t);
  end loop;
  foreach r in array array['anon', 'authenticated', 'service_role'] loop
    perform pg_temp.comprobar(not has_function_privilege(r, 'privado.prueba_cargar_claves(text, jsonb)', 'execute'), r || ' no carga claves');
    foreach t in array array['public.diagnostico_leer(text)', 'public.diagnostico_decidir(uuid, jsonb)'] loop
      perform pg_temp.comprobar(has_function_privilege(r, t, 'execute') = (r = 'authenticated'), format('%s y %s', r, t));
    end loop;
  end loop;
  perform pg_temp.comprobar((select bool_and(proconfig = array['search_path=""']) from pg_proc
    where proname in ('prueba_cargar_claves', 'diagnostico_leer', 'diagnostico_decidir')), 'fijan search_path');
end;
$$;

-- ---------- Datos ----------
insert into auth.users (id, email)
select md5(n)::uuid, n || '@alum.up.edu.pe' from unnest(array['dg-ana', 'dg-beto', 'dg-curso', 'dg-ingreso', 'dg-fuera', 'dg-demo']) n
union all select md5(n)::uuid, n || '@up.edu.pe' from unnest(array['dg-equipo', 'dg-equipo2', 'dg-docente']) n;
update auth.users set last_sign_in_at = now() where email like 'dg-%' and email not like 'dg-demo%';
insert into auth.identities (user_id, provider, identity_data)
select id, 'google', jsonb_build_object('email', email, 'full_name', 'Nombre de ' || split_part(email, '@', 1)) from auth.users where email like 'dg-%';
update public.perfiles set es_demo = true where user_id = md5('dg-demo')::uuid;
update public.perfiles set rol = 'docente' where user_id = md5('dg-docente')::uuid;
insert into privado.equipo_correo (correo) values ('dg-equipo@up.edu.pe'), ('dg-equipo2@up.edu.pe');
insert into public.cursos (id, nombre, version_material, fin_semestre) values (md5('dg-curso')::uuid, 'Curso inventado', 'x', current_date);
insert into public.secciones (id, curso_id, nombre, docente_id) values (md5('dg-sec')::uuid, md5('dg-curso')::uuid, 'A', md5('dg-docente')::uuid);
insert into public.matriculas (seccion_id, correo)
select md5('dg-sec')::uuid, n || '@alum.up.edu.pe' from unnest(array['dg-ana', 'dg-beto', 'dg-curso', 'dg-ingreso', 'dg-sin-cuenta']) n;

create function pg_temp.sacar(p_momento text default 'entrada') returns jsonb language sql as $$ select public.diagnostico_leer(p_momento) $$;
create function pg_temp.persona(p_correo text) returns jsonb language sql as $$
  select p from jsonb_array_elements(pg_temp.sacar() -> 'personas') p where p ->> 'correo' like p_correo || '@%'
$$;

select pg_temp.entra('dg-equipo');
set local role authenticated;
select pg_temp.comprobar(pg_temp.sacar() is null, 'sin prueba cargada no hay nada');
reset role;

select privado.prueba_cargar('entrada', md5('dg-sec')::uuid, array['dg-equipo@up.edu.pe'], 'sal-inventada-0001', repeat('a', 64),
  jsonb_build_array(pg_temp.preguntas('A') || '{"forma": "A", "version": "v1"}', pg_temp.preguntas('B') || '{"forma": "B", "version": "v1"}'),
  '{"version": "h1", "preguntas": []}');
insert into public.prueba_intentos (id, momento, user_id, forma, forma_version, encuesta_version, respuestas, posicion, entregado, de_prueba)
select md5('i-' || n)::uuid, 'entrada', md5(n)::uuid, f, v, 'h1', jsonb_build_object('preguntas', jsonb_build_object('e01', 'b', 'e02', 'Escrito por ' || n), 'parrafo', 'Un árbol.'),
  3, case when e then now() end, d
from (values ('dg-ana', 'A', 'v1', true, false), ('dg-beto', 'B', 'v1', true, false), ('dg-curso', 'A', 'v1', false, false),
  ('dg-fuera', 'A', 'v0', true, false), ('dg-demo', 'B', 'v1', true, true)) x(n, f, v, e, d);
create temp table antes as select id, respuestas, actualizado, version from public.prueba_intentos;

-- ---------- Sin claves: lo demás se ve ----------
set local role authenticated;
select pg_temp.comprobar(jsonb_array_length(pg_temp.sacar() -> 'formas') = 2 and (pg_temp.sacar() -> 'formas' -> 0 -> 'claves') = 'null', 'sin claves lo dice');
select pg_temp.comprobar(jsonb_array_length(pg_temp.sacar() -> 'personas') = 7, 'cinco inscritos, quien ya no está en la lista y el ensayo');
select pg_temp.comprobar(pg_temp.persona('dg-ana') @> '{"nombre": "Nombre de dg-ana", "inscrito": true, "ingreso": true, "ensayo": false, "intento": {"forma": "A", "version": "v1", "decisiones": []}}', 'Ana entregó');
select pg_temp.comprobar(pg_temp.persona('dg-ana') -> 'intento' -> 'respuestas' -> 'preguntas' ->> 'e02' = 'Escrito por dg-ana', 'tal como lo escribió');
select pg_temp.comprobar(pg_temp.persona('dg-curso') -> 'intento' @> '{"entregado": null, "posicion": 3}', 'sigue en curso');
select pg_temp.comprobar(pg_temp.persona('dg-ingreso') @> '{"ingreso": true, "intento": null}', 'entró a EDÜKA sin empezar');
select pg_temp.comprobar(pg_temp.persona('dg-sin-cuenta') @> '{"numero": null, "nombre": null, "ingreso": false, "ensayo": false, "intento": null}', 'inscrito que nunca entró');
select pg_temp.comprobar(pg_temp.persona('dg-fuera') @> '{"inscrito": false, "ensayo": false}', 'la dio y no está en la lista');
select pg_temp.comprobar(pg_temp.persona('dg-demo') @> '{"ensayo": true}', 'la demostración es un ensayo');
select pg_temp.rechaza($q$ select public.diagnostico_decidir(md5('i-dg-ana')::uuid, '[{"item": "e02", "acierto": true, "visto": null}]') $q$, 'no se decide', 'sin claves no se decide');
reset role;

-- ---------- Carga de claves ----------
select pg_temp.rechaza(format('select privado.prueba_cargar_claves(''entrada'', %L)', f), m, c) from (values
  (jsonb_build_array(pg_temp.forma('A', 'x')), 'Tienen que venir%', 'falta la forma B'),
  (jsonb_build_array(pg_temp.forma('A', 'x'), pg_temp.forma('B', 'x', 'v2')), '%de la forma B%no son las de estos archivos.', 'otra versión'),
  (jsonb_build_array(pg_temp.forma('A', 'x'), jsonb_set(pg_temp.forma('B', 'x'), '{preguntas,parrafo,texto}', '"Otro."')), '%de la forma B%no son las de estos archivos.', 'otras preguntas con la misma versión')
) v(f, m, c);
select pg_temp.rechaza(format('select privado.prueba_cargar_claves(''salida'', %L)', jsonb_build_array(pg_temp.forma('A', 'x'), pg_temp.forma('B', 'x'))), '%forma A%', 'la salida no está cargada');
select pg_temp.comprobar((select count(*) = 0 from privado.prueba_claves), 'una carga rechazada no deja ninguna clave');
select privado.prueba_cargar_claves('entrada', jsonb_build_array(pg_temp.forma('A', 'vieja'), pg_temp.forma('B', 'vieja')));
select pg_temp.comprobar(privado.prueba_cargar_claves('entrada', jsonb_build_array(pg_temp.forma('A', 'SECRETA'), pg_temp.forma('B', 'SECRETA')))
  = 'Claves de la prueba de entrada cargadas.', 'cargadas');
select pg_temp.comprobar((select count(*) = 2 and bool_and(contenido::text like '%SECRETA%') from privado.prueba_claves), 'repetirla corrige las claves');

-- Otras preguntas con la misma versión: las claves viejas no corrigen ni dejan decidir hasta que se carguen las nuevas.
update public.prueba_formas set contenido = jsonb_set(contenido, '{instrucciones}', '"Lee bien."') where momento = 'entrada' and forma = 'A';
set local role authenticated;
select pg_temp.comprobar(pg_temp.sacar() -> 'formas' -> 0 -> 'claves' = 'null' and pg_temp.sacar() -> 'formas' -> 1 -> 'claves' = pg_temp.claves('SECRETA'), 'solo a la forma que cambió le faltan las claves');
select pg_temp.rechaza($q$ select public.diagnostico_decidir(md5('i-dg-ana')::uuid, '[{"item": "e02", "acierto": true, "visto": null}]') $q$, 'no se decide', 'con claves de otras preguntas no se decide');
reset role;
select privado.prueba_cargar_claves('entrada', jsonb_build_array(jsonb_set(pg_temp.forma('A', 'NUEVA'), '{preguntas,instrucciones}', '"Lee bien."'), pg_temp.forma('B', 'SECRETA')));
set local role authenticated;
select pg_temp.comprobar(pg_temp.sacar() -> 'formas' -> 0 -> 'claves' = pg_temp.claves('NUEVA'), 'con las claves nuevas vuelve a corregir');
reset role;
update public.prueba_formas set contenido = pg_temp.preguntas('A') where momento = 'entrada' and forma = 'A';
select privado.prueba_cargar_claves('entrada', jsonb_build_array(pg_temp.forma('A', 'SECRETA'), pg_temp.forma('B', 'SECRETA')));

select pg_temp.rechaza($q$ update public.prueba_formas set contenido = contenido || '{"clave": ["b"]}' $q$, '%prueba_formas_contenido_check%', 'las preguntas siguen sin admitir claves');

-- ---------- Quién no entra ----------
create temp table ordenes (orden text);
insert into ordenes values ('select public.diagnostico_leer(''entrada'')'), ('select public.diagnostico_leer(''no existe'')'),
  ($q$ select public.diagnostico_decidir(md5('i-dg-ana')::uuid, '[{"item": "e02", "acierto": true, "visto": null}]') $q$),
  ($q$ select public.diagnostico_decidir(gen_random_uuid(), '[{"item": "x"}]') $q$);
grant select on ordenes to anon, authenticated, service_role;
set local role authenticated;
do $$
declare
  quien record;
begin
  for quien in select * from (values ('dg-ana', 'oauth'), ('dg-curso', 'oauth'), ('dg-docente', 'oauth'), ('dg-demo', 'password'), ('dg-equipo', 'password')) v(cuenta, metodo) loop
    perform pg_temp.entra(quien.cuenta, quien.metodo);
    -- El mismo mensaje siempre: no dice si la prueba, el intento o la pregunta existen.
    perform pg_temp.rechaza(o.orden, 'no equipo', format('%s con %s: %s', quien.cuenta, quien.metodo, o.orden)) from ordenes o;
    perform pg_temp.rechaza('select * from privado.prueba_claves', 'permission denied%', quien.cuenta || ' no lee la tabla de claves');
  end loop;
end;
$$;
set local role anon;
select pg_temp.rechaza(orden, 'permission denied%', 'anónimo: ' || orden) from ordenes;
set local role service_role;
select pg_temp.rechaza(orden, 'permission denied%', 'servidor: ' || orden) from ordenes;
select pg_temp.comprobar(public.prueba_estado(md5('dg-curso')::uuid, md5('i-dg-curso')::uuid)::text !~ 'SECRETA|árbol"\]|clave|puntos', 'quien está dando la prueba no recibe claves');
reset role;

-- ---------- Decidir y deshacer ----------
create function pg_temp.decidir(p_quien text, p_decisiones text) returns void language sql as $$
  select public.diagnostico_decidir(md5('i-' || p_quien)::uuid, p_decisiones::jsonb)
$$;
create function pg_temp.visto(p_item text) returns text language sql as $$
  select d ->> 'cuando' from jsonb_array_elements(pg_temp.persona('dg-ana') -> 'intento' -> 'decisiones') d where d ->> 'item' = p_item
$$;
select pg_temp.entra('dg-equipo');
set local role authenticated;
select pg_temp.comprobar(pg_temp.sacar() -> 'formas' -> 1 -> 'claves' = pg_temp.claves('SECRETA'), 'el equipo sí las lee');
select pg_temp.decidir('dg-ana', '[{"item": "e02", "acierto": true, "visto": null}, {"item": "parrafo:x1", "acierto": false, "visto": null}]');
select pg_temp.comprobar(jsonb_array_length(pg_temp.persona('dg-ana') -> 'intento' -> 'decisiones') = 2
  and pg_temp.persona('dg-ana') -> 'intento' -> 'decisiones' @> '[{"item": "e02", "acierto": true, "quien": "Nombre de dg-equipo"}, {"item": "parrafo:x1", "acierto": false}]'
  and pg_temp.visto('e02')::timestamptz > now() - interval '1 minute', 'queda quién decidió y cuándo');

-- Otra persona no pisa lo que no vio, ni a medias.
select pg_temp.entra('dg-equipo2');
select pg_temp.rechaza($q$ select pg_temp.decidir('dg-beto', '[{"item": "e02", "acierto": true, "visto": "2027-01-04T00:00:00Z"}]') $q$, 'cambio', 'ya la habían deshecho');
select pg_temp.rechaza(format($q$ select pg_temp.decidir('dg-ana', '[{"item": "parrafo:x1", "acierto": true, "visto": "%s"}, {"item": "e02", "acierto": false, "visto": null}]') $q$, pg_temp.visto('parrafo:x1')),
  'cambio', 'la decidió otra persona');
select pg_temp.comprobar(pg_temp.persona('dg-ana') -> 'intento' -> 'decisiones' @> '[{"item": "e02", "acierto": true}, {"item": "parrafo:x1", "acierto": false}]', 'no guardó nada');
select pg_temp.decidir('dg-ana', format('[{"item": "e02", "acierto": false, "visto": "%s"}]', pg_temp.visto('e02')));
select pg_temp.comprobar(pg_temp.persona('dg-ana') -> 'intento' -> 'decisiones' @> '[{"item": "e02", "acierto": false, "quien": "Nombre de dg-equipo2"}]', 'la cambió quien sí la vio');
select pg_temp.decidir('dg-ana', format('[{"item": "e02", "acierto": null, "visto": "%s"}]', pg_temp.visto('e02')));
select pg_temp.comprobar(jsonb_array_length(pg_temp.persona('dg-ana') -> 'intento' -> 'decisiones') = 1, 'deshecha');

select pg_temp.rechaza(format('select pg_temp.decidir(%L, %L)', q, format('[{"item": "%s", "acierto": true, "visto": null}]', i)), m, c) from (values
  ('dg-ana', 'e01', 'no se decide', 'una de marcar'), ('dg-ana', 'x1', 'no se decide', 'un error sin su prefijo'), ('dg-ana', 'e99', 'no se decide', 'una pregunta que no existe'),
  ('dg-curso', 'e02', 'sin entrega', 'una prueba sin entregar'), ('dg-nadie', 'e02', 'sin entrega', 'un intento que no existe'),
  ('dg-fuera', 'e02', 'no se decide', 'la versión que dio no tiene claves')) v(q, i, m, c);
reset role;
select pg_temp.comprobar(not exists (select 1 from antes a full join public.prueba_intentos i using (id)
  where (a.respuestas, a.actualizado, a.version) is distinct from (i.respuestas, i.actualizado, i.version)), 'lo que escribió cada alumno no cambió');

-- Al irse alguien del equipo queda su decisión; al borrar la cuenta del alumno se van la prueba y sus decisiones.
delete from auth.users where id = md5('dg-equipo')::uuid;
select pg_temp.comprobar((select quien is null from privado.prueba_decisiones where intento_id = md5('i-dg-ana')::uuid), 'queda la decisión');
delete from auth.users where id = md5('dg-ana')::uuid;
select pg_temp.comprobar((select count(*) = 0 from privado.prueba_decisiones), 'se borra con la prueba');

rollback;

-- ---------- Deshacer y volver a aplicar ----------
-- Estos archivos traen su propio begin/commit, así que esta parte guarda y al final borra lo suyo.
insert into auth.users (id, email) values (md5('dg-r')::uuid, 'dg-r@alum.up.edu.pe');
insert into public.cursos (id, nombre, version_material, fin_semestre) values (md5('dg-r')::uuid, 'Curso inventado', 'x', current_date);
insert into public.secciones (id, curso_id, nombre, docente_id) values (md5('dg-r')::uuid, md5('dg-r')::uuid, 'A', md5('dg-r')::uuid);
insert into public.prueba_config (momento, codigo_sal, codigo_hash, seccion_id, encuesta, encuesta_version)
values ('salida', 'sal-inventada-0001', repeat('a', 64), md5('dg-r')::uuid, '{}', 'h1');
insert into public.prueba_formas (momento, forma, version, contenido) values ('salida', 'A', 'v1', '{}');
insert into public.prueba_intentos (id, momento, user_id, forma, forma_version, encuesta_version, entregado, de_prueba)
values (md5('dg-r')::uuid, 'salida', md5('dg-r')::uuid, 'A', 'v1', 'h1', now(), false);
insert into privado.prueba_claves values ('salida', 'A', 'v1', '{}', '{}');
insert into privado.prueba_decisiones values (md5('dg-r')::uuid, 'e02', true, null, now());

\ir ../rollback/20261225110000_diagnostico.sql
do $$
begin
  if to_regclass('privado.prueba_claves') is not null or exists (select 1 from pg_proc
    where proname in ('prueba_cargar_claves', 'diagnostico_leer', 'diagnostico_decidir')) then
    raise exception 'Fallo: el rollback dejó las claves o sus funciones';
  end if;
  if (select count(*) from privado.prueba_decisiones) <> 1 then
    raise exception 'Fallo: el rollback perdió decisiones';
  end if;
end;
$$;
\ir ../migrations/20261225110000_diagnostico.sql
delete from public.prueba_intentos where id = md5('dg-r')::uuid;
\ir ../rollback/20261225110000_diagnostico.sql
do $$
begin
  if to_regclass('privado.prueba_decisiones') is not null then
    raise exception 'Fallo: sin decisiones, el rollback borra la tabla';
  end if;
end;
$$;
\ir ../migrations/20261225110000_diagnostico.sql
delete from public.prueba_formas where momento = 'salida';
delete from public.prueba_config where momento = 'salida';
delete from public.secciones where id = md5('dg-r')::uuid;
delete from public.cursos where id = md5('dg-r')::uuid;
delete from auth.users where id = md5('dg-r')::uuid;
select 'Resultados de la prueba de entrada: OK' as resultado;

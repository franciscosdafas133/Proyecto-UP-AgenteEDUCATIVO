-- Borrar los datos de un alumno (privado.borrar_alumno) o los de todo el piloto (privado.borrar_piloto).
-- Las ejecuta en el editor SQL quien administra la base; los pasos están en workflow/borrar-datos.md.
-- Sin confirmación solo cuentan. Con confirmación borran todo o nada: cualquier error deshace la orden entera.
-- service_role tampoco puede: es la clave del servidor web, y la web no necesita borrar esto.
begin;
set local lock_timeout = '5s';

-- Qué filas son de un alumno, en el orden en que se borran. La simulación, el borrado y la comprobación final usan
-- esta misma lista. $1: cuentas que se borran. $2: correos que se borran. $3: si es todo el piloto.
-- «cambio»: la fila se conserva y solo se corrige. «opcional»: la tabla puede no existir en esta base.
create function privado.borrado_reglas()
returns table (orden bigint, tabla text, condicion text, cambio text, opcional boolean)
language sql immutable set search_path to ''
as $$
  select row_number() over (), r.* from (values
    -- Primero: sus filas apuntan a sesiones, prácticas, quizzes y fotos que se borran después.
    ('public.datos_prueba', $r$(x.tabla = 'alias_alumno' and lower(btrim(x.id)) = any($2)) or (x.tabla <> 'alias_alumno' and x.id in (
        select s.id::text from public.sesiones s where s.user_id = any($1)
        union all select p.id::text from public.practicas p where p.user_id = any($1)
        union all select q.id::text from public.quiz_intentos q where q.user_id = any($1)
        union all select f.id::text from public.foto_metricas f where f.user_id = any($1) or ($3 and f.user_id is null)))$r$, null::text, false),
    ('public.sugerencias', 'x.user_id = any($1)', null, true),
    ('privado.equipo_marcas', 'x.turno_id in (select t.id from public.turnos t join public.sesiones s on s.id = t.sesion_id where s.user_id = any($1))', null, false),
    ('public.etiquetas', 'x.turno_id in (select t.id from public.turnos t join public.sesiones s on s.id = t.sesion_id where s.user_id = any($1))', null, false),
    ('public.turnos', 'x.sesion_id in (select s.id from public.sesiones s where s.user_id = any($1))', null, false),
    ('public.pruebas', 'x.sesion_id in (select s.id from public.sesiones s where s.user_id = any($1))', null, false),
    ('public.sesiones', 'x.user_id = any($1)', null, false),
    ('public.practica_eventos', 'x.practica_id in (select p.id from public.practicas p where p.user_id = any($1))', null, false),
    ('public.practicas', 'x.user_id = any($1)', null, false),
    ('public.quiz_intentos', 'x.user_id = any($1)', null, false),
    -- Las fotos sin cuenta no se pueden unir a nadie: solo se borran con todo el piloto.
    ('public.foto_metricas', 'x.user_id = any($1) or ($3 and x.user_id is null)', null, false),
    ('privado.prueba_decisiones', 'x.intento_id in (select i.id from public.prueba_intentos i where i.user_id = any($1))', null, false),
    ('public.prueba_intentos', 'x.user_id = any($1)', null, false),
    ('public.prueba_codigos_fallidos', 'x.user_id = any($1)', null, false),
    ('public.prueba_config', 'exists (select 1 from unnest(x.ensayo_correos) e where lower(btrim(e)) = any($2))',
      'ensayo_correos = array(select e from unnest(x.ensayo_correos) with ordinality l(e, n) where (lower(btrim(e)) = any($2)) is not true order by n)', false),
    ('public.uso_chat', 'x.user_id = any($1)', null, false),
    ('public.uso_ruta', 'x.user_id = any($1)', null, false),
    -- La huella no se puede unir a una cuenta desde la base.
    ('public.intentos_seguridad', '$3', null, false),
    ('privado.equipo_alumnos', 'x.user_id = any($1)', null, false),
    ('privado.simulado_cuentas', 'x.user_id = any($1)', null, true),
    ('public.alias_alumno', 'lower(btrim(x.correo)) = any($2)', null, false),
    ('public.matriculas', 'x.user_id = any($1) or lower(btrim(x.correo)) = any($2)', null, false),
    ('public.perfiles', 'x.user_id = any($1)', null, false),
    -- Tablas de Supabase que guardan la cuenta sin llave: el registro de accesos lleva el correo y el nombre.
    ('auth.audit_log_entries', $r$x.payload ->> 'actor_id' = any($1::text[]) or lower(btrim(x.payload ->> 'actor_username')) = any($2)
        or x.payload -> 'traits' ->> 'user_id' = any($1::text[]) or lower(btrim(x.payload -> 'traits' ->> 'user_email')) = any($2)
        or ($3 and not exists (select 1 from auth.users u where u.id::text = x.payload ->> 'actor_id' and u.id <> all($1)))$r$, null, true),
    ('auth.flow_state', 'x.user_id = any($1)', null, true),
    ('auth.identities', 'x.user_id = any($1)', null, false),
    ('auth.users', 'x.id = any($1)', null, false)
  ) r(tabla, condicion, cambio, opcional)
$$;

-- Todos los correos de cada cuenta: el principal y los de sus identidades.
create function privado.borrado_correos()
returns table (user_id uuid, correo text)
language sql stable set search_path to ''
as $$
  select u.id, lower(btrim(u.email)) from auth.users u where u.email is not null
  union
  select i.user_id, lower(btrim(i.identity_data ->> 'email')) from auth.identities i where i.identity_data ->> 'email' is not null
$$;

-- Lo que nunca se borra: docentes, dueños de una sección, equipo y probadores. Sin cuenta todavía, user_id va en null.
create function privado.borrado_protegidos()
returns table (user_id uuid, correo text)
language sql stable set search_path to ''
as $$
  with lista as (
    select lower(btrim(d.email)) as correo from privado.docentes_correo d
    union select e.correo from privado.equipo_correo e
    union select p.correo from privado.probador_correo p
  ), cuentas as (
    select c.user_id from privado.borrado_correos() c join lista l on l.correo = c.correo
    union select p.user_id from public.perfiles p where p.rol = 'docente'
    union select s.docente_id from public.secciones s
  )
  select a.user_id, c.correo from cuentas a left join privado.borrado_correos() c on c.user_id = a.user_id
  union all
  select null, l.correo from lista l
$$;

-- Parte común. No comprueba a quién se borra: solo la llaman las dos funciones de abajo.
create function privado.borrado_aplicar(p_cuentas uuid[], p_correos text[], p_piloto boolean, p_borrar boolean)
returns table (tabla text, accion text, filas bigint, quedan bigint)
language plpgsql set search_path to ''
as $$
declare
  r record;
  v_reglas text[] := '{}';
  v_filas bigint[] := '{}';
  v_total bigint := 0;
  v_quedan bigint := 0;
begin
  accion := case when p_borrar then 'borrado' else 'simulacion' end;
  if p_borrar then
    -- Lo que la web esté guardando de estas cuentas espera y luego falla: no deja filas sueltas.
    perform 1 from auth.users u where u.id = any(p_cuentas) order by u.id for update;
  end if;
  for r in select * from privado.borrado_reglas() g order by g.orden loop
    continue when r.opcional and to_regclass(r.tabla) is null;
    if p_borrar then
      execute case when r.cambio is null then format('delete from %s x where %s', r.tabla, r.condicion)
                   else format('update %s x set %s where %s', r.tabla, r.cambio, r.condicion) end
        using p_cuentas, p_correos, p_piloto;
      get diagnostics filas = row_count;
    else
      execute format('select count(*) from %s x where %s', r.tabla, r.condicion) into filas using p_cuentas, p_correos, p_piloto;
    end if;
    v_reglas := v_reglas || r.tabla;
    v_filas := v_filas || filas;
  end loop;
  for r in select g.*, array_position(v_reglas, g.tabla) as i from privado.borrado_reglas() g where g.tabla = any(v_reglas) order by g.orden loop
    execute format('select count(*) from %s x where %s', r.tabla, r.condicion) into quedan using p_cuentas, p_correos, p_piloto;
    if p_borrar and quedan > 0 then
      raise exception 'No se borró nada: quedaban % filas en %. Avisa al equipo técnico.', quedan, r.tabla;
    end if;
    tabla := r.tabla;
    filas := v_filas[r.i];
    v_total := v_total + filas;
    v_quedan := v_quedan + quedan;
    return next;
  end loop;
  tabla := 'TOTAL';
  filas := v_total;
  quedan := v_quedan;
  return next;
end;
$$;

-- Sin segundo argumento, cuenta. Para borrar, el segundo argumento repite el correo.
create function privado.borrar_alumno(p_correo text, p_confirmar text default null)
returns table (tabla text, accion text, filas bigint, quedan bigint)
language plpgsql set search_path to ''
as $$
declare
  v_correo text := lower(btrim(p_correo));
  v_cuentas uuid[];
begin
  if (v_correo ~ '^[^[:space:]@]+@[^[:space:]@]+$') is not true then
    raise exception 'No se borró nada: escribe el correo completo del alumno, sin espacios en medio.';
  end if;
  if lower(btrim(p_confirmar)) <> v_correo then
    raise exception 'No se borró nada: para confirmar, el segundo correo tiene que ser igual al primero.';
  end if;
  v_cuentas := array(select distinct c.user_id from privado.borrado_correos() c where c.correo = v_correo);
  if exists (select 1 from privado.borrado_protegidos() p where p.correo = v_correo or p.user_id = any(v_cuentas)) then
    raise exception 'No se borró nada: ese correo es de una docente, del equipo o de un probador.';
  end if;
  if cardinality(v_cuentas) > 1
    or exists (select 1 from privado.borrado_correos() c where c.user_id = any(v_cuentas) and c.correo <> v_correo) then
    raise exception 'No se borró nada: ese correo está unido a otra cuenta o a otro correo. Avisa al equipo técnico.';
  end if;
  for tabla, accion, filas, quedan in
    select * from privado.borrado_aplicar(v_cuentas, array[v_correo], false, p_confirmar is not null)
  loop
    if tabla = 'TOTAL' and filas = 0 then
      raise exception 'No se borró nada: no hay datos con ese correo. Revisa que esté bien escrito.';
    end if;
    return next;
  end loop;
end;
$$;

-- Sin argumentos, cuenta. Conserva cursos, temas, bancos, cupos, secciones, formas y claves de la prueba, y las cuentas protegidas.
create function privado.borrar_piloto(p_confirmar text default null, p_antes_del_plazo boolean default false)
returns table (tabla text, accion text, filas bigint, quedan bigint)
language plpgsql set search_path to ''
as $$
declare
  v_cuentas uuid[];
  v_correos text[];
begin
  if p_confirmar <> 'BORRAR DATOS DEL PILOTO' then
    raise exception 'No se borró nada: la frase de confirmación es BORRAR DATOS DEL PILOTO, en mayúsculas.';
  end if;
  if p_confirmar is not null and (now() at time zone 'America/Lima')::date < date '2027-08-17' and p_antes_del_plazo is not true then
    raise exception 'No se borró nada: los datos se guardan hasta el 17/08/2027. Para borrarlos antes hay que pedirlo aparte, como dice la guía.';
  end if;
  v_cuentas := array(select u.id from auth.users u
    where not exists (select 1 from privado.borrado_protegidos() p where p.user_id = u.id));
  v_correos := array(
    select c.correo from (
      select b.correo from privado.borrado_correos() b
      union select lower(btrim(m.correo)) from public.matriculas m
      union select lower(btrim(a.correo)) from public.alias_alumno a
      union select lower(btrim(d.id)) from public.datos_prueba d where d.tabla = 'alias_alumno'
      union select lower(btrim(e)) from public.prueba_config f, unnest(f.ensayo_correos) e
    ) c where not exists (select 1 from privado.borrado_protegidos() p where p.correo = c.correo));
  return query select * from privado.borrado_aplicar(v_cuentas, v_correos, true, p_confirmar is not null);
end;
$$;

revoke all on function
  privado.borrado_reglas(),
  privado.borrado_correos(),
  privado.borrado_protegidos(),
  privado.borrado_aplicar(uuid[], text[], boolean, boolean),
  privado.borrar_alumno(text, text),
  privado.borrar_piloto(text, boolean)
from public, anon, authenticated, service_role;

commit;

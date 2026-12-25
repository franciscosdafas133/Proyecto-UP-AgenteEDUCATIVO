-- Centro de control (/desarrollador): el equipo ve quién es cada alumno, lo suyo reunido y lo que cambia durante la clase.
-- Se aplica ANTES de publicar la página. Solo agrega: la página ya publicada sigue leyendo con las funciones equipo_*.
begin;
set local lock_timeout = '5s';

-- Lo que recorre centro_pulso(). El de turnos también da los últimos mensajes de Inicio.
create index turnos_creado on public.turnos (creado desc);
create index turnos_valorados on public.turnos (valoracion) where valoracion is not null;
create index etiquetas_creado on public.etiquetas (creado);
create index etiquetas_validadas on public.etiquetas (validado_en) where validado_en is not null;
create index practicas_actualizado on public.practicas (actualizado);
create index quiz_intentos_actualizado on public.quiz_intentos (actualizado);

-- Quién es cada cuenta, y quien está en la lista de una sección y todavía no entra (sin cuenta ni número).
-- El nombre sale de la cuenta de Google, no de user_metadata, que cada cuenta puede cambiar.
-- 20261226110000 la cambia para que el nombre y el código salgan de la lista de la clase.
create function privado.centro_personas()
returns table (user_id uuid, alumno integer, ensayo boolean, nombre text, codigo text, correo text)
language sql stable set search_path to ''
as $$
  select c.user_id, c.numero, c.ensayo, (
    select btrim(coalesce(i.identity_data ->> 'full_name', i.identity_data ->> 'name')) from auth.identities i
    where i.user_id = c.user_id and i.provider = 'google' and btrim(coalesce(i.identity_data ->> 'full_name', i.identity_data ->> 'name')) <> ''
    limit 1
  ), null, u.email::text
  from privado.equipo_cuentas c join auth.users u on u.id = c.user_id
  union all
  select null, null, exists (select 1 from privado.equipo_correo e where e.correo = l.correo), null, null, l.correo
  from (select distinct x.correo from public.matriculas x) l
  where not exists (
    select 1 from auth.users u join public.perfiles f on f.user_id = u.id where lower(btrim(u.email)) = l.correo
  );
$$;

-- La única regla de «sin respaldo»: con política «explicar», el tutor también puede contestar que no está en el material.
-- Sin «set»: así Postgres la incluye en la consulta. Quien la llama ya fija su search_path.
create function privado.centro_sin_respaldo(politica text, texto text)
returns boolean
language sql immutable
as $$
  select coalesce(politica = 'no_tengo_soporte'
    or texto ~* 'no\s+tengo\s+soporte|ese\s+tema\s+no\s+est[aáÁ]\s+en\s+el\s+material\s+del\s+curso', false);
$$;

-- equipo_turnos() con esa regla ya aplicada a cada respuesta.
create function public.centro_turnos(p_ensayos boolean default false, p_sesion uuid default null, p_desde integer default 0)
returns table (
  turno_id uuid, sesion_id uuid, alumno integer, ensayo boolean, rol text, texto text, paginas jsonb, creado timestamptz,
  politica text, valoracion smallint, tipo_error text, detalle text, validado boolean, version text,
  causa text, nota text, resuelta boolean, sin_respaldo boolean
)
language plpgsql security definer set search_path to ''
as $$
begin
  return query
  select e.*, e.rol = 'assistant' and privado.centro_sin_respaldo(e.politica, e.texto)
  from public.equipo_turnos(p_ensayos, p_sesion, p_desde) e order by e.creado desc, e.turno_id desc;
end;
$$;

-- Todos, con o sin actividad.
-- Los ensayos de una cuenta real no se suman a lo suyo.
create function public.centro_alumnos()
returns table (
  alumno integer, ensayo boolean, nombre text, codigo text, correo text, escribio timestamptz, ultima timestamptz,
  conversaciones bigint, mensajes bigint, practicas bigint, quizzes bigint, errores bigint
)
language plpgsql security definer set search_path to ''
as $$
begin
  perform privado.equipo_entrar();
  return query
  with c as materialized (select * from privado.centro_personas()), m as (
    select s.user_id, max(t.creado) as ultimo, count(distinct s.id) as conversaciones, count(*) as mensajes,
      count(*) filter (where e.tipo_error is not null and e.validado is distinct from false) as errores
    from public.turnos t join public.sesiones s on s.id = t.sesion_id join c using (user_id) left join public.etiquetas e on e.turno_id = t.id
    where t.rol = 'user' and (c.ensayo or not (s.de_demo or s.de_docente)) group by 1
  ), p as (
    select x.user_id, max(x.actualizado) as ultimo, count(*) as total from public.practicas x join c using (user_id)
    where c.ensayo or not (x.de_demo or x.de_docente) group by 1
  ), q as (
    select x.user_id, max(x.actualizado) as ultimo, count(*) as total from public.quiz_intentos x join c using (user_id)
    where c.ensayo or not x.de_prueba group by 1
  ), i as (
    select x.user_id, max(x.actualizado) as ultimo from public.prueba_intentos x join c using (user_id) where c.ensayo or not x.de_prueba group by 1
  )
  select c.alumno, c.ensayo, c.nombre, c.codigo, c.correo, m.ultimo, greatest(m.ultimo, p.ultimo, q.ultimo, i.ultimo),
    coalesce(m.conversaciones, 0), coalesce(m.mensajes, 0), coalesce(p.total, 0), coalesce(q.total, 0), coalesce(m.errores, 0)
  from c
  left join m using (user_id) left join p using (user_id) left join q using (user_id) left join i using (user_id)
  order by 7 desc nulls last, 1 nulls last, 5;
end;
$$;

-- Lo pendiente se cuenta en conversaciones, como lo muestra su lista.
create function public.centro_inicio(p_ensayos boolean default false)
returns jsonb
language plpgsql security definer set search_path to ''
as $$
begin
  perform privado.equipo_entrar();
  return (
    with t as (
      select t.id, t.sesion_id, t.rol, t.texto_anonimizado as texto, t.politica, t.valoracion, t.creado, c.numero
      from public.turnos t
      join public.sesiones s on s.id = t.sesion_id
      join privado.equipo_cuentas c on c.user_id = s.user_id
      where (c.ensayo or s.de_demo or s.de_docente) = p_ensayos
    )
    select jsonb_build_object(
      'pulgar', count(distinct t.sesion_id) filter (where t.rol = 'user' and t.valoracion = -1),
      'revisar', count(distinct t.sesion_id) filter (where t.rol = 'user' and e.tipo_error is not null and e.validado is null),
      'respaldo', count(distinct t.sesion_id) filter (where t.rol = 'assistant' and privado.centro_sin_respaldo(t.politica, t.texto)),
      'marcas', count(*) filter (where not m.resuelta),
      'ultimos', (
        select coalesce(jsonb_agg(to_jsonb(u) order by u.creado desc, u.turno_id), '[]') from (
          select x.id as turno_id, x.sesion_id, x.numero as alumno, p_ensayos as ensayo, left(x.texto, 300) as texto, x.creado
          from t x where x.rol = 'user' order by x.creado desc, x.id limit 10
        ) u
      ))
    from t left join public.etiquetas e on e.turno_id = t.id left join privado.equipo_marcas m on m.turno_id = t.id
  );
end;
$$;

-- Todo lo de un alumno. Null si ese número no existe. De los quizzes no sale la clave ni el texto cifrado.
create function public.centro_alumno(p_alumno integer)
returns jsonb
language plpgsql security definer set search_path to ''
as $$
declare
  quien uuid;
  de_ensayo boolean; -- En una cuenta real, sus ensayos no salen: igual que en centro_alumnos().
begin
  perform privado.equipo_entrar();
  select a.user_id, a.ensayo into quien, de_ensayo from privado.equipo_cuentas a where a.numero = p_alumno;
  return (
    select jsonb_build_object(
      'alumno', c.alumno, 'ensayo', c.ensayo, 'nombre', c.nombre, 'codigo', c.codigo, 'correo', c.correo,
      'conversaciones', (
        select coalesce(jsonb_agg(to_jsonb(x) order by x.ultimo desc, x.sesion_id), '[]') from (
          select s.id as sesion_id, max(t.creado) as ultimo, count(*) filter (where t.rol = 'user') as mensajes,
            left((array_agg(t.texto_anonimizado order by t.creado) filter (where t.rol = 'user'))[1], 300) as primera,
            coalesce((array_agg(t.id order by t.creado desc) filter (where t.rol = 'user'))[1], (array_agg(t.id order by t.creado desc))[1]) as ultimo_turno
          from public.sesiones s join public.turnos t on t.sesion_id = s.id
          where s.user_id = quien and (de_ensayo or not (s.de_demo or s.de_docente)) group by s.id
        ) x
      ),
      'practicas', (
        select coalesce(jsonb_agg(jsonb_build_object('id', p.id, 'tema', p.tema, 'terminado', p.terminado, 'actualizado', p.actualizado,
          'eventos', (
            select coalesce(jsonb_agg(jsonb_build_object('id', v.id, 'fase', v.fase, 'caso', v.caso, 'accion', v.accion, 'nivel', v.nivel,
              'resultado', v.resultado, 'texto', v.texto_anonimizado) order by v.creado, v.id), '[]')
            from public.practica_eventos v where v.practica_id = p.id
          )) order by p.actualizado desc, p.id), '[]')
        from public.practicas p where p.user_id = quien and (de_ensayo or not (p.de_demo or p.de_docente))
      ),
      'quizzes', (
        select coalesce(jsonb_agg(jsonb_build_object('id', q.id, 'titulo', q.titulo, 'terminado', q.terminado, 'actualizado', q.actualizado,
          'preguntas', (
            select coalesce(jsonb_agg(jsonb_build_object('id', v.vista ->> 'id', 'enunciado', left(v.vista ->> 'enunciado', 300),
              'texto', left(v.vista ->> 'texto', 300), 'respuesta', q.estado -> 'respuestas' -> (v.vista ->> 'id'),
              'puntos', r.dato -> 'puntos', 'maximo', r.dato -> 'maximo', 'pendiente', r.dato ? 'pendiente') order by v.orden), '[]')
            from jsonb_array_elements(case jsonb_typeof(q.estado -> 'vistas') when 'array' then q.estado -> 'vistas' else '[]' end)
              with ordinality v(vista, orden)
            left join lateral (
              select d as dato from jsonb_array_elements(case jsonb_typeof(q.estado -> 'resultados') when 'array' then q.estado -> 'resultados' else '[]' end) d
              where d ->> 'id' = v.vista ->> 'id' limit 1
            ) r on true
          )) order by q.actualizado desc, q.id), '[]')
        from public.quiz_intentos q where q.user_id = quien and (de_ensayo or not q.de_prueba)
      ),
      'errores', (
        select coalesce(jsonb_agg(jsonb_build_object('turno_id', t.id, 'sesion_id', t.sesion_id, 'creado', t.creado, 'tipo_error', e.tipo_error,
          'detalle', e.detalle, 'validado', e.validado, 'texto', left(t.texto_anonimizado, 300)) order by t.creado desc, t.id), '[]')
        from public.etiquetas e join public.turnos t on t.id = e.turno_id join public.sesiones s on s.id = t.sesion_id
        where s.user_id = quien and e.tipo_error is not null and (de_ensayo or not (s.de_demo or s.de_docente))
      ),
      'pruebas', (
        select coalesce(jsonb_agg(jsonb_build_object('momento', i.momento, 'empezado', i.empezado, 'entregado', i.entregado,
          'encuesta_entregada', i.encuesta_entregada, 'preguntas', f.encuesta -> 'preguntas',
          'encuesta', case when i.encuesta_entregada is not null then i.encuesta end) order by i.momento), '[]')
        from public.prueba_intentos i join public.prueba_config f using (momento)
        where i.user_id = quien and (de_ensayo or not i.de_prueba)
      ),
      'uso', (
        select coalesce(jsonb_agg(to_jsonb(u) order by u.dia), '[]') from (
          select (x.creado at time zone 'America/Lima')::date as dia, count(*) filter (where x.que = 'm') as mensajes,
            count(*) filter (where x.que = 'p') as practicas, count(*) filter (where x.que = 'q') as quizzes
          from (
            select 'm' as que, t.creado from public.turnos t join public.sesiones s on s.id = t.sesion_id
              where s.user_id = quien and t.rol = 'user' and (de_ensayo or not (s.de_demo or s.de_docente))
            union all select 'p', p.creado from public.practicas p where p.user_id = quien and (de_ensayo or not (p.de_demo or p.de_docente))
            union all select 'q', q.creado from public.quiz_intentos q where q.user_id = quien and (de_ensayo or not q.de_prueba)
          ) x group by 1
        ) u
      ))
    from privado.centro_personas() c where c.user_id = quien
  );
end;
$$;

-- Los totales salen desde la primera entrega, y van las respuestas de cada alumno.
create function public.centro_encuesta(p_ensayos boolean default false)
returns table (momento text, respondieron integer, preguntas jsonb, totales jsonb, respuestas jsonb)
language plpgsql security definer set search_path to ''
as $$
begin
  perform privado.equipo_entrar();
  return query
  with e as (
    select i.momento, i.encuesta, c.numero from public.prueba_intentos i join privado.equipo_cuentas c on c.user_id = i.user_id
    where i.encuesta_entregada is not null and (i.de_prueba or c.ensayo) = p_ensayos
  )
  select f.momento, (select count(*)::integer from e where e.momento = f.momento), f.encuesta -> 'preguntas', (
    select coalesce(jsonb_object_agg(q.pregunta, q.valores), '{}') from (
      select x.pregunta, jsonb_object_agg(x.valor, x.total) as valores from (
        select r.key as pregunta, v.valor, count(*) as total
        from e cross join lateral jsonb_each(e.encuesta) r
        cross join lateral jsonb_array_elements_text(
          case jsonb_typeof(r.value) when 'array' then r.value else jsonb_build_array(r.value) end) v(valor)
        where e.momento = f.momento group by 1, 2
      ) x group by 1
    ) q
  ), (
    select coalesce(jsonb_agg(jsonb_build_object('alumno', e.numero, 'encuesta', e.encuesta) order by e.numero), '[]') from e where e.momento = f.momento
  )
  from public.prueba_config f order by f.momento;
end;
$$;

-- Lo marcado, sin mezclar ensayos. Con p_resueltas, solo las resueltas o solo las que faltan.
create function public.centro_marcadas(p_ensayos boolean default false, p_resueltas boolean default null, p_desde integer default 0, p_limite integer default 50)
returns table (
  turno_id uuid, sesion_id uuid, alumno integer, ensayo boolean, texto text, creado timestamptz, version text,
  causa text, nota text, resuelta boolean
)
language plpgsql security definer set search_path to ''
as $$
begin
  perform privado.equipo_entrar();
  return query
  select t.id, s.id, c.numero, p_ensayos, t.texto_anonimizado, t.creado, t.version, m.causa, m.nota, m.resuelta
  from privado.equipo_marcas m
  join public.turnos t on t.id = m.turno_id
  join public.sesiones s on s.id = t.sesion_id
  join privado.equipo_cuentas c on c.user_id = s.user_id
  where (c.ensayo or s.de_demo or s.de_docente) = p_ensayos and (p_resueltas is null or m.resuelta = p_resueltas)
  order by m.resuelta, m.actualizada desc, t.id
  limit p_limite offset p_desde;
end;
$$;

-- Como equipo_marcar(), pero solo guarda si la marca sigue como la vio quien la cambia (p_antes; null: no había).
-- Si otra persona la cambió, no guarda y devuelve la actual. El candado hace esperar a dos que marcan a la vez.
create function public.centro_marcar(p_turno uuid, p_antes jsonb, p_causa text, p_nota text default '', p_resuelta boolean default false)
returns jsonb
language plpgsql security definer set search_path to ''
as $$
declare
  actual jsonb;
begin
  if not privado.es_equipo() then
    raise exception 'no equipo' using errcode = '42501';
  end if;
  perform pg_advisory_xact_lock(5, hashtext(p_turno::text));
  select jsonb_build_object('causa', m.causa, 'nota', m.nota, 'resuelta', m.resuelta) into actual
  from privado.equipo_marcas m where m.turno_id = p_turno;
  if actual is distinct from nullif(p_antes, 'null') then
    return jsonb_build_object('guardada', false, 'actual', actual);
  end if;
  perform public.equipo_marcar(p_turno, p_causa, p_nota, p_resuelta);
  return jsonb_build_object('guardada', true);
end;
$$;

-- Una huella que cambia cuando hay algo nuevo; no dice qué. La piden dos personas cada 15 s durante la clase: de las tablas
-- que crecen mira solo lo de hoy, por índice. Suma las horas en vez de tomar la última: así cuenta también lo que se confirma tarde.
-- Son cuatro, separadas por un espacio: la de los mensajes reales («r…»), la de los mensajes de ensayo («e…»), la de los pulgares,
-- errores y marcas («s…») y la de lo demás. La lista de conversaciones compara las suyas.
-- Una cuenta que aún no tiene número también cuenta: por eso el «left join».
create function public.centro_pulso()
returns text
language plpgsql stable security definer set search_path to ''
as $$
declare
  hoy timestamptz := date_trunc('day', now() at time zone 'America/Lima') at time zone 'America/Lima';
begin
  if not privado.es_equipo() then
    raise exception 'no equipo' using errcode = '42501';
  end if;
  return (
    select concat('r', md5(concat(count(*) filter (where not x.ensayo), '/', sum(x.hora) filter (where not x.ensayo))),
      ' e', md5(concat(count(*) filter (where x.ensayo), '/', sum(x.hora) filter (where x.ensayo))))
    from (
      select extract(epoch from t.creado) as hora, coalesce(c.ensayo, false) or s.de_demo or s.de_docente as ensayo
      from public.turnos t join public.sesiones s on s.id = t.sesion_id left join privado.equipo_cuentas c on c.user_id = s.user_id
      where t.creado >= hoy
    ) x
  ) || ' s' || md5(concat_ws('|',
    (select concat(count(*), '/', sum(t.valoracion)) from public.turnos t where t.valoracion is not null),
    (select count(*) from public.etiquetas e where e.creado >= hoy),
    (select concat(count(*), '/', sum(extract(epoch from e.validado_en))) from public.etiquetas e where e.validado_en is not null),
    (select concat(count(*), '/', sum(extract(epoch from m.actualizada))) from privado.equipo_marcas m)))
  || ' ' || md5(concat_ws('|', hoy,
    -- Quien dejó de escribir hace 10 minutos sale de la cuenta de Inicio aunque no llegue nada nuevo.
    (select count(distinct s.user_id) from public.turnos t join public.sesiones s on s.id = t.sesion_id
      where t.creado > now() - interval '10 minutes' and t.rol = 'user'),
    (select concat(count(*), '/', sum(extract(epoch from p.actualizado))) from public.practicas p where p.actualizado >= hoy),
    (select concat(count(*), '/', sum(extract(epoch from q.actualizado))) from public.quiz_intentos q where q.actualizado >= hoy),
    (select concat(count(*), '/', sum(extract(epoch from i.actualizado))) from public.prueba_intentos i),
    (select count(*) from public.perfiles)));
end;
$$;

revoke all on function privado.centro_personas(), privado.centro_sin_respaldo(text, text) from public, anon, authenticated, service_role;
revoke all on function public.centro_turnos(boolean, uuid, integer), public.centro_alumnos(), public.centro_inicio(boolean), public.centro_alumno(integer), public.centro_encuesta(boolean),
  public.centro_marcadas(boolean, boolean, integer, integer), public.centro_marcar(uuid, jsonb, text, text, boolean), public.centro_pulso()
  from public, anon, authenticated, service_role;
grant execute on function public.centro_turnos(boolean, uuid, integer), public.centro_alumnos(), public.centro_inicio(boolean), public.centro_alumno(integer), public.centro_encuesta(boolean),
  public.centro_marcadas(boolean, boolean, integer, integer), public.centro_marcar(uuid, jsonb, text, text, boolean), public.centro_pulso()
  to authenticated;

notify pgrst, 'reload schema';
commit;

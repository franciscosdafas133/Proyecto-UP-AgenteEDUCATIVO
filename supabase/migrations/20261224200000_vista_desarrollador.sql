-- Vista del desarrollador (/desarrollador): el equipo lee conversaciones, encuesta, práctica y quiz sin saber quién es
-- cada alumno, y marca lo que hay que corregir. Se aplica ANTES de publicar la página. No cierra nada de lo que usa la
-- sala docente ya publicada, salvo validar_etiqueta: eso va en 20261224210000, DESPUÉS de publicar.
begin;
-- La columna nueva y las llaves piden un bloqueo breve: si la tabla está ocupada, falla en vez de frenar el chat.
set local lock_timeout = '5s';

-- «if not exists»: el rollback conserva los datos, y así se puede volver a aplicar.
create table if not exists privado.equipo_correo (
  correo text primary key check (correo <> '' and correo = lower(btrim(correo)))
);
-- El número con el que el equipo ve a cada alumno. No sale de su nombre ni de su código.
create table if not exists privado.equipo_alumnos (
  user_id uuid primary key references auth.users (id) on delete cascade,
  numero integer generated always as identity unique
);
create table if not exists privado.equipo_marcas (
  turno_id uuid primary key references public.turnos (id) on delete cascade,
  causa text not null check (causa in ('tutor', 'manual', 'banco', 'pantalla', 'otra')),
  nota text not null default '' check (length(nota) <= 2000),
  resuelta boolean not null default false,
  actualizada timestamptz not null default now()
);
alter table privado.equipo_correo enable row level security;
alter table privado.equipo_alumnos enable row level security;
alter table privado.equipo_marcas enable row level security;
revoke all on privado.equipo_correo, privado.equipo_alumnos, privado.equipo_marcas
  from public, anon, authenticated, service_role;

-- Con qué versión de EDÜKA se dio la respuesta: commit publicado y flujo. Null: anterior a este cambio.
alter table public.turnos add column if not exists version text;

-- Todas sus identidades de Google están en la lista Y esta sesión entró con Google (no auth.users.email, que la
-- cuenta puede cambiar). «amr» y «app_metadata» vienen firmados en el token y la cuenta no los puede editar
-- (user_metadata sí). «amr» dice cómo entró esta sesión: con contraseña es «password».
create function privado.es_equipo()
returns boolean
language sql stable security definer set search_path to ''
as $$
  select coalesce(
    t.claims -> 'amr' @> '[{"method": "oauth"}]'
    and t.claims -> 'app_metadata' -> 'providers' @> '["google"]'
    and t.claims -> 'app_metadata' -> 'providers' <@ '["google", "email"]'
    and exists (
      select 1 from auth.identities i left join privado.equipo_correo e on e.correo = lower(btrim(i.identity_data ->> 'email'))
      where i.user_id = (select auth.uid()) and i.provider = 'google'
      having bool_and(e.correo is not null)
    ), false)
  from (select nullif(current_setting('request.jwt.claims', true), '')::jsonb as claims) t;
$$;

create function public.es_equipo()
returns boolean
language sql stable security definer set search_path to ''
as $$ select privado.es_equipo(); $$;

-- Todas las lecturas del equipo pasan por aquí: comprueba el permiso y numera a los alumnos nuevos al azar.
-- Solo toma el candado si falta alguien; tras obtenerlo, el insert toma una lectura nueva y no gasta números de más.
create function privado.equipo_entrar()
returns void
language plpgsql security definer set search_path to ''
as $$
begin
  if not privado.es_equipo() then
    raise exception 'no equipo' using errcode = '42501';
  end if;
  if exists (
    select 1 from public.perfiles p
    where not exists (select 1 from privado.equipo_alumnos a where a.user_id = p.user_id)
  ) then
    perform pg_advisory_xact_lock(4, 0);
    insert into privado.equipo_alumnos (user_id)
    select p.user_id from public.perfiles p
    where not exists (select 1 from privado.equipo_alumnos a where a.user_id = p.user_id)
    order by random();
  end if;
end;
$$;

-- Ensayo: cuenta de demostración, docente o del propio equipo. No entra en los totales.
create view privado.equipo_cuentas as
select a.user_id, a.numero,
  p.es_demo or p.rol = 'docente' or exists (
    select 1 from auth.identities i join privado.equipo_correo e on e.correo = lower(btrim(i.identity_data ->> 'email'))
    where i.user_id = a.user_id and i.provider = 'google'
  ) as ensayo
from privado.equipo_alumnos a join public.perfiles p on p.user_id = a.user_id;
revoke all on privado.equipo_cuentas from public, anon, authenticated, service_role;

-- Turnos del más reciente al más antiguo, o el hilo de una conversación. Se piden por tramos: la API corta en 1000.
create function public.equipo_turnos(p_ensayos boolean default false, p_sesion uuid default null, p_desde integer default 0)
returns table (
  turno_id uuid, sesion_id uuid, alumno integer, ensayo boolean, rol text, texto text, paginas jsonb, creado timestamptz,
  politica text, valoracion smallint, tipo_error text, detalle text, validado boolean, version text,
  causa text, nota text, resuelta boolean
)
language plpgsql security definer set search_path to ''
as $$
begin
  perform privado.equipo_entrar();
  return query
  select t.id, s.id, c.numero, c.ensayo or s.de_demo or s.de_docente, t.rol, t.texto_anonimizado, t.paginas_recuperadas,
    t.creado, t.politica, t.valoracion, e.tipo_error, e.detalle, e.validado, t.version, m.causa, m.nota, m.resuelta
  from public.turnos t
  join public.sesiones s on s.id = t.sesion_id
  join privado.equipo_cuentas c on c.user_id = s.user_id
  left join public.etiquetas e on e.turno_id = t.id
  left join privado.equipo_marcas m on m.turno_id = t.id
  where case when p_sesion is null then (c.ensayo or s.de_demo or s.de_docente) = p_ensayos else s.id = p_sesion end
  order by t.creado desc, t.id desc
  limit 1000 offset p_desde;
end;
$$;

create function public.equipo_marcadas(p_desde integer default 0, p_limite integer default 50)
returns table (
  turno_id uuid, sesion_id uuid, alumno integer, ensayo boolean, texto text, creado timestamptz, version text,
  causa text, nota text, resuelta boolean
)
language plpgsql security definer set search_path to ''
as $$
begin
  perform privado.equipo_entrar();
  return query
  select t.id, s.id, c.numero, c.ensayo or s.de_demo or s.de_docente, t.texto_anonimizado, t.creado, t.version,
    m.causa, m.nota, m.resuelta
  from privado.equipo_marcas m
  join public.turnos t on t.id = m.turno_id
  join public.sesiones s on s.id = t.sesion_id
  join privado.equipo_cuentas c on c.user_id = s.user_id
  order by m.resuelta, m.actualizada desc, t.id
  limit p_limite offset p_desde;
end;
$$;

-- Marca una respuesta del tutor o cambia su marca. Sin causa, la quita.
create function public.equipo_marcar(p_turno uuid, p_causa text, p_nota text default '', p_resuelta boolean default false)
returns void
language plpgsql security definer set search_path to ''
as $$
begin
  if not privado.es_equipo() then
    raise exception 'no equipo' using errcode = '42501';
  end if;
  if p_causa is null then
    delete from privado.equipo_marcas m where m.turno_id = p_turno;
    return;
  end if;
  insert into privado.equipo_marcas as m (turno_id, causa, nota, resuelta)
  select t.id, p_causa, p_nota, p_resuelta from public.turnos t where t.id = p_turno and t.rol = 'assistant'
  on conflict (turno_id) do update
    set causa = excluded.causa, nota = excluded.nota, resuelta = excluded.resuelta, actualizada = now();
  if not found then
    raise exception 'sin respuesta';
  end if;
end;
$$;

-- Confirmar o descartar un error de la IA pasa de la docente al equipo. «Mi repaso» muestra solo lo confirmado.
create or replace function public.validar_etiqueta(p_turno uuid, p_ok boolean)
returns void
language plpgsql security definer set search_path to ''
as $$
begin
  if not privado.es_equipo() then
    raise exception 'no equipo' using errcode = '42501';
  end if;
  update public.etiquetas
    set validado = p_ok, validado_en = case when p_ok is null then null else now() end
  where turno_id = p_turno;
  if not found then
    raise exception 'sin etiqueta';
  end if;
end;
$$;

-- Solo totales, nunca la encuesta de una persona: con menos de 5 encuestas entregadas dice cuántas son y nada más.
create function public.equipo_encuesta()
returns table (momento text, respondieron integer, ensayos integer, preguntas jsonb, totales jsonb)
language plpgsql stable security definer set search_path to ''
as $$
begin
  if not privado.es_equipo() then
    raise exception 'no equipo' using errcode = '42501';
  end if;
  return query
  select c.momento, n.alumnos, n.ensayos, c.encuesta -> 'preguntas', case when n.alumnos >= 5 then (
    select jsonb_object_agg(q.pregunta, q.valores) from (
      select x.pregunta, jsonb_object_agg(x.valor, x.total) as valores from (
        select r.key as pregunta, v.valor, count(*) as total
        from public.prueba_intentos i
        cross join lateral jsonb_each(i.encuesta) r
        cross join lateral jsonb_array_elements_text(
          case jsonb_typeof(r.value) when 'array' then r.value else jsonb_build_array(r.value) end) v(valor)
        where i.momento = c.momento and i.encuesta_entregada is not null and not i.de_prueba
        group by 1, 2
      ) x group by 1
    ) q
  ) end
  from public.prueba_config c
  cross join lateral (
    select count(*) filter (where not i.de_prueba)::integer as alumnos, count(*) filter (where i.de_prueba)::integer as ensayos
    from public.prueba_intentos i where i.momento = c.momento and i.encuesta_entregada is not null
  ) n
  order by c.momento;
end;
$$;

-- Quién entregó la prueba. Sin puntajes: las claves no están en la base.
create function public.equipo_entregas(p_ensayos boolean default false)
returns table (momento text, alumno integer)
language plpgsql security definer set search_path to ''
as $$
begin
  perform privado.equipo_entrar();
  return query
  select i.momento, c.numero from public.prueba_intentos i join privado.equipo_cuentas c on c.user_id = i.user_id
  where i.entregado is not null and (i.de_prueba or c.ensayo) = p_ensayos
  order by 1, 2;
end;
$$;

-- Una fila por ejercicio del banco. El cierre de la práctica es un ejercicio más, después del último caso.
-- Hasta dónde llegó lo dice el estado guardado: quien ve un ejercicio y se va no deja ningún evento en él.
-- Un resultado que no se conozca cuenta como terminado; solo «para_repasar» es haberlo dejado.
create function public.equipo_practica(p_ensayos boolean default false, p_desde integer default 0, p_limite integer default 50)
returns table (
  tema text, banco_id uuid, ejercicio integer, es_cierre boolean, pregunta text,
  empezaron bigint, terminaron bigint, para_repasar bigint, vieron_solucion bigint, ayudas jsonb, detenidos jsonb
)
language plpgsql security definer set search_path to ''
as $$
begin
  perform privado.equipo_entrar();
  return query
  with p as (
    select x.id, x.tema, x.banco_id, x.terminado, n.casos,
      case when x.estado ->> 'fase' in ('cierre', 'fin') then n.casos else coalesce((x.estado ->> 'caso')::integer, 0) end as llego,
      case when x.estado ->> 'listo' = 'true' then 'listo'
        else coalesce(x.estado ->> 'fase', '') || ':' || coalesce(x.estado ->> 'nivel', '0') end as paso
    from public.practicas x
    join public.practica_bancos b on b.id = x.banco_id
    join privado.equipo_cuentas c on c.user_id = x.user_id
    cross join lateral (select coalesce(jsonb_array_length(b.contenido -> 'casos'), 0) as casos) n
    where (c.ensayo or x.de_demo or x.de_docente) = p_ensayos
  ), hechos as (
    select v.practica_id, case when v.fase = 'cierre' then p.casos else v.caso end as ejercicio, max(v.nivel) as nivel,
      bool_or(v.resultado <> 'para_repasar') as termino, bool_or(v.resultado = 'para_repasar') as repasar
    from public.practica_eventos v join p on p.id = v.practica_id
    group by 1, 2
  ), uno as (
    select p.tema, p.banco_id, j.ejercicio, j.ejercicio = p.casos as es_cierre,
      coalesce(h.nivel, 0) as nivel, coalesce(h.termino, false) as termino, coalesce(h.repasar, false) as repasar,
      case when not p.terminado and j.ejercicio = p.llego then p.paso end as paso
    from p
    cross join lateral generate_series(0, p.llego) j(ejercicio)
    left join hechos h on h.practica_id = p.id and h.ejercicio = j.ejercicio
  ), ayuda as (
    select a.tema, a.banco_id, a.ejercicio, jsonb_object_agg(a.nivel, a.total) as ayudas
    from (select u.tema, u.banco_id, u.ejercicio, u.nivel, count(*) as total from uno u group by 1, 2, 3, 4) a group by 1, 2, 3
  ), detenido as (
    select d.tema, d.banco_id, d.ejercicio, jsonb_object_agg(d.paso, d.total) as detenidos
    from (select u.tema, u.banco_id, u.ejercicio, u.paso, count(*) as total from uno u where u.paso is not null group by 1, 2, 3, 4) d
    group by 1, 2, 3
  )
  select u.tema, u.banco_id, u.ejercicio, u.es_cierre,
    (select case when u.es_cierre then b.contenido -> 'cierre' ->> 'pregunta'
      else b.contenido -> 'casos' -> u.ejercicio -> 'principal' ->> 'pregunta' end
      from public.practica_bancos b where b.id = u.banco_id),
    count(*), count(*) filter (where u.termino), count(*) filter (where u.repasar and not u.termino),
    count(*) filter (where u.nivel >= 4), a.ayudas, coalesce(d.detenidos, '{}')
  from uno u
  join ayuda a using (tema, banco_id, ejercicio)
  left join detenido d using (tema, banco_id, ejercicio)
  group by u.tema, u.banco_id, u.ejercicio, u.es_cierre, a.ayudas, d.detenidos
  order by u.tema, u.banco_id, u.ejercicio
  limit p_limite offset p_desde;
end;
$$;

-- Una fila por pregunta de los quizzes entregados; si su texto cambió, cada versión va aparte. El acierto se mide sobre lo respondido; lo que está por corregir no cuenta.
create function public.equipo_quiz(p_ensayos boolean default false, p_desde integer default 0, p_limite integer default 50)
returns table (id text, tema text, formato text, enunciado text, texto text, intentos bigint, omitidos bigint, puntos numeric, maximo numeric)
language plpgsql security definer set search_path to ''
as $$
begin
  perform privado.equipo_entrar();
  return query
  with uno as (
    select r ->> 'id' as id, r ->> 'tema' as tema, r ->> 'formato' as formato,
      left(w.vista ->> 'enunciado', 300) as enunciado, left(w.vista ->> 'texto', 300) as texto,
      (r ->> 'puntos')::numeric as puntos, (r ->> 'maximo')::numeric as maximo,
      exists (
        select 1 from jsonb_each_text(
          case jsonb_typeof(q.estado -> 'respuestas' -> (r ->> 'id')) when 'object' then q.estado -> 'respuestas' -> (r ->> 'id') else '{}' end
        ) f where btrim(f.value) <> ''
      ) as respondida
    from public.quiz_intentos q
    join privado.equipo_cuentas c on c.user_id = q.user_id
    cross join lateral jsonb_array_elements(case jsonb_typeof(q.estado -> 'resultados') when 'array' then q.estado -> 'resultados' else '[]' end) r
    left join lateral (
      select v as vista from jsonb_array_elements(q.estado -> 'vistas') v where v ->> 'id' = r ->> 'id' limit 1
    ) w on true
    where q.terminado and (c.ensayo or q.de_prueba) = p_ensayos and not r ? 'pendiente'
  )
  select u.id, min(u.tema), min(u.formato), u.enunciado, u.texto,
    count(*) filter (where u.respondida), count(*) filter (where not u.respondida),
    coalesce(sum(u.puntos) filter (where u.respondida), 0), coalesce(sum(u.maximo) filter (where u.respondida), 0)
  from uno u
  group by u.id, u.enunciado, u.texto
  order by 6 desc, 1, 4, 5
  limit p_limite offset p_desde;
end;
$$;

-- Lo que lee el servidor para calcular la sala docente, texto incluido. Usa las mismas funciones de siempre en nombre de la
-- docente que el servidor ya identificó: el alcance por sección y los números no cambian. La docente no la puede llamar.
create function public.sala_docente(p_docente uuid, p_que text, p_seccion uuid default null, p_dias integer default 120)
returns setof jsonb
language plpgsql security definer set search_path to ''
as $$
begin
  perform set_config('request.jwt.claim.sub', coalesce(p_docente::text, ''), true);
  case p_que
    when 'turnos' then return query select to_jsonb(f) from public.turnos_docente(p_seccion, p_dias) f;
    when 'pruebas' then return query select to_jsonb(f) from public.pruebas_docente(p_seccion, p_dias) f;
    when 'practicas' then return query select to_jsonb(f) from public.practicas_docente(p_seccion, p_dias) f;
  end case;
end;
$$;

revoke all on function privado.es_equipo(), privado.equipo_entrar() from public, anon, authenticated, service_role;
revoke all on function public.es_equipo(), public.equipo_turnos(boolean, uuid, integer), public.equipo_marcadas(integer, integer),
  public.equipo_marcar(uuid, text, text, boolean), public.equipo_encuesta(), public.equipo_entregas(boolean),
  public.equipo_practica(boolean, integer, integer), public.equipo_quiz(boolean, integer, integer),
  public.sala_docente(uuid, text, uuid, integer)
  from public, anon, authenticated, service_role;
grant execute on function public.es_equipo(), public.equipo_turnos(boolean, uuid, integer), public.equipo_marcadas(integer, integer),
  public.equipo_marcar(uuid, text, text, boolean), public.equipo_encuesta(), public.equipo_entregas(boolean),
  public.equipo_practica(boolean, integer, integer), public.equipo_quiz(boolean, integer, integer)
  to authenticated;
grant execute on function public.sala_docente(uuid, text, uuid, integer) to service_role;

notify pgrst, 'reload schema';
commit;

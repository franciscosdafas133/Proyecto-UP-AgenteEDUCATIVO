begin;

create table public.secciones (
  id uuid primary key default gen_random_uuid(),
  curso_id uuid not null references public.cursos(id),
  nombre text not null check (btrim(nombre) <> ''),
  docente_id uuid not null references auth.users(id),
  unique (curso_id, nombre, docente_id)
);

create table public.matriculas (
  seccion_id uuid not null references public.secciones(id) on delete cascade,
  correo text not null check (correo <> '' and correo = lower(btrim(correo))),
  user_id uuid references auth.users(id) on delete set null,
  primary key (seccion_id, correo)
);

create index secciones_docente_idx on public.secciones(docente_id);
create index matriculas_correo_idx on public.matriculas(correo);
create index matriculas_usuario_idx on public.matriculas(user_id, seccion_id);

alter table public.secciones enable row level security;
alter table public.matriculas enable row level security;
revoke all on public.secciones, public.matriculas from public, anon, authenticated;
grant select on public.secciones, public.matriculas to authenticated;
grant select, insert, update on public.secciones, public.matriculas to service_role;

create policy secciones_del_docente on public.secciones for select to authenticated
  using (docente_id = (select auth.uid()) and (select privado.es_docente()));

create policy matriculas_visibles on public.matriculas for select to authenticated
  using (
    user_id = (select auth.uid())
    or exists (select 1 from public.secciones s where s.id = seccion_id)
  );

-- El disparador de perfiles existente usa la lista privada en las altas nuevas.
-- Los roles existentes y las asignaciones explícitas del servicio se conservan.
alter table privado.docentes_correo enable row level security;
revoke all on privado.docentes_correo from public, anon, authenticated;

create or replace function privado.fijar_rol()
returns trigger
language plpgsql security definer set search_path to ''
as $$
begin
  select case when exists (
    select 1 from auth.users u
    join privado.docentes_correo d on lower(btrim(d.email)) = lower(btrim(u.email))
    where u.id = new.user_id
  ) then 'docente' else 'alumno' end into new.rol;
  return new;
end;
$$;

-- Si la cuenta ya existe, se vincula al cargar la lista. El cliente no escribe aquí.
create function privado.resolver_matricula()
returns trigger
language plpgsql security definer set search_path to ''
as $$
begin
  new.correo := lower(btrim(new.correo));
  select u.id into new.user_id
  from auth.users u where lower(btrim(u.email)) = new.correo;
  return new;
end;
$$;

create trigger resolver_matricula before insert or update of correo on public.matriculas
  for each row execute function privado.resolver_matricula();

-- Si la lista llegó primero, el alta o el ingreso completan el vínculo.
-- Un cambio de correo desvincula las listas que tenían el correo anterior.
create function privado.vincular_matriculas_auth()
returns trigger
language plpgsql security definer set search_path to ''
as $$
declare
  correo_actual text := lower(btrim(new.email));
begin
  if tg_op = 'UPDATE' then
    if new.email is distinct from old.email then
      update public.matriculas m set user_id = null
      where m.user_id = new.id and m.correo is distinct from correo_actual;
    end if;
  end if;
  update public.matriculas m set user_id = new.id
  where m.correo = correo_actual and m.user_id is distinct from new.id;
  return new;
end;
$$;

create trigger vincular_matriculas_auth after insert or update of email, last_sign_in_at on auth.users
  for each row execute function privado.vincular_matriculas_auth();

-- Búsqueda exacta para aprovisionar la lista sin enumerar las cuentas de Auth.
create function public.usuarios_para_listas(p_correos text[])
returns table (correo text, user_id uuid)
language sql stable security definer set search_path to ''
as $$
  select lower(btrim(u.email)), u.id
  from auth.users u where lower(btrim(u.email)) = any(p_correos);
$$;

revoke all on function public.usuarios_para_listas(text[]) from public, anon, authenticated;
grant execute on function public.usuarios_para_listas(text[]) to service_role;

-- Una matrícula habilita solo datos del mismo curso. EXISTS evita duplicar alumnos
-- si forman parte de varias secciones del docente.
create function privado.docente_ve_alumno(p_usuario uuid, p_curso uuid, p_seccion uuid)
returns boolean
language sql stable set search_path to ''
as $$
  select exists (
    select 1 from public.matriculas m
    join public.secciones s on s.id = m.seccion_id
    join public.perfiles p on p.user_id = m.user_id and p.rol = 'alumno'
    join auth.users u on u.id = m.user_id and lower(btrim(u.email)) = m.correo
    where m.user_id = p_usuario and s.curso_id = p_curso
      and s.docente_id = (select auth.uid())
      and (p_seccion is null or s.id = p_seccion)
  );
$$;

revoke all on function privado.resolver_matricula() from public, anon, authenticated;
revoke all on function privado.vincular_matriculas_auth() from public, anon, authenticated;
revoke all on function privado.docente_ve_alumno(uuid, uuid, uuid) from public, anon, authenticated;

-- Las fotos anteriores conservan sus métricas, sin atribuirlas a una cuenta.
alter table public.foto_metricas
  add column user_id uuid references auth.users(id) on delete set null,
  add column curso_id uuid references public.cursos(id);

-- Las variantes por sección y las firmas anteriores comparten las mismas consultas.

create function public.turnos_docente(p_seccion uuid, p_dias integer default 120)
returns table (
  turno_id uuid,
  sesion_id uuid,
  alumno text,
  de_demo boolean,
  rol text,
  texto text,
  paginas jsonb,
  creado timestamptz,
  politica text,
  valoracion smallint,
  tipo_error text,
  detalle text,
  resuelto boolean,
  fuera_material boolean,
  vector jsonb,
  validado boolean
)
language plpgsql
stable security definer
set search_path to ''
as $$
begin
  if not privado.es_docente() then
    raise exception 'no docente';
  end if;
  return query
  select t.id,
         s.id,
         coalesce(u.email, 'alumno')::text,
         s.de_demo,
         t.rol::text,
         t.texto_anonimizado,
         t.paginas_recuperadas,
         t.creado,
         t.politica,
         t.valoracion,
         e.tipo_error,
         e.detalle,
         e.resuelto,
         e.fuera_material,
         e.vector,
         e.validado
  from public.turnos t
  join public.sesiones s on s.id = t.sesion_id
  left join auth.users u on u.id = s.user_id
  left join public.etiquetas e on e.turno_id = t.id
  where s.de_docente = false
    and privado.docente_ve_alumno(s.user_id, s.curso_id, p_seccion)
    and t.creado >= now() - make_interval(days => greatest(1, least(coalesce(p_dias, 120), 400)))
  order by s.id, t.creado;
end;
$$;

create or replace function public.turnos_docente(p_dias integer default 120)
returns table (
  turno_id uuid,
  sesion_id uuid,
  alumno text,
  de_demo boolean,
  rol text,
  texto text,
  paginas jsonb,
  creado timestamptz,
  politica text,
  valoracion smallint,
  tipo_error text,
  detalle text,
  resuelto boolean,
  fuera_material boolean,
  vector jsonb,
  validado boolean
)
language sql stable security invoker set search_path to ''
as $$
  select * from public.turnos_docente(null::uuid, p_dias);
$$;

create function public.pruebas_docente(p_seccion uuid)
returns table (
  sesion_id uuid,
  alumno text,
  de_demo boolean,
  estado jsonb,
  actualizado timestamptz
)
language plpgsql
stable security definer
set search_path to ''
as $$
begin
  if not privado.es_docente() then
    raise exception 'no docente';
  end if;
  return query
  select s.id,
         coalesce(u.email, 'alumno')::text,
         s.de_demo,
         p.estado,
         p.actualizado
  from public.pruebas p
  join public.sesiones s on s.id = p.sesion_id
  left join auth.users u on u.id = s.user_id
  where s.de_docente = false
    and privado.docente_ve_alumno(s.user_id, s.curso_id, p_seccion)
  order by p.actualizado desc;
end;
$$;

create or replace function public.pruebas_docente()
returns table (
  sesion_id uuid,
  alumno text,
  de_demo boolean,
  estado jsonb,
  actualizado timestamptz
)
language sql stable security invoker set search_path to ''
as $$
  select * from public.pruebas_docente(null::uuid);
$$;

create function public.practicas_docente(p_seccion uuid, p_dias integer default 120)
returns table (
  practica_id uuid,
  alumno text,
  de_demo boolean,
  tema text,
  terminado boolean,
  creado timestamptz,
  fase text,
  caso integer,
  accion text,
  rama text,
  nivel integer,
  resultado text,
  revelo boolean,
  clasificador text,
  texto text,
  ms integer
)
language plpgsql
stable security definer
set search_path to ''
as $$
begin
  if not privado.es_docente() then
    raise exception 'no docente';
  end if;
  return query
  select p.id,
         coalesce(u.email, 'alumno')::text,
         p.de_demo,
         p.tema,
         p.terminado,
         e.creado,
         e.fase,
         e.caso,
         e.accion,
         e.rama,
         e.nivel,
         e.resultado,
         e.revelo,
         e.clasificador,
         e.texto_anonimizado,
         e.ms
  from public.practica_eventos e
  join public.practicas p on p.id = e.practica_id
  left join auth.users u on u.id = p.user_id
  where p.de_docente = false
    and privado.docente_ve_alumno(p.user_id, p.curso_id, p_seccion)
    and e.creado >= now() - make_interval(days => greatest(1, least(coalesce(p_dias, 120), 400)))
  order by p.id, e.creado;
end;
$$;

create or replace function public.practicas_docente(p_dias integer default 120)
returns table (
  practica_id uuid,
  alumno text,
  de_demo boolean,
  tema text,
  terminado boolean,
  creado timestamptz,
  fase text,
  caso integer,
  accion text,
  rama text,
  nivel integer,
  resultado text,
  revelo boolean,
  clasificador text,
  texto text,
  ms integer
)
language sql stable security invoker set search_path to ''
as $$
  select * from public.practicas_docente(null::uuid, p_dias);
$$;

create function public.quiz_practico_docente(p_seccion uuid, p_dias integer default 7)
returns table (tema text, formato text, tipo_error text, respuestas bigint,
  con_error bigint, puntos numeric, maximo numeric)
language plpgsql stable security definer set search_path to ''
as $$
begin
  if not privado.es_docente() then
    raise exception 'Solo docentes' using errcode = '42501';
  end if;
  return query
    select r->>'tema', r->>'formato', r->>'tipoError', count(*),
      count(*) filter (where (r->>'puntos')::numeric < (r->>'maximo')::numeric),
      sum((r->>'puntos')::numeric), sum((r->>'maximo')::numeric)
    from public.quiz_intentos q
    cross join lateral jsonb_array_elements(q.estado->'resultados') r
    where q.terminado and not q.de_prueba
      and privado.docente_ve_alumno(q.user_id, q.curso_id, p_seccion)
      and q.actualizado >= now() - make_interval(days => greatest(1, least(p_dias, 365)))
    group by 1, 2, 3;
end;
$$;

create or replace function public.quiz_practico_docente(p_dias integer default 7)
returns table (tema text, formato text, tipo_error text, respuestas bigint,
  con_error bigint, puntos numeric, maximo numeric)
language sql stable security invoker set search_path to ''
as $$
  select * from public.quiz_practico_docente(null::uuid, p_dias);
$$;

create function public.fotos_docente(p_seccion uuid)
returns table (estado text, total bigint)
language plpgsql stable security definer set search_path to ''
as $$
begin
  if not privado.es_docente() then
    raise exception 'Solo docentes' using errcode = '42501';
  end if;
  return query select f.estado, count(*) from public.foto_metricas f
    where f.creado >= now() - interval '7 days' and not f.de_prueba
      and privado.docente_ve_alumno(f.user_id, f.curso_id, p_seccion)
    group by 1;
end;
$$;

create or replace function public.fotos_docente()
returns table (estado text, total bigint)
language sql stable security invoker set search_path to ''
as $$
  select * from public.fotos_docente(null::uuid);
$$;

create function public.foto_errores_docente(p_seccion uuid, p_dias integer default 7)
returns table (tema text, tipo text, total bigint)
language plpgsql stable security definer set search_path to ''
as $$
begin
  if not privado.es_docente() then
    raise exception 'Solo docentes' using errcode = '42501';
  end if;
  return query select e->>'tema', e->>'tipo', count(*) from public.foto_metricas f
    cross join lateral jsonb_array_elements(f.errores) e
    where f.creado >= now() - make_interval(days => greatest(1, least(p_dias, 365)))
      and not f.de_prueba
      and privado.docente_ve_alumno(f.user_id, f.curso_id, p_seccion)
    group by 1, 2;
end;
$$;

create or replace function public.foto_errores_docente(p_dias integer default 7)
returns table (tema text, tipo text, total bigint)
language sql stable security invoker set search_path to ''
as $$
  select * from public.foto_errores_docente(null::uuid, p_dias);
$$;

create function public.conversaciones_docente(p_seccion uuid)
returns table (
  sesion_id uuid,
  alumno text,
  inicio timestamptz,
  turnos integer,
  preview text
)
language plpgsql
stable security definer
set search_path to ''
as $$
begin
  if not privado.es_docente() then
    raise exception 'no docente';
  end if;
  return query
  select s.id,
         coalesce(u.email, 'alumno')::text,
         s.inicio,
         count(t.id)::integer,
         (
           select left(t2.texto_anonimizado, 160)
           from public.turnos t2
           where t2.sesion_id = s.id
             and t2.rol = 'user'
             and t2.texto_anonimizado is not null
           order by t2.creado
           limit 1
         )
  from public.sesiones s
  left join auth.users u on u.id = s.user_id
  left join public.turnos t on t.sesion_id = s.id
  where s.de_docente = false
    and privado.docente_ve_alumno(s.user_id, s.curso_id, p_seccion)
  group by s.id, u.email, s.inicio
  having count(t.id) > 0
  order by s.inicio desc;
end;
$$;

create or replace function public.conversaciones_docente()
returns table (
  sesion_id uuid,
  alumno text,
  inicio timestamptz,
  turnos integer,
  preview text
)
language sql stable security invoker set search_path to ''
as $$
  select * from public.conversaciones_docente(null::uuid);
$$;

create function public.hilo_docente(p_seccion uuid, p_sesion uuid)
returns table (
  rol text,
  texto text,
  creado timestamptz
)
language plpgsql
stable security definer
set search_path to ''
as $$
begin
  if not privado.es_docente() then
    raise exception 'no docente';
  end if;
  if not exists (
    select 1 from public.sesiones s
    where s.id = p_sesion and s.de_docente = false
      and privado.docente_ve_alumno(s.user_id, s.curso_id, p_seccion)
  ) then
    return;
  end if;
  return query
  select t.rol::text, t.texto_anonimizado, t.creado
  from public.turnos t
  where t.sesion_id = p_sesion
  order by t.creado;
end;
$$;

create or replace function public.hilo_docente(p_sesion uuid)
returns table (
  rol text,
  texto text,
  creado timestamptz
)
language sql stable security invoker set search_path to ''
as $$
  select * from public.hilo_docente(null::uuid, p_sesion);
$$;

create function public.metricas_docente(p_seccion uuid, semanas integer default 12)
returns table (semana text, tema text, turnos integer, alumnos integer)
language plpgsql
security definer
set search_path to ''
as $$
begin
  if not privado.es_docente() then
    raise exception 'no docente';
  end if;
  return query
  with base as (
    select date_trunc('week', t.creado at time zone 'America/Lima') as sem,
           coalesce(tm.unidad || ' · ' || tm.tema, 'Sin etiquetar') as nombre,
           s.user_id as alumno
    from public.turnos t
    join public.sesiones s on s.id = t.sesion_id
    left join public.etiquetas e on e.turno_id = t.id
    left join public.temas tm on tm.id = e.tema_id
    where t.rol = 'user'
      and s.de_docente = false
      and s.de_demo = false
      and privado.docente_ve_alumno(s.user_id, s.curso_id, p_seccion)
      and t.creado >= now() - make_interval(weeks => semanas)
  ), grupos as (
    select sem, nombre, count(*)::integer as n_turnos, count(distinct alumno)::integer as n_alumnos
    from base group by sem, nombre
  )
  select to_char(sem, 'IYYY-"S"IW'), nombre, n_turnos, n_alumnos
  from grupos
  where n_alumnos >= 5
  order by sem desc, nombre;
end;
$$;

create or replace function public.metricas_docente(semanas integer default 12)
returns table (semana text, tema text, turnos integer, alumnos integer)
language sql stable security invoker set search_path to ''
as $$
  select * from public.metricas_docente(null::uuid, semanas);
$$;

-- La revisi?n de etiquetas usa el mismo alcance que la lectura.
create or replace function public.validar_etiqueta(p_turno uuid, p_ok boolean)
returns void
language plpgsql
security definer
set search_path to ''
as $$
begin
  if not privado.es_docente() then
    raise exception 'no docente';
  end if;
  update public.etiquetas
    set validado = p_ok, validado_en = case when p_ok is null then null else now() end
  where turno_id = p_turno
    and exists (
      select 1
      from public.turnos t
      join public.sesiones s on s.id = t.sesion_id
      where t.id = p_turno and not s.de_docente
        and privado.docente_ve_alumno(s.user_id, s.curso_id, null)
    );
  if not found then
    raise exception 'sin etiqueta';
  end if;
end;
$$;

revoke all on function public.turnos_docente(uuid, integer) from public, anon;
grant execute on function public.turnos_docente(uuid, integer) to authenticated;
revoke all on function public.turnos_docente(integer) from public, anon;
grant execute on function public.turnos_docente(integer) to authenticated;
revoke all on function public.pruebas_docente(uuid) from public, anon;
grant execute on function public.pruebas_docente(uuid) to authenticated;
revoke all on function public.pruebas_docente() from public, anon;
grant execute on function public.pruebas_docente() to authenticated;
revoke all on function public.practicas_docente(uuid, integer) from public, anon;
grant execute on function public.practicas_docente(uuid, integer) to authenticated;
revoke all on function public.practicas_docente(integer) from public, anon;
grant execute on function public.practicas_docente(integer) to authenticated;
revoke all on function public.quiz_practico_docente(uuid, integer) from public, anon;
grant execute on function public.quiz_practico_docente(uuid, integer) to authenticated;
revoke all on function public.quiz_practico_docente(integer) from public, anon;
grant execute on function public.quiz_practico_docente(integer) to authenticated;
revoke all on function public.fotos_docente(uuid) from public, anon;
grant execute on function public.fotos_docente(uuid) to authenticated;
revoke all on function public.fotos_docente() from public, anon;
grant execute on function public.fotos_docente() to authenticated;
revoke all on function public.foto_errores_docente(uuid, integer) from public, anon;
grant execute on function public.foto_errores_docente(uuid, integer) to authenticated;
revoke all on function public.foto_errores_docente(integer) from public, anon;
grant execute on function public.foto_errores_docente(integer) to authenticated;
revoke all on function public.conversaciones_docente(uuid) from public, anon;
grant execute on function public.conversaciones_docente(uuid) to authenticated;
revoke all on function public.conversaciones_docente() from public, anon;
grant execute on function public.conversaciones_docente() to authenticated;
revoke all on function public.hilo_docente(uuid, uuid) from public, anon;
grant execute on function public.hilo_docente(uuid, uuid) to authenticated;
revoke all on function public.hilo_docente(uuid) from public, anon;
grant execute on function public.hilo_docente(uuid) to authenticated;
revoke all on function public.metricas_docente(uuid, integer) from public, anon;
grant execute on function public.metricas_docente(uuid, integer) to authenticated;
revoke all on function public.metricas_docente(integer) from public, anon;
grant execute on function public.metricas_docente(integer) to authenticated;

notify pgrst, 'reload schema';
commit;

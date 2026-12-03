-- Analítica, fase 2:
-- 1. Política del tutor por respuesta y valoración 👍/👎 del alumno.
-- 2. Etiquetas de IA con detalle, vector para agrupar preguntas y validación del docente.
-- 3. Lectura del panel docente con esos datos, y «Tu repaso» para el alumno.

alter table public.turnos
  add column if not exists politica text,
  add column if not exists valoracion smallint;

do $$
begin
  if not exists (select 1 from pg_constraint where conname = 'turnos_valoracion_check') then
    alter table public.turnos add constraint turnos_valoracion_check check (valoracion in (-1, 1));
  end if;
end;
$$;

alter table public.etiquetas
  add column if not exists detalle text,
  add column if not exists vector jsonb,
  add column if not exists modelo text,
  add column if not exists creado timestamptz not null default now(),
  add column if not exists validado boolean,
  add column if not exists validado_en timestamptz;

-- El alumno valora la respuesta a una pregunta suya. p_turno es el turno del alumno
-- (el id que devuelve /api/chat en x-turno-id). p_valor null quita la valoración.
create or replace function public.valorar_respuesta(p_turno uuid, p_valor smallint)
returns void
language plpgsql
security definer
set search_path to ''
as $$
begin
  if (select auth.uid()) is null then
    raise exception 'sin sesion';
  end if;
  if p_valor is not null and p_valor not in (-1, 1) then
    raise exception 'valor invalido';
  end if;
  update public.turnos t
    set valoracion = p_valor
  from public.sesiones s
  where t.id = p_turno
    and t.rol = 'user'
    and s.id = t.sesion_id
    and s.user_id = (select auth.uid());
  if not found then
    raise exception 'turno ajeno';
  end if;
end;
$$;

-- El docente confirma (true) o descarta (false) una etiqueta de la IA.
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
  where turno_id = p_turno;
  if not found then
    raise exception 'sin etiqueta';
  end if;
end;
$$;

-- El panel necesita columnas nuevas: cambiar el tipo de retorno exige borrar la función.
drop function if exists public.turnos_docente(integer);

create function public.turnos_docente(p_dias integer default 120)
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
    and t.creado >= now() - make_interval(days => greatest(1, least(coalesce(p_dias, 120), 400)))
  order by s.id, t.creado;
end;
$$;

-- «Tu repaso»: las prácticas del propio alumno, en todas sus sesiones.
create or replace function public.mis_pruebas()
returns table (sesion_id uuid, estado jsonb, actualizado timestamptz)
language sql
stable security definer
set search_path to ''
as $$
  select p.sesion_id, p.estado, p.actualizado
  from public.pruebas p
  join public.sesiones s on s.id = p.sesion_id
  where s.user_id = (select auth.uid())
  order by p.actualizado desc;
$$;

-- «Tu repaso»: errores detectados por la IA en sus conversaciones,
-- solo los que el docente confirmó.
create or replace function public.mis_errores()
returns table (turno_id uuid, texto text, tipo_error text, detalle text, creado timestamptz)
language sql
stable security definer
set search_path to ''
as $$
  select t.id, t.texto_anonimizado, e.tipo_error, e.detalle, t.creado
  from public.etiquetas e
  join public.turnos t on t.id = e.turno_id
  join public.sesiones s on s.id = t.sesion_id
  where s.user_id = (select auth.uid())
    and e.validado = true
    and e.tipo_error is not null
  order by t.creado desc;
$$;

revoke all on function public.valorar_respuesta(uuid, smallint) from public, anon;
revoke all on function public.validar_etiqueta(uuid, boolean) from public, anon;
revoke all on function public.turnos_docente(integer) from public, anon;
revoke all on function public.mis_pruebas() from public, anon;
revoke all on function public.mis_errores() from public, anon;
grant execute on function public.valorar_respuesta(uuid, smallint) to authenticated;
grant execute on function public.validar_etiqueta(uuid, boolean) to authenticated;
grant execute on function public.turnos_docente(integer) to authenticated;
grant execute on function public.mis_pruebas() to authenticated;
grant execute on function public.mis_errores() to authenticated;

-- Demo: el docente lee las conversaciones. No devuelve filas a un alumno.
-- DEC-16. La confirmación de correo sigue diferida a propósito.

create or replace function public.conversaciones_docente()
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
  group by s.id, u.email, s.inicio
  having count(t.id) > 0
  order by s.inicio desc;
end;
$$;

create or replace function public.hilo_docente(p_sesion uuid)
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

revoke all on function public.conversaciones_docente() from public, anon;
revoke all on function public.hilo_docente(uuid) from public, anon;
grant execute on function public.conversaciones_docente() to authenticated;
grant execute on function public.hilo_docente(uuid) to authenticated;

-- Vuelve a la versión de 20261203100000_panel_docente.sql. Conserva las columnas nuevas
-- (borrarlas perdería datos); solo quita las funciones y restaura turnos_docente.

drop function if exists public.valorar_respuesta(uuid, smallint);
drop function if exists public.validar_etiqueta(uuid, boolean);
drop function if exists public.mis_pruebas();
drop function if exists public.mis_errores();
drop function if exists public.turnos_docente(integer);

create function public.turnos_docente(p_dias integer default 120)
returns table (
  sesion_id uuid,
  alumno text,
  de_demo boolean,
  rol text,
  texto text,
  paginas jsonb,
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
  return query
  select s.id,
         coalesce(u.email, 'alumno')::text,
         s.de_demo,
         t.rol::text,
         t.texto_anonimizado,
         t.paginas_recuperadas,
         t.creado
  from public.turnos t
  join public.sesiones s on s.id = t.sesion_id
  left join auth.users u on u.id = s.user_id
  where s.de_docente = false
    and t.creado >= now() - make_interval(days => greatest(1, least(coalesce(p_dias, 120), 400)))
  order by s.id, t.creado;
end;
$$;

revoke all on function public.turnos_docente(integer) from public, anon;
grant execute on function public.turnos_docente(integer) to authenticated;

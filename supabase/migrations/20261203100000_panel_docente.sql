-- Panel del docente: datos crudos para calcular temas, preguntas frecuentes,
-- errores en las prácticas y vacíos del material. Solo lectura y solo docentes.
-- Las sesiones de docentes no cuentan; las de demo se marcan para filtrarlas en la vista.

create or replace function public.turnos_docente(p_dias integer default 120)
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

create or replace function public.pruebas_docente()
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
  order by p.actualizado desc;
end;
$$;

revoke all on function public.turnos_docente(integer) from public, anon;
revoke all on function public.pruebas_docente() from public, anon;
grant execute on function public.turnos_docente(integer) to authenticated;
grant execute on function public.pruebas_docente() to authenticated;

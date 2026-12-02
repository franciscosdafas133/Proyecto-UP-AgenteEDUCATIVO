-- Revierte DEC-13 y vuelve a dejar la función de borrado de semestre.
create or replace function public.borrar_textos_semestre()
returns integer
language plpgsql
security definer
set search_path to ''
as $$
declare
  n integer;
  fin date;
begin
  select c.fin_semestre into fin from public.cursos c limit 1;
  if fin is null or current_date <= fin then
    return 0;
  end if;
  with hechos as (
    update public.turnos
      set texto_anonimizado = null
      where texto_anonimizado is not null
      returning 1
  )
  select count(*)::integer into n from hechos;
  if n > 0 then
    insert into public.borrados (filas, motivo) values (n, 'semestre');
  end if;
  return n;
end;
$$;

revoke all on function public.borrar_textos_semestre() from public, anon, authenticated;
do $$
begin
  if exists (select 1 from pg_roles where rolname = 'service_role') then
    grant execute on function public.borrar_textos_semestre() to service_role;
  end if;
end
$$;

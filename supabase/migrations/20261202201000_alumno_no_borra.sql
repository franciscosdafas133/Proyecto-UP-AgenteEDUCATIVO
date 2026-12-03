-- DEC-14: el alumno no puede borrar sus datos.
create or replace function public.borrar_mis_datos()
returns integer
language plpgsql
security definer
set search_path to ''
as $$
begin
  raise exception 'el alumno no puede borrar sus datos';
end;
$$;

revoke all on function public.borrar_mis_datos() from public, anon, authenticated;

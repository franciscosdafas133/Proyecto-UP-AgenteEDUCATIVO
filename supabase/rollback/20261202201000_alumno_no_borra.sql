-- Restaura el borrado de la propia cuenta, anterior a DEC-14.
create or replace function public.borrar_mis_datos()
returns integer
language plpgsql
security definer
set search_path to ''
as $$
declare
  n integer := 0;
  uid uuid := (select auth.uid());
begin
  if uid is null then
    raise exception 'sin sesion';
  end if;
  delete from public.etiquetas e
  using public.turnos t, public.sesiones s
  where e.turno_id = t.id and t.sesion_id = s.id and s.user_id = uid;
  delete from public.turnos t
  using public.sesiones s
  where t.sesion_id = s.id and s.user_id = uid;
  get diagnostics n = row_count;
  delete from public.pruebas p
  using public.sesiones s
  where p.sesion_id = s.id and s.user_id = uid;
  delete from public.sesiones where user_id = uid;
  update public.perfiles
    set consentimiento_en = null, consentimiento_version = null
    where user_id = uid;
  insert into public.borrados (filas, motivo) values (n, 'alumno');
  return n;
end;
$$;

revoke all on function public.borrar_mis_datos() from public;
grant execute on function public.borrar_mis_datos() to authenticated;

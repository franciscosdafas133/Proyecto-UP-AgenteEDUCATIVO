-- Deshace 20261227100000_sugerencias.sql. Se niega si hay sugerencias guardadas.
begin;
set local lock_timeout = '5s';

do $$
begin
  if exists (select 1 from public.sugerencias) then
    raise exception 'Hay sugerencias guardadas. Expórtalas y bórralas antes de deshacer.';
  end if;
end;
$$;

create or replace function privado.simulado_vaciar(p_usuario uuid)
returns void
language plpgsql set search_path to ''
as $$
begin
  delete from public.etiquetas e using public.turnos t join public.sesiones s on s.id = t.sesion_id
    where e.turno_id = t.id and s.user_id = p_usuario;
  delete from public.turnos t using public.sesiones s where t.sesion_id = s.id and s.user_id = p_usuario;
  delete from public.pruebas p using public.sesiones s where p.sesion_id = s.id and s.user_id = p_usuario;
  delete from public.sesiones where user_id = p_usuario;
  delete from public.practica_eventos e using public.practicas p where e.practica_id = p.id and p.user_id = p_usuario;
  delete from public.practicas where user_id = p_usuario;
  delete from public.quiz_intentos where user_id = p_usuario;
  delete from public.foto_metricas where user_id = p_usuario;
  delete from public.prueba_intentos where user_id = p_usuario;
  delete from public.prueba_codigos_fallidos where user_id = p_usuario;
  delete from public.uso_chat where user_id = p_usuario;
  delete from public.uso_ruta where user_id = p_usuario;
end;
$$;
revoke all on function privado.simulado_vaciar(uuid) from public, anon, authenticated, service_role;

drop table if exists public.sugerencias;
delete from public.uso_ruta where ruta = 'sugerencia';
delete from public.cupos_ruta where ruta = 'sugerencia';

notify pgrst, 'reload schema';
commit;

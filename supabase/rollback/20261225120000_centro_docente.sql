-- Deshace 20261225120000_centro_docente.sql: sala_docente vuelve a ser la de 20261224200000. Antes hay que volver a publicar la
-- página anterior, y va antes que los rollback de 20261224210000 y 20261224200000. Los nombres ya asignados se quedan.
begin;
set local lock_timeout = '5s';

drop function public.sala_docente_alias(uuid, text[], uuid);
create or replace function public.sala_docente(p_docente uuid, p_que text, p_seccion uuid default null, p_dias integer default 120)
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

-- Si se deshace fuera de orden, la función se crea de nuevo y nacería abierta a todos.
revoke all on function public.sala_docente(uuid, text, uuid, integer) from public, anon, authenticated, service_role;
grant execute on function public.sala_docente(uuid, text, uuid, integer) to service_role;

notify pgrst, 'reload schema';
commit;

-- La sala docente dentro del centro de control (/desarrollador/docente): el servidor lee, a nombre de la docente de la sección
-- elegida, las lecturas que hasta ahora exigían su sesión. No cambia ninguna función de la sala ni quién las puede llamar.
-- Se aplica ANTES de publicar la página.
begin;
set local lock_timeout = '5s';

-- Igual que en 20261224200000 más cinco casos. Incluyen las cuentas de demostración, como /docente. «intentos» es de todo EDÜKA.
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
    when 'quiz' then return query select to_jsonb(f) from public.quiz_practico_docente(p_seccion, p_dias, true) f;
    when 'fotos' then return query select to_jsonb(f) from public.fotos_docente(p_seccion, p_dias, true) f;
    when 'foto_errores' then return query select to_jsonb(f) from public.foto_errores_docente(p_seccion, p_dias, true) f;
    when 'activos_quiz' then return query select to_jsonb(f) from (select * from public.activos_quiz_docente(p_seccion, p_dias, true)) f; -- una sola columna: sin el «select *» saldría el valor suelto
    when 'intentos' then return query select to_jsonb(f) from public.intentos_seguridad_docente(p_dias) f;
  end case;
end;
$$;

-- Los nombres que esa docente ve. Como en su sala, al alumno que aún no tiene uno se le asigna aquí.
create function public.sala_docente_alias(p_docente uuid, p_correos text[], p_seccion uuid default null)
returns table (correo text, nombre text, apellido text, codigo text)
language plpgsql security definer set search_path to ''
as $$
begin
  perform set_config('request.jwt.claim.sub', coalesce(p_docente::text, ''), true);
  return query select a.* from public.alias_de_alumnos(p_correos, p_seccion) a;
end;
$$;

revoke all on function public.sala_docente(uuid, text, uuid, integer), public.sala_docente_alias(uuid, text[], uuid)
  from public, anon, authenticated, service_role;
grant execute on function public.sala_docente(uuid, text, uuid, integer), public.sala_docente_alias(uuid, text[], uuid)
  to service_role;

notify pgrst, 'reload schema';
commit;

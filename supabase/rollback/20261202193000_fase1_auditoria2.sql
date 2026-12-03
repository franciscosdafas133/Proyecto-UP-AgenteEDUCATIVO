-- Vuelve a las funciones de 20261202180000 y quita el cupo y el borrado nuevos.
-- No quita solo_correo_up: esta migración solo lo crea si faltaba.

drop function if exists public.reservar_uso();
drop function if exists public.borrar_textos_semestre();

create or replace function privado.leer_prueba(p_sesion uuid)
returns jsonb
language plpgsql
stable security definer
set search_path to ''
as $$
declare
  dueno uuid;
  fila public.pruebas%rowtype;
begin
  select s.user_id into dueno from public.sesiones s where s.id = p_sesion;
  if dueno is null or dueno <> (select auth.uid()) then
    return null;
  end if;
  select * into fila from public.pruebas where sesion_id = p_sesion;
  if fila.sesion_id is null then
    return null;
  end if;
  return jsonb_build_object('estado', fila.estado, 'version', fila.version);
end;
$$;

create or replace function privado.guardar_prueba(p_sesion uuid, p_estado jsonb, p_version integer)
returns void
language plpgsql
security definer
set search_path to ''
as $$
declare
  dueno uuid;
  actual integer;
begin
  select s.user_id into dueno from public.sesiones s where s.id = p_sesion;
  if dueno is null or dueno <> (select auth.uid()) then
    raise exception 'sesion ajena';
  end if;
  select version into actual from public.pruebas where sesion_id = p_sesion;
  if actual is not null and p_version is not null and p_version <> actual then
    raise exception 'version en conflicto';
  end if;
  insert into public.pruebas (sesion_id, estado, actualizado, version)
  values (p_sesion, p_estado, now(), 1)
  on conflict (sesion_id) do update
    set estado = excluded.estado,
        actualizado = now(),
        version = public.pruebas.version + 1
    where public.pruebas.version = coalesce(p_version, public.pruebas.version);
  if not found and actual is not null then
    raise exception 'version en conflicto';
  end if;
end;
$$;

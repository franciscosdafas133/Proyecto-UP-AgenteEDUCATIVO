-- Una actualización del quiz exige la versión leída. Sin versión no se pisa la fila.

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
  if (select auth.uid()) is null then
    raise exception 'sin sesion';
  end if;
  select s.user_id into dueno from public.sesiones s where s.id = p_sesion;
  if dueno is null or dueno is distinct from (select auth.uid()) then
    raise exception 'sesion ajena';
  end if;
  select version into actual from public.pruebas where sesion_id = p_sesion;
  if actual is null then
    begin
      insert into public.pruebas (sesion_id, estado, actualizado, version)
      values (p_sesion, p_estado, now(), 1);
    exception
      when unique_violation then
        raise exception 'version en conflicto';
    end;
    return;
  end if;
  if p_version is null or p_version is distinct from actual then
    raise exception 'version en conflicto';
  end if;
  update public.pruebas
    set estado = p_estado, actualizado = now(), version = public.pruebas.version + 1
    where sesion_id = p_sesion and version = p_version;
  if not found then
    raise exception 'version en conflicto';
  end if;
end;
$$;

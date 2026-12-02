drop function if exists public.guardar_prueba(uuid, jsonb, integer);
drop function if exists privado.guardar_prueba(uuid, jsonb, integer);
drop table if exists public.uso_chat;
grant update on table public.perfiles to authenticated;
grant insert, update, delete on table public.turnos to authenticated;

-- Restaura la firma de dos argumentos que esta migración eliminó.
create or replace function privado.guardar_prueba(p_sesion uuid, p_estado jsonb)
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
  if actual is not null and (p_estado ? 'version') and (p_estado ->> 'version')::integer <> actual then
    raise exception 'version en conflicto';
  end if;
  insert into public.pruebas (sesion_id, estado, actualizado, version)
  values (p_sesion, p_estado, now(), 1)
  on conflict (sesion_id) do update
    set estado = excluded.estado,
        actualizado = now(),
        version = public.pruebas.version + 1;
end;
$$;

create or replace function public.guardar_prueba(p_sesion uuid, p_estado jsonb)
returns void
language sql
security definer
set search_path to ''
as $$
  select privado.guardar_prueba(p_sesion, p_estado);
$$;


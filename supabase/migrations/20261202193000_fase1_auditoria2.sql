-- Cierra la identidad nula, reserva el cupo en la misma transacción,
-- borra el texto del semestre junto con su registro y deja en git el disparador de dominio.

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
  if (select auth.uid()) is null then
    return null;
  end if;
  select s.user_id into dueno from public.sesiones s where s.id = p_sesion;
  if dueno is null or dueno is distinct from (select auth.uid()) then
    return null;
  end if;
  select * into fila from public.pruebas where sesion_id = p_sesion;
  if fila.sesion_id is null then
    return null;
  end if;
  return jsonb_build_object('estado', fila.estado, 'version', fila.version);
end;
$$;

create or replace function public.leer_prueba(p_sesion uuid)
returns jsonb
language sql
security definer
set search_path to ''
as $$
  select privado.leer_prueba(p_sesion);
$$;

revoke all on function public.leer_prueba(uuid) from public, anon;
grant execute on function public.leer_prueba(uuid) to authenticated;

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
  if p_version is null then
    update public.pruebas
      set estado = p_estado, actualizado = now(), version = public.pruebas.version + 1
      where sesion_id = p_sesion and version = actual;
  elsif p_version is distinct from actual then
    raise exception 'version en conflicto';
  else
    update public.pruebas
      set estado = p_estado, actualizado = now(), version = public.pruebas.version + 1
      where sesion_id = p_sesion and version = p_version;
  end if;
  if not found then
    raise exception 'version en conflicto';
  end if;
end;
$$;

create or replace function public.guardar_prueba(p_sesion uuid, p_estado jsonb, p_version integer default null)
returns void
language sql
security definer
set search_path to ''
as $$
  select privado.guardar_prueba(p_sesion, p_estado, p_version);
$$;

revoke all on function public.guardar_prueba(uuid, jsonb, integer) from public, anon;
grant execute on function public.guardar_prueba(uuid, jsonb, integer) to authenticated;

create or replace function public.reservar_uso()
returns boolean
language plpgsql
security definer
set search_path to ''
as $$
declare
  n integer;
  quien uuid := (select auth.uid());
begin
  if quien is null then
    raise exception 'sin sesion';
  end if;
  perform pg_advisory_xact_lock(1, hashtext(quien::text));
  select count(*)::integer into n
  from public.uso_chat
  where user_id = quien
    and creado >= now() - interval '1 hour';
  if n >= 60 then
    return false;
  end if;
  insert into public.uso_chat (user_id) values (quien);
  return true;
end;
$$;

revoke all on function public.reservar_uso() from public, anon;
grant execute on function public.reservar_uso() to authenticated;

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

do $$
begin
  if not exists (
    select 1
    from pg_trigger t
    join pg_proc p on p.oid = t.tgfoid
    where t.tgrelid = 'auth.users'::regclass
      and p.proname = 'solo_correo_up'
      and not t.tgisinternal
  ) then
    create trigger solo_correo_up
      before insert on auth.users
      for each row execute function privado.solo_correo_up();
  end if;
end
$$;

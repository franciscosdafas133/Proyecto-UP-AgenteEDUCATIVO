-- Completa el arranque local. Conserva el alta instalada en producción.
do $migracion$
begin
  if to_regprocedure('privado.alta_perfil()') is null then
    create function privado.alta_perfil()
    returns trigger
    language plpgsql
    security definer
    set search_path to ''
    as $alta$
    begin
      -- El trigger de perfiles asigna el rol.
      insert into public.perfiles (user_id, es_demo)
      values (new.id, coalesce(lower(new.email) = 'demo@alum.up.edu.pe', false))
      on conflict (user_id) do nothing;
      return new;
    end;
    $alta$;
  end if;

  if not exists (
    select 1 from pg_trigger
    where tgrelid = 'auth.users'::regclass
      and tgfoid = 'privado.alta_perfil()'::regprocedure
      and not tgisinternal
  ) then
    create trigger pluma_alta_perfil
      after insert on auth.users
      for each row execute function privado.alta_perfil();
  end if;
end;
$migracion$;

revoke execute on function privado.alta_perfil() from public, anon, authenticated;

revoke select on public.cursos, public.perfiles from public, anon;
grant select on public.cursos, public.perfiles, public.sesiones to authenticated;
grant update (consentimiento_en, consentimiento_version) on public.perfiles to authenticated;
grant insert (id, user_id, curso_id, de_docente, de_demo) on public.sesiones to authenticated;

drop policy if exists pluma_cursos_lectura on public.cursos;
create policy pluma_cursos_lectura on public.cursos
  for select to authenticated using (true);

drop policy if exists pluma_perfil_lectura on public.perfiles;
create policy pluma_perfil_lectura on public.perfiles
  for select to authenticated using (user_id = (select auth.uid()));

drop policy if exists pluma_perfil_consentimiento on public.perfiles;
create policy pluma_perfil_consentimiento on public.perfiles
  for update to authenticated
  using (user_id = (select auth.uid()))
  with check (user_id = (select auth.uid()));

drop policy if exists pluma_sesion_propia on public.sesiones;
create policy pluma_sesion_propia on public.sesiones
  for insert to authenticated
  with check (user_id = (select auth.uid()) and de_docente = (select privado.es_docente()));

insert into public.cursos (id, nombre, version_material, fin_semestre)
select 'ea787218-1279-4bff-be0b-8c01bb212064', 'Nivelación en Lenguaje', '2026-1', date '2027-03-15'
where not exists (select 1 from public.cursos)
on conflict (id) do nothing;

-- El chat autentica al usuario y anonimiza el estado antes de usar esta RPC.
create or replace function public.guardar_prueba_servidor(
  p_sesion uuid, p_usuario uuid, p_estado jsonb, p_version integer default null
)
returns void
language plpgsql
security definer
set search_path to ''
as $$
begin
  perform 1 from public.sesiones s
  where s.id = p_sesion and s.user_id = p_usuario
  for share;
  if not found then
    raise exception 'sesion ajena';
  end if;
  if jsonb_typeof(p_estado) is distinct from 'object' or p_version < 1 then
    raise exception 'estado o versión inválidos' using errcode = '22023';
  end if;

  if p_version is null then
    insert into public.pruebas (sesion_id, estado)
    values (p_sesion, p_estado)
    on conflict (sesion_id) do nothing;
  else
    update public.pruebas
    set estado = p_estado, actualizado = now(), version = version + 1
    where sesion_id = p_sesion and version = p_version;
  end if;
  if not found then
    raise exception 'version en conflicto';
  end if;
end;
$$;

revoke execute on function public.guardar_prueba_servidor(uuid, uuid, jsonb, integer) from public, anon, authenticated;
grant execute on function public.guardar_prueba_servidor(uuid, uuid, jsonb, integer) to service_role;

revoke execute on function public.guardar_prueba(uuid, jsonb, integer) from public, anon, authenticated, service_role;
revoke execute on function privado.guardar_prueba(uuid, jsonb, integer) from public, anon, authenticated, service_role;
revoke insert, update, delete, truncate on public.pruebas from public, anon, authenticated;

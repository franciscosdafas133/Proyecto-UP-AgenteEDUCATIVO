-- Revierte supabase/migrations/20261202150000_fase1_permisos.sql
-- No restaura el texto de las políticas anteriores palabra por palabra:
-- vuelve a permitir que el docente lea turnos y sesiones.

drop function if exists public.borrar_mis_datos();
drop function if exists public.metricas_docente(integer);
drop table if exists public.borrados;

alter table public.pruebas drop column if exists version;
alter table public.perfiles drop column if exists consentimiento_version;

drop policy if exists turnos_lectura on public.turnos;
create policy turnos_lectura on public.turnos
  for select to authenticated
  using (
    exists (
      select 1 from public.sesiones s
      where s.id = turnos.sesion_id
        and (s.user_id = (select auth.uid()) or (select privado.es_docente()))
    )
  );

drop policy if exists sesiones_lectura on public.sesiones;
create policy sesiones_lectura on public.sesiones
  for select to authenticated
  using (user_id = (select auth.uid()) or (select privado.es_docente()));

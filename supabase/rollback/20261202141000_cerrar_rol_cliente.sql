-- Revierte supabase/migrations/20261202141000_cerrar_rol_cliente.sql
-- No quita proteger_rol: esa migración tiene su propio rollback.

drop trigger if exists perfiles_fijar_rol on public.perfiles;
drop function if exists privado.fijar_rol();

grant select, insert, update, delete, truncate, references, trigger
  on table public.perfiles to authenticated;

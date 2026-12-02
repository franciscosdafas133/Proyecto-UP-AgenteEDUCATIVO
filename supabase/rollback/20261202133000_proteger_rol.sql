-- Revierte supabase/migrations/20261202133000_proteger_rol.sql

drop trigger if exists perfiles_rol on public.perfiles;
drop function if exists privado.proteger_rol();

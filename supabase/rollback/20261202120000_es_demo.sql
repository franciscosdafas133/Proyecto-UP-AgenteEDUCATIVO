-- Revierte supabase/migrations/20261202120000_es_demo.sql

drop trigger if exists sesiones_de_demo on public.sesiones;
drop function if exists privado.fijar_de_demo();

drop trigger if exists perfiles_es_demo on public.perfiles;
drop function if exists privado.proteger_es_demo();

alter table public.sesiones drop column if exists de_demo;
alter table public.perfiles drop column if exists es_demo;

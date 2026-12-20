-- Deshace 20261220110000_intentos_seguridad.sql. Se pierden los conteos de intentos bloqueados.

drop function if exists public.purgar_intentos_seguridad();
drop function if exists public.intentos_seguridad_docente(integer);
drop table if exists public.intentos_seguridad;

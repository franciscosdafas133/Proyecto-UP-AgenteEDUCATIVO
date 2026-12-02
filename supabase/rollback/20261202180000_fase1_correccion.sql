drop function if exists public.guardar_prueba(uuid, jsonb, integer);
drop function if exists privado.guardar_prueba(uuid, jsonb, integer);
drop table if exists public.uso_chat;
grant update on table public.perfiles to authenticated;
grant insert, update, delete on table public.turnos to authenticated;

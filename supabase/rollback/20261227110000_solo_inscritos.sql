-- Deshace 20261227110000_solo_inscritos.sql: entra otra vez cualquier cuenta de la universidad. No toca la lista (matriculas).
-- Para volver a abrir EDÜKA no hace falta esto: basta con  select privado.solo_inscritos(false);
-- Primero la API deja de llamar a la función y solo después se borra: al revés, rechazaría todos los pedidos.
begin;
alter role authenticator reset pgrst.db_pre_request;
notify pgrst, 'reload config';
commit;
-- La espera no asegura que la API ya recargó. En la base real, ejecuta los dos bloques por separado y, antes del segundo,
-- comprueba en los registros de la API (PostgREST) que recargó su configuración.
select pg_sleep(2);

begin;
set local lock_timeout = '5s';
drop function public.exigir_inscrito();
drop function privado.solo_inscritos(boolean);
drop view privado.inscritos;
drop table privado.acceso;
notify pgrst, 'reload schema';
commit;

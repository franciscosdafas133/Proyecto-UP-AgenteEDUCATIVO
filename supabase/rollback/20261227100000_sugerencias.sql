-- Deshace 20261227100000_sugerencias.sql.
begin;
set local lock_timeout = '5s';

drop table if exists public.sugerencias;
delete from public.uso_ruta where ruta = 'sugerencia';
delete from public.cupos_ruta where ruta = 'sugerencia';

notify pgrst, 'reload schema';
commit;

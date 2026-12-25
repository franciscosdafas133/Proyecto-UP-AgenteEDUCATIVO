-- Deshace 20261225110000_diagnostico.sql. Va antes que el rollback de 20261224200000 y que el de 20261224100000.
-- Las claves se borran: están en los archivos privados. Las decisiones, si hay alguna, quedan cerradas a todos: son trabajo
-- de una persona, y la migración se puede volver a aplicar encima.
begin;
set local lock_timeout = '5s';

drop function public.diagnostico_decidir(uuid, jsonb);
drop function public.diagnostico_leer(text);
drop function privado.prueba_cargar_claves(text, jsonb);
drop table privado.prueba_claves;
do $$
begin
  if not exists (select 1 from privado.prueba_decisiones) then
    drop table privado.prueba_decisiones;
  end if;
end;
$$;

notify pgrst, 'reload schema';
commit;

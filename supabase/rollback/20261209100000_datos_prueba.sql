-- Deshace 20261209100000_datos_prueba.sql. Primero borra los datos de prueba que
-- sigan creados, para no dejar filas falsas sin registro.
do $$
begin
  if to_regprocedure('public.vaciar_datos_prueba()') is not null then
    perform public.vaciar_datos_prueba();
  end if;
end;
$$;

drop function if exists public.vaciar_datos_prueba();
drop table if exists public.datos_prueba;

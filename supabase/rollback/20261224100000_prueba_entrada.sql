-- Deshace 20261224100000_prueba_entrada.sql. Se niega si algún alumno ya empezó: esa medición no se repite.
-- Quien está en la lista de la clase cuenta como alumno aunque figure como ensayo, igual que en prueba_borrar_ensayos.
-- Antes va el de 20261225110000_diagnostico.sql. Si quedaron decisiones, hay que borrar también privado.prueba_decisiones.
begin;

do $$
begin
  if exists (select 1 from public.prueba_intentos
    where not de_prueba or id in (select id from privado.prueba_ensayos where en_la_lista)) then
    raise exception 'Hay pruebas de alumnos guardadas. Expórtalas y bórralas antes de deshacer.';
  end if;
end;
$$;

drop function privado.prueba_borrar_ensayos(text, integer);
drop view privado.prueba_ensayos;
drop view privado.prueba_clase;
drop function public.prueba_guardar(uuid, uuid, text, integer, uuid, integer, jsonb, integer, boolean);
drop function public.prueba_entrar(uuid, text);
drop function public.prueba_estado(uuid, uuid);
drop function privado.prueba_cargar(text, uuid, text[], text, text, jsonb, jsonb);
drop function privado.prueba_entra_como(uuid, text);
drop function privado.prueba_resumen_codigo(text, text);
drop table public.prueba_codigos_fallidos;
drop table public.prueba_intentos;
drop table public.prueba_formas;
drop table public.prueba_config;
drop function privado.prueba_sin_claves(jsonb);

commit;

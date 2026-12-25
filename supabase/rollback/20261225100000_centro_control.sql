-- Deshace 20261225100000_centro_control.sql. Antes, el rollback de 20261226110000 y volver a publicar la página anterior. No borra ningún dato: las marcas quedan.
begin;
set local lock_timeout = '5s';

drop function public.centro_pulso();
drop function public.centro_marcar(uuid, jsonb, text, text, boolean);
drop function public.centro_marcadas(boolean, boolean, integer, integer);
drop function public.centro_encuesta(boolean);
drop function public.centro_alumno(integer);
drop function public.centro_inicio(boolean);
drop function public.centro_alumnos();
drop function public.centro_turnos(boolean, uuid, integer);
drop function privado.centro_personas(), privado.centro_sin_respaldo(text, text);
drop index public.turnos_creado, public.turnos_valorados, public.etiquetas_creado, public.etiquetas_validadas,
  public.practicas_actualizado, public.quiz_intentos_actualizado;

notify pgrst, 'reload schema';
commit;

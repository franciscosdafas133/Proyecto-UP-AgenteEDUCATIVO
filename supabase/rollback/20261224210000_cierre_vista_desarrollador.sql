-- Deshace 20261224210000: la sala docente anterior vuelve a leer con la cuenta de la docente. Va antes que el rollback de 20261224200000.
begin;
set local lock_timeout = '5s';

grant execute on function
  public.turnos_docente(uuid, integer), public.turnos_docente(integer),
  public.pruebas_docente(uuid, integer), public.pruebas_docente(integer),
  public.practicas_docente(uuid, integer), public.practicas_docente(integer),
  public.conversaciones_docente(uuid), public.conversaciones_docente(),
  public.hilo_docente(uuid, uuid), public.hilo_docente(uuid)
  to authenticated;

commit;

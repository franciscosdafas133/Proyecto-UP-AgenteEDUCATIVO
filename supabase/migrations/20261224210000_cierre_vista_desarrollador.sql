-- La docente deja de recibir texto de los alumnos por llamadas directas a la base. Se aplica DESPUÉS de publicar la página
-- que lee con sala_docente(): la sala anterior todavía usa estas funciones y, sin ellas, solo mostraría errores.
begin;
set local lock_timeout = '5s';

revoke execute on function
  public.turnos_docente(uuid, integer), public.turnos_docente(integer),
  public.pruebas_docente(uuid, integer), public.pruebas_docente(integer),
  public.practicas_docente(uuid, integer), public.practicas_docente(integer),
  public.conversaciones_docente(uuid), public.conversaciones_docente(),
  public.hilo_docente(uuid, uuid), public.hilo_docente(uuid)
  from public, anon, authenticated;

commit;

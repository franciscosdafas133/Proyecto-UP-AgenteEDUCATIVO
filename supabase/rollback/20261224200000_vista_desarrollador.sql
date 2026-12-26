-- Deshace 20261224200000_vista_desarrollador.sql. Antes va el rollback de 20261224210000 y volver a publicar la página anterior.
-- Quedan, cerrados a todos, la lista del equipo, los números, las marcas y la versión de cada respuesta: borrarlos perdería
-- trabajo, y la migración se puede volver a aplicar encima.
begin;
set local lock_timeout = '5s';

drop function public.sala_docente(uuid, text, uuid, integer);
drop function public.equipo_quiz(boolean, integer, integer);
drop function public.equipo_practica(boolean, integer, integer);
drop function public.equipo_entregas(boolean);
drop function public.equipo_encuesta();
drop function public.equipo_marcar(uuid, text, text, boolean);
drop function public.equipo_marcadas(integer, integer);
drop function public.equipo_turnos(boolean, uuid, integer);
drop view privado.equipo_cuentas;
drop function privado.equipo_entrar();
drop function public.es_equipo();

-- Igual que en 20261206200000_secciones.sql: vuelve a confirmar los errores la docente de ese alumno.
create or replace function public.validar_etiqueta(p_turno uuid, p_ok boolean)
returns void
language plpgsql security definer set search_path to ''
as $$
begin
  if not privado.es_docente() then
    raise exception 'no docente';
  end if;
  update public.etiquetas
    set validado = p_ok, validado_en = case when p_ok is null then null else now() end
  where turno_id = p_turno
    and exists (
      select 1
      from public.turnos t
      join public.sesiones s on s.id = t.sesion_id
      where t.id = p_turno and not s.de_docente
        and privado.docente_ve_alumno(s.user_id, s.curso_id, null)
    );
  if not found then
    raise exception 'sin etiqueta';
  end if;
end;
$$;

drop function privado.es_equipo();

notify pgrst, 'reload schema';
commit;

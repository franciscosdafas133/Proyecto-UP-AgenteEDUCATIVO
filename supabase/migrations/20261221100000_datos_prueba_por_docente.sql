-- T53: el interruptor «Datos de prueba» de un docente borraba los datos de prueba de todos los docentes.
-- Ahora cada fila del registro anota qué docente la creó, y vaciar_datos_prueba(p_docente) borra solo las suyas.
-- Las filas viejas (sin docente) se siguen borrando con cualquier docente, para no dejarlas huérfanas.

alter table public.datos_prueba
  add column if not exists docente_id uuid references auth.users (id) on delete cascade;
create index if not exists datos_prueba_docente on public.datos_prueba (docente_id);

-- La versión sin argumentos se queda: el código ya publicado la llama hasta que se despliegue este cambio.
-- Se borra en una migración posterior, cuando producción use vaciar_datos_prueba(uuid).

create or replace function public.vaciar_datos_prueba(p_docente uuid)
returns void
language plpgsql
security definer
set search_path to ''
as $$
begin
  if p_docente is null then
    raise exception 'falta el docente';
  end if;
  -- Se compara como texto: el registro mezcla uuid y correos.
  delete from public.etiquetas e
    using public.turnos t, public.datos_prueba d
    where d.tabla = 'sesiones' and (d.docente_id = p_docente or d.docente_id is null) and t.sesion_id::text = d.id and e.turno_id = t.id;
  delete from public.turnos t
    using public.datos_prueba d
    where d.tabla = 'sesiones' and (d.docente_id = p_docente or d.docente_id is null) and t.sesion_id::text = d.id;
  delete from public.pruebas p
    using public.datos_prueba d
    where d.tabla = 'sesiones' and (d.docente_id = p_docente or d.docente_id is null) and p.sesion_id::text = d.id;
  delete from public.sesiones s
    using public.datos_prueba d
    where d.tabla = 'sesiones' and (d.docente_id = p_docente or d.docente_id is null) and s.id::text = d.id;
  delete from public.practica_eventos e
    using public.datos_prueba d
    where d.tabla = 'practicas' and (d.docente_id = p_docente or d.docente_id is null) and e.practica_id::text = d.id;
  delete from public.practicas p
    using public.datos_prueba d
    where d.tabla = 'practicas' and (d.docente_id = p_docente or d.docente_id is null) and p.id::text = d.id;
  delete from public.quiz_intentos q
    using public.datos_prueba d
    where d.tabla = 'quiz_intentos' and (d.docente_id = p_docente or d.docente_id is null) and q.id::text = d.id;
  delete from public.foto_metricas f
    using public.datos_prueba d
    where d.tabla = 'foto_metricas' and (d.docente_id = p_docente or d.docente_id is null) and f.id::text = d.id;
  delete from public.alias_alumno a
    using public.datos_prueba d
    where d.tabla = 'alias_alumno' and (d.docente_id = p_docente or d.docente_id is null) and a.correo = d.id;
  delete from public.datos_prueba d where d.docente_id = p_docente or d.docente_id is null;
end;
$$;

revoke all on function public.vaciar_datos_prueba(uuid) from public, anon, authenticated;
grant execute on function public.vaciar_datos_prueba(uuid) to service_role;

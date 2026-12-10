-- Datos de prueba de la sala del docente (rama mejora/mejoras-de-la-ux).
-- El interruptor de la sala crea filas falsas para 15 alumnos demo por sección y
-- anota aquí cada fila raíz que creó. Al apagarlo, vaciar_datos_prueba() borra
-- exactamente esas filas y sus dependientes, y nada más.
-- Solo el servidor (service_role) lee y escribe: el docente pasa por una acción
-- del servidor que antes comprueba su rol.

create table if not exists public.datos_prueba (
  tabla text not null check (tabla in ('sesiones', 'practicas', 'quiz_intentos', 'foto_metricas', 'alias_alumno')),
  id text not null,
  creado timestamptz not null default now(),
  primary key (tabla, id)
);

alter table public.datos_prueba enable row level security;
revoke all on public.datos_prueba from anon, authenticated;

comment on table public.datos_prueba is
  'Filas creadas por el interruptor «Datos de prueba» de la sala del docente. id es el uuid de la fila (o el correo en alias_alumno).';

create or replace function public.vaciar_datos_prueba()
returns void
language plpgsql
security definer
set search_path to ''
as $$
begin
  -- Se compara como texto: el registro mezcla uuid y correos.
  delete from public.etiquetas e
    using public.turnos t, public.datos_prueba d
    where d.tabla = 'sesiones' and t.sesion_id::text = d.id and e.turno_id = t.id;
  delete from public.turnos t
    using public.datos_prueba d
    where d.tabla = 'sesiones' and t.sesion_id::text = d.id;
  delete from public.pruebas p
    using public.datos_prueba d
    where d.tabla = 'sesiones' and p.sesion_id::text = d.id;
  delete from public.sesiones s
    using public.datos_prueba d
    where d.tabla = 'sesiones' and s.id::text = d.id;
  delete from public.practica_eventos e
    using public.datos_prueba d
    where d.tabla = 'practicas' and e.practica_id::text = d.id;
  delete from public.practicas p
    using public.datos_prueba d
    where d.tabla = 'practicas' and p.id::text = d.id;
  delete from public.quiz_intentos q
    using public.datos_prueba d
    where d.tabla = 'quiz_intentos' and q.id::text = d.id;
  delete from public.foto_metricas f
    using public.datos_prueba d
    where d.tabla = 'foto_metricas' and f.id::text = d.id;
  delete from public.alias_alumno a
    using public.datos_prueba d
    where d.tabla = 'alias_alumno' and a.correo = d.id;
  delete from public.datos_prueba where true;
end;
$$;

revoke all on function public.vaciar_datos_prueba() from public, anon, authenticated;
grant execute on function public.vaciar_datos_prueba() to service_role;

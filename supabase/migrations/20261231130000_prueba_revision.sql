-- Revisión de la prueba de entrada por la docente (/docente/prueba), antes de abrirla a los alumnos.
-- Por cada pantalla (pregunta, párrafo, instrucciones, parte de la encuesta o consulta) guarda su veredicto sobre el
-- contenido y sobre el diseño, y un comentario. Escribe solo una cuenta docente y solo sus propias filas. El equipo
-- lee con la clave del servidor. Las preguntas no van aquí: se leen de Storage (privado), como los bancos.
-- Puede aplicarse antes o después de publicar la página: sin la tabla, la vista se ve igual y avisa que no se guardó.
begin;
set local lock_timeout = '5s';

create table public.prueba_revision (
  docente uuid not null default auth.uid() references auth.users (id) on delete cascade,
  -- A y B: las dos versiones; encuesta; consultas: las preguntas al docente; general: el envío y lo demás.
  parte text not null check (parte in ('A', 'B', 'encuesta', 'consultas', 'general')),
  item text not null check (item ~ '^[a-z0-9_-]{1,40}$'),
  contenido text check (contenido in ('si', 'cambiar', 'quitar')),
  diseno text check (diseno in ('si', 'cambiar')),
  comentario text not null default '' check (length(comentario) <= 2000),
  actualizado timestamptz not null default now(),
  primary key (docente, parte, item)
);

alter table public.prueba_revision enable row level security;
revoke all on table public.prueba_revision from public, anon, authenticated, service_role;
grant select, insert (parte, item, contenido, diseno, comentario, actualizado),
  update (contenido, diseno, comentario, actualizado) on table public.prueba_revision to authenticated;
grant select on table public.prueba_revision to service_role;

create policy prueba_revision_propia on public.prueba_revision to authenticated
  using ((select privado.es_docente()) and docente = (select auth.uid()))
  with check ((select privado.es_docente()) and docente = (select auth.uid()));

notify pgrst, 'reload schema';
commit;

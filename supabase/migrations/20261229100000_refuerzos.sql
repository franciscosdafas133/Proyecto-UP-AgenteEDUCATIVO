-- «Marcar como trabajado»: qué tema reforzó la docente con una sección, qué día y cómo. No guarda datos de alumnos.
-- Escribe la cuenta de la docente y solo en sus secciones: lo comprueba la base. El equipo lee con la clave del servidor.
-- Puede aplicarse antes o después de publicar la página: sin la tabla, la portada se ve igual y el botón avisa que no se guardó.
begin;
set local lock_timeout = '5s';

create table public.refuerzos (
  id uuid primary key default gen_random_uuid(),
  seccion_id uuid not null references public.secciones (id) on delete cascade,
  tema text not null check (tema ~ '^[a-z0-9-]{1,80}$'),
  -- El día en Lima lo pone la base: quien marca no puede escribir esta columna.
  fecha date not null default (now() at time zone 'America/Lima')::date,
  formas text[] not null check (
    cardinality(formas) between 1 and 4 and formas <@ array['explicacion', 'ejercicios', 'grupo', 'tarea']
    and cardinality(formas) = length(array_to_tsvector(formas)) -- sin repetidas: un tsvector guarda cada una una vez
  ),
  creado timestamptz not null default now(),
  unique (seccion_id, tema, fecha)
);

alter table public.refuerzos enable row level security;
revoke all on table public.refuerzos from public, anon, authenticated, service_role;
grant select, delete, insert (seccion_id, tema, formas) on table public.refuerzos to authenticated;
grant select on table public.refuerzos to service_role;

create policy refuerzos_de_la_docente on public.refuerzos to authenticated
  using ((select privado.es_docente()) and exists (
    select 1 from public.secciones s where s.id = seccion_id and s.docente_id = (select auth.uid())
  ));
-- Se suma a la anterior: solo se deshace lo de hoy en Lima. Lo de otros días se lee, pero queda fijo.
create policy refuerzos_se_deshacen_el_mismo_dia on public.refuerzos as restrictive for delete to authenticated
  using (fecha = (now() at time zone 'America/Lima')::date);

notify pgrst, 'reload schema';
commit;

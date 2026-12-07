-- La respuesta queda ligada a su pregunta, dentro de la misma sesión.
-- Las filas viejas conservan pregunta_id nulo.

alter table public.turnos
  add column if not exists pregunta_id uuid;

do $$
begin
  if not exists (select 1 from pg_constraint where conname = 'turnos_sesion_id_id_key') then
    alter table public.turnos
      add constraint turnos_sesion_id_id_key unique (sesion_id, id);
  end if;
  if not exists (select 1 from pg_constraint where conname = 'turnos_pregunta_fkey') then
    alter table public.turnos
      add constraint turnos_pregunta_fkey
        foreign key (sesion_id, pregunta_id) references public.turnos (sesion_id, id)
        on delete cascade;
  end if;
  if not exists (select 1 from pg_constraint where conname = 'turnos_pregunta_respuesta') then
    alter table public.turnos
      add constraint turnos_pregunta_respuesta
        check (pregunta_id is null or (rol = 'assistant' and pregunta_id <> id));
  end if;
end $$;

create index if not exists turnos_sesion_pregunta_idx on public.turnos (sesion_id, pregunta_id)
  where pregunta_id is not null;

-- Vínculo opcional entre la respuesta y la pregunta del alumno.
-- Aditiva: no reescribe filas. El panel lee el mismo vínculo dentro de
-- paginas_recuperadas.pregunta_id mientras esta columna no se rellene.
-- Borrar la pregunta deja pregunta_id en nulo; no impide borrar la respuesta ni la sesión.

alter table public.turnos
  add column if not exists pregunta_id uuid references public.turnos (id) on delete set null;

comment on column public.turnos.pregunta_id is
  'Turno del alumno al que responde esta salida. Nulo en preguntas y en respuestas anteriores al vínculo.';

-- Botón de sugerencias: el alumno reporta un problema o una duda desde cualquier pantalla.
-- Se guarda el texto anonimizado (máximo 1000 caracteres), la pantalla y la referencia
-- (turno del chat, pregunta del quiz o práctica) si corresponde, sin guardar el user_id.
-- Ni el alumno ni la docente leen ni escriben la tabla directamente: solo guarda el servidor
-- con la clave de servicio después de comprobar sesión, aviso vigente y propiedad de la referencia.
-- Tope: 10 por hora usando el mecanismo existente (public.cupos_ruta + public.reservar_uso_ruta).
-- Se aplica ANTES de publicar la página y DESPUÉS de 20261226200000_pruebas_equipo.sql.
begin;
set local lock_timeout = '5s';

insert into public.cupos_ruta (ruta, por_hora)
values ('sugerencia', 10)
on conflict (ruta) do nothing;

create table public.sugerencias (
  id uuid primary key default gen_random_uuid(),
  creado timestamptz not null default now(),
  pantalla text not null check (pantalla in ('chat', 'quiz', 'practica', 'repaso')),
  texto text not null check (char_length(btrim(texto)) between 1 and 1000 and char_length(texto) <= 1000),
  turno_id uuid references public.turnos (id) on delete set null,
  quiz_id uuid references public.quiz_intentos (id) on delete set null,
  pregunta_id text check (pregunta_id is null or char_length(btrim(pregunta_id)) between 1 and 120),
  practica_id uuid references public.practicas (id) on delete set null,
  tema text check (tema is null or char_length(btrim(tema)) between 1 and 80),
  solicitud_clave text unique check (solicitud_clave is null or solicitud_clave ~ '^[0-9a-f]{64}$'),
  de_demo boolean not null default false
);

create index sugerencias_creado on public.sugerencias (creado desc);

alter table public.sugerencias enable row level security;
-- Sin políticas: ni anon, ni alumno, ni docente leen o escriben la tabla.
revoke all on table public.sugerencias from public, anon, authenticated, service_role;
grant select, insert on table public.sugerencias to service_role;

notify pgrst, 'reload schema';
commit;

-- Consulta guardada para el equipo en el editor SQL de Supabase:
-- select
--   creado at time zone 'America/Lima' as hora_lima,
--   pantalla,
--   texto,
--   tema,
--   pregunta_id,
--   quiz_id,
--   turno_id,
--   practica_id,
--   de_demo
-- from public.sugerencias
-- where not de_demo
-- order by creado desc
-- limit 100;

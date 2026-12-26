-- Botón de sugerencias: el alumno reporta un problema o una duda desde cualquier pantalla.
-- Se guarda el texto anonimizado (máximo 1000 caracteres), el dueño (user_id, para borrarlo con la
-- cuenta o al reiniciar un alumno simulado), la pantalla y la referencia (turno, pregunta o práctica).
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
  user_id uuid not null references auth.users (id) on delete cascade,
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
create index sugerencias_usuario on public.sugerencias (user_id);

alter table public.sugerencias enable row level security;
-- Sin políticas: ni anon, ni alumno, ni docente leen o escriben la tabla.
revoke all on table public.sugerencias from public, anon, authenticated, service_role;
grant select, insert on table public.sugerencias to service_role;

-- Al reiniciar un alumno simulado también se borran sus sugerencias.
create or replace function privado.simulado_vaciar(p_usuario uuid)
returns void
language plpgsql set search_path to ''
as $$
begin
  delete from public.etiquetas e using public.turnos t join public.sesiones s on s.id = t.sesion_id
    where e.turno_id = t.id and s.user_id = p_usuario;
  delete from public.turnos t using public.sesiones s where t.sesion_id = s.id and s.user_id = p_usuario;
  delete from public.pruebas p using public.sesiones s where p.sesion_id = s.id and s.user_id = p_usuario;
  delete from public.sesiones where user_id = p_usuario;
  delete from public.practica_eventos e using public.practicas p where e.practica_id = p.id and p.user_id = p_usuario;
  delete from public.practicas where user_id = p_usuario;
  delete from public.quiz_intentos where user_id = p_usuario;
  delete from public.foto_metricas where user_id = p_usuario;
  delete from public.prueba_intentos where user_id = p_usuario;
  delete from public.prueba_codigos_fallidos where user_id = p_usuario;
  delete from public.uso_chat where user_id = p_usuario;
  delete from public.uso_ruta where user_id = p_usuario;
  delete from public.sugerencias where user_id = p_usuario;
end;
$$;
revoke all on function privado.simulado_vaciar(uuid) from public, anon, authenticated, service_role;

notify pgrst, 'reload schema';
commit;

-- Consulta guardada para el equipo en el editor SQL de Supabase (sin user_id):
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
-- order by creado desc
-- limit 100;

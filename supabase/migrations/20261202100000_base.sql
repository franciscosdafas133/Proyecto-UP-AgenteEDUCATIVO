-- Esquema base de Pluma. Las migraciones posteriores solo alteran esto.
-- En producción estas tablas ya existen: todo es IF NOT EXISTS.

create schema if not exists privado;

create table if not exists public.cursos (
  id uuid primary key default gen_random_uuid(),
  nombre text not null,
  version_material text not null,
  fin_semestre date not null
);

create table if not exists public.perfiles (
  user_id uuid primary key references auth.users (id) on delete cascade,
  rol text not null default 'alumno',
  seccion text,
  consentimiento_en timestamptz,
  es_demo boolean not null default false,
  consentimiento_version text
);

create table if not exists public.sesiones (
  id uuid primary key default gen_random_uuid(),
  curso_id uuid not null references public.cursos (id),
  user_id uuid not null references auth.users (id) on delete cascade,
  inicio timestamptz not null default now(),
  de_docente boolean not null default false,
  de_demo boolean not null default false
);

create table if not exists public.turnos (
  id uuid primary key default gen_random_uuid(),
  sesion_id uuid not null references public.sesiones (id) on delete cascade,
  rol text not null,
  texto_anonimizado text,
  paginas_recuperadas jsonb not null default '[]'::jsonb,
  latencia_ms integer,
  creado timestamptz not null default now()
);

create table if not exists public.pruebas (
  sesion_id uuid primary key references public.sesiones (id) on delete cascade,
  estado jsonb not null,
  actualizado timestamptz not null default now(),
  version integer not null default 1
);

create table if not exists public.temas (
  id uuid primary key default gen_random_uuid(),
  curso_id uuid not null references public.cursos (id),
  unidad text not null,
  tema text not null,
  paginas text
);

create table if not exists public.etiquetas (
  turno_id uuid primary key references public.turnos (id) on delete cascade,
  tema_id uuid references public.temas (id),
  modo text,
  tipo_error text,
  resuelto boolean,
  fuera_material boolean not null default false
);

create table if not exists public.uso_chat (
  id bigint generated always as identity primary key,
  user_id uuid not null references auth.users (id) on delete cascade,
  creado timestamptz not null default now()
);

create table if not exists privado.docentes_correo (
  email text primary key
);

create or replace function privado.es_docente()
returns boolean
language sql
stable
security definer
set search_path to ''
as $$
  select exists (
    select 1
    from public.perfiles p
    where p.user_id = (select auth.uid())
      and p.rol = 'docente'
  );
$$;

alter table public.cursos enable row level security;
alter table public.perfiles enable row level security;
alter table public.sesiones enable row level security;
alter table public.turnos enable row level security;
alter table public.pruebas enable row level security;
alter table public.temas enable row level security;
alter table public.etiquetas enable row level security;
alter table public.uso_chat enable row level security;

create table if not exists public.borrados (
  id bigint generated always as identity primary key,
  fecha timestamptz not null default now(),
  filas integer not null,
  motivo text not null
);

alter table public.borrados enable row level security;

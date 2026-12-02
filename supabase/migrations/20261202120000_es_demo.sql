-- Cuenta demo (DEC-09). es_demo la marca el alta, no el alumno.
-- de_demo se copia del perfil en cada sesión, para que el cliente no pueda ocultarse.

alter table public.perfiles
  add column if not exists es_demo boolean not null default false;

alter table public.sesiones
  add column if not exists de_demo boolean not null default false;

create or replace function privado.proteger_es_demo()
returns trigger
language plpgsql
security definer
set search_path to ''
as $$
begin
  if new.es_demo is distinct from old.es_demo
     and auth.role() = 'authenticated' then
    raise exception 'es_demo no se puede cambiar desde la cuenta';
  end if;
  return new;
end;
$$;

drop trigger if exists perfiles_es_demo on public.perfiles;
create trigger perfiles_es_demo
  before update on public.perfiles
  for each row execute function privado.proteger_es_demo();

create or replace function privado.fijar_de_demo()
returns trigger
language plpgsql
security definer
set search_path to ''
as $$
begin
  new.de_demo := coalesce(
    (select p.es_demo from public.perfiles p where p.user_id = new.user_id),
    false
  );
  return new;
end;
$$;

drop trigger if exists sesiones_de_demo on public.sesiones;
create trigger sesiones_de_demo
  before insert or update on public.sesiones
  for each row execute function privado.fijar_de_demo();

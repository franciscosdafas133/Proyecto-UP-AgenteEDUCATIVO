-- El alumno no puede cambiar su rol. Lo asigna la base, no el cliente (DEC-05).

create or replace function privado.proteger_rol()
returns trigger
language plpgsql
security definer
set search_path to ''
as $$
begin
  if new.rol is distinct from old.rol
     and auth.role() = 'authenticated' then
    raise exception 'rol no se puede cambiar desde la cuenta';
  end if;
  return new;
end;
$$;

drop trigger if exists perfiles_rol on public.perfiles;
create trigger perfiles_rol
  before update on public.perfiles
  for each row execute function privado.proteger_rol();

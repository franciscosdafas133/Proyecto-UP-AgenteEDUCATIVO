-- El cliente no elige el rol ni puede borrar su perfil.
-- El alta sigue en privado.alta_perfil, que es security definer.

revoke insert, delete, truncate, references, trigger on table public.perfiles from authenticated;
revoke insert, delete, truncate, references, trigger on table public.perfiles from anon;

create or replace function privado.fijar_rol()
returns trigger
language plpgsql
security definer
set search_path to ''
as $$
declare
  correo text;
begin
  select lower(u.email) into correo
  from auth.users u
  where u.id = new.user_id;
  if correo is not null and exists (
    select 1 from privado.docentes_correo d where lower(d.email) = correo
  ) then
    new.rol := 'docente';
  else
    new.rol := 'alumno';
  end if;
  return new;
end;
$$;

drop trigger if exists perfiles_fijar_rol on public.perfiles;
create trigger perfiles_fijar_rol
  before insert on public.perfiles
  for each row execute function privado.fijar_rol();

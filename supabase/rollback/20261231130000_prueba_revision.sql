-- Deshace 20261231130000_prueba_revision.sql. Se niega si la docente ya dejó su revisión: no se puede reconstruir.
begin;
set local lock_timeout = '5s';

do $$
begin
  if exists (select 1 from public.prueba_revision) then
    raise exception 'Hay revisiones guardadas. Expórtalas y bórralas antes de deshacer.';
  end if;
end;
$$;

drop table public.prueba_revision;

notify pgrst, 'reload schema';
commit;

-- Deshace 20261229100000_refuerzos.sql. Se niega si hay refuerzos guardados: no se pueden reconstruir.
begin;
set local lock_timeout = '5s';

do $$
begin
  if exists (select 1 from public.refuerzos) then
    raise exception 'Hay refuerzos guardados. Expórtalos y bórralos antes de deshacer.';
  end if;
end;
$$;

drop table public.refuerzos;

notify pgrst, 'reload schema';
commit;

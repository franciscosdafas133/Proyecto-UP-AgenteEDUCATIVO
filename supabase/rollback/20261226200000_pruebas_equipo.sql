-- Deshace 20261226200000_pruebas_equipo.sql. Antes hay que volver a publicar la página anterior. Va antes que el rollback de
-- 20261225120000, 20261225110000 y 20261224200000. Queda, cerrada a todos, la lista de probadores: así no hay que escribirla otra vez.
-- No borra nada de lo que hicieron los alumnos simulados.
begin;
set local lock_timeout = '5s';

drop function public.simulado_reiniciar_todos();
drop function public.simulado_reiniciar(integer);
drop function public.simulado_hilo(integer);
drop function public.simulados_resumen();
drop function public.simulado_cuenta(integer);
drop function public.simulado_acceso();
drop function privado.simulado_vaciar(uuid);
drop function privado.exigir_probador();
drop function privado.es_probador();
drop function privado.simulados_elegir(uuid);

-- Igual que en 20261224200000_vista_desarrollador.sql.
create or replace view privado.equipo_cuentas as
select a.user_id, a.numero,
  p.es_demo or p.rol = 'docente' or exists (
    select 1 from auth.identities i join privado.equipo_correo e on e.correo = lower(btrim(i.identity_data ->> 'email'))
    where i.user_id = a.user_id and i.provider = 'google'
  ) as ensayo
from privado.equipo_alumnos a join public.perfiles p on p.user_id = a.user_id;

-- Igual que en 20261224100000_prueba_entrada.sql.
create or replace function privado.prueba_entra_como(p_usuario uuid, p_momento text)
returns text
language sql stable set search_path to ''
as $$
  select case
    when p.es_demo or p.rol = 'docente'
      or exists (select 1 from unnest(c.ensayo_correos) e where lower(btrim(e)) = lower(btrim(u.email))) then 'ensayo'
    when exists (
      select 1 from public.matriculas m where m.seccion_id = c.seccion_id and m.correo = lower(btrim(u.email))
    ) then 'alumno'
  end
  from auth.users u
  join public.prueba_config c on c.momento = p_momento
  left join public.perfiles p on p.user_id = u.id
  where u.id = p_usuario;
$$;

drop view privado.simulados;
drop view privado.probadores;
drop table privado.simulado_cuentas;

notify pgrst, 'reload schema';
commit;

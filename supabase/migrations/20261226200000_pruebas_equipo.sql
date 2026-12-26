-- Apartado de pruebas (/pruebas): el equipo y la profesora usan EDÜKA como un alumno simulado, miran la sala de su sección y
-- lo reinician. Los 6 alumnos simulados se fijan aquí, en la base: la página solo puede pedir un número del 1 al 6.
-- Se aplica ANTES de publicar la página y DESPUÉS de las anteriores. Luego una persona escribe los correos
-- en privado.probador_correo y elige la sección con privado.simulados_elegir().
begin;
set local lock_timeout = '5s';

-- Quien prueba sin ser desarrollador. «if not exists»: el rollback conserva la lista.
create table if not exists privado.probador_correo (
  correo text primary key check (correo <> '' and correo = lower(btrim(correo)))
);
create table privado.simulado_cuentas (
  numero integer primary key check (numero between 1 and 6),
  user_id uuid not null unique references auth.users (id) on delete cascade,
  seccion_id uuid not null references public.secciones (id) on delete cascade
);
alter table privado.probador_correo enable row level security;
alter table privado.simulado_cuentas enable row level security;

-- Un desarrollador también puede probar.
create view privado.probadores as
select correo from privado.equipo_correo union select correo from privado.probador_correo;

-- Lo único que se puede abrir, leer o reiniciar. Cada vez se vuelve a exigir que el alumno y la docente sigan siendo de
-- demostración, que él siga en la sección y que ninguno tenga Google: una cuenta con Google es de una persona. Si en alguna sección
-- de esa docente hay alguien que no es de demostración, no queda ninguno: quien prueba lo vería en la sala.
create view privado.simulados as
select c.numero, c.user_id, s.docente_id, s.id as seccion_id, m.correo
from privado.simulado_cuentas c
join public.perfiles p on p.user_id = c.user_id and p.es_demo and p.rol = 'alumno'
join public.matriculas m on m.user_id = c.user_id and m.seccion_id = c.seccion_id
join public.secciones s on s.id = c.seccion_id
join public.perfiles d on d.user_id = s.docente_id and d.es_demo and d.rol = 'docente'
where not exists (select 1 from auth.identities i where i.user_id in (c.user_id, s.docente_id) and i.provider = 'google')
  and not exists (
    select 1 from public.secciones o join public.matriculas x on x.seccion_id = o.id left join public.perfiles q on q.user_id = x.user_id
    where o.docente_id = s.docente_id and q.es_demo is not true
  );

revoke all on privado.probador_correo, privado.simulado_cuentas, privado.probadores, privado.simulados
  from public, anon, authenticated, service_role;

-- La ejecuta una persona desde el editor SQL. Toma los 6 últimos por correo: «Datos de prueba» de la sala llena a los primeros.
create function privado.simulados_elegir(p_seccion uuid)
returns text
language plpgsql set search_path to ''
as $$
begin
  if exists (
    select 1 from public.secciones s join public.secciones o on o.docente_id = s.docente_id
    join public.matriculas x on x.seccion_id = o.id left join public.perfiles q on q.user_id = x.user_id
    where s.id = p_seccion and q.es_demo is not true
  ) then
    raise exception 'No cambié nada: en las secciones de esa docente hay alguien que no es de demostración, y quien prueba lo vería en la sala.';
  end if;
  delete from privado.simulado_cuentas where true;
  insert into privado.simulado_cuentas (numero, user_id, seccion_id)
  select row_number() over (order by e.correo), e.user_id, p_seccion from (
    select m.correo, m.user_id from public.matriculas m
    join public.perfiles p on p.user_id = m.user_id and p.es_demo and p.rol = 'alumno'
    where m.seccion_id = p_seccion
      and not exists (select 1 from auth.identities i where i.user_id = m.user_id and i.provider = 'google')
    order by m.correo desc limit 6
  ) e;
  if (select count(*) from privado.simulados) <> 6 then
    raise exception 'No cambié nada: la sección tiene que ser de demostración, con su docente y al menos 6 alumnos de demostración.';
  end if;
  -- El nombre de ejemplo es el mismo que muestra la sala.
  perform set_config('request.jwt.claim.sub', (select s.docente_id::text from public.secciones s where s.id = p_seccion), true);
  perform public.alias_de_alumnos((select array_agg(x.correo) from privado.simulados x), p_seccion);
  return 'Listo: 6 alumnos simulados.';
end;
$$;

-- Igual que privado.es_equipo(), con las dos listas: esta sesión entró con Google y todas sus identidades de Google están en ellas.
create function privado.es_probador()
returns boolean
language sql stable security definer set search_path to ''
as $$
  select coalesce(
    t.claims -> 'amr' @> '[{"method": "oauth"}]'
    and t.claims -> 'app_metadata' -> 'providers' @> '["google"]'
    and t.claims -> 'app_metadata' -> 'providers' <@ '["google", "email"]'
    and exists (
      select 1 from auth.identities i left join privado.probadores e on e.correo = lower(btrim(i.identity_data ->> 'email'))
      where i.user_id = (select auth.uid()) and i.provider = 'google'
      having bool_and(e.correo is not null)
    ), false)
  from (select nullif(current_setting('request.jwt.claims', true), '')::jsonb as claims) t;
$$;

create function privado.exigir_probador()
returns void
language plpgsql stable security definer set search_path to ''
as $$
begin
  if not privado.es_probador() then
    raise exception 'no probador' using errcode = '42501';
  end if;
end;
$$;

-- «desarrollador», «probador» o null.
create function public.simulado_acceso()
returns text
language sql stable security definer set search_path to ''
as $$ select case when privado.es_equipo() then 'desarrollador' when privado.es_probador() then 'probador' end; $$;

-- La cuenta que el servidor va a abrir: del 1 al 6, un alumno; 0, la docente de su sección.
create function public.simulado_cuenta(p_numero integer)
returns table (user_id uuid, nombre text)
language plpgsql stable security definer set search_path to ''
as $$
begin
  perform privado.exigir_probador();
  return query
  select case p_numero when 0 then s.docente_id else s.user_id end,
    case when p_numero <> 0 then coalesce(a.nombre || ' ' || a.apellido, 'Alumno ' || s.numero) end
  from privado.simulados s left join public.alias_alumno a on a.correo = s.correo
  where s.numero = p_numero or p_numero = 0
  order by s.numero limit 1;
end;
$$;

create function public.simulados_resumen()
returns table (numero integer, nombre text, ultima timestamptz, conversaciones bigint, practicas bigint, quizzes bigint, prueba text)
language plpgsql stable security definer set search_path to ''
as $$
begin
  perform privado.exigir_probador();
  return query
  select s.numero, coalesce(a.nombre || ' ' || a.apellido, 'Alumno ' || s.numero),
    greatest(t.ultima, p.ultima, q.ultima, f.ultima, i.actualizado), t.total, p.total, q.total,
    case when i.entregado is not null then 'entregada' when i.id is not null then 'empezada' else 'sin empezar' end
  from privado.simulados s
  left join public.alias_alumno a on a.correo = s.correo
  cross join lateral (select count(distinct x.id) as total, max(y.creado) as ultima
    from public.sesiones x join public.turnos y on y.sesion_id = x.id where x.user_id = s.user_id) t
  cross join lateral (select count(*) as total, max(x.actualizado) as ultima from public.practicas x where x.user_id = s.user_id) p
  cross join lateral (select count(*) as total, max(x.actualizado) as ultima from public.quiz_intentos x where x.user_id = s.user_id) q
  cross join lateral (select max(x.creado) as ultima from public.foto_metricas x where x.user_id = s.user_id) f
  left join public.prueba_intentos i on i.user_id = s.user_id and i.momento = 'entrada'
  order by s.numero;
end;
$$;

-- Lo que se conversó con ese alumno simulado: los 1000 mensajes más recientes, del más nuevo al más antiguo.
create function public.simulado_hilo(p_numero integer)
returns table (sesion_id uuid, turno_id uuid, rol text, texto text, creado timestamptz)
language plpgsql stable security definer set search_path to ''
as $$
begin
  perform privado.exigir_probador();
  return query
  select t.sesion_id, t.id, t.rol, t.texto_anonimizado, t.creado
  from privado.simulados s join public.sesiones x on x.user_id = s.user_id join public.turnos t on t.sesion_id = x.id
  where s.numero = p_numero
  order by t.creado desc, t.id desc limit 1000;
end;
$$;

-- Todo lo que cuelga de esa cuenta, menos la cuenta, el perfil, la matrícula, su nombre de ejemplo y su número. Con los turnos y
-- la prueba se van las marcas del equipo y las decisiones. Si aparece una tabla nueva con user_id, falla supabase/tests/pruebas_equipo.sql.
create function privado.simulado_vaciar(p_usuario uuid)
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
end;
$$;

create function public.simulado_reiniciar(p_numero integer)
returns void
language plpgsql security definer set search_path to ''
as $$
declare
  cuenta uuid;
begin
  perform privado.exigir_probador();
  select s.user_id into cuenta from privado.simulados s where s.numero = p_numero;
  if cuenta is null then
    raise exception 'sin alumno';
  end if;
  -- De a uno: dos reinicios cruzados se trabarían entre sí.
  perform pg_advisory_xact_lock(5, 0);
  perform privado.simulado_vaciar(cuenta);
end;
$$;

create function public.simulado_reiniciar_todos()
returns void
language plpgsql security definer set search_path to ''
as $$
begin
  if not privado.es_equipo() then
    raise exception 'no equipo' using errcode = '42501';
  end if;
  perform pg_advisory_xact_lock(5, 0);
  perform privado.simulado_vaciar(s.user_id) from privado.simulados s;
end;
$$;

-- Lo que haga un probador con su propia cuenta es ensayo. Mismas columnas que en 20261224200000.
create or replace view privado.equipo_cuentas as
select a.user_id, a.numero,
  p.es_demo or p.rol = 'docente' or exists (
    select 1 from auth.identities i join privado.probadores e on e.correo = lower(btrim(i.identity_data ->> 'email'))
    where i.user_id = a.user_id and i.provider = 'google'
  ) as ensayo
from privado.equipo_alumnos a join public.perfiles p on p.user_id = a.user_id;

-- Igual que en 20261224100000, salvo que un probador que está en la lista de la clase entra como ensayo. No deja entrar a nadie más.
create or replace function privado.prueba_entra_como(p_usuario uuid, p_momento text)
returns text
language sql stable set search_path to ''
as $$
  select case
    when p.es_demo or p.rol = 'docente'
      or exists (select 1 from unnest(c.ensayo_correos) e where lower(btrim(e)) = lower(btrim(u.email))) then 'ensayo'
    when exists (
      select 1 from public.matriculas m where m.seccion_id = c.seccion_id and m.correo = lower(btrim(u.email))
    ) then case when exists (
      select 1 from auth.identities i join privado.probadores e on e.correo = lower(btrim(i.identity_data ->> 'email'))
      where i.user_id = u.id and i.provider = 'google'
    ) then 'ensayo' else 'alumno' end
  end
  from auth.users u
  join public.prueba_config c on c.momento = p_momento
  left join public.perfiles p on p.user_id = u.id
  where u.id = p_usuario;
$$;

revoke all on function privado.simulados_elegir(uuid), privado.es_probador(), privado.exigir_probador(), privado.simulado_vaciar(uuid),
  public.simulado_acceso(), public.simulado_cuenta(integer), public.simulados_resumen(), public.simulado_hilo(integer),
  public.simulado_reiniciar(integer), public.simulado_reiniciar_todos()
  from public, anon, authenticated, service_role;
grant execute on function public.simulado_acceso(), public.simulado_cuenta(integer), public.simulados_resumen(),
  public.simulado_hilo(integer), public.simulado_reiniciar(integer), public.simulado_reiniciar_todos()
  to authenticated;

notify pgrst, 'reload schema';
commit;

-- El nombre y el código que ve el equipo en /desarrollador: de dónde salen y quién los obtiene.
-- Ejecutar con un rol de administración en una base de pruebas, tras las migraciones. Cuentas, nombres y códigos inventados.
begin;

create function pg_temp.comprobar(condicion boolean, caso text)
returns void language plpgsql as $$
begin
  if condicion is distinct from true then
    raise exception 'Fallo: %', caso;
  end if;
end;
$$;

create function pg_temp.entra(cuenta text)
returns void language plpgsql as $$
begin
  perform set_config('request.jwt.claim.sub', md5(cuenta)::uuid::text, true);
  perform set_config('request.jwt.claims', format(
    '{"sub": "%s", "role": "authenticated", "amr": [{"method": "oauth", "timestamp": 1}], "app_metadata": {"provider": "google", "providers": ["google"]}}',
    md5(cuenta)::uuid), true);
end;
$$;

insert into auth.users (id, email)
select md5(n)::uuid, n || '@alum.up.edu.pe' from unnest(array['nd-lista', 'nd-google', 'nd-nada', 'nd-doble', 'nd-docente', 'nd-equipo', 'nd-probador']) n;
insert into auth.identities (user_id, provider, identity_data)
select md5(n)::uuid, 'google', jsonb_build_object('email', n || '@alum.up.edu.pe', 'full_name', nombre)
from (values ('nd-lista', 'Google De Lista'), ('nd-google', 'Solo Google'), ('nd-doble', 'Google Doble'), ('nd-equipo', 'Equipo Uno'), ('nd-docente', 'Docente Supuesta'), ('nd-probador', 'Probador Supuesto')) v(n, nombre);
insert into privado.equipo_correo (correo) values ('nd-equipo@alum.up.edu.pe');
update public.perfiles set rol = 'docente' where user_id = md5('nd-docente')::uuid;
update public.perfiles set es_demo = true where user_id = md5('nd-probador')::uuid;
insert into public.cursos (id, nombre, version_material, fin_semestre) values (md5('nd-curso')::uuid, 'Curso inventado', 'x', current_date);
insert into public.secciones (id, curso_id, nombre, docente_id)
select md5(s)::uuid, md5('nd-curso')::uuid, s, md5('nd-docente')::uuid from unnest(array['nd-a', 'nd-b']) s;

create function pg_temp.vistos() returns text[] language sql as $$
  select array_agg(concat_ws('|', split_part(correo, '@', 1), coalesce(nombre, '-'), coalesce(codigo, '-'), alumno is not null) order by correo)
  from public.centro_alumnos() where correo like 'nd-%' and not ensayo
$$;

-- ---------- Sin lista ----------
select pg_temp.entra('nd-equipo');
set local role authenticated;
select pg_temp.comprobar(pg_temp.vistos() = array['nd-doble|Google Doble|-|t', 'nd-google|Solo Google|-|t', 'nd-lista|Google De Lista|-|t', 'nd-nada|-|-|t'], 'sin lista, el nombre de Google y ningún código');
reset role;

-- ---------- Con la lista, sin ningún otro paso ----------
select pg_temp.comprobar((select bool_and(resultado like 'guardado%') from privado.cargar_lista(md5('nd-a')::uuid::text,
  E'nd-lista@alum.up.edu.pe\t20270001\tAna De Lista\nnd-nada@alum.up.edu.pe\t20270002\t\nnd-sin-cuenta@alum.up.edu.pe\t20270003\tBeto Por Entrar\nnd-doble@alum.up.edu.pe\t20270004\tNombre En A')), 'carga la lista');
insert into public.matriculas (seccion_id, correo) values (md5('nd-b')::uuid, 'nd-doble@alum.up.edu.pe'), (md5('nd-b')::uuid, 'nd-sin-cuenta@alum.up.edu.pe');
set local role authenticated;
select pg_temp.comprobar(pg_temp.vistos() = array['nd-doble|Nombre En A|20270004|t', 'nd-google|Solo Google|-|t', 'nd-lista|Ana De Lista|20270001|t', 'nd-nada|-|20270002|t',
  'nd-sin-cuenta|Beto Por Entrar|20270003|f'], 'manda la lista, nadie sale dos veces y también está quien todavía no entra');
select pg_temp.comprobar((select bool_and((d ->> 'nombre', d ->> 'codigo', d ->> 'correo') is not distinct from (a.nombre, a.codigo, a.correo)) and count(*) = 4
  from public.centro_alumnos() a, public.centro_alumno(a.alumno) d where a.correo like 'nd-%' and not a.ensayo and a.alumno is not null), 'la página de cada uno dice lo mismo que la lista');
reset role;
-- La docente de la sección ve lo mismo.
select pg_temp.comprobar((select (nombre, codigo) = ('Ana De Lista', '20270001') from public.sala_docente_nombres(md5('nd-docente')::uuid, array['nd-lista@alum.up.edu.pe'])), 'la sala docente dice lo mismo');

-- ---------- Quién no puede ----------
do $$
declare
  cuenta text;
  rol text;
  o text;
begin
  foreach cuenta in array array['nd-lista', 'nd-docente', 'nd-probador', 'nadie'] loop
    perform pg_temp.entra(cuenta);
    foreach rol in array array['authenticated', 'anon', 'service_role'] loop
      foreach o in array array['select * from public.centro_alumnos()', 'select public.centro_alumno(1)', 'select * from privado.centro_personas()'] loop
        execute format('set local role %I', rol);
        begin
          execute o;
          raise exception 'Fallo: % entra como % a: %', cuenta, rol, o;
        exception when insufficient_privilege then null;
        end;
        reset role;
      end loop;
    end loop;
  end loop;
end;
$$;
rollback;

-- ---------- Deshacer y volver a aplicar ----------
create temp table antes as select md5(prosrc) as cuerpo, proacl::text as permisos from pg_proc where oid = 'privado.centro_personas()'::regprocedure;
\ir ../rollback/20261226110000_nombres_desarrollador.sql
do $$
begin
  if (select prosrc like '%identidad_alumno%' or proacl::text is distinct from (select permisos from antes) from pg_proc where oid = 'privado.centro_personas()'::regprocedure) then
    raise exception 'Fallo: el rollback no devolvió la función anterior, cerrada a todos';
  end if;
end;
$$;
\ir ../migrations/20261226110000_nombres_desarrollador.sql
do $$
begin
  if (select (md5(prosrc), proacl::text) is distinct from (select (cuerpo, permisos) from antes) from pg_proc where oid = 'privado.centro_personas()'::regprocedure) then
    raise exception 'Fallo: al volver a aplicar cambió la función';
  end if;
end;
$$;
select 'Nombres en /desarrollador: OK' as resultado;

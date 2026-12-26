-- Barrido del catálogo: cubre lo que se agregue en migraciones futuras sin prueba propia.
-- Falla si una tabla de public no tiene RLS, o si anon puede ejecutar una función de public
-- que no esté en la lista de permitidas. Ejecutar con un rol de administración tras las migraciones.
begin;

-- Funciones que anon puede ejecutar a propósito: agregar aquí, con su firma
-- exacta (como la muestra regprocedure) y un motivo, solo si de verdad debe ser pública.
create temp table funciones_anon_permitidas (firma text primary key, motivo text not null);
insert into funciones_anon_permitidas values
  ('exigir_inscrito()', 'la API la ejecuta antes de cada pedido con el rol de ese pedido; no devuelve nada');

do $$
declare
  faltan text;
begin
  select string_agg(c.relname, ', ' order by c.relname) into faltan
  from pg_class c
  join pg_namespace n on n.oid = c.relnamespace
  where n.nspname = 'public'
    and c.relkind in ('r', 'p')
    and not c.relrowsecurity;
  if faltan is not null then
    raise exception 'Fallo: tablas de public sin RLS: %', faltan;
  end if;
end;
$$;

do $$
declare
  abiertas text;
begin
  select string_agg(p.oid::regprocedure::text, ', ' order by p.oid::regprocedure::text) into abiertas
  from pg_proc p
  join pg_namespace n on n.oid = p.pronamespace
  where n.nspname = 'public'
    and has_function_privilege('anon', p.oid, 'execute')
    and p.oid::regprocedure::text not in (select firma from funciones_anon_permitidas);
  if abiertas is not null then
    raise exception 'Fallo: anon puede ejecutar funciones de public: %', abiertas;
  end if;
end;
$$;

rollback;

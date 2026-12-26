-- Deshace 20261226100000_docente_nombres.sql. Antes hay que volver a publicar la página anterior, y va antes que el rollback de 20261225120000.
-- La página anterior vuelve a inventar nombres. La lista ya cargada se conserva: las columnas nombre y codigo se quedan, y nada las lee.
begin;
set local lock_timeout = '5s';

drop function public.sala_docente_nombres(uuid, text[], uuid);
drop function privado.identidad_alumno(text, uuid, uuid);
drop function privado.cargar_lista(text, text);

-- La de 20261208130000, sin cambios.
create or replace function public.alias_de_alumnos(p_correos text[], p_seccion uuid default null)
returns table (correo text, nombre text, apellido text, codigo text)
language plpgsql
security definer
set search_path to ''
as $alias$
declare
  crudo text;
  limpio text;
  nuevo text;
  intento integer;
  nombres text[] := array[
    'Ana', 'Luis', 'María', 'José', 'Carmen', 'Pedro', 'Lucía', 'Jorge', 'Rosa', 'Diego',
    'Andrea', 'Miguel', 'Valeria', 'Carlos', 'Camila', 'Juan', 'Sofía', 'Ricardo', 'Elena', 'Andrés',
    'Paula', 'Fernando', 'Daniela', 'Hugo', 'Gabriela', 'Martín', 'Alejandra', 'Sergio', 'Patricia', 'Raúl',
    'Claudia', 'Óscar', 'Natalia', 'Emilio', 'Verónica', 'Iván', 'Teresa', 'Bruno', 'Fiorella', 'César'
  ];
  apellidos text[] := array[
    'Quispe', 'Rojas', 'García', 'Flores', 'Vargas', 'Torres', 'Díaz', 'Ramos', 'Castillo', 'Mendoza',
    'Herrera', 'Silva', 'Castro', 'Romero', 'Aguilar', 'Chávez', 'Peña', 'Núñez', 'Medina', 'Vega',
    'Salazar', 'Paredes', 'Delgado', 'Cruz', 'Morales', 'Ortiz', 'Guerrero', 'Ríos', 'Soto', 'Cabrera',
    'León', 'Campos', 'Espinoza', 'Valdez', 'Ponce', 'Navarro', 'Ibarra', 'Fuentes', 'Benavides', 'Palacios'
  ];
begin
  if not privado.es_docente() then
    raise exception 'no docente';
  end if;
  if coalesce(array_length(p_correos, 1), 0) > 2000 then
    raise exception 'demasiados correos';
  end if;

  foreach crudo in array coalesce(p_correos, '{}') loop
    limpio := lower(btrim(crudo));
    if limpio is null or position('@' in limpio) < 2 then
      continue;
    end if;
    if not exists (
      select 1
      from auth.users u
      join public.sesiones s on s.user_id = u.id
      where lower(btrim(u.email)) = limpio
        and s.de_docente = false
        and privado.docente_ve_alumno(s.user_id, s.curso_id, p_seccion)
    ) and not exists (
      select 1
      from public.matriculas m
      join public.secciones sec on sec.id = m.seccion_id
      where m.correo = limpio
        and sec.docente_id = (select auth.uid())
        and (p_seccion is null or sec.id = p_seccion)
    ) then
      continue;
    end if;
    if exists (select 1 from public.alias_alumno a where a.correo = limpio) then
      continue;
    end if;

    intento := 0;
    while intento < 20 loop
      intento := intento + 1;
      nuevo := '000' || lpad((floor(random() * 1000000))::integer::text, 6, '0');
      begin
        insert into public.alias_alumno (correo, nombre, apellido, codigo)
        values (
          limpio,
          nombres[1 + floor(random() * array_length(nombres, 1))::integer],
          apellidos[1 + floor(random() * array_length(apellidos, 1))::integer],
          nuevo
        );
        exit;
      exception
        when unique_violation then
          if exists (select 1 from public.alias_alumno a where a.correo = limpio) then
            exit;
          end if;
      end;
    end loop;
  end loop;

  return query
  select a.correo, a.nombre, a.apellido, a.codigo
  from public.alias_alumno a
  where a.correo in (
    select lower(btrim(c)) from unnest(coalesce(p_correos, '{}')) as lista(c) where c is not null
  )
  and (
    exists (
      select 1
      from auth.users u
      join public.sesiones s on s.user_id = u.id
      where lower(btrim(u.email)) = a.correo
        and s.de_docente = false
        and privado.docente_ve_alumno(s.user_id, s.curso_id, p_seccion)
    )
    or exists (
      select 1
      from public.matriculas m
      join public.secciones sec on sec.id = m.seccion_id
      where m.correo = a.correo
        and sec.docente_id = (select auth.uid())
        and (p_seccion is null or sec.id = p_seccion)
    )
  );
end;
$alias$;

notify pgrst, 'reload schema';
commit;

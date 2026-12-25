-- La docente ve el nombre y el código de su lista. Sin nombre en la lista, el de la cuenta de Google; sin ninguno, la página pone el correo.
-- Los nombres de ejemplo quedan solo para las cuentas de demostración.
-- Se aplica ANTES de publicar la página. La página ya publicada sigue abriendo; solo deja de inventar nombres a quien no es demostración.
begin;
set local lock_timeout = '5s';

-- La fila la leen quien ya la leía: el propio alumno y la docente de la sección (matriculas_visibles).
alter table public.matriculas
  add column if not exists nombre text check (nombre = btrim(nombre) and length(nombre) between 1 and 200),
  add column if not exists codigo text check (codigo ~ '^[A-Za-z0-9-]{1,20}$');

-- Como en 20261208130000, pero solo con cuentas de demostración: a un alumno real ya no se le asigna ni se le devuelve un nombre inventado.
create or replace function public.alias_de_alumnos(p_correos text[], p_seccion uuid default null)
returns table (correo text, nombre text, apellido text, codigo text)
language plpgsql security definer set search_path to ''
as $$
declare
  demos text[];
  limpio text;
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
  select array_agg(distinct m.correo) into demos
  from public.matriculas m
  join public.secciones s on s.id = m.seccion_id
  join public.perfiles p on p.user_id = m.user_id and p.es_demo
  where s.docente_id = (select auth.uid()) and (p_seccion is null or s.id = p_seccion)
    and m.correo in (select lower(btrim(c)) from unnest(p_correos) c);

  foreach limpio in array coalesce(demos, '{}') loop
    intento := 0;
    while intento < 20 and not exists (select 1 from public.alias_alumno a where a.correo = limpio) loop
      intento := intento + 1;
      insert into public.alias_alumno (correo, nombre, apellido, codigo)
      values (
        limpio,
        nombres[1 + floor(random() * array_length(nombres, 1))::integer],
        apellidos[1 + floor(random() * array_length(apellidos, 1))::integer],
        '000' || lpad(floor(random() * 1000000)::integer::text, 6, '0')
      )
      on conflict do nothing;
    end loop;
  end loop;

  return query select a.correo, a.nombre, a.apellido, a.codigo from public.alias_alumno a where a.correo = any(demos);
end;
$$;

-- Quién es un alumno. El único lugar que lo decide. Con p_docente, solo cuentan las listas de sus secciones; sin él, todas.
-- Si está en varias, manda la de p_seccion. El nombre de Google sale de la identidad, no de user_metadata, que cada cuenta puede cambiar.
create function privado.identidad_alumno(p_correo text, p_docente uuid default null, p_seccion uuid default null)
returns table (user_id uuid, nombre text, codigo text, demo boolean)
language sql stable set search_path to ''
as $$
  select u.id, coalesce(l.nombre, case when p.es_demo then a.nombre || ' ' || a.apellido end, (
    select btrim(coalesce(nullif(btrim(i.identity_data ->> 'full_name'), ''), i.identity_data ->> 'name')) from auth.identities i
    where i.user_id = u.id and i.provider = 'google'
      and btrim(coalesce(nullif(btrim(i.identity_data ->> 'full_name'), ''), i.identity_data ->> 'name')) <> ''
    limit 1
  )), l.codigo, coalesce(p.es_demo, false)
  from (select lower(btrim(p_correo)) as correo) c
  left join auth.users u on lower(btrim(u.email)) = c.correo
  left join public.perfiles p on p.user_id = u.id
  left join public.alias_alumno a on a.correo = c.correo
  cross join lateral (
    select (array_agg(m.nombre order by (s.id = p_seccion) desc, s.id) filter (where m.nombre is not null))[1] as nombre,
      (array_agg(m.codigo order by (s.id = p_seccion) desc, s.id) filter (where m.codigo is not null))[1] as codigo
    from public.matriculas m join public.secciones s on s.id = m.seccion_id
    where m.correo = c.correo and (p_docente is null or s.docente_id = p_docente)
  ) l;
$$;

-- Los alumnos de esa docente que muestra su sala. «alumno» es lo que va en la dirección de la ficha.
create function public.sala_docente_nombres(p_docente uuid, p_correos text[], p_seccion uuid default null)
returns table (correo text, alumno uuid, nombre text, codigo text, demo boolean)
language plpgsql security definer set search_path to ''
as $$
begin
  perform set_config('request.jwt.claim.sub', coalesce(p_docente::text, ''), true);
  -- Rechaza a quien no es docente y da un nombre de ejemplo a las cuentas de demostración que no tienen.
  perform public.alias_de_alumnos(p_correos, p_seccion);
  return query
  select v.correo, i.user_id, i.nombre, i.codigo, i.demo
  from (
    select distinct m.correo from public.matriculas m join public.secciones s on s.id = m.seccion_id
    where s.docente_id = p_docente and (p_seccion is null or s.id = p_seccion)
      and m.correo in (select lower(btrim(c)) from unnest(p_correos) c)
  ) v cross join lateral privado.identidad_alumno(v.correo, p_docente, p_seccion) i;
end;
$$;

-- Carga la lista pegada en SQL Editor: un alumno por línea, con correo, código y nombre. Si algo está mal no guarda nada y devuelve esas
-- líneas con el motivo. No da error a propósito: Postgres copiaría la lista entera en sus registros.
create function privado.cargar_lista(p_seccion text, p_lista text)
returns table (linea bigint, correo text, codigo text, nombre text, resultado text)
language plpgsql set search_path to ''
as $$
#variable_conflict use_column
declare
  filas jsonb;
begin
  p_seccion := lower(btrim(p_seccion));
  if not exists (select 1 from public.secciones s where s.id::text = p_seccion) then
    return query select null::bigint, null::text, null::text, null::text, 'NO SE GUARDÓ NADA: esa sección no existe'::text;
    return;
  end if;

  with leidas as (
    -- Excel y Word pegan espacios que no se ven, comillas y tildes en dos piezas.
    select n, regexp_match(btrim(translate(normalize(t, NFC), U&'\00A0\0009\000D"\200B\FEFF', '   '), ' ,;'),
      '^([^\s,;]+@[^\s,;]+)(?:[\s,;]+([A-Za-z0-9-]*[0-9][A-Za-z0-9-]*))?(?:[\s,;]+(.*))?$') as p
    from regexp_split_to_table(p_lista, '\n') with ordinality x(t, n)
    where translate(t, U&' ,;"\00A0\0009\000D\200B\FEFF', '') <> ''
  ), campos as (
    select n, lower(p[1]) as correo, p[2] as codigo, nullif(btrim(regexp_replace(p[3], '\s+', ' ', 'g')), '') as nombre from leidas
  ), revisadas as (
    select c.*, case
      when c.correo is null then 'la línea no empieza con un correo'
      when c.correo ~ '[^a-z0-9._%+@-]' then 'el correo tiene un carácter raro: escríbelo a mano'
      when c.correo !~ '^[a-z0-9._%+-]+@(alum\.)?up\.edu\.pe$' then 'el correo no es de la universidad'
      when count(*) over (partition by c.correo) > 1 then 'el correo está repetido'
      when c.nombre ~ '[0-9@]' then 'el nombre lleva números o @: el orden es correo, código y nombre'
      -- Con rangos y no con [[:alpha:]], que según el idioma de la base no reconoce las tildes.
      when c.nombre !~ '^[A-Za-z\u00C0-\u00D6\u00D8-\u00F6\u00F8-\u024F\u1E00-\u1EFF]' then 'el nombre no empieza con una letra: si falta el código, deja vacío su lugar'
      when length(c.nombre) > 200 then 'el nombre es demasiado largo'
      when length(c.codigo) > 20 then 'el código es demasiado largo'
      when c.codigo is not null and count(*) over (partition by lower(c.codigo)) > 1 then 'el código está repetido'
    end as mal
    from campos c
  )
  select jsonb_agg(to_jsonb(r)) into filas from revisadas r;

  if filas is null then
    return query select null::bigint, null::text, null::text, null::text, 'NO SE GUARDÓ NADA: la lista está vacía'::text;
    return;
  end if;
  if exists (select 1 from jsonb_array_elements(filas) f where f ->> 'mal' is not null) then
    return query select (f ->> 'n')::bigint, f ->> 'correo', f ->> 'codigo', f ->> 'nombre', 'NO SE GUARDÓ NADA: ' || (f ->> 'mal')
    from jsonb_array_elements(filas) f where f ->> 'mal' is not null order by 1;
    return;
  end if;

  insert into public.matriculas as m (seccion_id, correo, codigo, nombre)
  select p_seccion::uuid, f ->> 'correo', f ->> 'codigo', f ->> 'nombre' from jsonb_array_elements(filas) f
  -- Lo que esta vez viene vacío no borra lo que ya había.
  on conflict (seccion_id, correo) do update
    set codigo = coalesce(excluded.codigo, m.codigo), nombre = coalesce(excluded.nombre, m.nombre);

  return query
  select (f ->> 'n')::bigint, m.correo, m.codigo, m.nombre, 'guardado' || case
    when m.codigo is null and m.nombre is null then ', sin código ni nombre'
    when m.codigo is null then ', sin código' when m.nombre is null then ', sin nombre' else '' end || case
    when exists (select 1 from public.matriculas o where lower(o.codigo) = lower(m.codigo) and o.correo <> m.correo)
    then ', pero ese código ya lo tiene otro correo' else '' end || case
    when exists (select 1 from public.matriculas o where o.correo = m.correo and o.seccion_id <> m.seccion_id and lower(o.nombre) <> lower(m.nombre))
    then ', pero ese correo ya está en otra sección con otro nombre' else '' end
  from jsonb_array_elements(filas) f join public.matriculas m on m.seccion_id = p_seccion::uuid and m.correo = f ->> 'correo'
  order by 1;
-- Tampoco un fallo que nadie previó, ni el límite de tiempo. No se copia el mensaje de Postgres: puede llevar datos de la lista.
exception when others or query_canceled then
  return query select null::bigint, null::text, null::text, null::text,
    'NO SE GUARDÓ NADA: hubo un fallo inesperado (' || sqlstate || '). Repite la consulta y, si vuelve a salir, pasa ese código al equipo';
end;
$$;

revoke all on function privado.identidad_alumno(text, uuid, uuid), privado.cargar_lista(text, text),
  public.sala_docente_nombres(uuid, text[], uuid) from public, anon, authenticated, service_role;
grant execute on function public.sala_docente_nombres(uuid, text[], uuid) to service_role;

notify pgrst, 'reload schema';
commit;

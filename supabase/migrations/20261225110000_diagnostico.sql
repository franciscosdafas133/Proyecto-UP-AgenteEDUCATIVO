-- Resultados de la prueba de entrada y de salida (/desarrollador/diagnostico). Las claves entran aquí, en una tabla de
-- «privado» que nadie lee directo: solo el equipo, por las dos funciones de abajo. prueba_formas sigue sin admitirlas.
begin;
-- La llave hacia prueba_intentos pide un bloqueo breve: si la tabla está ocupada, falla en vez de frenar la prueba.
set local lock_timeout = '5s';

create table privado.prueba_claves (
  momento text not null check (momento in ('entrada', 'salida')),
  forma text not null check (forma in ('A', 'B')),
  version text not null,
  -- Las preguntas con que se cargaron: si las de la base cambian, aunque sea con la misma versión, estas claves ya no valen.
  preguntas jsonb not null,
  contenido jsonb not null,
  primary key (momento, forma, version)
);

-- Lo que decidió una persona sobre una respuesta escrita o un error del párrafo. Lo que escribió el alumno no se toca.
-- «if not exists»: el rollback conserva las decisiones, y así se puede volver a aplicar.
create table if not exists privado.prueba_decisiones (
  intento_id uuid not null references public.prueba_intentos (id) on delete cascade,
  -- El id de la pregunta, o «parrafo:» y el id del error.
  item text not null,
  acierto boolean not null,
  quien uuid references auth.users (id) on delete set null,
  cuando timestamptz not null,
  primary key (intento_id, item)
);
create index if not exists prueba_decisiones_quien on privado.prueba_decisiones (quien);

alter table privado.prueba_claves enable row level security;
alter table privado.prueba_decisiones enable row level security;
revoke all on privado.prueba_claves, privado.prueba_decisiones from public, anon, authenticated, service_role;

-- La llama el archivo SQL de claves que escribe cargar_prueba_entrada.py y que ejecuta una persona. Cada forma trae también
-- sus preguntas: si no son exactamente las que hay en la base, las claves son de otra prueba y no entra ninguna.
create function privado.prueba_cargar_claves(p_momento text, p_formas jsonb)
returns text
language plpgsql set search_path to ''
as $$
declare
  f jsonb;
begin
  if (select array_agg(x ->> 'forma' order by x ->> 'forma') from jsonb_array_elements(p_formas) x)
    is distinct from array['A', 'B'] then
    raise exception 'Tienen que venir las claves de las formas A y B.';
  end if;
  for f in select x from jsonb_array_elements(p_formas) x loop
    if not exists (
      select 1 from public.prueba_formas p
      where p.momento = p_momento and p.forma = f ->> 'forma' and p.version = f ->> 'version' and p.contenido = f -> 'preguntas'
    ) then
      raise exception 'No cargué ninguna clave: las preguntas de la forma % que hay en la base no son las de estos archivos.', f ->> 'forma'
        using hint = 'Carga primero las preguntas, o usa los mismos archivos con que se cargaron (ver workflow/formato-prueba-entrada.md).';
    end if;
    insert into privado.prueba_claves (momento, forma, version, preguntas, contenido)
    values (p_momento, f ->> 'forma', f ->> 'version', f -> 'preguntas', f -> 'claves')
    on conflict (momento, forma, version) do update set preguntas = excluded.preguntas, contenido = excluded.contenido;
  end loop;
  return format('Claves de la prueba de %s cargadas.', p_momento);
end;
$$;

-- Todo lo que necesita la página, en un solo objeto. Incluye a los inscritos que no entraron y a quien dio la prueba y ya no
-- está en la lista. «ensayo»: demostración, docente o equipo, igual que al entrar a la prueba.
create function public.diagnostico_leer(p_momento text)
returns jsonb
language plpgsql security definer set search_path to ''
as $$
begin
  perform privado.equipo_entrar();
  return (
    select jsonb_build_object(
      'activa', c.activa,
      'formas', (select coalesce(jsonb_agg(jsonb_build_object('forma', f.forma, 'version', f.version, 'contenido', f.contenido,
          'claves', k.contenido) order by f.forma), '[]')
        from public.prueba_formas f left join privado.prueba_claves k
          on k.momento = f.momento and k.forma = f.forma and k.version = f.version and k.preguntas = f.contenido
        where f.momento = c.momento),
      'personas', (select coalesce(jsonb_agg(jsonb_build_object(
          'numero', a.numero, 'nombre', g.nombre, 'correo', m.correo, 'inscrito', m.inscrito,
          'ingreso', u.last_sign_in_at is not null,
          'ensayo', coalesce(i.de_prueba, privado.prueba_entra_como(u.id, c.momento) = 'ensayo', false),
          'intento', case when i.id is not null then jsonb_build_object(
            'id', i.id, 'forma', i.forma, 'version', i.forma_version, 'respuestas', i.respuestas, 'posicion', i.posicion,
            'empezado', i.empezado, 'actualizado', i.actualizado, 'entregado', i.entregado,
            'decisiones', (select coalesce(jsonb_agg(jsonb_build_object('item', d.item, 'acierto', d.acierto, 'cuando', d.cuando,
                'quien', coalesce(q.nombre, y.email))), '[]')
              from privado.prueba_decisiones d
              left join auth.users y on y.id = d.quien
              left join lateral (select x.identity_data ->> 'full_name' as nombre from auth.identities x
                where x.user_id = d.quien and x.provider = 'google' limit 1) q on true
              where d.intento_id = i.id)
          ) end) order by a.numero, m.correo), '[]')
        from (
          select x.correo, bool_or(x.inscrito) as inscrito from (
            select y.correo, true as inscrito from public.matriculas y where y.seccion_id = c.seccion_id
            union all
            select lower(btrim(v.email)), false from public.prueba_intentos x join auth.users v on v.id = x.user_id
            where x.momento = c.momento
          ) x group by x.correo
        ) m
        left join auth.users u on lower(btrim(u.email)) = m.correo
        left join privado.equipo_alumnos a on a.user_id = u.id
        left join lateral (select x.identity_data ->> 'full_name' as nombre from auth.identities x
          where x.user_id = u.id and x.provider = 'google' limit 1) g on true
        left join public.prueba_intentos i on i.momento = c.momento and i.user_id = u.id)
    )
    from public.prueba_config c where c.momento = p_momento
  );
end;
$$;

-- Guarda lo que decidió una persona; con «acierto» en null lo deshace. Cada decisión trae la hora de la que tenía a la vista:
-- si otra persona la cambió mientras tanto, no se guarda nada. Las de marcar no se deciden: se corrigen solas.
create function public.diagnostico_decidir(p_intento uuid, p_decisiones jsonb)
returns void
language plpgsql security definer set search_path to ''
as $$
declare
  claves jsonb;
  d jsonb;
begin
  if not privado.es_equipo() then
    raise exception 'no equipo' using errcode = '42501';
  end if;
  -- La fila queda tomada: dos personas que deciden a la vez pasan de una en una.
  perform 1 from public.prueba_intentos i where i.id = p_intento and i.entregado is not null for update;
  if not found then
    raise exception 'sin entrega';
  end if;
  select k.contenido into claves from privado.prueba_claves k
    join public.prueba_formas f on f.momento = k.momento and f.forma = k.forma and f.version = k.version and f.contenido = k.preguntas
    join public.prueba_intentos i on i.momento = k.momento and i.forma = k.forma and i.forma_version = k.version
  where i.id = p_intento;
  for d in select x from jsonb_array_elements(p_decisiones) x loop
    if not exists (
      select 1 from jsonb_array_elements(claves -> 'preguntas') p where p ->> 'tipo' = 'texto' and p ->> 'id' = d ->> 'item'
      union all
      select 1 from jsonb_array_elements(claves -> 'parrafo' -> 'errores') e where 'parrafo:' || (e ->> 'id') = d ->> 'item'
    ) then
      raise exception 'no se decide';
    end if;
    if (select x.cuando from privado.prueba_decisiones x where x.intento_id = p_intento and x.item = d ->> 'item')
      is distinct from (d ->> 'visto')::timestamptz then
      raise exception 'cambio' using errcode = 'PT409';
    end if;
    if (d ->> 'acierto') is null then
      delete from privado.prueba_decisiones x where x.intento_id = p_intento and x.item = d ->> 'item';
    else
      insert into privado.prueba_decisiones (intento_id, item, acierto, quien, cuando)
      values (p_intento, d ->> 'item', (d ->> 'acierto')::boolean, (select auth.uid()), clock_timestamp())
      on conflict (intento_id, item) do update
        set acierto = excluded.acierto, quien = excluded.quien, cuando = excluded.cuando;
    end if;
  end loop;
end;
$$;

revoke all on function privado.prueba_cargar_claves(text, jsonb), public.diagnostico_leer(text),
  public.diagnostico_decidir(uuid, jsonb) from public, anon, authenticated, service_role;
grant execute on function public.diagnostico_leer(text), public.diagnostico_decidir(uuid, jsonb) to authenticated;

notify pgrst, 'reload schema';
commit;

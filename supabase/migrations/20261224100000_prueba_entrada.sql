-- Prueba de entrada y encuesta de hábitos (/prueba). Sirve igual para la de salida: el momento es un dato.
-- Las tablas no se abren a nadie: el servidor (service_role) pasa solo por las tres funciones prueba_*, que reciben
-- al alumno que ya identificó. Las preguntas llegan sin claves (cargar_prueba_entrada.py) y una regla lo exige aquí.
begin;
-- Las llaves hacia auth.users piden un bloqueo breve: si la tabla está ocupada, falla en vez de frenar los ingresos.
set local lock_timeout = '5s';

-- El contenido que se guarda no puede traer nada que ayude a responder ni que diga cómo se corrige.
create function privado.prueba_sin_claves(p_contenido jsonb)
returns boolean
language sql immutable set search_path to ''
as $$
  select jsonb_typeof(p_contenido) = 'object' and p_contenido::text
    !~* '"(clave|claves|porque|errores|correccion|fragmento|contenido|unidad|puntos)"\s*:';
$$;

create table public.prueba_config (
  momento text primary key check (momento in ('entrada', 'salida')),
  activa boolean not null default false,
  -- sha256(sal + ':' + código en mayúsculas, solo letras y números). El código no se guarda.
  codigo_sal text not null check (length(codigo_sal) >= 16),
  codigo_hash text not null check (codigo_hash ~ '^[0-9a-f]{64}$'),
  -- Solo entra quien está en la lista (matriculas) de esta sección, o el equipo, que entra como ensayo.
  seccion_id uuid not null references public.secciones (id),
  ensayo_correos text[] not null default '{}',
  encuesta jsonb not null check (privado.prueba_sin_claves(encuesta)),
  encuesta_version text not null
);
create unique index prueba_config_una_activa on public.prueba_config (activa) where activa;

create table public.prueba_formas (
  momento text not null references public.prueba_config (momento),
  forma text not null check (forma in ('A', 'B')),
  version text not null,
  contenido jsonb not null check (privado.prueba_sin_claves(contenido)),
  primary key (momento, forma)
);

create table public.prueba_intentos (
  id uuid primary key default gen_random_uuid(),
  momento text not null,
  user_id uuid not null references auth.users (id) on delete cascade,
  forma text not null,
  forma_version text not null,
  encuesta_version text not null,
  -- Tal como las escribió el alumno: {"preguntas": {id: respuesta}, "parrafo": texto o null}
  respuestas jsonb not null default '{"preguntas": {}, "parrafo": null}'
    check (jsonb_typeof(respuestas) = 'object' and octet_length(respuestas::text) <= 200000),
  -- La encuesta va aparte y después de entregar la prueba: {id: respuesta}
  encuesta jsonb not null default '{}' check (jsonb_typeof(encuesta) = 'object' and octet_length(encuesta::text) <= 50000),
  -- Pantalla, versión, pestaña y paso son de la parte que está en curso: la prueba o, ya entregada, la encuesta.
  posicion integer not null default 0 check (posicion >= 0),
  version integer not null default 1,
  -- La pestaña que guardó por última vez y su número de guardado: así se reconoce un guardado atrasado.
  editor uuid,
  paso integer not null default 0,
  -- El último número de cada pestaña que guardó. Un equipo que se vuelve a abrir ve aquí si lo suyo ya había llegado.
  pasos jsonb not null default '{}',
  empezado timestamptz not null default now(),
  actualizado timestamptz not null default now(),
  entregado timestamptz,
  encuesta_entregada timestamptz,
  de_prueba boolean not null,
  unique (momento, user_id),
  foreign key (momento, forma) references public.prueba_formas (momento, forma),
  check (encuesta_entregada is null or entregado is not null)
);
create index prueba_intentos_usuario on public.prueba_intentos (user_id);

create table public.prueba_codigos_fallidos (
  id bigint generated always as identity primary key,
  user_id uuid not null references auth.users (id) on delete cascade,
  creado timestamptz not null default now()
);
create index prueba_codigos_fallidos_usuario on public.prueba_codigos_fallidos (user_id, creado);

alter table public.prueba_config enable row level security;
alter table public.prueba_formas enable row level security;
alter table public.prueba_intentos enable row level security;
alter table public.prueba_codigos_fallidos enable row level security;
revoke all on public.prueba_config, public.prueba_formas, public.prueba_intentos, public.prueba_codigos_fallidos
  from public, anon, authenticated, service_role;
revoke all on sequence public.prueba_codigos_fallidos_id_seq from public, anon, authenticated, service_role;

create function privado.prueba_resumen_codigo(p_sal text, p_codigo text)
returns text
language sql immutable set search_path to ''
as $$
  select encode(sha256(convert_to(
    p_sal || ':' || upper(regexp_replace(coalesce(p_codigo, ''), '[^A-Za-z0-9]', '', 'g')), 'UTF8')), 'hex');
$$;

-- «ensayo» (demostración, docente o correo del equipo), «alumno» (está en la lista) o null (no entra).
create function privado.prueba_entra_como(p_usuario uuid, p_momento text)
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

-- Lo que ve el alumno. Con p_id se busca ese intento aunque la prueba ya esté cerrada: quien empezó puede guardar
-- y entregar. La encuesta sigue abierta para quien entregó. Nunca devuelve la letra de la forma.
create function public.prueba_estado(p_usuario uuid, p_id uuid default null)
returns jsonb
language plpgsql stable security definer set search_path to ''
as $$
declare
  actual text;
  i public.prueba_intentos;
begin
  if p_id is null then
    select c.momento into actual from public.prueba_config c where c.activa;
    -- Con todo cerrado vale su último intento: puede quedarle la encuesta.
    select * into i from public.prueba_intentos x
    where x.user_id = p_usuario and (actual is null or x.momento = actual)
    order by x.empezado desc limit 1;
    if actual is null and i.entregado is null then
      return jsonb_build_object('estado', 'cerrada', 'guardada', i.id is not null);
    end if;
  else
    select * into i from public.prueba_intentos x where x.id = p_id and x.user_id = p_usuario;
    if not found then
      return jsonb_build_object('estado', 'sin_prueba');
    end if;
  end if;
  if i.id is null then
    if privado.prueba_entra_como(p_usuario, actual) is null then
      return jsonb_build_object('estado', 'fuera_de_lista',
        'correo', (select coalesce(u.email, '') from auth.users u where u.id = p_usuario));
    end if;
    return jsonb_build_object('estado', 'codigo', 'momento', actual);
  elsif i.entregado is null then
    return (
      select jsonb_build_object('estado', 'en_curso', 'momento', i.momento, 'id', i.id, 'version', i.version,
        'editor', i.editor, 'paso', i.paso, 'pasos', i.pasos, 'posicion', i.posicion, 'respuestas', i.respuestas, 'forma', f.contenido)
      from public.prueba_formas f where f.momento = i.momento and f.forma = i.forma
    );
  elsif i.encuesta_entregada is null then
    return (
      select jsonb_build_object('estado', 'encuesta', 'momento', i.momento, 'id', i.id, 'version', i.version,
        'editor', i.editor, 'paso', i.paso, 'pasos', i.pasos, 'posicion', i.posicion, 'respuestas', i.encuesta, 'encuesta', c.encuesta)
      from public.prueba_config c where c.momento = i.momento
    );
  end if;
  return jsonb_build_object('estado', 'terminada', 'momento', i.momento);
end;
$$;

-- Entra con el código del aula y recibe su forma. El límite es por alumno, no por dirección de red: toda la clase
-- sale por la misma.
create function public.prueba_entrar(p_usuario uuid, p_codigo text)
returns jsonb
language plpgsql security definer set search_path to ''
as $$
declare
  tope constant integer := 10;
  ventana constant interval := interval '10 minutes';
  c public.prueba_config;
  fallidos integer;
  primero timestamptz;
  estado jsonb;
  ensayo boolean;
  elegida text;
begin
  -- Un pedido a la vez por alumno: ni dos pestañas crean dos pruebas ni una ráfaga se salta el límite.
  perform pg_advisory_xact_lock(3, hashtext(p_usuario::text));
  estado := public.prueba_estado(p_usuario);
  if estado ->> 'estado' <> 'codigo' then
    return estado;
  end if;
  select * into c from public.prueba_config x where x.momento = estado ->> 'momento';

  delete from public.prueba_codigos_fallidos x where x.user_id = p_usuario and x.creado <= now() - ventana;
  select count(*)::integer, min(x.creado) into fallidos, primero
  from public.prueba_codigos_fallidos x where x.user_id = p_usuario;
  if fallidos >= tope then
    return jsonb_build_object('estado', 'espera',
      'segundos', greatest(1, ceil(extract(epoch from primero + ventana - now())))::integer);
  end if;
  if c.codigo_hash is distinct from privado.prueba_resumen_codigo(c.codigo_sal, p_codigo) then
    insert into public.prueba_codigos_fallidos (user_id) values (p_usuario);
    return jsonb_build_object('estado', 'codigo_incorrecto');
  end if;

  -- El reparto va de uno en uno: la fila queda tomada hasta que el intento se guarda, así que cada quien
  -- cuenta también a los que entraron justo antes. En empate decide la suerte.
  select * into c from public.prueba_config x where x.momento = c.momento and x.activa for update;
  if not found then
    return public.prueba_estado(p_usuario);
  end if;
  ensayo := privado.prueba_entra_como(p_usuario, c.momento) = 'ensayo';
  select f.forma into elegida
  from public.prueba_formas f
  left join public.prueba_intentos i
    on i.momento = f.momento and i.forma = f.forma and i.de_prueba = ensayo
  where f.momento = c.momento
  group by f.forma order by count(i.id), random() limit 1;

  insert into public.prueba_intentos (momento, user_id, forma, forma_version, encuesta_version, de_prueba)
  select c.momento, p_usuario, f.forma, f.version, c.encuesta_version, ensayo
  from public.prueba_formas f where f.momento = c.momento and f.forma = elegida;
  return public.prueba_estado(p_usuario);
end;
$$;

-- Guarda el avance o entrega la prueba o la encuesta, con la fila tomada. Lo entregado no cambia más.
-- Que esté completa lo revisa la ruta, que es la única que llama aquí, con el contenido que devuelve prueba_estado.
-- Se acepta si nadie guardó después de lo que esta pestaña leyó (misma versión), o si lo último lo guardó esta misma
-- pestaña con un número menor (la respuesta se perdió en el camino). Todo lo demás llegó tarde.
create function public.prueba_guardar(
  p_usuario uuid, p_id uuid, p_parte text, p_version integer, p_editor uuid, p_paso integer,
  p_respuestas jsonb, p_posicion integer, p_entregar boolean default false
)
returns jsonb
language plpgsql security definer set search_path to ''
as $$
declare
  i public.prueba_intentos;
begin
  select * into i from public.prueba_intentos x where x.id = p_id and x.user_id = p_usuario for update;
  if not found or p_parte is null or p_parte not in ('prueba', 'encuesta')
    or (p_parte = 'encuesta' and i.entregado is null) then
    return jsonb_build_object('estado', 'sin_prueba');
  elsif (case p_parte when 'prueba' then i.entregado else i.encuesta_entregada end) is not null then
    return jsonb_build_object('estado', 'entregada');
  elsif i.editor = p_editor and p_paso <= i.paso then
    return jsonb_build_object('estado', 'atrasado', 'version', i.version, 'editor', i.editor, 'paso', i.paso);
  elsif i.editor is distinct from p_editor and p_version is distinct from i.version then
    return jsonb_build_object('estado', 'conflicto', 'version', i.version, 'editor', i.editor, 'paso', i.paso);
  end if;
  update public.prueba_intentos x set
    respuestas = case p_parte when 'prueba' then p_respuestas else x.respuestas end,
    encuesta = case p_parte when 'encuesta' then p_respuestas else x.encuesta end,
    entregado = case when p_parte = 'prueba' and p_entregar then now() else x.entregado end,
    encuesta_entregada = case when p_parte = 'encuesta' and p_entregar then now() end,
    -- La encuesta empieza por su primera parte.
    posicion = case when p_parte = 'prueba' and p_entregar then 0 else p_posicion end,
    -- shortcut: pasados unos 300 ingresos empieza de cero; solo volvería a salir un aviso de más en un equipo viejo.
    pasos = case when octet_length(x.pasos::text) > 15000 then '{}' else x.pasos end || jsonb_build_object(p_editor, p_paso),
    version = i.version + 1, editor = p_editor, paso = p_paso, actualizado = now()
  where x.id = i.id;
  return jsonb_build_object('estado', case when p_entregar then 'entregada' else 'guardado' end, 'version', i.version + 1);
end;
$$;

-- La llama el archivo SQL que escribe cargar_prueba_entrada.py y que ejecuta una persona. La prueba queda cerrada:
-- se abre a mano (workflow/formato-prueba-entrada.md).
create function privado.prueba_cargar(
  p_momento text, p_seccion uuid, p_ensayo text[], p_sal text, p_hash text, p_formas jsonb, p_encuesta jsonb
)
returns text
language plpgsql set search_path to ''
as $$
begin
  perform 1 from public.prueba_config c where c.momento = p_momento for update;
  if exists (select 1 from public.prueba_intentos i where i.momento = p_momento) then
    raise exception 'Ya hay pruebas de % empezadas: cambiar las preguntas ahora las dañaría.', p_momento
      using hint = 'Si solo son ensayos, bórralos antes (ver workflow/formato-prueba-entrada.md).';
  end if;
  if (select array_agg(f ->> 'forma' order by f ->> 'forma') from jsonb_array_elements(p_formas) f)
    is distinct from array['A', 'B'] then
    raise exception 'Tienen que venir las formas A y B.';
  end if;
  insert into public.prueba_config as c
    (momento, codigo_sal, codigo_hash, seccion_id, ensayo_correos, encuesta, encuesta_version)
  values (p_momento, p_sal, p_hash, p_seccion, p_ensayo, p_encuesta - 'version', p_encuesta ->> 'version')
  on conflict (momento) do update set activa = false, codigo_sal = excluded.codigo_sal, codigo_hash = excluded.codigo_hash,
    seccion_id = excluded.seccion_id, ensayo_correos = excluded.ensayo_correos,
    encuesta = excluded.encuesta, encuesta_version = excluded.encuesta_version;
  insert into public.prueba_formas (momento, forma, version, contenido)
  select p_momento, f ->> 'forma', f ->> 'version', f - 'forma' - 'version' from jsonb_array_elements(p_formas) f
  on conflict (momento, forma) do update set version = excluded.version, contenido = excluded.contenido;
  return format('Prueba de %s cargada y cerrada. Ábrela cuando empiece la clase.', p_momento);
end;
$$;

-- Lo que mira el equipo desde el editor SQL. Horas de Lima. Incluye a quien empezó y ya no está en la lista.
create view privado.prueba_clase as
select c.momento, m.correo,
  case
    when i.de_prueba then 'ensayo'
    when i.entregado is not null then 'entregó'
    when i.id is not null then 'empezó'
    when u.last_sign_in_at is not null then 'ingresó'
    else 'no entró'
  end as situacion,
  i.forma, i.empezado at time zone 'America/Lima' as empezado, i.entregado at time zone 'America/Lima' as entregado,
  case
    when i.encuesta_entregada is not null then 'entregada'
    when i.encuesta <> '{}' then 'a medias'
    when i.entregado is not null then 'sin empezar'
  end as encuesta
from public.prueba_config c
cross join lateral (
  select y.correo from public.matriculas y where y.seccion_id = c.seccion_id
  union
  select lower(btrim(v.email)) from public.prueba_intentos x join auth.users v on v.id = x.user_id
  where x.momento = c.momento and not x.de_prueba
) m
left join auth.users u on lower(btrim(u.email)) = m.correo
left join public.prueba_intentos i on i.momento = c.momento and i.user_id = u.id;

create view privado.prueba_ensayos as
select i.id, i.momento, lower(u.email) as correo, i.empezado at time zone 'America/Lima' as empezado,
  i.entregado at time zone 'America/Lima' as entregado,
  exists (
    select 1 from public.prueba_config c join public.matriculas m on m.seccion_id = c.seccion_id
    where c.momento = i.momento and m.correo = lower(btrim(u.email))
  ) as en_la_lista
from public.prueba_intentos i join auth.users u on u.id = i.user_id
where i.de_prueba;

-- Borra solo ensayos, y solo si son tantos como vio en la consulta quien lo pide. Quien está en la lista de la clase
-- no se borra aunque figure como ensayo: puede ser un alumno anotado por error entre los correos del equipo.
create function privado.prueba_borrar_ensayos(p_momento text, p_cuantos integer)
returns text
language plpgsql set search_path to ''
as $$
declare
  borrados integer;
begin
  delete from public.prueba_intentos i using privado.prueba_ensayos e
  where i.id = e.id and i.de_prueba and e.momento = p_momento and not e.en_la_lista;
  get diagnostics borrados = row_count;
  if borrados is distinct from p_cuantos then
    raise exception 'No borré nada: hay % ensayos por borrar y pediste %. Mira otra vez la consulta de ensayos.', borrados, p_cuantos;
  end if;
  return format('Borré %s ensayos.', borrados);
end;
$$;

revoke all on privado.prueba_clase, privado.prueba_ensayos from public, anon, authenticated, service_role;
revoke all on function privado.prueba_sin_claves(jsonb), privado.prueba_resumen_codigo(text, text),
  privado.prueba_entra_como(uuid, text), privado.prueba_borrar_ensayos(text, integer),
  privado.prueba_cargar(text, uuid, text[], text, text, jsonb, jsonb)
  from public, anon, authenticated, service_role;
revoke all on function public.prueba_estado(uuid, uuid), public.prueba_entrar(uuid, text),
  public.prueba_guardar(uuid, uuid, text, integer, uuid, integer, jsonb, integer, boolean)
  from public, anon, authenticated;
grant execute on function public.prueba_estado(uuid, uuid), public.prueba_entrar(uuid, text),
  public.prueba_guardar(uuid, uuid, text, integer, uuid, integer, jsonb, integer, boolean)
  to service_role;

commit;

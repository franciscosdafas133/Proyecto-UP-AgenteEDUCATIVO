-- Ejecutar en la base local migrada con psql -v ON_ERROR_STOP=1 -f.
begin;

insert into auth.users (id, email) values
  ('00000000-0000-4000-8000-000000000014', 'pr14-local@alum.up.edu.pe'),
  ('00000000-0000-4000-8000-000000000015', 'otro-pr14-local@alum.up.edu.pe');

set local role authenticated;
set local request.jwt.claim.sub = '00000000-0000-4000-8000-000000000014';
set local request.jwt.claim.role = 'authenticated';

do $$
declare
  alumno constant uuid := '00000000-0000-4000-8000-000000000014';
  otro constant uuid := '00000000-0000-4000-8000-000000000015';
  sesion constant uuid := '00000000-0000-4000-8000-000000000024';
  curso uuid;
begin
  if (select count(*) from public.perfiles) <> 1
     or not exists (select 1 from public.perfiles where user_id = alumno and rol = 'alumno' and not es_demo) then
    raise exception 'No se obtuvo solo el perfil propio tras el alta';
  end if;
  raise notice 'Alta → perfil propio de alumno: OK';

  update public.perfiles
  set consentimiento_en = now(), consentimiento_version = 'pr14-local'
  where user_id = alumno;
  if not found then
    raise exception 'No se pudo guardar el consentimiento propio';
  end if;
  update public.perfiles set consentimiento_en = now() where user_id = otro;
  if found then
    raise exception 'Se pudo actualizar el consentimiento ajeno';
  end if;

  select id into strict curso from public.cursos where nombre = 'Nivelación en Lenguaje';
  insert into public.sesiones (id, user_id, curso_id, de_docente, de_demo)
  values (sesion, alumno, curso, false, false);
  if not exists (select 1 from public.sesiones where id = sesion) then
    raise exception 'No se pudo leer la sesión creada';
  end if;
  begin
    insert into public.sesiones (user_id, curso_id) values (otro, curso);
    raise exception 'Se pudo crear una sesión ajena';
  exception when insufficient_privilege then
    null;
  end;
  raise notice 'Consentimiento propio y sesión de chat: OK';

  begin
    perform public.guardar_prueba(sesion, '{"intento":"directo"}');
    raise exception 'La RPC anterior permitió escribir';
  exception when insufficient_privilege then
    raise notice 'RPC anterior rechazada para authenticated: SQLSTATE %', sqlstate;
  end;
  begin
    perform public.guardar_prueba_servidor(sesion, alumno, '{"intento":"directo"}');
    raise exception 'La RPC de servidor permitió escribir como alumno';
  exception when insufficient_privilege then
    raise notice 'RPC de servidor rechazada para authenticated: SQLSTATE %', sqlstate;
  end;
  begin
    insert into public.pruebas (sesion_id, estado) values (sesion, '{}');
    raise exception 'La tabla permitió escritura directa';
  exception when insufficient_privilege then
    raise notice 'Escritura directa rechazada para authenticated: SQLSTATE %', sqlstate;
  end;
end;
$$;

set local role service_role;

do $$
declare
  alumno constant uuid := '00000000-0000-4000-8000-000000000014';
  otro constant uuid := '00000000-0000-4000-8000-000000000015';
  sesion constant uuid := '00000000-0000-4000-8000-000000000024';
begin
  begin
    perform public.guardar_prueba_servidor(sesion, otro, '{}');
    raise exception 'Se aceptó una sesión ajena' using errcode = 'XX000';
  exception when raise_exception then
    if sqlerrm <> 'sesion ajena' then raise; end if;
  end;
  begin
    perform public.guardar_prueba_servidor(sesion, alumno, '[]');
    raise exception 'Se aceptó un estado inválido';
  exception when invalid_parameter_value then
    null;
  end;
  perform public.guardar_prueba_servidor(sesion, alumno, '{"paso":1}');
  perform public.guardar_prueba_servidor(sesion, alumno, '{"paso":2}', 1);
  begin
    perform public.guardar_prueba_servidor(sesion, alumno, '{"paso":3}', 1);
    raise exception 'Se aceptó una versión vencida' using errcode = 'XX000';
  exception when raise_exception then
    if sqlerrm <> 'version en conflicto' then raise; end if;
  end;
  raise notice 'Guardado por service_role, validación y control de versión: OK';
end;
$$;

set local role authenticated;

do $$
declare
  sesion constant uuid := '00000000-0000-4000-8000-000000000024';
begin
  if public.leer_prueba(sesion) is distinct from '{"estado":{"paso":2},"version":2}'::jsonb then
    raise exception 'El alumno no pudo leer su prueba guardada';
  end if;
  perform set_config('request.jwt.claim.sub', '00000000-0000-4000-8000-000000000015', true);
  if public.leer_prueba(sesion) is not null then
    raise exception 'Se pudo leer la prueba ajena';
  end if;
  raise notice 'Lectura del avance propio y aislamiento del ajeno: OK';
end;
$$;

rollback;

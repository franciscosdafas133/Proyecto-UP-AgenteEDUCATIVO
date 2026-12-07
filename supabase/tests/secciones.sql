-- Ejecutar con un rol de administración en una base de pruebas, tras las migraciones.
-- Las cuentas y los datos de este escenario se revierten al terminar.
begin;

create function pg_temp.comprobar(condicion boolean, caso text)
returns void language plpgsql as $$
begin
  if condicion is distinct from true then
    raise exception 'Fallo: %', caso;
  end if;
end;
$$;

create temp table claves (nombre text primary key, id uuid);
insert into claves
select nombre, md5('pr02-' || nombre)::uuid
from unnest(array['curso', 'otro curso', 'docente', 'otro docente', 'sin autorizar', 'pendiente',
  'A', 'B', 'C', 'ajena', 'a01-sesion', 'b01-sesion', 'c01-sesion', 'ajena-sesion', 'curso-sesion', 'a02-sesion']) nombre;
grant select on claves to authenticated;

insert into public.cursos (id, nombre, version_material, fin_semestre)
select id, nombre, 'pr02', current_date from claves where nombre in ('curso', 'otro curso');

insert into privado.docentes_correo(email) values (' pr02.docente@up.edu.pe ');
insert into auth.users (id, email)
select id, 'pr02.' || replace(nombre, ' ', '.') || '@up.edu.pe'
from claves where nombre in ('docente', 'otro docente', 'sin autorizar');
insert into public.perfiles (user_id, rol)
select id, 'docente' from claves where nombre in ('docente', 'otro docente', 'sin autorizar')
on conflict do nothing;
select pg_temp.comprobar((select rol = 'alumno' from public.perfiles p join claves c on c.id = p.user_id where c.nombre = 'sin autorizar'), 'el dominio no concede el rol');
select pg_temp.comprobar((select rol = 'docente' from public.perfiles p join claves c on c.id = p.user_id where c.nombre = 'docente'), 'docente autorizado por correo');
update public.perfiles set rol = 'docente' where user_id = (select id from claves where nombre = 'otro docente');

insert into public.secciones (id, curso_id, nombre, docente_id)
select id, (select id from claves where nombre = 'curso'), nombre,
  (select d.id from claves d where d.nombre = case when c.nombre = 'ajena' then 'otro docente' else 'docente' end)
from claves c where nombre in ('A', 'B', 'C', 'ajena');

create temp table alumnos as
select s.id as seccion_id, format('pr02.%s%s@alum.up.edu.pe', lower(s.nombre), lpad(i::text, 2, '0')) as correo
from claves s cross join generate_series(1, 30) i where s.nombre in ('A', 'B', 'C');

-- La sección A se carga antes del alta, B y C después.
insert into public.matriculas (seccion_id, correo)
select seccion_id, ' ' || upper(correo) || ' ' from alumnos where correo like 'pr02.a%';
select pg_temp.comprobar((select count(*) = 30 and count(user_id) = 0 from public.matriculas where seccion_id = (select id from claves where nombre = 'A')), 'matrículas pendientes normalizadas');

insert into auth.users (id, email)
select md5(correo)::uuid, correo from alumnos
union all select md5('pr02.ajeno@alum.up.edu.pe')::uuid, 'pr02.ajeno@alum.up.edu.pe';
insert into public.perfiles (user_id)
select md5(correo)::uuid from alumnos union all select md5('pr02.ajeno@alum.up.edu.pe')::uuid
on conflict do nothing;
insert into public.matriculas (seccion_id, correo)
select seccion_id, correo from alumnos where correo not like 'pr02.a%'
union all select id, 'pr02.ajeno@alum.up.edu.pe' from claves where nombre = 'ajena';

update public.matriculas set user_id = null where correo = 'pr02.a01@alum.up.edu.pe';
update auth.users set last_sign_in_at = now() where email = 'pr02.a01@alum.up.edu.pe';
select pg_temp.comprobar((select user_id = md5(correo)::uuid from public.matriculas where correo = 'pr02.a01@alum.up.edu.pe'), 'se enlaza al ingresar');

update auth.users set email = 'pr02.alterno@alum.up.edu.pe' where email = 'pr02.a30@alum.up.edu.pe';
select pg_temp.comprobar((select user_id is null from public.matriculas where correo = 'pr02.a30@alum.up.edu.pe'), 'se desvincula al cambiar el correo');
update auth.users set email = 'pr02.a30@alum.up.edu.pe' where email = 'pr02.alterno@alum.up.edu.pe';

insert into public.sesiones (id, curso_id, user_id)
select c.id, k.id, md5('pr02.' || a.correo || '@alum.up.edu.pe')::uuid
from (values ('a01-sesion', 'a01', 'curso'), ('a02-sesion', 'a02', 'curso'), ('b01-sesion', 'b01', 'curso'),
  ('c01-sesion', 'c01', 'curso'), ('ajena-sesion', 'ajeno', 'curso'), ('curso-sesion', 'a01', 'otro curso')) a(sesion, correo, curso)
join claves c on c.nombre = a.sesion join claves k on k.nombre = a.curso;
insert into public.turnos (id, sesion_id, rol, texto_anonimizado)
select id, id, 'user', nombre from claves where nombre like '%-sesion';
insert into public.etiquetas (turno_id) select id from claves where nombre like '%-sesion';
insert into public.pruebas (sesion_id, estado) select id, '{}' from claves where nombre like '%-sesion';
insert into public.practica_bancos (id, curso_id, tema, huella, contenido)
select id, id, 'tema', 'pr02', '{}' from claves where nombre in ('curso', 'otro curso');
insert into public.practicas (id, curso_id, banco_id, tema, estado, user_id)
select s.id, s.curso_id, s.curso_id, 'tema', '{}', s.user_id from public.sesiones s join claves c on c.id = s.id where c.nombre like '%-sesion';
insert into public.practica_eventos (practica_id, fase, accion)
select id, 'inicio', 'inicio' from claves where nombre like '%-sesion';
insert into public.quiz_intentos (user_id, curso_id, titulo, estado, terminado)
select s.user_id, s.curso_id, 'Quiz', '{"resultados":[{"tema":"tema","formato":"corto","tipoError":"error","puntos":0,"maximo":1}]}', true
from public.sesiones s join claves c on c.id = s.id where c.nombre like '%-sesion';
insert into public.foto_metricas (user_id, curso_id, comprobante, estado, errores)
select s.user_id, s.curso_id, s.id::text, 'corregida', '[{"tema":"tema","tipo":"error"}]'
from public.sesiones s join claves c on c.id = s.id where c.nombre like '%-sesion';
insert into public.foto_metricas (comprobante, estado, errores) values ('histórica', 'corregida', '[{"tema":"tema","tipo":"error"}]');

set local role authenticated;
select set_config('request.jwt.claim.sub', (select id::text from claves where nombre = 'docente'), true);
select pg_temp.comprobar((select count(*) = 3 from public.secciones), 'el docente solo ve A, B y C');
select pg_temp.comprobar((select count(*) = 90 and count(user_id) = 90 from public.matriculas), 'el docente ve sus 90 alumnos y todos están vinculados');
select pg_temp.comprobar((select count(*) = 4 from public.turnos_docente()), 'firma original: turnos de todas las propias');
select pg_temp.comprobar((select count(*) = 2 from public.turnos_docente(p_seccion => (select id from claves where nombre = 'A'))), 'turnos filtrados en SQL');
select pg_temp.comprobar((select count(*) = 1 from public.pruebas_docente((select id from claves where nombre = 'B'))), 'pruebas filtradas');
select pg_temp.comprobar((select count(*) = 1 from public.practicas_docente(p_seccion => (select id from claves where nombre = 'C'))), 'práctica filtrada');
select pg_temp.comprobar((select sum(presentados) = 2 from public.quiz_practico_docente(p_seccion => (select id from claves where nombre = 'A'))), 'quiz filtrado antes de agregar');
select pg_temp.comprobar((select count(*) = 2 from public.activos_quiz_docente(p_seccion => (select id from claves where nombre = 'A'))), 'activos del quiz filtrados por sección');
select pg_temp.comprobar((select count(*) = 4 from public.pruebas_docente()), 'firma sin sección: pruebas de todas las propias');
select pg_temp.comprobar((select sum(total) = 2 from public.fotos_docente((select id from claves where nombre = 'A'))), 'fotos filtradas antes de agregar');
select pg_temp.comprobar((select sum(total) = 4 from public.foto_errores_docente()), 'errores de foto excluyen históricas, ajenas y otro curso');
select pg_temp.comprobar((select count(*) = 1 from public.conversaciones_docente((select id from claves where nombre = 'B'))), 'listado de conversaciones filtrado');
select pg_temp.comprobar((select count(*) = 0 from public.turnos_docente(p_seccion => (select id from claves where nombre = 'ajena'))), 'una sección ajena no devuelve turnos');
select pg_temp.comprobar((select count(*) = 0 from public.hilo_docente((select id from claves where nombre = 'ajena-sesion'))), 'un enlace directo a un alumno ajeno no devuelve texto');
select pg_temp.comprobar((select count(*) = 0 from public.hilo_docente(p_seccion => (select id from claves where nombre = 'B'), p_sesion => (select id from claves where nombre = 'a01-sesion'))), 'un enlace de otra sección propia queda filtrado');
select pg_temp.comprobar((select count(*) = 1 from public.hilo_docente((select id from claves where nombre = 'a01-sesion'))), 'el hilo del alumno propio sigue accesible');
select pg_temp.comprobar(not has_function_privilege('public.usuarios_para_listas(text[])', 'execute'), 'la búsqueda administrativa no es pública');

do $$
begin
  perform public.validar_etiqueta((select id from claves where nombre = 'a01-sesion'), true);
  begin
    perform public.validar_etiqueta((select id from claves where nombre = 'ajena-sesion'), true);
    raise exception 'se pudo validar un turno ajeno';
  exception when raise_exception then
    if sqlerrm <> 'sin etiqueta' then raise; end if;
  end;
end;
$$;

select set_config('request.jwt.claim.sub', (select id::text from claves where nombre = 'otro docente'), true);
select pg_temp.comprobar((select count(*) = 1 and min(nombre) = 'ajena' from public.secciones), 'el segundo docente solo ve su propia sección');
select pg_temp.comprobar((select count(*) = 1 and min(alumno) = 'pr02.ajeno@alum.up.edu.pe' from public.turnos_docente()), 'el segundo docente solo ve a su alumno');

select set_config('request.jwt.claim.sub', md5('pr02.a01@alum.up.edu.pe')::uuid::text, true);
select pg_temp.comprobar((select count(*) = 0 from public.secciones), 'el alumno no accede al listado de secciones docentes');
select pg_temp.comprobar((select count(*) = 1 and min(correo) = 'pr02.a01@alum.up.edu.pe' from public.matriculas), 'el alumno solo ve su matrícula');
do $$
begin
  perform public.turnos_docente();
  raise exception 'un alumno pudo consultar el panel';
exception when raise_exception then
  if sqlerrm <> 'no docente' then raise; end if;
end;
$$;

reset role;
select 'Secciones, matrículas y RPC del docente: OK' as resultado;
rollback;

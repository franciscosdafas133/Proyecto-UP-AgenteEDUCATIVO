-- Tarea 0.5. Corrige sesiones de docentes que quedaron con de_docente = false.
-- Criterio: el user_id tiene perfiles.rol = 'docente'. No toca otras sesiones.
-- Ejecutado el 2026-12-02 en el proyecto pluma-academica (producción).

begin;

select s.id, s.de_docente
from public.sesiones s
join public.perfiles p on p.user_id = s.user_id
where p.rol = 'docente'
  and s.de_docente = false;

update public.sesiones s
set de_docente = true
from public.perfiles p
where p.user_id = s.user_id
  and p.rol = 'docente'
  and s.de_docente = false;

select count(*) as por_corregir
from public.sesiones s
join public.perfiles p on p.user_id = s.user_id
where p.rol = 'docente'
  and s.de_docente = false;

commit;

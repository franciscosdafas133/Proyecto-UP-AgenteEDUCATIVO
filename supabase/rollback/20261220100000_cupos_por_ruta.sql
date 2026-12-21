-- Deshace 20261220100000_cupos_por_ruta.sql. Las fotos que quedaron en 'revisando'
-- vuelven a 'pendiente' para que la restricción anterior las acepte.

drop function if exists public.reservar_uso_ruta(text);
drop table if exists public.uso_ruta;
drop table if exists public.cupos_ruta;

update public.foto_metricas set estado = 'pendiente' where estado = 'revisando';

alter table public.foto_metricas drop constraint if exists foto_metricas_estado_check;
alter table public.foto_metricas
  add constraint foto_metricas_estado_check
  check (estado in ('pendiente', 'primera', 'corregida', 'ilegible', 'fallo_lectura'));

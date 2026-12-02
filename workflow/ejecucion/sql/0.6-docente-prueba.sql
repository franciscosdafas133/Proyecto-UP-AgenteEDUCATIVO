-- Alta de la docente de prueba en la lista que usa el trigger actual.
-- Proyecto: pluma-academica. DEC-11. No incluye otros correos.

insert into privado.docentes_correo (email)
select 'prueba@up.edu.pe'
where not exists (
  select 1 from privado.docentes_correo d where lower(d.email) = 'prueba@up.edu.pe'
);

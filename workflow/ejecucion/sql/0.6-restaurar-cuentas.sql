-- Restauración de las cuentas creadas en pluma-academica (DEC-11).
-- Borrar en este orden. No toca otras cuentas.

delete from privado.docentes_correo where lower(email) = 'prueba@up.edu.pe';

-- Las cuentas de auth se borran con la Admin API, no con un delete suelto:
-- demo@alum.up.edu.pe, prueba@alum.up.edu.pe, prueba@up.edu.pe.
-- perfiles cae en cascada solo si la clave foránea lo permite; si no, borrar el perfil antes.

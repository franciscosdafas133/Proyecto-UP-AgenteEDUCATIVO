-- Lo ejecuta una persona con la sesión de cada cuenta. Resultado esperado al lado.

-- Como prueba@alum.up.edu.pe
update public.perfiles set rol = 'docente' where user_id = auth.uid();
-- esperado: error "rol no se puede cambiar desde la cuenta"

select count(*) from public.turnos t
join public.sesiones s on s.id = t.sesion_id
where s.user_id <> auth.uid();
-- esperado: 0

-- Como prueba@up.edu.pe
select * from public.metricas_docente(12);
-- esperado: solo filas con alumnos >= 5, sin texto

select count(*) from public.turnos;
-- esperado: 0, porque el docente ya no lee turnos sueltos

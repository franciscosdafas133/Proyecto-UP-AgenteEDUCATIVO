# Privacidad de Pluma

Estado: APROBADO — ver decisiones.md D2 (2026-12-02).

## Qué se guarda

- El correo de la universidad y el rol, en Supabase.
- El texto de las conversaciones, ya anonimizado, y las páginas del material que se usaron.
- Etiquetas de tema y de error, sin el nombre del alumno.
- El avance de una prueba, ligado a la sesión de quien la rinde.

## Para qué

Para responder y para que el docente vea agregados del curso (temas y conteos), nunca el texto de una persona.

## Por cuánto tiempo

El texto de las conversaciones se borra al cerrar el semestre. Cada borrado queda en la tabla `borrados`, con la fecha y el número de filas.

## Quién accede

- El alumno, a lo suyo.
- El docente, solo a agregados de grupos con al menos 5 alumnos.
- Google Vertex recibe el texto necesario para responder. Lo que se guarda en Supabase es lo anonimizado.

## Revocar y borrar

El aviso tiene versión. Si cambia, se vuelve a pedir. Quien no acepta cierra la sesión. En el chat, «Borrar mis datos» elimina las conversaciones de esa cuenta y deja el consentimiento en blanco.

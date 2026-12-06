# Privacidad de Pluma

Estado: APROBADO — ver decisiones.md D2 (2026-12-02) y DEC-16.

## Qué se guarda

- El correo de la universidad y el rol, en Supabase.
- El texto de las conversaciones, ya anonimizado, y las páginas del material que se usaron.
- Etiquetas de tema y de error, sin el nombre del alumno.
- El avance de una prueba, ligado a la sesión de quien la rinde.
- La práctica paso a paso: cada práctica y sus eventos (fase, acción, nivel de ayuda, resultado y el texto de la respuesta ya anonimizado), ligados a la cuenta.
- El quiz: cada intento con sus preguntas, respuestas anonimizadas y resultados, ligado a la cuenta.
- La foto de un texto a mano: la imagen y su transcripción no se guardan. Solo queda el estado de la carga (leída, ilegible, corregida) y la clasificación de los errores (tema y tipo), con un comprobante que no guarda la cuenta.

## Para qué

Para responder, para que el docente revise las conversaciones guardadas (DEC-16) y para las métricas del curso. Uso solo académico, aprobado por el área de privacidad y el comité de ética de la universidad.

## Por cuánto tiempo

No hay borrado automático al cerrar el semestre (DEC-13). El texto anonimizado se conserva, también el de la práctica y el quiz. El alumno no puede borrarlo (DEC-14). Las ventanas de días del panel docente limitan lo que se consulta, no son plazos de borrado.

## Quién accede

- El alumno, a lo suyo.
- El docente, a la sala de conversaciones guardadas (DEC-16), a los eventos de práctica con el correo del alumno y a las métricas del curso (incluidas las del quiz y las fotos). Un alumno no lee los turnos de otro.
- Google Vertex recibe el texto necesario para responder, las respuestas de práctica y quiz cuando hace falta el modelo para corregirlas y, en la revisión a mano, primero la imagen para transcribirla y después el texto confirmado para revisarlo. Lo que se guarda en Supabase es lo anonimizado.

## Revocar y borrar

Al entrar, el alumno ve un aviso breve («Usamos tus datos para mejorar el servicio.») con un solo botón, «Aceptar». La aceptación queda registrada con la versión del aviso y no vuelve a salir salvo que la versión cambie. Este documento es el detalle de ese aviso. Sin la aceptación vigente, el servidor no responde en el chat, la práctica, el quiz ni la foto. Salir limpia el historial de esa cuenta en el navegador; no borra lo que ya está en la base.

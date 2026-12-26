// Los términos y condiciones: los muestran /privacidad y el aviso (components/Consentimiento.tsx).
// workflow/privacidad.md dice lo mismo: privacidad.test.ts los compara.
// Si cambia lo que el alumno acepta, sube VERSION_AVISO (lib/perfil.ts). privacidad.test.ts guarda la huella
// del texto de cada versión: con una versión nueva se agrega otra.

export const TITULO = "Términos y condiciones";

export const INTRODUCCION =
  "EDÜKA es un tutor con inteligencia artificial para el curso Propedéutico en Lenguaje de la Universidad del Pacífico. Estos términos explican qué ofrece y cómo usarlo.";

// Primero qué es EDÜKA y cómo usarlo; lo de los datos personales va al final.
export const POLITICA: { titulo: string; texto: string }[] = [
  {
    titulo: "Qué es EDÜKA",
    texto:
      "EDÜKA te ayuda a estudiar: responde tus preguntas con el material del curso, te guía paso a paso en los ejercicios, te da quizzes para practicar y revisa tus textos. Es un apoyo para tus clases y no reemplaza a tu docente. Está en una etapa de prueba, así que algunas funciones pueden cambiar.",
  },
  {
    titulo: "Quién puede usarlo",
    texto:
      "Lo usan los alumnos del curso, su docente y el equipo que lo desarrolla. Entras con tu cuenta de la universidad, que es personal: no la prestes ni uses la de otra persona. Lo que se haga con ella queda asociado a ti.",
  },
  {
    titulo: "Cómo usarlo",
    texto:
      "Úsalo para aprender. No presentes como tuyo un texto que escribió EDÜKA ni lo uses durante una evaluación, salvo que tu docente lo permita. No subas contenido ofensivo, ni textos, fotos o datos de otras personas sin su permiso. Tampoco intentes entrar a cuentas ajenas, saltarte los límites de uso, sacar las claves de las preguntas ni hacer que EDÜKA deje de funcionar. Si alguien incumple estas reglas, el equipo puede quitarle el acceso y avisar a su docente.",
  },
  {
    titulo: "Las respuestas pueden tener errores",
    texto:
      "La inteligencia artificial se equivoca. Compara las respuestas, las correcciones y los puntajes con el material del curso y, si tienes dudas, pregúntale a tu docente. Los puntajes de las prácticas y de los quizzes son para que practiques. La nota del curso la pone tu docente.",
  },
  {
    titulo: "Tu contenido y el material del curso",
    texto:
      "Lo que escribes sigue siendo tuyo. Al usar EDÜKA permites que lo guardemos y lo usemos para lo que explican estos términos. El material, las preguntas y las correcciones son para tu estudio: no los publiques ni los vendas.",
  },
  {
    titulo: "Disponibilidad",
    texto:
      "Hay un límite de uso por hora. EDÜKA puede fallar, cambiar o dejar de funcionar por un tiempo. Guarda aparte lo que no quieras perder.",
  },
  {
    titulo: "Cambios en estos términos",
    texto:
      "Si los términos cambian, te pediremos que los aceptes otra vez. Si prefieres no aceptarlos, no podrás usar EDÜKA y puedes salir de tu cuenta desde el aviso que ves al entrar.",
  },
  {
    titulo: "Tus datos personales",
    texto:
      "EDÜKA guarda tu correo, tu nombre y tu sección; tus conversaciones con el tutor; tus respuestas y resultados en las prácticas, los quizzes, las pruebas y las encuestas; los errores que encuentra en tus textos; las sugerencias que nos envíes, con la pantalla y el mensaje o la pregunta a la que se refieren; y registros de cuándo lo usas. Las fotos y los archivos que subes no se guardan, pero sí el texto que contienen, para que EDÜKA pueda seguir corrigiéndolo, y la respuesta del tutor, que puede citar partes de tu texto, y lo que uses como respuesta. La encuesta incluye preguntas sobre tu descanso y tus nervios en los exámenes; en cada una puedes elegir «Prefiero no responder». Evita escribir datos personales, tuyos o de otras personas: un programa intenta quitarlos de tus conversaciones, pero puede fallar. Tu navegador también guarda una copia de tus conversaciones, que se borra al salir de tu cuenta.",
  },
  {
    titulo: "Para qué los usamos",
    texto:
      "Para responderte, guardar tu avance, ayudar a tu docente a ver qué reforzar, medir cuánto avanzas durante el curso y mejorar EDÜKA. No vendemos tus datos ni los usamos para mostrarte publicidad.",
  },
  {
    titulo: "Quién puede verlos",
    texto:
      "Otros alumnos no ven tus datos. Tu docente puede ver tus resultados, qué opciones marcaste y de qué temas preguntas, y saber quién eres. No ve tus conversaciones ni lo que escribes. El equipo de EDÜKA puede leer lo que se guarda, incluidas tus conversaciones. Tus respuestas a la encuesta solo las lee el equipo; tu docente recibe totales del grupo.",
  },
  {
    titulo: "Cuánto tiempo los guardamos y tus derechos",
    texto:
      "Guardamos tus datos hasta seis meses después de que termine el curso, es decir, hasta el 17 de agosto de 2027. Luego los borramos. Los totales del grupo, sin nombres ni correos, pueden conservarse. Según la Ley 29733, Ley de Protección de Datos Personales, puedes pedir que te digamos qué datos tuyos tenemos, que los corrijamos o que los borremos antes, y oponerte a que los usemos. Escribe a jr.mendozaf@up.edu.pe. El responsable de tus datos es la Universidad del Pacífico, Jirón Sánchez Cerro 2141, Jesús María, Lima 15072. Si no quedas conforme con la respuesta, puedes reclamar ante la Autoridad Nacional de Protección de Datos Personales.",
  },
  {
    titulo: "Servicios de otras empresas",
    texto:
      "Para funcionar, EDÜKA usa servicios de otras empresas de tecnología, que pueden procesar tus datos fuera del Perú.",
  },
];

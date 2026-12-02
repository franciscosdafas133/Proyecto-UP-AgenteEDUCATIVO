const NOMBRES = [
  "ana", "luis", "maria", "maría", "jose", "josé", "juan", "carla", "pedro", "lucia", "lucía",
  "diego", "sofia", "sofía", "andres", "andrés", "camila", "miguel", "valeria", "rosa",
];

const TRAS_PRESENTACION = /(?:^|[.!?]\s+|\s)(?:[Mm]e llamo|[Mm]i nombre es|[Ss]oy)\s+([A-ZÁÉÍÓÚÑ][\p{L}'’-]{1,30}(?:\s+[A-ZÁÉÍÓÚÑ][\p{L}'’-]{1,30}){0,3})/gu

export function anonimizar(texto: string): string {
  let salida = texto;
  salida = salida.replace(/[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}/gi, "[correo]");
  salida = salida.replace(TRAS_PRESENTACION, (todo, nombre: string) => todo.replace(nombre, "[nombre]"));
  salida = salida.replace(
    /(?<![\p{L}\p{N}])([\p{L}][\p{L}'’-]*?)(?![\p{L}\p{N}])/gu,
    (palabra) => {
      if (!/^\p{Lu}/u.test(palabra)) return palabra;
      return NOMBRES.includes(palabra.toLocaleLowerCase("es")) ? "[nombre]" : palabra;
    },
  );
  salida = salida.replace(/\b(?:tel[eé]fono|fijo|celular|ll[aá]mame al)\s*:?\s*(?:\+?51[\s-]?)?\d(?:[\s-]?\d){6,8}\b/gi, "[telefono]");
  salida = salida.replace(/\+?(?:51[\s-]?)?9(?:[\s-]?\d){8}\b/g, "[telefono]");
  salida = salida.replace(/\b(?:dni|documento)(?:\s+\p{L}+){0,3}\s*:?\s*\d{2}[.\s]?\d{3}[.\s]?\d{3}\b/giu, "[dni]");
  salida = salida.replace(/\b000\d{6}\b/g, "[codigo]");
  return salida;
}

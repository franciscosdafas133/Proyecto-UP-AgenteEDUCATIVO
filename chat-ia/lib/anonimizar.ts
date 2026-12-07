const NOMBRES = [
  "ana", "luis", "maria", "maría", "jose", "josé", "juan", "carla", "pedro", "lucia", "lucía",
  "diego", "sofia", "sofía", "andres", "andrés", "camila", "miguel", "valeria", "rosa",
];

const TRAS_PRESENTACION = /(?:^|[.!?]\s+|\s)(?:[Mm][Ee] llamo|[Mm]i nombre es|[Ss][Oo][Yy])\s+(\p{Lu}[\p{L}'’-]{1,30}(?:\s+(?:del|de|la|los|las|y)\s+\p{Lu}[\p{L}'’-]{1,30}|\s+\p{Lu}[\p{L}'’-]{1,30}){0,5})/gu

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
  salida = salida.replace(/\b(?:tel[eé]fono|fijo|celular|ll[aá]mame al)(?:\s+\p{L}+){0,4}\s*:?\s*(?:\(\s*0\d\s*\)\s*)?(?:\+?51[\s-]?)?\d(?:[\s-]?\d){6,8}\b/giu, "[telefono]");
  salida = salida.replace(/(?<!\d)\+?(?:51[\s-]?)?9(?:[\s-]?\d){8}(?!\d)/g, "[telefono]");
  salida = salida.replace(/\b(?:dni|documento)(?:\s+\p{L}+\.?){0,3}\s*:?\s*(?:n[º°.]*\s*)?\d{2}[.\s-]?\d{3}[.\s-]?\d{3}\b/giu, "[dni]");
  salida = salida.replace(/\b000\d{6}\b/g, "[codigo]");
  salida = salida.replace(/\b(?:c[oó]digo)\s*:?\s*\d{8}\b/giu, (todo) => todo.replace(/\d{8}$/, "[codigo]"));
  return salida;
}

export function anonimizarDatos(valor: unknown): unknown {
  if (typeof valor === "string") return anonimizar(valor);
  if (Array.isArray(valor)) return valor.map(anonimizarDatos);
  if (valor && typeof valor === "object") {
    return Object.fromEntries(
      Object.entries(valor as Record<string, unknown>).map(([clave, item]) => [clave, anonimizarDatos(item)]),
    );
  }
  return valor;
}

// Los UUID de cada gesto no son datos del alumno. La regex de celular parte un tramo como 9123-45678.
export function anonimizarEstado(estado: unknown): unknown {
  const anonimo = anonimizarDatos(estado);
  if (!estado || typeof estado !== "object" || Array.isArray(estado)) return anonimo;
  if (!anonimo || typeof anonimo !== "object" || Array.isArray(anonimo)) return anonimo;
  const original = estado as Record<string, unknown>;
  if (!("operaciones" in original)) return anonimo;
  return { ...(anonimo as Record<string, unknown>), operaciones: original.operaciones };
}

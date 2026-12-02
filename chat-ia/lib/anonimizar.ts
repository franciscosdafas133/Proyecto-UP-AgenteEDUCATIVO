/** Quita correos, teléfonos y DNI antes de guardar el turno. */
export function anonimizar(texto: string): string {
  return texto
    .replace(/[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}/gi, "[correo]")
    .replace(/\b(?:\+?51[\s-]?)?9\d{8}\b/g, "[telefono]")
    .replace(/\b\d{8}\b/g, "[dni]");
}

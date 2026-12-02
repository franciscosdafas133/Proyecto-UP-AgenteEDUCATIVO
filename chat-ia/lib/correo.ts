export function correoUp(email: string): boolean {
  const limpio = email.trim().toLowerCase();
  if (/\s/.test(limpio)) return false;
  if (limpio.endsWith("@alum.up.edu.pe")) return limpio.length > "@alum.up.edu.pe".length;
  if (limpio.endsWith("@up.edu.pe")) return limpio.length > "@up.edu.pe".length && !limpio.endsWith("@alum.up.edu.pe");
  return false;
}

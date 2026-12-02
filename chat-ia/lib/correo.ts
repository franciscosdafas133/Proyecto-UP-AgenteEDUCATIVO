const DOMINIOS = /@(up\.edu\.pe|alum\.up\.edu\.pe)$/i;

export function correoUp(email: string): boolean {
  return DOMINIOS.test(email.trim());
}

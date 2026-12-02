/** Ruta interna segura para el callback de acceso. */
export function siguienteSeguro(pedido: string | null): string {
  if (!pedido) return "/";
  if (!pedido.startsWith("/")) return "/";
  if (pedido.startsWith("//") || pedido.startsWith("/\\")) return "/";
  if (pedido.includes("\\") || pedido.includes("://")) return "/";
  return pedido;
}

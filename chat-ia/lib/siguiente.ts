/** Ruta interna segura. Se valida el resultado de `new URL`, no la cadena cruda. */
export function siguienteSeguro(pedido: string | null, base = "https://pluma.local"): string {
  if (!pedido) return "/";
  let texto = pedido;
  try {
    texto = decodeURIComponent(pedido);
  } catch {
    return "/";
  }
  let destino: URL;
  try {
    destino = new URL(texto, base);
  } catch {
    return "/";
  }
  if (destino.origin !== new URL(base).origin) return "/";
  return `${destino.pathname}${destino.search}`;
}

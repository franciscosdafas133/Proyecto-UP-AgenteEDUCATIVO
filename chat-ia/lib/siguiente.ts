/** Ruta interna. Solo entra lo que empieza por una barra y sigue en el mismo origen. */
export function siguienteSeguro(pedido: string | null, base = "https://pluma.local"): string {
  if (!pedido) return "/";
  let texto = pedido;
  try {
    texto = decodeURIComponent(pedido);
  } catch {
    return "/";
  }
  if (!texto.startsWith("/") || texto.startsWith("//") || texto.includes("\\")) return "/";
  if (/[\u0000-\u001F\u007F]/.test(texto)) return "/";
  let destino: URL;
  try {
    destino = new URL(texto, base);
  } catch {
    return "/";
  }
  const origen = new URL(base).origin;
  if (destino.origin !== origen) return "/";
  const ruta = `${destino.pathname}${destino.search}`;
  if (!ruta.startsWith("/") || ruta.startsWith("//") || ruta.includes("\\")) return "/";
  return ruta;
}

/** El objeto que se entrega a `redirect`, comprobado otra vez contra el origen real. */
export function urlInterna(pedido: string | null, origin: string): URL {
  const ruta = siguienteSeguro(pedido, origin);
  const destino = new URL(ruta, origin);
  if (destino.origin !== origin || destino.pathname.startsWith("//")) return new URL("/", origin);
  return destino;
}

// Redirección con ruta relativa. En Render, request.url trae la dirección interna
// del servidor (https://0.0.0.0:10000), que el navegador no puede abrir; una ruta
// relativa la resuelve el navegador contra el dominio que está viendo.
export function redirigir(ruta: string, status: 302 | 303 | 307 = 307): Response {
  return new Response(null, { status, headers: { Location: ruta } });
}

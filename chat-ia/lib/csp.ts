// CSP con nonce por petición (T20). El middleware la arma y la manda en la respuesta;
// Next lee el nonce de la cabecera de la petición y lo pone en sus propios <script>.

/** 16 bytes al azar en base64: el formato que Next reconoce en 'nonce-…'. */
export function crearNonce(): string {
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  return btoa(String.fromCharCode(...bytes));
}

/**
 * script-src sin 'unsafe-inline': solo corre lo que trae el nonce y lo que esos scripts cargan
 * ('strict-dynamic'). En desarrollo Next evalúa código (recarga en caliente) y necesita 'unsafe-eval'.
 * style-src mantiene 'unsafe-inline' por ahora: Next y los componentes usan estilos en línea.
 */
export function politicaCsp(nonce: string, desarrollo = process.env.NODE_ENV === "development"): string {
  const scriptSrc = `'self' 'nonce-${nonce}' 'strict-dynamic'${desarrollo ? " 'unsafe-eval'" : ""}`;
  // La foto se sube con <input type="file">; la app no abre la cámara con getUserMedia.
  return [
    "default-src 'self'",
    `script-src ${scriptSrc}`,
    "style-src 'self' 'unsafe-inline'",
    "img-src 'self' data: blob:",
    "worker-src 'self' blob:",
    "connect-src 'self' https://*.supabase.co",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
  ].join("; ");
}

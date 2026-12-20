import { type NextRequest } from "next/server";
import { crearNonce, politicaCsp } from "@/lib/csp";
import { updateSession } from "@/lib/supabase/middleware";

export async function middleware(request: NextRequest) {
  // Nonce nuevo en cada petición. Va en la petición (Next lo pone en sus <script> y el
  // layout lo lee con headers()) y en la respuesta, también en redirecciones y rutas públicas.
  const nonce = crearNonce();
  const csp = politicaCsp(nonce);
  request.headers.set("x-nonce", nonce);
  request.headers.set("content-security-policy", csp);
  const response = await updateSession(request);
  response.headers.set("Content-Security-Policy", csp);
  return response;
}

export const config = {
  // Los archivos públicos (el sello, por ejemplo) tienen que verse también en /login.
  matcher: ["/((?!_next/static|_next/image|favicon.ico|.*\\.(?:svg|png|jpg|jpeg|gif|webp|ico)$).*)"],
};

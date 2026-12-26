import { createServerClient } from "@supabase/ssr";
import { NextResponse, type NextRequest } from "next/server";
import { comprobarAcceso } from "@/lib/acceso";
import { correoUp } from "@/lib/correo";
import { GALLETA_DESTINO } from "@/lib/ingreso";
import type { Database } from "@/lib/supabase/database.types";

const PUBLICAS = new Set(["/login", "/login/demo", "/privacidad", "/api/auth/reenviar"]);

function esPublica(ruta: string): boolean {
  return PUBLICAS.has(ruta) || ruta.startsWith("/auth/");
}

export async function updateSession(request: NextRequest) {
  const ruta = request.nextUrl.pathname;
  if (ruta === "/api/health" || ruta === "/api/ready") {
    return NextResponse.next({ request });
  }
  let response = NextResponse.next({ request });
  const supabase = createServerClient<Database>(
    process.env.NEXT_PUBLIC_SUPABASE_URL!,
    process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY!,
    {
      cookies: {
        getAll() {
          return request.cookies.getAll();
        },
        setAll(cookiesToSet, cabeceras) {
          cookiesToSet.forEach(({ name, value }) => request.cookies.set(name, value));
          response = NextResponse.next({ request });
          cookiesToSet.forEach(({ name, value, options }) => response.cookies.set(name, value, options));
          // Cache-Control/Expires/Pragma: que ningún proxy guarde una respuesta con la sesión renovada.
          Object.entries(cabeceras ?? {}).forEach(([clave, valor]) => response.headers.set(clave, valor));
        },
      },
    },
  );
  // A la vez que la identidad, para no sumar otra espera. Sin galletas no hay sesión que comprobar.
  // /sin-acceso hace su propia comprobación: aquí daría vueltas.
  const accesoP = esPublica(ruta) || ruta === "/sin-acceso" || !request.cookies.size ? null : comprobarAcceso(supabase);
  const { data: { user } } = await supabase.auth.getUser();
  // El callback de Google cierra por su cuenta una sesión ajena; si el middleware
  // la corta antes, se pierde el código de OAuth.
  if (user && !correoUp(user.email ?? "") && !ruta.startsWith("/auth/")) {
    await supabase.auth.signOut();
    if (!esPublica(ruta)) {
      const url = request.nextUrl.clone();
      url.pathname = "/login";
      url.search = "error=dominio";
      const redir = NextResponse.redirect(url);
      response.cookies.getAll().forEach((cookie) => redir.cookies.set(cookie));
      return redir;
    }
    return response;
  }
  if (!user && !esPublica(ruta)) {
    const url = request.nextUrl.clone();
    url.pathname = "/login";
    url.search = "";
    const redir = NextResponse.redirect(url);
    // Solo las páginas que abre el alumno: los pedidos de datos y las precargas no piden text/html. /sin-acceso no es un destino.
    if (!ruta.startsWith("/api/") && ruta !== "/sin-acceso" && request.headers.get("accept")?.includes("text/html")) {
      redir.cookies.set(GALLETA_DESTINO, `${ruta}${request.nextUrl.search}`, { httpOnly: true, sameSite: "lax", maxAge: 15 * 60 });
    }
    return redir;
  }
  const acceso = user && accesoP ? await accesoP : "pasa";
  if (acceso !== "pasa") {
    let rechazo: NextResponse;
    if (ruta.startsWith("/api/")) {
      rechazo = acceso === "fuera"
        ? NextResponse.json({ error: "inscripcion" }, { status: 403 })
        : NextResponse.json({ error: "No pude comprobar tu cuenta. Inténtalo otra vez." }, { status: 503 });
    } else {
      const url = request.nextUrl.clone();
      url.pathname = "/sin-acceso";
      url.search = "";
      rechazo = NextResponse.redirect(url);
    }
    rechazo.headers.set("Cache-Control", "no-store");
    response.cookies.getAll().forEach((cookie) => rechazo.cookies.set(cookie));
    return rechazo;
  }
  // Ya entró: el destino no debe servir para otro ingreso.
  if (user && !esPublica(ruta) && request.cookies.has(GALLETA_DESTINO)) response.cookies.delete(GALLETA_DESTINO);
  return response;
}

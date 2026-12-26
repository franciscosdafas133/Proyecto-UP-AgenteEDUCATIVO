import "server-only";
import { createClient as crearCliente, isAuthRetryableFetchError, type Session, type SupabaseClient } from "@supabase/supabase-js";
import { cookies } from "next/headers";
import { fechaPruebaValida } from "./calendario";
import { obtenerPerfil } from "./perfil";
import { GALLETA_BOTON, GALLETA_FECHA, GALLETA_FRANJA, GALLETA_PROPIA, lugarDe, SALA, type Simulado, type TurnoSimulado } from "./probador";
import { createClient } from "./supabase/server";
import { crearServicio } from "./supabase/servicio";

type SinArgumentos = Record<PropertyKey, never>;
type Funciones = {
  simulado_acceso: { Args: SinArgumentos; Returns: "desarrollador" | "probador" | null };
  simulado_cuenta: { Args: { p_numero: number }; Returns: { user_id: string; nombre: string | null }[] };
  simulados_resumen: { Args: SinArgumentos; Returns: Simulado[] };
  simulado_hilo: { Args: { p_numero: number }; Returns: TurnoSimulado[] };
  simulado_reiniciar: { Args: { p_numero: number }; Returns: undefined };
  simulado_reiniciar_todos: { Args: SinArgumentos; Returns: undefined };
};
type Base = { public: { Tables: Record<never, never>; Views: Record<never, never>; Functions: Funciones } };
type Cliente = SupabaseClient<Base>;

/** Con la cuenta de quien mira: la base comprueba el permiso en cada llamada. */
const cliente = async () => (await createClient()) as unknown as Cliente;

function avisar(que: string, error: { code?: string } | null) {
  if (error) console.error(`pruebas ${que}`, error.code);
  return !error;
}

/** Espera 2 s como mucho: si no hay respuesta, undefined. */
export const conLimite = <T>(consulta: PromiseLike<T>) =>
  Promise.race([consulta, new Promise<undefined>((listo) => setTimeout(listo, 2000))]);

/** Está en una de las dos listas y esta sesión entró con Google. null: no puede. undefined: no se pudo comprobar, y tampoco pasa. */
export async function accesoPruebas() {
  const { data, error } = await (await cliente()).rpc("simulado_acceso");
  return avisar("acceso", error) ? data : undefined;
}

export async function leerSimulados() {
  const { data, error } = await (await cliente()).rpc("simulados_resumen");
  return avisar("resumen", error) ? data ?? [] : null;
}

export async function leerHiloSimulado(numero: number) {
  const { data, error } = await (await cliente()).rpc("simulado_hilo", { p_numero: numero });
  return avisar("conversación", error) ? data ?? [] : null;
}

/** «todos» solo lo acepta la base de un desarrollador. */
export async function reiniciar(cual: number | "todos"): Promise<boolean> {
  const base = await cliente();
  const { error } = cual === "todos" ? await base.rpc("simulado_reiniciar_todos") : await base.rpc("simulado_reiniciar", { p_numero: cual });
  return avisar("reiniciar", error);
}

export const GALLETA = { path: "/", httpOnly: true, sameSite: "lax", maxAge: 400 * 24 * 60 * 60 } as const;

async function guardarPropia({ access_token, refresh_token }: Session) {
  (await cookies()).set(GALLETA_PROPIA, JSON.stringify([access_token, refresh_token]), GALLETA);
}

export async function borrarPropia() {
  const galletas = await cookies();
  galletas.delete(GALLETA_PROPIA);
  galletas.delete(GALLETA_FRANJA);
  galletas.delete(GALLETA_FECHA);
}

/** Deja o quita la marca del botón «Modo de pruebas». */
export async function marcarBoton(puede: boolean) {
  const galletas = await cookies();
  if (puede) galletas.set(GALLETA_BOTON, "1", GALLETA);
  else galletas.delete(GALLETA_BOTON);
}

/**
 * La sesión de quien prueba: la guardada, si está usando otra cuenta, o la actual. Supabase la comprueba y la renueva.
 * «vencida»: hay que entrar otra vez. «sin conexion»: no se pudo comprobar.
 */
async function sesionPropia(): Promise<{ base: Cliente; sesion: Session } | "vencida" | "sin conexion"> {
  const guardada = (await cookies()).get(GALLETA_PROPIA)?.value;
  let tokens: unknown[] = [];
  if (guardada) {
    try {
      tokens = JSON.parse(guardada);
    } catch {}
  } else {
    const { data: { session } } = await (await createClient()).auth.getSession();
    if (session) tokens = [session.access_token, session.refresh_token];
  }
  const base = crearCliente<Base>(process.env.NEXT_PUBLIC_SUPABASE_URL!, process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY!, {
    auth: { persistSession: false, autoRefreshToken: false },
  });
  const { data: { session }, error } = await base.auth.setSession({ access_token: String(tokens?.[0] ?? ""), refresh_token: String(tokens?.[1] ?? "") })
    // Un token dañado a mano no siempre llega como error.
    .catch(() => ({ data: { session: null }, error: null }));
  if (!session) return isAuthRetryableFetchError(error) ? "sin conexion" : "vencida";
  if (guardada && session.refresh_token !== tokens[1]) await guardarPropia(session);
  return { base, sesion: session };
}

/** Abre la cuenta de un alumno simulado o, con 0, la de su docente. Devuelve a dónde ir. */
export async function abrirSimulado(numero: number, fecha?: string): Promise<string> {
  // Si ya está en otra cuenta simulada, no puede ver /pruebas: se queda donde estaba.
  const fallo = (await cookies()).has(GALLETA_PROPIA) ? "/" : "/pruebas?aviso=abrir";
  const propia = await sesionPropia();
  if (propia === "vencida") return terminar();
  if (propia === "sin conexion") return fallo;

  const { data, error } = await propia.base.rpc("simulado_cuenta", { p_numero: numero });
  if (error?.code === "42501") {
    await marcarBoton(false);
    return "/";
  }
  const cuenta = data?.[0];
  if (!avisar("cuenta", error) || !cuenta) return fallo;

  const admin = crearServicio()?.auth.admin;
  const { data: dueno } = await admin?.getUserById(cuenta.user_id) ?? {};
  if (!admin || !dueno?.user?.email) return fallo;
  // No manda ningún correo: devuelve un código de un solo uso, que se canjea aquí mismo.
  const { data: enlace, error: sinEnlace } = await admin.generateLink({ type: "magiclink", email: dueno.user.email });
  if (!avisar("enlace", sinEnlace) || !enlace.properties || enlace.user?.id !== cuenta.user_id) return fallo;
  const actual = await createClient();
  const { error: sinSesion } = await actual.auth.verifyOtp({ type: "magiclink", token_hash: enlace.properties.hashed_token });
  if (!avisar("abrir", sinSesion)) return fallo;

  await guardarPropia(propia.sesion);
  const galletas = await cookies();
  galletas.set(GALLETA_FRANJA, cuenta.nombre ?? SALA, GALLETA);
  if (fecha !== undefined) {
    const valida = fechaPruebaValida(fecha);
    if (valida) galletas.set(GALLETA_FECHA, valida, GALLETA);
    else galletas.delete(GALLETA_FECHA);
  }
  return numero === 0 ? "/docente" : "/";
}

/** Vuelve a la cuenta propia sin pasar por Google: a la página de siempre o, para elegir otro alumno, a /pruebas. */
export async function volverAPropia(aPruebas: boolean): Promise<string> {
  const galletas = await cookies();
  if (!galletas.has(GALLETA_PROPIA)) return galletas.has(GALLETA_FRANJA) ? terminar() : "/";
  const propia = await sesionPropia();
  if (propia === "sin conexion") return "/";
  if (propia === "vencida") return terminar();
  const { access_token, refresh_token } = propia.sesion;
  const { error } = await (await createClient()).auth.setSession({ access_token, refresh_token });
  if (!avisar("volver", error)) return "/";
  await borrarPropia();
  if (aPruebas) return "/pruebas";
  const [acceso, { perfil }] = await Promise.all([accesoPruebas(), obtenerPerfil()]);
  return lugarDe(acceso, perfil?.rol);
}

/** La sesión propia ya no sirve: se cierra también la simulada y se pide entrar otra vez. */
async function terminar(): Promise<string> {
  const { error } = await (await createClient()).auth.signOut({ scope: "local" });
  if (!avisar("cerrar", error)) return "/";
  await borrarPropia();
  await marcarBoton(false);
  return "/login";
}

/** La sesión se cerró sin pasar por «Salir»: cierra también la propia. No queda ninguna galleta de pruebas. */
export async function cerrarPropia() {
  if ((await cookies()).has(GALLETA_PROPIA)) {
    const propia = await sesionPropia();
    if (typeof propia === "object") await propia.base.auth.signOut({ scope: "local" });
  }
  await borrarPropia();
  await marcarBoton(false);
}

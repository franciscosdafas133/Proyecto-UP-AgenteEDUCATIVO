import { NextResponse } from "next/server";
import { createClient } from "@/lib/supabase/server";
import { conversacionesDelServidor } from "@/lib/historial-servidor";

// Conversaciones que el alumno puede recuperar al volver a entrar o desde otro equipo.
const MAX_SESIONES = 50;
const MAX_TURNOS = 2000;

export async function GET() {
  const supabase = await createClient();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) return NextResponse.json({ error: "Entra con tu correo de la universidad." }, { status: 401 });

  // Cliente del alumno: RLS solo deja ver lo propio; el filtro por user_id lo deja explícito.
  const { data: sesiones, error: errorSesiones } = await supabase
    .from("sesiones")
    .select("id, inicio")
    .eq("user_id", user.id)
    .order("inicio", { ascending: false })
    .limit(MAX_SESIONES);
  if (errorSesiones) {
    console.error("historial sesiones", errorSesiones.code);
    return NextResponse.json({ error: "No se pudo cargar tu historial." }, { status: 502 });
  }
  if (!sesiones?.length) return NextResponse.json({ conversaciones: [] }, { headers: { "Cache-Control": "no-store" } });

  const { data: turnos, error: errorTurnos } = await supabase
    .from("turnos")
    .select("id, sesion_id, rol, texto_anonimizado, creado, pregunta_id, valoracion")
    .in("sesion_id", sesiones.map((s) => s.id))
    .order("creado", { ascending: true })
    .limit(MAX_TURNOS);
  if (errorTurnos) {
    console.error("historial turnos", errorTurnos.code);
    return NextResponse.json({ error: "No se pudo cargar tu historial." }, { status: 502 });
  }

  return NextResponse.json(
    { conversaciones: conversacionesDelServidor(sesiones, turnos ?? []) },
    { headers: { "Cache-Control": "no-store" } },
  );
}

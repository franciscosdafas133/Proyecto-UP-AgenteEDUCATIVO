import { createClient } from "@/lib/supabase/server";

export const runtime = "nodejs";

// Una huella que cambia cuando hay algo nuevo. La base comprueba que quien llama es del equipo y entró con Google.
export async function GET() {
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("centro_pulso");
  const cabeceras = { "Cache-Control": "no-store" };
  if (error) {
    console.error("desarrollador pulso", error.code);
    return Response.json({ error: "No se pudo leer" }, { status: error.code === "42501" ? 403 : 503, headers: cabeceras });
  }
  return Response.json({ pulso: data }, { headers: cabeceras });
}

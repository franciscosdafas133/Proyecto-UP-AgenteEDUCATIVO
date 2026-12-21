import { NextResponse } from "next/server";
import { DEMASIADO_GRANDE, leerJsonAcotado } from "@/lib/cuerpo-acotado";
import { createClient } from "@/lib/supabase/server";

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

// 👍/👎 de una respuesta. turnoId es el turno del alumno al que responde EDÜKA.
export async function POST(req: Request) {
  const leido = await leerJsonAcotado(req, 4 * 1024);
  if (!leido.ok) return new NextResponse(leido.status === 413 ? DEMASIADO_GRANDE : "Cuerpo inválido", { status: leido.status === 413 ? 413 : 400 });
  const body = leido.body;
  const { turnoId, valor } = (body ?? {}) as { turnoId?: unknown; valor?: unknown };
  if (typeof turnoId !== "string" || !UUID.test(turnoId)) return new NextResponse("Cuerpo inválido", { status: 400 });
  if (valor !== 1 && valor !== -1 && valor !== null) return new NextResponse("Cuerpo inválido", { status: 400 });

  const supabase = await createClient();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) return new NextResponse("Entra con tu correo", { status: 401 });

  // null quita la valoración. La función solo acepta turnos del propio alumno.
  const { error } = await supabase.rpc("valorar_respuesta", { p_turno: turnoId, p_valor: valor });
  if (error) {
    console.error("valoracion", error.code);
    return new NextResponse("No se pudo guardar", { status: 400 });
  }
  return NextResponse.json({ ok: true });
}

import type { createClient } from "@/lib/supabase/server";
import { registrarIntentoSesion } from "@/lib/registro-seguridad";

// Cupo por alumno y por hora de las rutas que llaman al modelo (foto, práctica y quiz).
// Lo lleva la base (reservar_uso_ruta, migración 20261220100000) igual que el cupo del chat.
// Los topes por hora están en la tabla public.cupos_ruta.
export type RutaConCupo = "foto" | "practica" | "quiz";

type Cliente = Awaited<ReturnType<typeof createClient>>;

const AGOTADO: Record<RutaConCupo, string> = {
  foto: "Llegaste al máximo de fotos de esta hora. Vuelve a intentarlo más tarde.",
  practica: "Llegaste al máximo de pasos de práctica de esta hora. Vuelve a intentarlo más tarde.",
  quiz: "Llegaste al máximo de quizzes de esta hora. Vuelve a intentarlo más tarde.",
};

export type Reserva = { ok: true } | { ok: false; status: 429 | 503; error: string };

export async function reservarRuta(supabase: Cliente, ruta: RutaConCupo): Promise<Reserva> {
  const { data, error } = await supabase.rpc("reservar_uso_ruta", { p_ruta: ruta });
  if (error) {
    console.error("cupo ruta", ruta, error.code);
    return { ok: false, status: 503, error: "No pude comprobar tu cupo. Intenta en unos segundos." };
  }
  if (data !== true) {
    void registrarIntentoSesion("cupo", ruta, supabase);
    return { ok: false, status: 429, error: AGOTADO[ruta] };
  }
  return { ok: true };
}

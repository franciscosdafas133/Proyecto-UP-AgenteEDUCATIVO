import { asegurarServidor, usarServidor } from "@/lib/pluma-servicio";

export const runtime = "nodejs";

export function GET() {
  // Render consulta /api/health al desplegar: así el índice ya está en memoria
  // cuando llega la primera pregunta. No se espera: el health responde enseguida.
  if (usarServidor()) asegurarServidor().catch(() => console.error("pluma servidor: no arrancó"));
  return Response.json({ ok: true });
}

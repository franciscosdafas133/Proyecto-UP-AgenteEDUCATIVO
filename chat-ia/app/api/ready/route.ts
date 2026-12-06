import { asegurarServidor, motorListo, usarServidor } from "@/lib/pluma-servicio";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export function GET() {
  const ok = usarServidor() && motorListo();
  // El arranque se comparte con el chat y continúa mientras Render vuelve a consultar.
  if (!ok && usarServidor()) {
    void asegurarServidor().catch(() => console.error("pluma servidor: no arrancó"));
  }
  return Response.json({ ok }, {
    status: ok ? 200 : 503,
    headers: { "Cache-Control": "no-store" },
  });
}

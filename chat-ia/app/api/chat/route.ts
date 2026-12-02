// La burbuja sigue siendo un solo texto. El recuperador ahora devuelve JSON
// con los pasajes y el tiempo; aquí se guarda el turno y se muestra solo el texto.

import { spawn } from "node:child_process";
import path from "node:path";
import { anonimizar } from "@/lib/anonimizar";
import { createClient } from "@/lib/supabase/server";

export const runtime = "nodejs";
export const maxDuration = 120;

const RESPONDER =
  process.env.PLUMA_SCRIPT ??
  path.resolve(process.cwd(), "..", "workflow/arquitectura/material/responder_pluma.py");

type ChatMessage = { role: "user" | "assistant"; content: string };
type Pasaje = { page: number; title: string };
type Respuesta = {
  texto?: string;
  pasajes?: Pasaje[];
  latencia_ms?: number;
  prueba?: unknown;
};

const textHeaders = {
  "Content-Type": "text/plain; charset=utf-8",
  "Cache-Control": "no-cache",
};

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

export async function POST(req: Request) {
  const supabase = await createClient();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) return new Response("Entra con tu correo de la universidad", { status: 401 });
  const { data: perfil } = await supabase
    .from("perfiles")
    .select("consentimiento_en, rol, es_demo")
    .eq("user_id", user.id)
    .maybeSingle();
  if (!perfil?.consentimiento_en) return new Response("Falta aceptar el aviso", { status: 403 });

  let messages: ChatMessage[];
  let sesionPedida = "";
  try {
    const body = await req.json();
    messages = body.messages;
    sesionPedida = String(body.sesionId ?? "");
    if (!Array.isArray(messages)) throw new Error();
  } catch {
    return new Response("Cuerpo inválido", { status: 400 });
  }

  const { data: curso } = await supabase.from("cursos").select("id").limit(1).maybeSingle();
  if (!curso) return new Response("No hay curso configurado", { status: 500 });

  let sesionId = UUID.test(sesionPedida) ? sesionPedida : crypto.randomUUID();
  const { data: propia } = await supabase
    .from("sesiones")
    .select("id")
    .eq("id", sesionId)
    .eq("user_id", user.id)
    .maybeSingle();
  if (!propia) {
    const { error } = await supabase.from("sesiones").insert({
      id: sesionId,
      user_id: user.id,
      curso_id: curso.id,
      de_docente: perfil?.rol === "docente",
      de_demo: perfil?.es_demo === true,
    });
    if (error) {
      sesionId = crypto.randomUUID();
      const retry = await supabase.from("sesiones").insert({
        id: sesionId,
        user_id: user.id,
        curso_id: curso.id,
        de_docente: perfil?.rol === "docente",
        de_demo: perfil?.es_demo === true,
      });
      if (retry.error) return new Response(retry.error.message, { status: 500 });
    }
  }

  const { data: prueba } = await supabase.rpc("leer_prueba", { p_sesion: sesionId });

  try {
    return await pluma(messages, req.signal, sesionId, prueba, async (respuesta) => {
      const ultimo = [...messages].reverse().find((m) => m.role === "user");
      if (ultimo) {
        await supabase.from("turnos").insert({
          sesion_id: sesionId,
          rol: "user",
          texto_anonimizado: anonimizar(ultimo.content),
        });
      }
      await supabase.from("turnos").insert({
        sesion_id: sesionId,
        rol: "assistant",
        texto_anonimizado: anonimizar(respuesta.texto ?? ""),
        paginas_recuperadas: respuesta.pasajes ?? [],
        latencia_ms: respuesta.latencia_ms ?? null,
      });
      if (respuesta.prueba) {
        await supabase.rpc("guardar_prueba", { p_sesion: sesionId, p_estado: respuesta.prueba });
      }
    });
  } catch (err) {
    const msg = err instanceof Error ? err.message : "Error desconocido";
    return new Response(msg, { status: 500 });
  }
}

function pluma(
  messages: ChatMessage[],
  signal: AbortSignal,
  sesionId: string,
  prueba: unknown,
  guardar: (respuesta: Respuesta) => Promise<void>,
) {
  const python = process.platform === "win32" ? "python" : "python3";
  const child = spawn(python, [RESPONDER], { stdio: ["pipe", "pipe", "pipe"] });
  let stdout = "";
  let stderr = "";
  child.stdout.on("data", (chunk) => {
    stdout += chunk.toString();
  });
  child.stderr.on("data", (chunk) => {
    stderr += chunk.toString();
  });
  child.stdin.write(JSON.stringify({ messages, prueba: prueba ?? null }));
  child.stdin.end();
  const closed: Promise<number> = new Promise((resolve) => child.on("close", resolve));
  signal.addEventListener("abort", () => child.kill());

  const encoder = new TextEncoder();
  const stream = new ReadableStream({
    async start(controller) {
      const code = await closed;
      if (signal.aborted) {
        controller.close();
        return;
      }
      if (code !== 0 || !stdout.trim()) {
        controller.error(new Error(stderr.trim() || `El recuperador salió con código ${code}`));
        return;
      }
      let data: Respuesta;
      try {
        data = JSON.parse(stdout) as Respuesta;
      } catch {
        controller.error(new Error("El recuperador no devolvió JSON"));
        return;
      }
      const texto = data.texto ?? "";
      if (!texto.trim()) {
        controller.error(new Error(stderr.trim() || "El recuperador no escribió respuesta"));
        return;
      }
      await guardar(data);
      const tokens = texto.match(/\S+\s*|\s+/g) ?? [texto];
      for (const token of tokens) {
        if (signal.aborted) break;
        controller.enqueue(encoder.encode(token));
        await new Promise((r) => setTimeout(r, 12));
      }
      controller.close();
    },
  });
  return new Response(stream, {
    headers: { ...textHeaders, "x-sesion-id": sesionId },
  });
}

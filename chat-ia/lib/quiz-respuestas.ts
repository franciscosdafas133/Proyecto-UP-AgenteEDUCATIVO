import "server-only";
import { createCipheriv, createDecipheriv, createHash, randomBytes } from "node:crypto";
import { anonimizarDatos } from "@/lib/anonimizar";
import type { EstadoQuiz, RespuestasQuiz } from "@/lib/quiz-practico";

function clave() {
  const secreto = process.env.QUIZ_CLAVE_RESPUESTAS ?? process.env.SUPABASE_SECRET_KEY;
  if (!secreto) throw new Error("Falta la clave de respuestas del quiz");
  return createHash("sha256").update("pluma:quiz:respuestas:v1\0").update(secreto).digest();
}

export function guardarRespuestas(id: string, respuestas: RespuestasQuiz) {
  const nonce = randomBytes(12);
  const cifrador = createCipheriv("aes-256-gcm", clave(), nonce);
  cifrador.setAAD(Buffer.from(id));
  const texto = Buffer.concat([cifrador.update(JSON.stringify(respuestas), "utf8"), cifrador.final()]);
  return {
    respuestas: anonimizarDatos(respuestas) as RespuestasQuiz,
    textoCifrado: Buffer.concat([nonce, cifrador.getAuthTag(), texto]).toString("base64url"),
  };
}

export function leerRespuestas(id: string, estado: EstadoQuiz): RespuestasQuiz {
  if (!estado.textoCifrado) return estado.respuestas;
  try {
    const bytes = Buffer.from(estado.textoCifrado, "base64url");
    const descifrador = createDecipheriv("aes-256-gcm", clave(), bytes.subarray(0, 12));
    descifrador.setAAD(Buffer.from(id));
    descifrador.setAuthTag(bytes.subarray(12, 28));
    const datos = JSON.parse(Buffer.concat([descifrador.update(bytes.subarray(28)), descifrador.final()]).toString("utf8"));
    if (!datos || typeof datos !== "object" || Array.isArray(datos)) return estado.respuestas;
    return datos as RespuestasQuiz;
  } catch {
    return estado.respuestas;
  }
}

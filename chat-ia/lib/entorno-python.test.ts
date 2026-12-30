import { describe, expect, it } from "vitest";
import { entornoPython } from "@/lib/entorno-python";

const PADRE = {
  PATH: "/usr/bin",
  HOME: "/home/node",
  LANG: "C.UTF-8",
  NODE_ENV: "production",
  HOSTNAME: "0.0.0.0",
  PORT: "10000",
  PYTHONUNBUFFERED: "1",
  PLUMA_SERVIDOR: "1",
  PLUMA_SCRIPT: "/opt/pluma/responder_pluma.py",
  OPENAI_API_KEY: "sk-openai",
  RAE_API_KEY: "rae",
  SUPABASE_SECRET_KEY: "sb-secreta",
  NEXT_PUBLIC_SUPABASE_URL: "https://x.supabase.co",
  NEXT_PUBLIC_X: "publica",
  QUIZ_CLAVE_RESPUESTAS: "clave-quiz",
  GCP_SA_JSON: "{\"type\":\"service_account\"}",
  GOOGLE_APPLICATION_CREDENTIALS: "/etc/secrets/sa.json",
  RANDOM_SECRET: "otro",
};

describe("entornoPython", () => {
  it("con OpenAI pasa solo las claves permitidas", () => {
    const hijo = entornoPython(PADRE, { PYTHONUTF8: "1" });
    expect(Object.keys(hijo).sort()).toEqual([
      "HOME", "LANG", "NODE_ENV", "OPENAI_API_KEY", "PATH", "PLUMA_SCRIPT", "PLUMA_SERVIDOR",
      "PYTHONUNBUFFERED", "PYTHONUTF8", "RAE_API_KEY", "SUPABASE_SECRET_KEY", "SUPABASE_URL",
    ]);
    // La URL pública de Supabase llega como SUPABASE_URL; las NEXT_PUBLIC_* no pasan.
    expect(hijo.SUPABASE_URL).toBe("https://x.supabase.co");
    for (const fuera of ["NEXT_PUBLIC_X", "NEXT_PUBLIC_SUPABASE_URL", "QUIZ_CLAVE_RESPUESTAS", "GCP_SA_JSON", "RANDOM_SECRET", "HOSTNAME", "PORT"]) {
      expect(hijo).not.toHaveProperty(fuera);
    }
  });

  it("pasa las variables de la versión nueva (TUTOR_*)", () => {
    const hijo = entornoPython({ ...PADRE, TUTOR_TRAZA: "1", TUTOR_MODELO: "gpt-6-luna", TUTORIA: "no" });
    expect(hijo.TUTOR_TRAZA).toBe("1");
    expect(hijo.TUTOR_MODELO).toBe("gpt-6-luna");
    expect(hijo).not.toHaveProperty("TUTORIA");
  });

  it("incluye las credenciales de Vertex solo si el proveedor no es OpenAI", () => {
    expect(entornoPython({ ...PADRE, PLUMA_PROVEEDOR: " OpenAI " })).not.toHaveProperty("GCP_SA_JSON");
    const vertex = entornoPython({ ...PADRE, PLUMA_PROVEEDOR: "gemini" });
    expect(vertex.GCP_SA_JSON).toBe(PADRE.GCP_SA_JSON);
    expect(vertex.GOOGLE_APPLICATION_CREDENTIALS).toBe(PADRE.GOOGLE_APPLICATION_CREDENTIALS);
    expect(vertex.PLUMA_PROVEEDOR).toBe("gemini");
    expect(vertex).not.toHaveProperty("QUIZ_CLAVE_RESPUESTAS");
  });

  it("prefiere SUPABASE_URL y deja que los extras ganen", () => {
    const hijo = entornoPython({ ...PADRE, SUPABASE_URL: "https://privada" }, { PYTHONIOENCODING: "utf-8" });
    expect(hijo.SUPABASE_URL).toBe("https://privada");
    expect(hijo.PYTHONIOENCODING).toBe("utf-8");
  });
});

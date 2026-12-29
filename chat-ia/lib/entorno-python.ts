// Entorno mínimo para los procesos Python (T23). El hijo no hereda process.env entero:
// solo lo que el motor lee (grep de os.environ / getenv en workflow/arquitectura/material).
// Quedan fuera NEXT_PUBLIC_*, QUIZ_CLAVE_RESPUESTAS y cualquier otra variable.

type Entorno = Record<string, string | undefined>;

// Sistema y Python: arrancar el intérprete, archivos temporales, zona horaria y codificación.
// SYSTEMROOT y WINDIR solo existen en Windows, donde Python no arranca sin ellos.
const BASE = [
  "PATH", "HOME", "LANG", "LC_ALL", "TZ", "TMPDIR", "TEMP", "TMP", "SYSTEMROOT", "WINDIR",
  "PYTHONPATH", "PYTHONUNBUFFERED", "PYTHONIOENCODING", "PYTHONUTF8", "NODE_ENV",
];

// Claves de los proveedores: OpenAI (modelo y embeddings) y la API de la RAE.
const CLAVES = ["OPENAI_API_KEY", "RAE_API_KEY"];

// Credenciales de Vertex: solo si el motor no usa OpenAI (misma regla que config.py).
const VERTEX = ["GCP_SA_JSON", "GOOGLE_APPLICATION_CREDENTIALS"];

export function usaVertex(origen: Entorno = process.env): boolean {
  return (origen.PLUMA_PROVEEDOR ?? "openai").trim().toLowerCase() !== "openai";
}

export function entornoPython(origen: Entorno = process.env, extra: Record<string, string> = {}): NodeJS.ProcessEnv {
  const destino: Record<string, string> = {};
  const copiar = (clave: string) => {
    const valor = origen[clave];
    if (valor !== undefined) destino[clave] = valor;
  };
  BASE.forEach(copiar);
  CLAVES.forEach(copiar);
  // TUTOR_*: modelo, razonamiento y traza de la versión nueva (workflow/arquitectura/material/tutor). Ninguna es secreta.
  Object.keys(origen).filter((clave) => clave.startsWith("PLUMA_") || clave.startsWith("TUTOR_")).forEach(copiar);
  if (usaVertex(origen)) VERTEX.forEach(copiar);
  // quiz_practico.banco_remoto lee el banco de quiz en Supabase con la clave secreta.
  // La URL no es secreta: si solo existe la pública, se pasa como SUPABASE_URL (igual que servicio.ts).
  const url = origen.SUPABASE_URL ?? origen.NEXT_PUBLIC_SUPABASE_URL;
  if (url !== undefined) destino.SUPABASE_URL = url;
  copiar("SUPABASE_SECRET_KEY");
  // Next declara NODE_ENV obligatorio en ProcessEnv; aquí solo pasa si el padre lo tiene.
  return { ...destino, ...extra } as NodeJS.ProcessEnv;
}

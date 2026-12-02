import { api, archivoEnv, buscarUsuario, contrasena, destinoArg, escribirClave, leerEnv } from "./cuentas.ts";

const destino = destinoArg();
const archivo = archivoEnv(destino);
const env = leerEnv(archivo);
const url = env.get("NEXT_PUBLIC_SUPABASE_URL");
const clave = env.get("SUPABASE_SECRET_KEY");
const email = env.get("DEMO_ALUMNO_EMAIL") ?? "demo@alum.up.edu.pe";
if (!url || !clave) {
  console.error(`Falta NEXT_PUBLIC_SUPABASE_URL o SUPABASE_SECRET_KEY en el entorno ${destino}.`);
  process.exit(1);
}

const { estado, usuario } = await buscarUsuario(url, clave, email);
if (estado !== 200 || !usuario) {
  console.error(`No se encontró la cuenta demo en ${destino} (${estado}).`);
  process.exit(1);
}

const anterior = env.get("DEMO_ALUMNO_PASS");
const pass = contrasena();
escribirClave(archivo, "DEMO_ALUMNO_EMAIL", email);
escribirClave(archivo, "DEMO_ALUMNO_PASS", pass);
let cambio;
try {
  cambio = await api(url, clave, `/auth/v1/admin/users/${usuario.id}`, {
    method: "PUT",
    body: JSON.stringify({ password: pass }),
  });
} catch {
  if (anterior) escribirClave(archivo, "DEMO_ALUMNO_PASS", anterior);
  console.error("No se pudo rotar la contraseña de la demo: falló la red.");
  process.exit(1);
}
if (cambio.estado !== 200) {
  if (anterior) escribirClave(archivo, "DEMO_ALUMNO_PASS", anterior);
  console.error(`No se pudo rotar la contraseña de la demo (${cambio.estado}).`);
  process.exit(1);
}
console.log(`contraseña de la demo rotada en ${destino}`);

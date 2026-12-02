import {
  CUENTAS,
  api,
  archivoEnv,
  buscarUsuario,
  contrasena,
  destinoArg,
  escribirClave,
  leerEnv,
} from "./cuentas.ts";

const destino = destinoArg();
const archivo = archivoEnv(destino);
const env = leerEnv(archivo);
const url = env.get("NEXT_PUBLIC_SUPABASE_URL");
const clave = env.get("SUPABASE_SECRET_KEY");
if (!url || !clave) {
  console.error(`Falta NEXT_PUBLIC_SUPABASE_URL o SUPABASE_SECRET_KEY en el entorno ${destino}.`);
  process.exit(1);
}

for (const cuenta of CUENTAS.filter((item) => item.destinos.includes(destino))) {
  escribirClave(archivo, cuenta.emailKey, cuenta.email);
  let usuario = (await buscarUsuario(url, clave, cuenta.email)).usuario;
  if (!usuario) {
    const pass = leerEnv(archivo).get(cuenta.passKey) ?? contrasena();
    escribirClave(archivo, cuenta.passKey, pass);
    const alta = await api(url, clave, "/auth/v1/admin/users", {
      method: "POST",
      body: JSON.stringify({ email: cuenta.email, password: pass, email_confirm: true }),
    });
    if (alta.estado !== 200 && alta.estado !== 201) {
      console.error(`Alta de ${cuenta.email} respondió ${alta.estado}.`);
      process.exit(1);
    }
    const creado = JSON.parse(alta.texto) as { id?: string; user?: { id?: string } };
    const id = creado.id ?? creado.user?.id;
    if (!id) {
      console.error(`Alta de ${cuenta.email} no devolvió un id.`);
      process.exit(1);
    }
    usuario = { id, email: cuenta.email };
    console.log(`creada ${cuenta.email}`);
  } else {
    console.log(`ya existía ${cuenta.email}`);
  }

  const lectura = await api(
    url,
    clave,
    `/rest/v1/perfiles?user_id=eq.${usuario.id}&select=rol,es_demo,consentimiento_en`,
  );
  if (lectura.estado !== 200) {
    console.error(`Lectura del perfil de ${cuenta.email} respondió ${lectura.estado}.`);
    process.exit(1);
  }
  const filas = JSON.parse(lectura.texto) as Array<{
    rol: string;
    es_demo: boolean;
    consentimiento_en: string | null;
  }>;
  const actual = filas[0];
  if (!actual) {
    console.error(`No hay perfil para ${cuenta.email}.`);
    process.exit(1);
  }
  const cambios: Record<string, unknown> = {};
  if (cuenta.demo && actual.es_demo !== true) cambios.es_demo = true;
  if (cuenta.demo && !actual.consentimiento_en) cambios.consentimiento_en = new Date().toISOString();
  const rolEsperado = cuenta.docente ? "docente" : "alumno";
  if (actual.rol !== rolEsperado) cambios.rol = rolEsperado;
  if (Object.keys(cambios).length > 0) {
    const guarda = await api(url, clave, `/rest/v1/perfiles?user_id=eq.${usuario.id}`, {
      method: "PATCH",
      headers: { Prefer: "return=minimal" },
      body: JSON.stringify(cambios),
    });
    if (guarda.estado !== 200 && guarda.estado !== 204) {
      console.error(`Perfil de ${cuenta.email} respondió ${guarda.estado}.`);
      process.exit(1);
    }
  }

  const pass = leerEnv(archivo).get(cuenta.passKey);
  if (!pass) {
    console.log(`login ${cuenta.email} omitido: no hay contraseña en el entorno local`);
  } else {
    const login = await api(url, clave, "/auth/v1/token?grant_type=password", {
      method: "POST",
      body: JSON.stringify({ email: cuenta.email, password: pass }),
    });
    console.log(`login ${cuenta.email} ${login.estado}`);
    if (login.estado !== 200) process.exit(1);
  }

  const verificacion = await api(
    url,
    clave,
    `/rest/v1/perfiles?user_id=eq.${usuario.id}&select=rol,es_demo`,
  );
  const perfil = (JSON.parse(verificacion.texto) as Array<{ rol: string; es_demo: boolean }>)[0];
  console.log(`${cuenta.email} rol=${perfil?.rol} es_demo=${perfil?.es_demo}`);
}

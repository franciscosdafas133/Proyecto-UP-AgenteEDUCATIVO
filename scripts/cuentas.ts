import { randomBytes } from "node:crypto";
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

export const RAIZ = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");

export type Destino = "staging" | "produccion";

export type Cuenta = {
  email: string;
  emailKey: string;
  passKey: string;
  demo: boolean;
  docente: boolean;
  destinos: Destino[];
};

export const CUENTAS: Cuenta[] = [
  {
    email: "demo@alum.up.edu.pe",
    emailKey: "DEMO_ALUMNO_EMAIL",
    passKey: "DEMO_ALUMNO_PASS",
    demo: true,
    docente: false,
    destinos: ["staging", "produccion"],
  },
  {
    email: "prueba@alum.up.edu.pe",
    emailKey: "PRUEBA_ALUMNO_EMAIL",
    passKey: "PRUEBA_ALUMNO_PASS",
    demo: false,
    docente: false,
    destinos: ["staging", "produccion"],
  },
  {
    email: "prueba@up.edu.pe",
    emailKey: "PRUEBA_DOCENTE_EMAIL",
    passKey: "PRUEBA_DOCENTE_PASS",
    demo: false,
    docente: true,
    destinos: ["staging", "produccion"],
  },
];

export function archivoEnv(destino: Destino) {
  return path.join(RAIZ, destino === "staging" ? ".env.staging" : ".env.produccion");
}

export function leerEnv(archivo: string) {
  const valores = new Map<string, string>();
  if (!existsSync(archivo)) return valores;
  for (const linea of readFileSync(archivo, "utf8").split(/\r?\n/)) {
    const limpia = linea.trim();
    if (!limpia || limpia.startsWith("#") || !limpia.includes("=")) continue;
    const corte = limpia.indexOf("=");
    valores.set(limpia.slice(0, corte).trim(), limpia.slice(corte + 1));
  }
  return valores;
}

export function escribirClave(archivo: string, clave: string, valor: string) {
  const lineas = existsSync(archivo) ? readFileSync(archivo, "utf8").split(/\r?\n/) : [];
  let escrita = false;
  const salida = lineas.map((linea) => {
    if (linea.startsWith(`${clave}=`)) {
      escrita = true;
      return `${clave}=${valor}`;
    }
    return linea;
  });
  if (!escrita) salida.push(`${clave}=${valor}`);
  const texto = salida.filter((linea, i, todas) => linea !== "" || i < todas.length - 1).join("\n");
  writeFileSync(archivo, texto.endsWith("\n") ? texto : `${texto}\n`, { encoding: "utf8" });
}

export function contrasena() {
  const alfabeto = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789";
  const bytes = randomBytes(20);
  return Array.from(bytes, (byte) => alfabeto[byte % alfabeto.length]).join("");
}

export function destinoArg(): Destino {
  const pedido = process.argv[2];
  if (pedido !== "staging" && pedido !== "produccion") {
    console.error("Uso: node --experimental-strip-types scripts/<script>.ts staging|produccion");
    process.exit(1);
  }
  return pedido;
}

export async function api(url: string, clave: string, ruta: string, init: RequestInit = {}) {
  const headers = new Headers(init.headers);
  headers.set("apikey", clave);
  headers.set("Authorization", `Bearer ${clave}`);
  if (init.body) headers.set("Content-Type", "application/json");
  const respuesta = await fetch(`${url}${ruta}`, { ...init, headers });
  const texto = await respuesta.text();
  return { estado: respuesta.status, texto };
}

type Usuario = { id?: string; email?: string; user?: { id?: string; email?: string } };

export async function buscarUsuario(url: string, clave: string, email: string) {
  const lista = await api(url, clave, "/auth/v1/admin/users?page=1&per_page=200");
  if (lista.estado !== 200) return { estado: lista.estado, usuario: null as { id: string; email: string } | null };
  const cuerpo = JSON.parse(lista.texto) as { users?: Usuario[] };
  const hallado = (cuerpo.users ?? []).find((item) => (item.email ?? "").toLowerCase() === email);
  if (!hallado?.id) return { estado: 200, usuario: null };
  return { estado: 200, usuario: { id: hallado.id, email } };
}

// Comprueba las cabeceras de seguridad contra un servidor ya levantado (T30).
// Uso: node scripts/comprobar_cabeceras.mjs [http://127.0.0.1:3000]
// Lee las cabeceras crudas (node:http): fetch juntaría dos CSP en una sola y no se notaría.
import http from "node:http";
import https from "node:https";

const base = process.argv[2] ?? "http://127.0.0.1:3000";
const rutas = ["/login", "/api/health"];

function pedir(url) {
  const cliente = url.startsWith("https:") ? https : http;
  return new Promise((resolver, rechazar) => {
    const req = cliente.get(url, (res) => {
      res.resume();
      // rawHeaders alterna nombre y valor, y conserva las repetidas.
      const crudas = [];
      for (let i = 0; i < res.rawHeaders.length; i += 2) {
        crudas.push([res.rawHeaders[i].toLowerCase(), res.rawHeaders[i + 1]]);
      }
      res.on("end", () => resolver({ estado: res.statusCode, crudas }));
    });
    req.setTimeout(15000, () => req.destroy(new Error(`sin respuesta de ${url}`)));
    req.on("error", rechazar);
  });
}

function directiva(csp, nombre) {
  const parte = csp.split(";").map((d) => d.trim()).find((d) => d.split(/\s+/)[0] === nombre);
  return parte === undefined ? null : parte.split(/\s+/).slice(1);
}

function revisar(crudas) {
  const fallos = [];
  const valores = (nombre) => crudas.filter(([n]) => n === nombre).map(([, v]) => v);
  const una = (nombre) => {
    const v = valores(nombre);
    if (v.length === 0) fallos.push(`falta ${nombre}`);
    return v[0] ?? "";
  };

  if (!/max-age=\d+/.test(una("strict-transport-security"))) fallos.push("Strict-Transport-Security sin max-age");
  if (una("x-content-type-options").trim().toLowerCase() !== "nosniff") fallos.push("X-Content-Type-Options no es nosniff");
  una("permissions-policy");
  if (valores("x-powered-by").length > 0) fallos.push("sobra X-Powered-By");

  const csps = valores("content-security-policy");
  if (csps.length !== 1) {
    fallos.push(`se esperaba una sola Content-Security-Policy y hay ${csps.length}`);
  } else {
    const csp = csps[0];
    const igual = (nombre, esperado) => {
      const d = directiva(csp, nombre);
      if (d === null || d.join(" ") !== esperado) fallos.push(`CSP: ${nombre} debe ser ${esperado}`);
    };
    igual("frame-ancestors", "'none'");
    igual("object-src", "'none'");
    const script = directiva(csp, "script-src");
    if (script === null) {
      fallos.push("CSP: falta script-src");
    } else {
      if (!script.some((t) => /^'nonce-[A-Za-z0-9+/_=-]{16,}'$/.test(t))) fallos.push("CSP: script-src sin nonce");
      if (script.includes("'unsafe-inline'")) fallos.push("CSP: script-src con 'unsafe-inline'");
    }
  }
  return fallos;
}

async function main() {
  let total = 0;
  for (const ruta of rutas) {
    const { estado, crudas } = await pedir(new URL(ruta, base).toString());
    const fallos = revisar(crudas);
    total += fallos.length;
    console.log(`${fallos.length === 0 ? "ok" : "FALLA"} ${ruta} (HTTP ${estado})`);
    for (const f of fallos) console.log(`  - ${f}`);
  }
  if (total > 0) process.exit(1);
}

await main();

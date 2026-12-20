// Filtro de npm audit con excepciones que vencen (T37).
// Uso: npm audit --omit=dev --json | node scripts/auditar_npm.mjs [audit.json] [excepciones.json]
// Falla si hay un aviso high o critical que no esté en .github/auditoria-excepciones.json,
// o si su excepción ya venció. Los avisos low y moderate solo se listan.
import { readFileSync } from "node:fs";

const [entrada, rutaExcepciones = new URL("../.github/auditoria-excepciones.json", import.meta.url)] = process.argv.slice(2);
const auditoria = JSON.parse(readFileSync(entrada ?? 0, "utf8"));
// Sin red o con el registro caído, npm audit devuelve {"error": …}: eso no es "sin avisos".
if (auditoria.error || !auditoria.vulnerabilities) {
  console.log(`FALLA: npm audit no dio un informe (${JSON.stringify(auditoria.error ?? "sin vulnerabilities")})`);
  process.exit(1);
}
const { excepciones } = JSON.parse(readFileSync(rutaExcepciones, "utf8"));
const hoy = new Date().toISOString().slice(0, 10);
const GRAVES = new Set(["high", "critical"]);

// npm audit --json (v7+): cada paquete trae en "via" los avisos propios como objetos
// y los heredados como nombres de otros paquetes. Basta con los objetos.
const avisos = new Map();
for (const [paquete, v] of Object.entries(auditoria.vulnerabilities ?? {})) {
  for (const via of v.via ?? []) {
    if (typeof via !== "object") continue;
    const id = (via.url ?? "").split("/").pop() || String(via.source);
    avisos.set(id, { id, paquete, severidad: via.severity, titulo: via.title ?? "" });
  }
}

let fallos = 0;
const usadas = new Set();
for (const a of avisos.values()) {
  if (!GRAVES.has(a.severidad)) {
    console.log(`aviso ${a.severidad}: ${a.id} (${a.paquete})`);
    continue;
  }
  const e = excepciones.find((x) => x.id === a.id);
  if (!e) {
    console.log(`FALLA ${a.severidad}: ${a.id} (${a.paquete}) ${a.titulo}`);
    fallos++;
  } else if (!/^\d{4}-\d{2}-\d{2}$/.test(e.vence ?? "") || e.vence < hoy) {
    usadas.add(e.id);
    console.log(`FALLA ${a.severidad}: ${a.id} (${a.paquete}) excepción vencida o sin fecha (${e.vence})`);
    fallos++;
  } else {
    usadas.add(e.id);
    console.log(`excepción ${a.severidad}: ${a.id} (${a.paquete}) hasta ${e.vence}: ${e.motivo}`);
  }
}
for (const e of excepciones) {
  if (!usadas.has(e.id)) console.log(`excepción sin uso, se puede borrar: ${e.id}`);
}
if (fallos > 0) {
  console.log(`${fallos} aviso(s) high/critical sin excepción vigente`);
  process.exit(1);
}
console.log("npm audit: sin avisos high/critical pendientes");

// Doble local de servidor_pluma.py para las pruebas: mismo contrato HTTP en loopback
// (anuncia "PUERTO n", GET /health, POST /v1/flujo en NDJSON), sin índice ni Vertex.
// El último mensaje del alumno elige el comportamiento:
//   "lento:<ms>"      tarda <ms> antes de mandar las cabeceras
//   "esperar:<clave>" manda un trozo y no cierra hasta POST /liberar {"clave": ...}
//   "colgar"          nunca responde
//   "error"           manda un trozo y luego un evento de error
//   "morir"           el proceso termina sin responder
//   "aviso"           escribe en stderr un fallo de OpenAI y responde
//   otro              responde enseguida
import http from "node:http";

const esperando = new Map();
let activos = 0;
let maximo = 0;

function json(res, codigo, cuerpo) {
  const datos = JSON.stringify(cuerpo);
  res.writeHead(codigo, { "Content-Type": "application/json", "Content-Length": Buffer.byteLength(datos) });
  res.end(datos);
}

function linea(res, evento) {
  res.write(`${JSON.stringify(evento)}\n`);
}

function hastaCerrar(res, ms) {
  return new Promise((resolve) => {
    const timer = ms === undefined ? null : setTimeout(resolve, ms);
    res.on("close", () => {
      if (timer) clearTimeout(timer);
      resolve();
    });
  });
}

const servidor = http.createServer(async (req, res) => {
  const ruta = (req.url ?? "").split("?")[0];
  if (req.method === "GET" && ruta === "/health") {
    json(res, 200, { ok: true, pid: process.pid, activos, maximo });
    return;
  }
  let texto = "";
  for await (const trozo of req) texto += trozo;
  const data = JSON.parse(texto || "{}");
  if (ruta === "/liberar") {
    const soltar = esperando.get(data.clave);
    esperando.delete(data.clave);
    soltar?.();
    json(res, 200, { ok: Boolean(soltar) });
    return;
  }
  if (ruta !== "/v1/flujo") {
    json(res, 404, { ok: false });
    return;
  }
  const modo = String(data.messages?.at(-1)?.content ?? "");
  if (modo === "morir") process.exit(3);
  if (modo === "aviso") process.stderr.write("openai: fallo modelo=doble tipo=limite reintento=si\n");
  activos += 1;
  maximo = Math.max(maximo, activos);
  res.on("close", () => {
    activos -= 1;
  });
  if (modo === "colgar") return;
  if (modo.startsWith("lento:")) {
    await hastaCerrar(res, Number(modo.slice(6)));
    if (res.destroyed) return;
  }
  res.writeHead(200, { "Content-Type": "application/x-ndjson; charset=utf-8", Connection: "close" });
  linea(res, { tipo: "trozo", texto: "hola " });
  if (modo === "error") {
    linea(res, { tipo: "fin", estado: "error" });
    res.end();
    return;
  }
  if (modo.startsWith("esperar:")) {
    const clave = modo.slice(8);
    await Promise.race([new Promise((resolve) => esperando.set(clave, resolve)), hastaCerrar(res)]);
    esperando.delete(clave);
    if (res.destroyed) return;
  }
  linea(res, { tipo: "fin", estado: "ok", texto: `hola pid:${process.pid}`, pasajes: [] });
  res.end();
});

servidor.listen(0, "127.0.0.1", () => {
  process.stdout.write(`PUERTO ${servidor.address().port}\n`);
});

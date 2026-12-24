import { beforeEach, describe, expect, it, vi } from "vitest";
import { MAX_PARRAFO, MAX_TEXTO } from "@/lib/prueba-entrada";

// Preguntas inventadas. La base de este doble trae a propósito lo que nunca debe salir al navegador.
const ID = "00000000-0000-4000-8000-000000000001";
const PESTANA = "00000000-0000-4000-8000-0000000000aa";
const privado = { clave: ["SECRETO"], porque: "SECRETO", contenido: "SECRETO", unidad: 7654, puntos: 9876 };
const base = () => ({
  estado: "en_curso", momento: "entrada", id: ID, version: 4, editor: null as string | null, paso: 0, pasos: { [PESTANA]: 2 }, posicion: 2,
  forma_version: "SECRETO", respuestas: { preguntas: { e01: "a" }, parrafo: null },
  forma: {
    forma: "SECRETO", version: "SECRETO", instrucciones: "Lee con calma.",
    preguntas: [
      { id: "e01", tipo: "opcion", consigna: "Elige.", texto: null, opciones: [{ id: "a", texto: "uno", correcta: "SECRETO" }, { id: "b", texto: "dos" }], ...privado },
      { id: "e02", tipo: "texto", consigna: "Escribe.", texto: "El sol sale.", opciones: null, ...privado },
    ],
    parrafo: { id: "p1", consigna: "Corrige.", texto: "Un parrafo.", puntos: 9876, errores: [{ id: "x1", correccion: ["SECRETO"] }] },
  },
});
const conSola = [{ id: "a", texto: "casa" }, { id: "b", texto: "bus" }, { id: "c", texto: "ninguno", sola: true, correcta: "SECRETO" }];
const baseEncuesta = () => ({
  estado: "encuesta", momento: "entrada", id: ID, version: 4, editor: null as string | null, paso: 0, pasos: { [PESTANA]: 2 }, posicion: 1, forma: "SECRETO",
  respuestas: { h1: "3" },
  encuesta: { version: "SECRETO", preguntas: [
    { id: "h1", parte: "Lectura", tipo: "numero", consigna: "¿Libros?", opciones: null, obligatoria: true, ...privado },
    { id: "h2", parte: "Lectura", tipo: "varias", consigna: "¿Dónde?", opciones: conSola, obligatoria: true },
    { id: "h3", parte: "Lectura", tipo: "escala", consigna: "Toco un instrumento.", opciones: [{ id: "a", texto: "1" }, { id: "b", texto: "2" }], obligatoria: true },
  ] },
});

let usuario: { id: string } | null;
let aviso: Response | null;
let respuestasBase: Record<string, { data?: unknown; error?: { code: string } }>;
const llamadas: [string, Record<string, unknown>][] = [];

vi.mock("@/lib/supabase/server", () => ({
  createClient: async () => ({ auth: { getUser: async () => ({ data: { user: usuario } }) } }),
}));
vi.mock("@/lib/aviso", () => ({ exigirAviso: async () => aviso }));
vi.mock("@/lib/supabase/servicio", () => ({
  crearServicio: () => ({
    rpc: async (nombre: string, args: Record<string, unknown>) => {
      llamadas.push([nombre, args]);
      return { data: null, error: null, ...respuestasBase[nombre] };
    },
  }),
}));

import { GET, POST } from "./route";

const pedir = (cuerpo: unknown) => POST(new Request("http://localhost/api/prueba", {
  method: "POST", headers: { "Content-Type": "application/json" }, body: typeof cuerpo === "string" ? cuerpo : JSON.stringify(cuerpo),
}));
const completas = { preguntas: { e01: "b", e02: "  El sol\nsale. " }, parrafo: "Un párrafo." };
const habitos = { h1: "20", h2: ["b", "a"], h3: "b" };
const avance = (respuestas: unknown = completas, accion = "guardar", parte = "prueba") =>
  ({ accion, parte, id: ID, version: 4, editor: PESTANA, paso: 1, posicion: 3, respuestas });
const guardados = () => llamadas.filter(([n]) => n === "prueba_guardar").map(([, a]) => a);

beforeEach(() => {
  usuario = { id: "alumno" };
  aviso = null;
  llamadas.length = 0;
  respuestasBase = {
    prueba_estado: { data: base() }, prueba_entrar: { data: base() },
    prueba_guardar: { data: { estado: "guardado", version: 5 } },
  };
  vi.spyOn(console, "error").mockImplementation(() => {});
});

describe("quién entra", () => {
  it("sin sesión o sin el aviso vigente no llega a la base", async () => {
    usuario = null;
    expect((await GET()).status).toBe(401);
    expect((await pedir({ accion: "entrar", codigo: "X" })).status).toBe(401);
    usuario = { id: "alumno" };
    aviso = Response.json({ error: "aviso" }, { status: 403 });
    expect((await GET()).status).toBe(403);
    expect((await pedir(avance())).status).toBe(403);
    expect(llamadas).toEqual([]);
  });

  it("usa siempre al alumno de la sesión, no uno que venga en el pedido", async () => {
    await GET();
    await pedir({ accion: "entrar", codigo: "X", usuario: "otro", p_usuario: "otro" });
    await pedir({ ...avance(), usuario: "otro", p_usuario: "otro" });
    expect(llamadas.length).toBe(4);
    expect(llamadas.every(([, args]) => args.p_usuario === "alumno")).toBe(true);
  });
});

describe("lo que sale al navegador", () => {
  it("ninguna respuesta lleva claves, errores ni la forma, aunque la base los tuviera", async () => {
    const textos = [];
    for (const accion of ["guardado", "entregada", "conflicto"]) {
      respuestasBase.prueba_guardar = { data: { estado: accion, version: 5, editor: null, paso: 1, ...privado, forma: "SECRETO" } };
      textos.push(await (await pedir(avance())).text(), await (await pedir(avance(completas, "entregar"))).text());
    }
    textos.push(await (await GET()).text(), await (await pedir({ accion: "entrar", codigo: "X" })).text());
    for (const estado of ["cerrada", "fuera_de_lista", "codigo", "terminada"]) {
      respuestasBase.prueba_estado = { data: { ...base(), estado, guardada: true, correo: "ana@alum.example" } };
      const res = await GET();
      expect(res.status, estado).toBe(200);
      textos.push(await res.text());
    }
    respuestasBase.prueba_estado = { data: baseEncuesta() };
    textos.push(await (await GET()).text());
    expect(textos.at(-1)).toContain('"sola":true');
    for (const texto of textos) {
      expect(texto).not.toMatch(/SECRETO|7654|9876|clave|porque|errores|unidad|puntos|"contenido"|"version":"/);
    }
  });

  it("antes del código y al terminar no manda preguntas", async () => {
    respuestasBase.prueba_estado = { data: { ...base(), estado: "codigo" } };
    expect(await (await GET()).json()).toEqual({ estado: "codigo", momento: "entrada" });
    respuestasBase.prueba_estado = { data: { ...base(), estado: "terminada" } };
    expect(await (await GET()).json()).toEqual({ estado: "terminada", momento: "entrada" });
  });

  it("devuelve lo avanzado al recargar y no se guarda en ninguna caché", async () => {
    const res = await GET();
    expect(res.headers.get("cache-control")).toBe("no-store");
    expect(await res.json()).toMatchObject({ version: 4, posicion: 2, respuestas: { preguntas: { e01: "a" } } });
  });

  it("si lo guardado no calza con las preguntas falla, en vez de mostrarlo vacío", async () => {
    respuestasBase.prueba_estado = { data: { ...base(), respuestas: { preguntas: { z9: "a" }, parrafo: null } } };
    expect((await GET()).status).toBe(502);
    respuestasBase.prueba_estado = { data: { ...baseEncuesta(), respuestas: { h2: ["a", "c"] } } };
    expect((await GET()).status).toBe(502);
  });
});

describe("código del aula", () => {
  it("dice si está mal y cuánto esperar", async () => {
    respuestasBase.prueba_entrar = { data: { estado: "codigo_incorrecto" } };
    expect((await pedir({ accion: "entrar", codigo: "X" })).status).toBe(422);
    respuestasBase.prueba_entrar = { data: { estado: "espera", segundos: 61 } };
    const res = await pedir({ accion: "entrar", codigo: "X" });
    expect(res.status).toBe(429);
    expect((await res.json()).error).toContain("2 min");
  });

  it("el código tecleado no llega a ningún registro", async () => {
    const registros = (["log", "info", "warn", "error", "debug"] as const).map((n) => vi.spyOn(console, n).mockImplementation(() => {}));
    for (const respuesta of [{ error: { code: "57014" } }, { data: { raro: true } }, { data: { estado: "codigo_incorrecto" } }, { data: base() }]) {
      respuestasBase.prueba_entrar = respuesta;
      await pedir({ accion: "entrar", codigo: "TECLEADO-9" });
    }
    const escrito = JSON.stringify(registros.map((r) => r.mock.calls));
    expect(escrito).toContain("57014");
    expect(escrito).not.toContain("TECLEADO");
  });
});

describe("guardar y entregar", () => {
  it("guarda tal como se escribió", async () => {
    const res = await pedir(avance());
    expect([res.status, await res.json()]).toEqual([200, { estado: "guardado", version: 5 }]);
    expect(guardados()[0]).toEqual({
      p_usuario: "alumno", p_id: ID, p_parte: "prueba", p_version: 4, p_editor: PESTANA, p_paso: 1, p_posicion: 3, p_entregar: false, p_respuestas: completas,
    });
  });

  it.each<[string, unknown]>([
    ["una pregunta que no es de su forma", { ...completas, preguntas: { e09: "a" } }],
    ["una opción que no existe", { ...completas, preguntas: { e01: "c" } }],
    ["un texto que no es texto", { ...completas, preguntas: { e02: { a: 1 } } }],
    ["un texto demasiado largo", { ...completas, preguntas: { e02: "x".repeat(MAX_TEXTO + 1) } }],
    ["un párrafo demasiado largo", { ...completas, parrafo: "x".repeat(MAX_PARRAFO + 1) }],
    ["nada", null],
    ["una propiedad heredada", JSON.parse('{"preguntas": {"__proto__": "a"}, "parrafo": null}')],
  ])("rechaza %s", async (_, respuestas) => {
    expect((await pedir(avance(respuestas))).status).toBe(400);
    expect((await pedir(avance(respuestas, "entregar"))).status).toBe(400);
    expect(guardados()).toEqual([]);
  });

  it.each<[string, unknown]>([
    ["una opción repetida", { h2: ["a", "a"] }],
    ["«ninguno» junto con otra", { h2: ["a", "c"] }],
    ["una lista donde va una sola", { h3: ["a"] }],
    ["un grado que no existe", { h3: "z" }],
    ...["tres", "21", "-1", "1.5", "05", ""].map((n): [string, unknown] => [`el número «${n}»`, { h1: n }]),
    ["una pregunta de la prueba", { e01: "a" }],
  ])("en la encuesta rechaza %s", async (_, respuestas) => {
    respuestasBase.prueba_estado = { data: baseEncuesta() };
    expect((await pedir(avance(respuestas, "guardar", "encuesta"))).status).toBe(400);
    expect((await pedir(avance(respuestas, "entregar", "encuesta"))).status).toBe(400);
    expect(guardados()).toEqual([]);
  });

  it("guarda la encuesta aparte, y solo cuando le toca", async () => {
    expect((await pedir(avance(habitos, "guardar", "encuesta"))).status).toBe(404);
    respuestasBase.prueba_estado = { data: baseEncuesta() };
    expect((await pedir(avance(habitos, "guardar", "encuesta"))).status).toBe(200);
    expect((await pedir(avance({ h1: "0", h2: ["c"] }, "guardar", "encuesta"))).status).toBe(200);
    expect(guardados()).toMatchObject([{ p_parte: "encuesta", p_respuestas: habitos }, { p_parte: "encuesta", p_respuestas: { h1: "0", h2: ["c"] } }]);
    // Una pestaña vieja con la prueba abierta no guarda nada.
    expect(await (await pedir(avance())).json()).toEqual({ estado: "entregada" });
    expect(guardados().length).toBe(2);
  });

  it("separar o unir palabras sí es una corrección del párrafo", async () => {
    expect((await pedir(avance({ ...completas, parrafo: "Un par rafo." }, "entregar"))).status).toBe(200);
  });

  it("rechaza un pedido enorme o ilegible sin tocar la base", async () => {
    expect((await pedir({ ...avance(), relleno: "x".repeat(170 * 1024) })).status).toBe(413);
    expect((await pedir("{")).status).toBe(400);
    expect((await pedir({ ...avance(), paso: 0 })).status).toBe(400);
    expect(llamadas).toEqual([]);
  });

  it("acepta los topes completos, con el peor caso de escapes", async () => {
    const respuestas = { ...completas, preguntas: { e02: "\u0001".repeat(MAX_TEXTO) }, parrafo: "ñ\n".repeat(MAX_PARRAFO / 2) };
    expect((await pedir(avance(respuestas))).status).toBe(200);
  });

  it("cambia solo lo que la base no puede guardar", async () => {
    await pedir(avance({ ...completas, preguntas: { e02: "a\u0000b \ud83d 😀" } }));
    expect(guardados()[0].p_respuestas).toMatchObject({ preguntas: { e02: "a\ufffdb \ufffd 😀" } });
  });

  it("avisa del conflicto y no lo da por guardado", async () => {
    for (const estado of ["conflicto", "atrasado"]) {
      respuestasBase.prueba_guardar = { data: { estado, version: 9, editor: PESTANA, paso: 3 } };
      const res = await pedir(avance());
      expect([res.status, await res.json()]).toEqual([409, { estado, version: 9, editor: PESTANA, paso: 3 }]);
    }
  });

  it.each<[string, unknown, string[]]>([
    ["todo vacío", { preguntas: {}, parrafo: null }, ["e01", "e02", "p1"]],
    ["un texto de espacios", { ...completas, preguntas: { e01: "b", e02: " \n\t " } }, ["e02"]],
    ["una pregunta sin responder", { ...completas, preguntas: { e02: "x" } }, ["e01"]],
    ["el párrafo borrado", { ...completas, parrafo: "  " }, ["p1"]],
    ["el párrafo igual al original", { ...completas, parrafo: "Un parrafo." }, ["p1"]],
    ["el párrafo con solo espacios o saltos de más", { ...completas, parrafo: " Un\n parrafo. " }, ["p1"]],
  ])("la prueba con %s se guarda, pero no se entrega", async (_, respuestas, faltan) => {
    const res = await pedir({ ...avance(respuestas, "entregar"), forma: { preguntas: [] }, faltan: [] });
    expect([res.status, await res.json()]).toEqual([422, { estado: "faltan", faltan, error: "Todavía falta responder algo." }]);
    expect(guardados()).toEqual([]);
    expect((await pedir(avance(respuestas))).status).toBe(200);
    expect(guardados()).toMatchObject([{ p_entregar: false, p_respuestas: respuestas }]);
  });

  it.each<[string, unknown, string[]]>([
    ["todo vacío", {}, ["h1", "h2", "h3"]],
    ["una lista vacía", { ...habitos, h2: [] }, ["h2"]],
    ["una sin responder", { h1: "0", h2: ["c"] }, ["h3"]],
  ])("la encuesta con %s se guarda, pero no se entrega", async (_, respuestas, faltan) => {
    respuestasBase.prueba_estado = { data: baseEncuesta() };
    const res = await pedir(avance(respuestas, "entregar", "encuesta"));
    expect([res.status, await res.json()]).toMatchObject([422, { estado: "faltan", faltan }]);
    expect(guardados()).toEqual([]);
    expect((await pedir(avance(respuestas, "guardar", "encuesta"))).status).toBe(200);
  });

  it("completas, se entregan", async () => {
    respuestasBase.prueba_guardar = { data: { estado: "entregada", version: 5 } };
    const res = await pedir(avance(completas, "entregar"));
    expect([res.status, await res.json()]).toEqual([200, { estado: "entregada" }]);
    respuestasBase.prueba_estado = { data: baseEncuesta() };
    expect((await pedir(avance(habitos, "entregar", "encuesta"))).status).toBe(200);
    expect(guardados().map((g) => g.p_entregar)).toEqual([true, true]);
  });

  it("lo entregado no se vuelve a guardar", async () => {
    respuestasBase.prueba_estado = { data: baseEncuesta() };
    expect(await (await pedir(avance(completas, "entregar"))).json()).toEqual({ estado: "entregada" });
    respuestasBase.prueba_estado = { data: { estado: "terminada", momento: "entrada" } };
    expect(await (await pedir(avance())).json()).toEqual({ estado: "entregada" });
    expect(await (await pedir(avance(habitos, "entregar", "encuesta"))).json()).toEqual({ estado: "entregada" });
    expect(guardados()).toEqual([]);
  });

  it("la prueba de otro no existe", async () => {
    respuestasBase.prueba_estado = { data: { estado: "sin_prueba" } };
    expect((await pedir(avance())).status).toBe(404);
  });

  it("si la base falla no dice que guardó, y al registro no va lo escrito", async () => {
    respuestasBase.prueba_guardar = { error: { code: "57014" } };
    expect((await pedir(avance(completas, "entregar"))).status).toBe(502);
    respuestasBase.prueba_guardar = { data: { raro: true } };
    expect((await pedir(avance())).status).toBe(502);
    expect(JSON.stringify(vi.mocked(console.error).mock.calls)).not.toContain("sol");
  });
});

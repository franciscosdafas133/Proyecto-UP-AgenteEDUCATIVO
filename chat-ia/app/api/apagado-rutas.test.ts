import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { EN_PAUSA, funcionesApagadas } from "@/lib/apagado";
import { TEMAS } from "@/lib/temas";

// T21: con la función en PLUMA_APAGADO la ruta responde 503 sin leer el cuerpo,
// sin abrir Supabase (ni reservar cupo), sin tomar turno de concurrencia y sin llamar al motor.
const pedirJSON = vi.fn();
const abrirFlujo = vi.fn();
const ejecutarPython = vi.fn();
const tomarCupo = vi.fn(() => true);
const tomarCupoPractica = vi.fn(() => true);
const createClient = vi.fn();
const rpc = vi.fn();
const crearServicio = vi.fn(() => null);

vi.mock("@/lib/pluma-servicio", () => ({
  pedirJSON: (...args: unknown[]) => pedirJSON(...args),
  abrirFlujo: (...args: unknown[]) => abrirFlujo(...args),
  usarServidor: () => true,
}));
vi.mock("@/lib/pluma-proceso", async () => ({
  ejecutarPython: (...args: unknown[]) => ejecutarPython(...args),
  cupoChat: (await import("@/lib/pruebas/cupo")).cupoFalso(() => tomarCupo()),
  mensajeAlumno: () => "error",
}));
vi.mock("@/lib/practica", async (original) => ({
  ...(await original<typeof import("@/lib/practica")>()),
  cupoPractica: (await import("@/lib/pruebas/cupo")).cupoFalso(() => tomarCupoPractica()),
}));
vi.mock("@/lib/supabase/servicio", () => ({ crearServicio: () => crearServicio() }));
vi.mock("@/lib/supabase/server", () => ({
  createClient: async () => {
    createClient();
    // Sin sesión: la ruta activa corta en 401 sin llegar al motor.
    return { auth: { getUser: async () => ({ data: { user: null } }) }, rpc };
  },
}));

let leyoCuerpo = false;

function pedido(ruta: string, cuerpo: unknown, tipo = "application/json") {
  const bytes = new TextEncoder().encode(typeof cuerpo === "string" ? cuerpo : JSON.stringify(cuerpo));
  const body = new ReadableStream<Uint8Array>({
    pull(controller) {
      leyoCuerpo = true;
      controller.enqueue(bytes);
      controller.close();
    },
  }, { highWaterMark: 0 });
  return new Request(`http://localhost/api/${ruta}`, {
    method: "POST", headers: { "Content-Type": tipo }, body, duplex: "half",
  } as RequestInit);
}

const casos = {
  chat: async () => (await import("./chat/route")).POST(pedido("chat", { messages: [{ role: "user", content: "hola" }], sesionId: "s" })),
  foto: async () => (await import("./foto/route")).POST(pedido("foto", "\xff\xd8\xff", "image/jpeg")),
  practica: async () => (await import("./practica/route")).POST(pedido("practica", { accion: "iniciar", temaId: TEMAS[0].id })),
  quiz: async () => (await import("./quiz/route")).POST(pedido("quiz", { accion: "armar", modo: "temas", temas: [TEMAS[0].id] })),
} as const;
type Ruta = keyof typeof casos;
const RUTAS = Object.keys(casos) as Ruta[];

function sinEfectos() {
  expect(leyoCuerpo).toBe(false);
  expect(createClient).not.toHaveBeenCalled();
  expect(rpc).not.toHaveBeenCalled();
  expect(tomarCupo).not.toHaveBeenCalled();
  expect(tomarCupoPractica).not.toHaveBeenCalled();
  expect(pedirJSON).not.toHaveBeenCalled();
  expect(abrirFlujo).not.toHaveBeenCalled();
  expect(ejecutarPython).not.toHaveBeenCalled();
}

// La ruta activa avanzó: leyó el cuerpo o abrió la sesión.
function siguio() {
  expect(leyoCuerpo || createClient.mock.calls.length > 0).toBe(true);
}

async function mensaje(res: Response, ruta: Ruta) {
  return ruta === "chat" ? res.text() : (await res.json()).error;
}

describe("PLUMA_APAGADO", () => {
  beforeEach(() => {
    leyoCuerpo = false;
    vi.clearAllMocks();
  });
  afterEach(() => {
    delete process.env.PLUMA_APAGADO;
  });

  for (const ruta of RUTAS) {
    it(`${ruta}: responde 503 sin cuerpo, cupo, concurrencia ni motor`, async () => {
      process.env.PLUMA_APAGADO = ruta;
      const res = await casos[ruta]();
      expect(res.status).toBe(503);
      expect(await mensaje(res, ruta)).toBe(EN_PAUSA);
      sinEfectos();
    });

    it(`${ruta}: sigue activa si se apaga otra función`, async () => {
      process.env.PLUMA_APAGADO = RUTAS.filter((otra) => otra !== ruta).join(", ");
      const res = await casos[ruta]();
      expect(res.status).not.toBe(503);
      siguio();
    });

    it(`${ruta}: «todo» la apaga`, async () => {
      process.env.PLUMA_APAGADO = " TODO ";
      const res = await casos[ruta]();
      expect(res.status).toBe(503);
      sinEfectos();
    });

    it(`${ruta}: sin la variable funciona`, async () => {
      const res = await casos[ruta]();
      expect(res.status).not.toBe(503);
      siguio();
    });
  }
});

describe("funcionesApagadas", () => {
  it("lee la lista sin distinguir mayúsculas y con espacios", () => {
    expect([...funcionesApagadas(" Chat , QUIZ,,desconocida ")].sort()).toEqual(["chat", "quiz"]);
  });
  it("vacía o sin definir no apaga nada", () => {
    expect(funcionesApagadas(undefined).size).toBe(0);
    expect(funcionesApagadas("  ").size).toBe(0);
  });
  it("«todo» apaga las cuatro", () => {
    expect([...funcionesApagadas("todo")].sort()).toEqual(["chat", "foto", "practica", "quiz"]);
  });
});

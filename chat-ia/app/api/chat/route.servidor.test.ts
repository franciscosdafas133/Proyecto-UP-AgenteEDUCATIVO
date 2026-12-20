import { afterAll, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import { VERSION_AVISO } from "@/lib/perfil";
import { soltarCupo, tomarCupo } from "@/lib/pluma-proceso";
import { apagarDoble, liberar, salud, usarDoble } from "@/lib/pruebas/doble";

// Ruta real con el cupo real y pluma-servicio real contra el doble del servidor Python.
// Solo Supabase es un doble.

// Cada pedido es de otro alumno salvo que la prueba fije uno: el tope por alumno es 1.
let siguiente = 0;
let alumnoFijo: string | null = null;
vi.mock("@/lib/supabase/server", () => ({ createClient: async () => cliente(alumnoFijo ?? `u${(siguiente += 1)}`) }));
vi.mock("@/lib/supabase/servicio", () => ({ crearServicio: () => null }));

function cadena(alLeer: unknown, alEsperar: unknown = { data: [], error: null }) {
  const nodo = {
    select: () => nodo,
    eq: () => nodo,
    order: () => nodo,
    limit: () => nodo,
    maybeSingle: async () => alLeer,
    insert: () =>
      Object.assign(Promise.resolve({ data: null, error: null }), {
        select: () => ({ maybeSingle: async () => ({ data: { id: "turno-1" }, error: null }) }),
      }),
    then: (ok: (valor: unknown) => unknown, mal?: (error: unknown) => unknown) =>
      Promise.resolve(alEsperar).then(ok, mal),
  };
  return nodo;
}

function cliente(id: string) {
  return {
    auth: { getUser: async () => ({ data: { user: { id } } }) },
    from: (tabla: string) => {
      if (tabla === "perfiles") return cadena({ data: { rol: "alumno", es_demo: false, consentimiento_en: "2026-12-06T00:00:00Z", consentimiento_version: VERSION_AVISO }, error: null });
      if (tabla === "cursos") return cadena({ data: { id: "curso" }, error: null });
      if (tabla === "sesiones") return cadena({ data: { id: "sesion" }, error: null });
      return cadena(null, { data: [], error: null });
    },
    rpc: async (nombre: string) => ({ data: nombre === "reservar_uso" ? true : null, error: null }),
  };
}

// Cupos libres sin alterar el contador (2 - en curso).
function libres(): number {
  let tomados = 0;
  while (tomarCupo()) tomados += 1;
  for (let i = 0; i < tomados; i += 1) soltarCupo();
  return tomados;
}

async function preguntar(modo: string, signal?: AbortSignal) {
  const { POST } = await import("./route");
  return POST(new Request("https://pluma.local/api/chat", {
    method: "POST",
    signal,
    body: JSON.stringify({ messages: [{ role: "user", content: modo }] }),
  }));
}

describe("POST /api/chat con el servidor persistente", () => {
  beforeAll(() => usarDoble());
  beforeEach(() => {
    alumnoFijo = null;
    vi.spyOn(console, "error").mockImplementation(() => {});
  });
  afterAll(() => apagarDoble());

  it("mantiene el cupo mientras transmite: el tercero recibe 429 hasta que uno termina", async () => {
    const a = await preguntar("esperar:a");
    const b = await preguntar("esperar:b");
    expect(a.status).toBe(200);
    expect(b.status).toBe(200);
    expect(libres()).toBe(0);

    const tercera = await preguntar("rapido");
    expect(tercera.status).toBe(429);
    expect(await tercera.text()).toMatch(/muchas consultas/);
    expect((await salud()).activos).toBe(2);

    await liberar("a");
    expect(await a.text()).toMatch(/^hola pid:\d+$/);
    // A soltó su cupo una sola vez: B sigue contando.
    expect(libres()).toBe(1);

    const cuarta = await preguntar("rapido");
    expect(cuarta.status).toBe(200);
    expect(await cuarta.text()).toMatch(/^hola pid:\d+$/);
    expect(libres()).toBe(1);

    await liberar("b");
    await b.text();
    expect(libres()).toBe(2);
    expect((await salud()).maximo).toBeLessThanOrEqual(2);
  });

  it("un alumno no ocupa los dos cupos: su segunda pregunta simultánea recibe 429", async () => {
    alumnoFijo = "mismo";
    const a = await preguntar("esperar:m0");
    expect(a.status).toBe(200);
    const segunda = await preguntar("rapido");
    expect(segunda.status).toBe(429);
    expect(await segunda.text()).toMatch(/muchas consultas/);
    expect(libres()).toBe(1);
    alumnoFijo = null;
    const otro = await preguntar("rapido");
    expect(otro.status).toBe(200);
    await otro.text();
    await liberar("m0");
    await a.text();
    alumnoFijo = "mismo";
    const despues = await preguntar("rapido");
    expect(despues.status).toBe(200);
    await despues.text();
    expect(libres()).toBe(2);
  });

  it("libera el cupo una sola vez tras un error del flujo", async () => {
    const otra = await preguntar("esperar:e");
    const res = await preguntar("error");
    expect(res.status).toBe(200);
    await expect(res.text()).rejects.toBeDefined();
    expect(libres()).toBe(1);
    await liberar("e");
    await otra.text();
    expect(libres()).toBe(2);
  });

  it("libera el cupo una sola vez si el alumno cancela a mitad del flujo", async () => {
    const otra = await preguntar("esperar:c0");
    const control = new AbortController();
    const res = await preguntar("esperar:c1", control.signal);
    expect(res.status).toBe(200);
    expect(libres()).toBe(0);
    control.abort();
    await expect(res.text()).rejects.toBeDefined();
    expect(libres()).toBe(1);
    await liberar("c0");
    await otra.text();
    expect(libres()).toBe(2);
  });

  it("libera el cupo una sola vez si se cancela el cuerpo de la respuesta", async () => {
    const otra = await preguntar("esperar:d0");
    const res = await preguntar("esperar:d1");
    expect(libres()).toBe(0);
    await res.body!.cancel();
    expect(libres()).toBe(1);
    await liberar("d1");
    await liberar("d0");
    await otra.text();
    expect(libres()).toBe(2);
  });

  it("cancelar antes de las cabeceras responde 499, no mata el proceso y la otra pregunta termina", async () => {
    const { pid } = await salud();
    const control = new AbortController();
    const cancelada = preguntar("lento:600", control.signal);
    const otra = preguntar("lento:250");
    setTimeout(() => control.abort(), 50);
    expect((await cancelada).status).toBe(499);
    const res = await otra;
    expect(res.status).toBe(200);
    expect(await res.text()).toBe(`hola pid:${pid}`);
    expect((await salud()).pid).toBe(pid);
    expect(libres()).toBe(2);
  });
});

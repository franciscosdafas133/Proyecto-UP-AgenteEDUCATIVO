// @vitest-environment jsdom
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { act, createElement as h } from "react";
import { createRoot, type Root } from "react-dom/client";
import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import BotonPruebas from "@/components/pruebas/BotonPruebas";
import { ProveedorFecha, SelectorFecha } from "@/components/pruebas/FechaPrueba";
import FormCuenta from "@/components/pruebas/FormCuenta";
import Franja from "@/components/pruebas/Franja";
import QuitarBoton from "@/components/pruebas/QuitarBoton";
import Reiniciar from "@/components/pruebas/Reiniciar";
import { GALLETA_BOTON, GALLETA_FECHA, GALLETA_FRANJA } from "@/lib/probador";

const abrirSimulado = vi.fn(async (_n: number, _f?: string) => "/");
const volverAPropia = vi.fn(async (_p: boolean) => "/pruebas");
const reiniciar = vi.fn(async (_c: number | "todos") => true);
const marcarBoton = vi.fn(async (_p: boolean) => {});
let acceso: string | null | undefined = null;
let rol = "docente";
let ruta = "/";
let galletas: { name: string; value: string }[] = [];
const leerSimulados = vi.fn();
const leerHiloSimulado = vi.fn();
vi.mock("@/lib/probador-servidor", () => ({
  abrirSimulado: (...args: [number, string?]) => abrirSimulado(...args), volverAPropia: (p: boolean) => volverAPropia(p), reiniciar: (c: number | "todos") => reiniciar(c),
  marcarBoton: (p: boolean) => marcarBoton(p), accesoPruebas: async () => acceso, leerSimulados: () => leerSimulados(), leerHiloSimulado: (n: number) => leerHiloSimulado(n),
}));
vi.mock("@/lib/perfil", () => ({ obtenerPerfil: async () => ({ perfil: { rol } }) }));
vi.mock("next/headers", () => ({
  cookies: async () => ({ getAll: () => galletas, get: (n: string) => galletas.find(({ name }) => name === n) }),
}));
vi.mock("next/navigation", () => ({ usePathname: () => ruta, redirect: (a: string) => { throw new Error(`redirige a ${a}`); } }));

import { POST as cambiar } from "./cuenta/route";
import Pruebas from "./page";
import { POST as borrar } from "./reiniciar/route";

const pedir = (ruta: typeof cambiar, cuenta?: string, extra: Record<string, string> = {}) =>
  ruta(new Request("https://x/", { method: "POST", body: new URLSearchParams({ ...(cuenta === undefined ? {} : { cuenta }), ...extra }) }));
const FUERA = [undefined, "", "7", "-1", "01", "1 ", "3.0", "todas", "00000000-0000-4000-8000-000000000001", "ana@inventado"];

beforeEach(() => {
  vi.clearAllMocks();
  acceso = null;
  rol = "docente";
  galletas = [];
  const alumno = { numero: 1, nombre: "Ana Inventada", ultima: "2026-12-24T15:00:00Z", conversaciones: 1, practicas: 2, quizzes: 0, prueba: "entregada" };
  leerSimulados.mockResolvedValue([alumno, { ...alumno, numero: 2, nombre: "Luis Inventado", ultima: null }]);
  leerHiloSimulado.mockResolvedValue([{ sesion_id: "s", turno_id: "t", rol: "user", texto: "¿Qué es una coma?", creado: "2026-12-24T15:00:00Z" }]);
});

describe("las rutas", () => {
  it("cambiar de cuenta solo acepta un número de la lista, la sala o la propia", async () => {
    for (const malo of FUERA) expect((await pedir(cambiar, malo)).headers.get("location")).toBe("/pruebas");
    expect((await cambiar(new Request("https://x/", { method: "POST" }))).headers.get("location")).toBe("/pruebas");
    expect(abrirSimulado).not.toHaveBeenCalled();
    await pedir(cambiar, "6");
    await pedir(cambiar, "0");
    await pedir(cambiar, "3", { fecha: "2027-01-12" });
    await pedir(cambiar, "1", { fecha: "" });
    await pedir(cambiar, "propia");
    await pedir(cambiar, "otro");
    expect(abrirSimulado.mock.calls).toEqual([[6], [0], [3, "2027-01-12"], [1, ""]]);
    expect(volverAPropia.mock.calls).toEqual([[false], [true]]);
  });

  it("reiniciar solo acepta a uno de los 6 o a todos, y dice si salió bien", async () => {
    for (const malo of [...FUERA, "0", "propia"]) await pedir(borrar, malo);
    expect(reiniciar).not.toHaveBeenCalled();
    expect((await pedir(borrar, "2")).headers.get("location")).toBe("/pruebas?aviso=listo");
    reiniciar.mockResolvedValueOnce(false);
    expect((await pedir(borrar, "todos")).headers.get("location")).toBe("/pruebas?aviso=reiniciar");
    expect(reiniciar.mock.calls).toEqual([[2], ["todos"]]);
  });
});

describe("la página", () => {
  const ver = async (busqueda = {}) => renderToStaticMarkup(await Pruebas({ searchParams: Promise.resolve(busqueda) }));

  it("sin permiso manda al inicio y no lee nada", async () => {
    await expect(ver()).rejects.toThrow("redirige a /");
    expect(leerSimulados).not.toHaveBeenCalled();
  });

  it("solo quita el botón si la base dice que esa cuenta ya no puede probar", async () => {
    const sesion = { name: "sb-inventado-auth-token", value: "x" };
    const boton = { name: GALLETA_BOTON, value: "1" };
    galletas = [sesion, boton];
    expect((await Pruebas({ searchParams: Promise.resolve({}) })).type).toBe(QuitarBoton);
    acceso = undefined;
    await expect(ver()).rejects.toThrow("redirige a /");
    acceso = null;
    galletas = [sesion, boton, { name: GALLETA_FRANJA, value: "Ana" }];
    await expect(ver()).rejects.toThrow("redirige a /");
    expect(leerSimulados).not.toHaveBeenCalled();
  });

  it("el botón para salir dice a dónde lleva", async () => {
    acceso = "probador";
    expect(await ver()).toMatch(/href="\/docente"[^>]*>Volver a mi sala</);
    rol = "alumno";
    expect(await ver()).toMatch(/href="\/"[^>]*>Volver a EDÜKA</);
    acceso = "desarrollador";
    for (rol of ["alumno", "docente"]) expect(await ver()).toMatch(/href="\/desarrollador"[^>]*>Volver a la vista del desarrollador</);
  });

  it("muestra qué hizo cada uno, la lista de fechas y «Reiniciar todas» solo a un desarrollador", async () => {
    acceso = "probador";
    const html = await ver();
    expect(html).toContain("Ana Inventada");
    expect(html).toContain("1 conversación · 2 prácticas · 0 quizzes");
    expect(html).toContain("Todavía no hizo nada.");
    expect(html).toContain("Fecha del curso");
    expect(html).toContain('value="2027-01-04"');
    expect(html).toContain('value="2027-01-12"');
    expect(html).toContain('value="2027-02-18"');
    expect(html).not.toContain("Reiniciar todas");
    acceso = "desarrollador";
    expect(await ver()).toContain("Reiniciar todas las pruebas");
  });

  it("abre la conversación de uno; un número ajeno muestra la lista", async () => {
    acceso = "probador";
    // El detalle es un componente del servidor: aquí basta con saber cuál se eligió.
    await expect(ver({ alumno: "1" })).rejects.toThrow();
    expect(leerHiloSimulado).toHaveBeenCalledWith(1);
    leerHiloSimulado.mockClear();
    expect(await ver({ alumno: "9" })).toContain("Luis Inventado");
    expect(leerHiloSimulado).not.toHaveBeenCalled();
  });

  it("distingue un error de lectura de que falte elegir a los alumnos", async () => {
    acceso = "probador";
    leerSimulados.mockResolvedValueOnce(null);
    expect(await ver()).toContain("No se pudieron leer estos datos");
    leerSimulados.mockResolvedValueOnce([]);
    expect(await ver()).toContain("Todavía no se eligieron los alumnos simulados");
  });
});

it("el botón «Modo de pruebas» sale en todas las páginas, menos en /pruebas y en /desarrollador, que ya lo tiene", () => {
  const con = (donde: string) => { ruta = donde; return renderToStaticMarkup(h(BotonPruebas)); };
  for (const donde of ["/", "/docente", "/prueba", "/repaso"]) expect(con(donde)).toMatch(/href="\/pruebas"/);
  for (const donde of ["/pruebas", "/desarrollador", "/desarrollador/docente"]) expect(con(donde)).toBe("");
});

it("las páginas no preguntan si la cuenta es simulada: solo el layout sabe del modo de pruebas", () => {
  const raiz = process.cwd();
  // Las rutas de /api y «Datos de prueba» marcan qué filas son de ensayo; no pintan nada.
  const aparte = /^(app\/(api|pruebas)\/|app\/auth\/(callback|salir)\/|app\/docente\/datos-prueba\.ts|components\/pruebas\/)|\.test\.tsx?$/;
  const preguntan = ["app", "components"]
    .flatMap((carpeta) => (readdirSync(join(raiz, carpeta), { recursive: true }) as string[]).map((archivo) => `${carpeta}/${archivo}`))
    .filter((archivo) => /\.tsx?$/.test(archivo) && !aparte.test(archivo))
    .filter((archivo) => /es_demo|simulad|lib\/probador|eduka-(propia|prueba|puede-probar)/i.test(readFileSync(join(raiz, archivo), "utf8")));
  expect(preguntan).toEqual(["app/layout.tsx"]);
});

describe("en el navegador", () => {
  let caja: HTMLDivElement;
  let raiz: Root;
  const boton = (texto: string) => [...caja.querySelectorAll("button")].find((b) => b.textContent === texto);
  beforeEach(() => {
    vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
    caja = document.body.appendChild(document.createElement("div"));
    raiz = createRoot(caja);
    caja.addEventListener("submit", (e) => e.preventDefault());
    localStorage.clear();
  });
  afterEach(async () => {
    await act(async () => raiz.unmount());
    caja.remove();
    vi.unstubAllGlobals();
  });

  it("al cambiar de cuenta borra las conversaciones guardadas, también las que se escriben al irse", async () => {
    localStorage.setItem("chat-ia:conversations:x:1", "SECRETO");
    localStorage.setItem("theme", "dark");
    const vista = await Franja({ nombre: "Ana Inventada" });
    await act(async () => raiz.render(vista));
    expect(caja.textContent).toContain("Modo prueba · Alumno simulado: Ana Inventada");
    await act(async () => boton("Ver la sala")!.click());
    expect(localStorage.length).toBe(1);
    localStorage.setItem("chat-ia:conversations:x:1", "SECRETO");
    window.dispatchEvent(new Event("pagehide"));
    expect({ ...localStorage }).toEqual({ theme: "dark" });
  });

  it.each([["Ana Inventada", "Otro alumno"], [null, "Elegir alumno"]])("la franja distingue elegir alumno de volver a la cuenta propia (%s)", async (nombre, elegir) => {
    const vista = await Franja({ nombre });
    await act(async () => raiz.render(vista));
    const pide = (texto: string) => new FormData(boton(texto)!.closest("form")!).get("cuenta");
    expect([pide(elegir), pide("Volver a mi cuenta")]).toEqual(["otro", "propia"]);
  });

  it("la franja muestra la fecha elegida en alumno y en la sala, e ignora una fecha inválida", async () => {
    galletas = [{ name: GALLETA_FECHA, value: "2027-01-12" }];
    let vista = await Franja({ nombre: "Ana Inventada" });
    await act(async () => raiz.render(vista));
    expect(caja.textContent).toContain("Modo prueba · Alumno simulado: Ana Inventada · 12 ene");
    vista = await Franja({ nombre: null });
    await act(async () => raiz.render(vista));
    expect(caja.textContent).toContain("Modo prueba · Sala de la profesora · 12 ene");
    galletas = [{ name: GALLETA_FECHA, value: "2027-03-01" }];
    vista = await Franja({ nombre: "Ana Inventada" });
    await act(async () => raiz.render(vista));
    expect(caja.textContent).not.toContain("mar");
  });

  it("elegir una fecha en /pruebas la envía al entrar como alumno o sala, pero no al reiniciar", async () => {
    await act(async () => raiz.render(h(ProveedorFecha, {
      children: [
        h(SelectorFecha, { key: "f" }),
        h(FormCuenta, { key: "e", cuenta: "1", className: "", children: "Entrar" }),
        h(FormCuenta, { key: "b", accion: "/pruebas/reiniciar", cuenta: "1", className: "", children: "Borrar" }),
      ],
    })));
    const select = caja.querySelector("select")!;
    await act(async () => {
      Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value")!.set!.call(select, "2027-01-12");
      select.dispatchEvent(new Event("change", { bubbles: true }));
    });
    expect(new FormData(boton("Entrar")!.closest("form")!).get("fecha")).toBe("2027-01-12");
    expect(new FormData(boton("Borrar")!.closest("form")!).has("fecha")).toBe(false);
  });

  it("a quien ya no puede probar se le quita la marca del botón", async () => {
    await act(async () => raiz.render(h(QuitarBoton)));
    expect(marcarBoton.mock.calls).toEqual([[false]]);
  });

  it("reiniciar pide confirmar, dice qué se borra y se puede cancelar", async () => {
    await act(async () => raiz.render(h(Reiniciar, { cuenta: "2", nombre: "Ana Inventada" })));
    expect(caja.querySelector("form")).toBeNull();
    await act(async () => boton("Reiniciar a este alumno")!.click());
    expect(caja.textContent).toContain("¿Borrar todo lo de Ana Inventada?");
    expect(caja.textContent).toContain("conversaciones, prácticas, quizzes, fotos, prueba de entrada y encuesta");
    expect(new FormData(caja.querySelector("form")!).get("cuenta")).toBe("2");
    await act(async () => boton("Cancelar")!.click());
    expect(caja.querySelector("form")).toBeNull();
  });
});

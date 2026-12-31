import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { contenidoPrueba, revisada, type ContenidoPrueba } from "@/lib/prueba-revision";

vi.mock("@/app/docente/prueba/acciones", () => ({ guardarMarca: async () => ({ ok: true }) }));
vi.mock("@/components/Marca", () => ({ AvatarEduka: () => null, NombreEduka: () => null }));
const { default: RevisarPrueba } = await import("@/components/docente/RevisarPrueba");

// Datos inventados: las preguntas reales no van al repositorio.
const forma = (letra: string) => ({
  forma: letra, instrucciones: "Responde sin ayuda.",
  preguntas: [{
    id: "e01", unidad: 1, contenido: "articulo", tipo: "opcion" as const, consigna: `¿Cuál está bien? (${letra})`, texto: null,
    opciones: [{ id: "a", texto: "La agua fría" }, { id: "b", texto: "El agua fría" }], puntos: 1, clave: ["b"], porque: "Ante a tónica va «el» (manual, p. 29).",
  }],
  parrafo: { id: "p1", consigna: "Corrige el párrafo.", texto: "El arbol crecio.", puntos: 2,
    errores: [{ id: "x1", contenido: "acentuacion", fragmento: "arbol", correccion: ["árbol"] }] },
});
const contenido: ContenidoPrueba = contenidoPrueba.parse({
  version: "prueba", formas: { A: forma("A"), B: forma("B") },
  encuesta: { preguntas: [{ id: "h1", parte: "Tu tiempo", tipo: "numero", consigna: "¿Cuántas horas estudias?", opciones: null }] },
  consultas: [{ id: "c1", pregunta: "¿Cuántos minutos nos da?", propuesta: "28 minutos." }],
});
const ver = (props: Partial<Parameters<typeof RevisarPrueba>[0]>) =>
  renderToStaticMarkup(<RevisarPrueba contenido={contenido} revision={{}} sinGuardar={false} {...props} />);

describe("revisión de la prueba por la docente", () => {
  it("empieza explicando qué hacer y deja elegir la versión A o B", () => {
    const html = ver({});
    expect(html).toContain("Así verán la prueba sus alumnos");
    expect(html).toContain("Empezar con la versión A");
    expect(html).toContain("Versión B");
  });

  it("muestra la pregunta como la ve el alumno y, aparte, la respuesta y su revisión", () => {
    const html = ver({ abrirEn: { seccion: "B", paso: 1 } });
    expect(html).toContain("¿Cuál está bien? (B)");
    expect(html).toContain("Así la ve el alumno");
    expect(html).toContain("Ver respuesta");
    expect(html).toContain("El agua fría");
    expect(html).toContain("¿El contenido está bien?");
    expect(html).toContain("¿La pantalla se ve y se entiende bien?");
  });

  it("en el párrafo muestra los errores con su corrección", () => {
    const html = ver({ abrirEn: { seccion: "A", paso: 2 } });
    expect(html).toContain("árbol");
    expect(html).toContain("Corrige aquí mismo");
  });

  it("cuenta lo revisado: las pantallas, con veredicto; las consultas, con respuesta escrita", () => {
    expect(revisada("A", { contenido: "si", diseno: null, comentario: "" })).toBe(true);
    expect(revisada("A", { contenido: null, diseno: "si", comentario: "algo" })).toBe(false);
    expect(revisada("consultas", { contenido: null, diseno: null, comentario: "Sí, 28 minutos" })).toBe(true);
    const html = ver({ revision: { "A/e01": { contenido: "si", diseno: "si", comentario: "" } } });
    expect(html).toContain("1 de 3");
  });

  it("sin la prueba subida, avisa en vez de fallar", () => {
    expect(ver({ contenido: null })).toContain("La prueba todavía no está lista para revisar");
  });
});

describe("vista del equipo", () => {
  it("se ve igual que la de la docente, avisa que no se guarda y vuelve a la sala del equipo", () => {
    const html = ver({ soloMirar: true });
    expect(html).toContain("Vista del equipo.");
    expect(html).toContain("no se guarda");
    expect(html).toContain('href="/desarrollador/docente"');
    expect(html).toContain("Así verán la prueba sus alumnos");
  });
});

import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import path from "node:path";
import { createElement as h } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { POST as salir } from "@/app/auth/salir/route";
import MarcoIngreso from "@/app/login/layout";
import Home from "@/app/page";
import Repaso from "@/app/repaso/page";
import Consentimiento from "@/components/Consentimiento";
import { VERSION_AVISO } from "@/lib/perfil";
import { cargarRepaso } from "@/lib/repaso";
import PrivacidadPage from "./page";
import { INTRODUCCION, POLITICA, TITULO } from "./politica";

let perfil: Record<string, unknown> | null;
const signOut = vi.fn(async () => ({ error: null }));

vi.mock("next/navigation", () => ({
  useRouter: () => ({ refresh: vi.fn() }),
  redirect: (ruta: string) => { throw new Error(`redirect ${ruta}`); },
}));
vi.mock("@/components/Chat", () => ({ default: () => "CHAT" }));
vi.mock("@/lib/repaso", async (original) => ({
  ...await original<typeof import("@/lib/repaso")>(),
  cargarRepaso: vi.fn(async () => ({ turnos: [], pruebas: { total: 0, temas: [] }, errores: [], practicas: [], quizzes: [] })),
}));
vi.mock("@/lib/supabase/server", () => {
  const consulta = { select: () => consulta, eq: () => consulta, maybeSingle: async () => ({ data: perfil }) };
  return {
    createClient: async () => ({
      auth: { getUser: async () => ({ data: { user: { id: "u1", email: "alumno@alum.up.edu.pe" } } }), signOut },
      from: () => consulta,
    }),
  };
});

/** Lo que se lee, sin etiquetas. */
function texto(html: string) {
  return html.replace(/<[^>]+>/g, "\n").replace(/\s*\n\s*/g, "\n").trim();
}

const paginaPolitica = renderToStaticMarkup(h(PrivacidadPage));
const politica = texto(paginaPolitica);
const aviso = renderToStaticMarkup(h(Consentimiento));
const tarjeta = aviso.slice(aviso.indexOf("<section"), aviso.lastIndexOf("</main>"));
const [, detalle] = /<details[^>]*>.*?<\/summary>(.*)<\/details>/.exec(tarjeta)!;
const TERMINOS = [INTRODUCCION, ...POLITICA.flatMap(({ titulo, texto }) => [titulo, texto])];

// Huella de todo lo que se lee en la tarjeta del aviso, con los términos completos (el texto está en workflow/privacidad.md).
// Una entrada publicada no se edita. Si cambia el texto, sube VERSION_AVISO y agrega otra.
const ACEPTADO: Record<string, string> = {
  "2026-12-24": "e44a6baef713526f727553f632b67af65b30572d89d06fe2ebc0ce2bf2bcd2e3",
  "2026-12-25": "591082b24faf6ce937122543e421d723c4cf5f90b6fb4d9a2900d8acb0a14854",
  "2026-12-26": "6c415ad311fa8e10fc0a36b8689098d420a6230794de28e6b8aa4661a71c55e6",
  "2026-12-27": "0dcd496d147d705fa87a861ea42fc70a7c0b0395f9facf8e5a55f680f4d3bf4e",
};

describe("política de privacidad", () => {
  it("la página muestra el título, la versión vigente y el texto completo, y vuelve al inicio", () => {
    expect(politica.split("\n")).toEqual(["Volver a EDÜKA", TITULO, `Versión del aviso: ${VERSION_AVISO}`, ...TERMINOS]);
    expect([...paginaPolitica.matchAll(/<a\b[^>]*?href="([^"]*)"/g)].map(([, destino]) => destino)).toEqual(["/"]);
  });

  it("no nombra empresas, ni numera, ni usa viñetas", () => {
    expect(politica).not.toMatch(/\b(openai|google|supabase|render|github|rae-api|vertex)\b/i);
    expect(POLITICA.filter(({ titulo }) => /\d/.test(titulo))).toEqual([]);
    expect(paginaPolitica + detalle).not.toMatch(/<(ul|ol|li)\b/);
  });

  it("explica primero qué es EDÜKA y deja los datos personales para el final", () => {
    const titulos = POLITICA.map(({ titulo }) => titulo);
    expect(titulos[0]).toBe("Qué es EDÜKA");
    expect(titulos.slice(-5)).toEqual(["Tus datos personales", "Para qué los usamos", "Quién puede verlos", "Cuánto tiempo los guardamos y tus derechos", "Servicios de otras empresas"]);
  });

  it("llama al curso por su nombre", () => {
    expect(INTRODUCCION).toContain("curso Propedéutico en Lenguaje");
    expect(politica).not.toMatch(/nivelación/i);
  });

  it("dice qué se guarda y quién lo ve", () => {
    const seccion = (titulo: string) => POLITICA.find((parte) => parte.titulo === titulo)!.texto;
    expect(seccion("Tus datos personales")).toMatch(/tus conversaciones con el tutor.*Las fotos y los archivos que subes no se guardan, pero sí el texto que contienen, para que EDÜKA pueda seguir corrigiéndolo, y la respuesta del tutor/);
    expect(seccion("Tus datos personales")).toContain("las sugerencias que nos envíes, con la pantalla y el mensaje o la pregunta a la que se refieren");
    expect(seccion("Quién puede verlos")).toContain("Tu docente puede ver tus resultados, qué opciones marcaste y de qué temas preguntas, y saber quién eres. No ve tus conversaciones ni lo que escribes.");
    expect(seccion("Quién puede verlos")).toContain("El equipo de EDÜKA puede leer lo que se guarda, incluidas tus conversaciones.");
  });

  it("dice el responsable, el contacto y el plazo", () => {
    expect(politica).toContain("El responsable de tus datos es la Universidad del Pacífico, Jirón Sánchez Cerro 2141, Jesús María, Lima 15072.");
    expect(politica).toContain("Escribe a jr.mendozaf@up.edu.pe");
    expect(politica).toContain("hasta el 17 de agosto de 2027");
    expect(politica).not.toMatch(/[[\]]/);
  });

  it("no usa jerga", () => {
    expect(politica).not.toMatch(/cifrad|métrica|bloqueados por seguridad|aviso vigente|transcripción/i);
  });

  it("no afirma lo que nadie ha confirmado", () => {
    expect(politica).not.toMatch(/comité|ética|aprobad/i);
  });

  it("workflow/privacidad.md dice lo mismo que la página", () => {
    const esperado = [
      `# ${TITULO}`,
      `Versión del aviso: ${VERSION_AVISO}. El alumno lee este mismo texto en \`/privacidad\` (\`chat-ia/app/privacidad/politica.ts\`).`,
      INTRODUCCION,
      ...POLITICA.flatMap(({ titulo, texto }) => [`## ${titulo}`, texto]),
    ].join("\n\n");
    const documento = readFileSync(path.resolve(__dirname, "../../../workflow/privacidad.md"), "utf8");
    expect(documento.trim()).toBe(esperado);
  });
});

describe("aviso", () => {
  it("a la vista solo van el título, la frase, el desplegable cerrado y «Aceptar»", () => {
    expect(texto(tarjeta.replace(detalle, "")).split("\n")).toEqual([
      "Antes de empezar",
      "Usamos tus datos para mejorar cada vez más nuestro servicio.",
      TITULO,
      "Al aceptar, aceptas los términos y condiciones",
      "Aceptar",
    ]);
    expect(tarjeta).toMatch(/<details(?![^>]*\sopen)/);
    expect(aviso).not.toMatch(/<a\b|<input|href=/);
    // Que nada esté oculto con estilos lo mira components/interfaz.test.ts.
  });

  it("el desplegable trae los términos completos y, al final, «Salir»", () => {
    expect(texto(detalle).split("\n")).toEqual([...TERMINOS, "Salir"]);
  });

  it("el detalle se puede recorrer con el teclado y tiene nombre para el lector de pantalla", () => {
    expect(detalle.startsWith(`<div role="region" aria-label="${TITULO}" tabindex="0"`)).toBe(true);
  });

  it("el detalle se desplaza dentro de la tarjeta y «Aceptar» no queda fijo encima de los términos", () => {
    expect(detalle).toMatch(/^<div [^>]*class="[^"]*\bmax-h-\[[^"]*\boverflow-y-auto\b/);
    expect(tarjeta).not.toMatch(/\b(sticky|fixed)\b/);
  });

  it("la letra de los términos es pequeña, crece con la del navegador y «Salir» se puede tocar", () => {
    expect(detalle).toMatch(/^<div [^>]*class="[^"]*\btext-\[0\.6875rem\] leading-4\b/);
    expect(paginaPolitica).toContain('class="mt-4 text-xs leading-[1.125rem]"');
    expect(detalle).toMatch(/<button [^>]*class="[^"]*\bmin-h-11\b[^"]*"[^>]*>Salir</);
  });

  it("usa el mismo marco que el ingreso", () => {
    expect(aviso.replace(tarjeta, "TARJETA")).toBe(renderToStaticMarkup(h(MarcoIngreso, null, "TARJETA")));
  });

  it("si cambia algo de lo que se lee al aceptar, hay que subir la versión", () => {
    expect(createHash("sha256").update(texto(tarjeta)).digest("hex")).toBe(ACEPTADO[VERSION_AVISO]);
  });

  describe.each([["el inicio", Home, "CHAT"], ["«Mi repaso»", Repaso, "Volver al chat"]])("en %s", (_nombre, Pagina, contenido) => {
    beforeEach(() => vi.mocked(cargarRepaso).mockClear());

    it.each([
      ["la versión anterior", { consentimiento_en: "2026-12-06T10:00:00Z", consentimiento_version: "2026-12-06" }],
      ["ninguna versión", { consentimiento_en: null, consentimiento_version: null }],
    ])("se pide otra vez a quien aceptó %s", async (_caso, datos) => {
      perfil = { rol: "alumno", ...datos };
      expect(renderToStaticMarkup(await Pagina())).toBe(aviso);
      expect(cargarRepaso).not.toHaveBeenCalled();
    });

    it("una cuenta sin perfil ve el aviso y puede cerrar la sesión", async () => {
      perfil = null;
      signOut.mockClear();
      expect(renderToStaticMarkup(await Pagina())).toMatch(/<form action="\/auth\/salir" method="post"><button type="submit"[^>]*>Salir</);
      const respuesta = await salir();
      expect(signOut).toHaveBeenCalledOnce();
      expect([respuesta.status, respuesta.headers.get("location")]).toEqual([303, "/login"]);
    });

    it("no se pide a quien aceptó la vigente", async () => {
      perfil = { rol: "alumno", consentimiento_en: "2026-12-24T10:00:00Z", consentimiento_version: VERSION_AVISO };
      const html = renderToStaticMarkup(await Pagina());
      expect(html).toContain(contenido);
      expect(html).not.toContain("Antes de empezar");
    });
  });
});

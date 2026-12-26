import { describe, expect, it } from "vitest";
import { anonimizar, anonimizarEstado, anonimizarSesion } from "./anonimizar";

const casos: Array<[string, string]> = [
  ["soy Ana Torres", "soy [nombre]"],
  ["Me llamo Luis Pérez", "Me llamo [nombre]"],
  ["Mi nombre es Carla Díaz", "Mi nombre es [nombre]"],
  ["hola, soy María", "hola, soy [nombre]"],
  ["DNI 12345678", "[dni]"],
  ["dni: 12.345.678", "[dni]"],
  ["documento 12 345 678", "[dni]"],
  ["mi código es 000123456", "mi código es [codigo]"],
  ["alumno 000654321", "alumno [codigo]"],
  ["tarea_000123456.pdf", "tarea_[codigo].pdf"],
  ["correo ana@up.edu.pe", "correo [correo]"],
  ["escribe a a.b+c@alum.up.edu.pe", "escribe a [correo]"],
  ["celular 987654321", "[telefono]"],
  ["llámame al 987 654 321", "[telefono]"],
  ["+51 987654321", "[telefono]"],
  ["teléfono 014445566", "[telefono]"],
  ["el año 2026", "el año 2026"],
  ["hay 2024 palabras", "hay 2024 palabras"],
  ["página 12", "página 12"],
  ["son 150 alumnos", "son 150 alumnos"],
  ["el verbo ser", "el verbo ser"],
  ["hiato y diptongo", "hiato y diptongo"],
  ["soy el verbo", "soy el verbo"],
  ["Pedro llegó tarde", "[nombre] llegó tarde"],
  ["Lucía estudia", "[nombre] estudia"],
  ["Diego y Sofía", "[nombre] y [nombre]"],
  ["un número de página 8", "un número de página 8"],
  ["código de aula 12", "código de aula 12"],
  ["fijo: 014447788", "[telefono]"],
  ["Ana escribió el ensayo", "[nombre] escribió el ensayo"],
  ["mi DNI es 12345678", "mi [dni]"],
  ["mi DNI es 12.345.678", "mi [dni]"],
  ["José llegó", "[nombre] llegó"],
  ["nos vemos mañana", "nos vemos mañana"],
  ["Mañana estudio", "Mañana estudio"],
  ["la rosa es roja", "la rosa es roja"],
  ["soy Ana María Torres", "soy [nombre]"],
  ["DNI 12-345-678", "[dni]"],
  ["código 12345678", "código [codigo]"],
  ["Mi número fijo es (01) 234-5678", "Mi número [telefono]"],
  ["1941234567", "1941234567"],
  ["Soy María del Pilar Rojas", "Soy [nombre]"],
  ["SOY ELENA RÍOS", "SOY [nombre]"],
  ["documento N.º 12.345.678", "[dni]"],
  ["código: 12345678", "código: [codigo]"],
  // El nombre del tutor no es un dato personal.
  ["¡Hola! Soy EDÜKA, tu tutor de lenguaje.", "¡Hola! Soy EDÜKA, tu tutor de lenguaje."],
  ["Soy Pluma Académica, tu tutor.", "Soy Pluma Académica, tu tutor."],
  ["Hola, soy Ana. ¿Eres EDÜKA?", "Hola, soy [nombre]. ¿Eres EDÜKA?"],
];

describe("anonimizar", () => {
  it.each(casos)("%s", (entrada, esperado) => {
    expect(anonimizar(entrada)).toBe(esperado);
  });
});

describe("anonimizarEstado", () => {
  it("conserva el UUID y la pista del banco, y anonimiza lo que escribió el alumno", () => {
    const operacion = "aaaaaaaa-aaaa-4aaa-9123-45678abcde";
    const pista = 'Ayuda 1 de 4 · Dónde mirar: Fíjate en "a María".';
    const guardado = anonimizarEstado({
      operaciones: [operacion],
      mensajes_ultimo: [{ tipo: "ayuda", texto: pista }],
      respuestas: ["987654321"],
      cita_ultima: { texto: "Sergio le compró flores para María.", pagina: 101 },
      ideas: [{ texto: "soy María", estado: "construida", idea: 'El objeto indirecto es "a María".' }],
    }) as {
      operaciones: string[];
      mensajes_ultimo: { texto: string }[];
      respuestas: string[];
      cita_ultima: { texto: string };
      ideas: { texto: string; idea: string }[];
    };

    expect(guardado.operaciones).toEqual([operacion]);
    expect(guardado.mensajes_ultimo[0].texto).toBe(pista);
    expect(guardado.cita_ultima.texto).toBe("Sergio le compró flores para María.");
    expect(guardado.respuestas[0]).toBe("[telefono]");
    expect(guardado.ideas[0].texto).toBe("soy [nombre]");
    expect(guardado.ideas[0].idea).toBe('El objeto indirecto es "a María".');
  });
});

describe("anonimizar con textos raros (T56)", () => {
  it("no tarda más de lo normal y sigue tapando correos", () => {
    for (const c of [".", "-", "a.", "0", "_", "+", "%", "a-"]) {
      const texto = c.repeat(Math.floor(12_000 / c.length)) + " escríbeme a ana.perez@up.edu.pe";
      const inicio = performance.now();
      const salida = anonimizar(texto);
      expect(performance.now() - inicio).toBeLessThan(150);
      expect(salida).not.toContain("ana.perez@up.edu.pe");
    }
  });
});

describe("anonimizarSesion: el texto de una foto o un Word", () => {
  const guardar = (texto: string, fragmento: string, correccion: string) => {
    const estado = { fase: "x", revision: { huella: "9123456780000000", texto, errores: [{ fragmento, correccion, estado: "pendiente" }] } };
    return (anonimizarSesion(estado) as typeof estado).revision;
  };

  it.each([
    ["El profesor Carranza dictaron.", "Carranza dictaron", "Carranza dictó", "[nombre] dictaron", "[nombre] dictó"],
    ["Mi tía Rosa Huamán ayudaron a Juan ayer.", "Huamán ayudaron a Juan", "Huamán ayudó a Juan", "[nombre] ayudaron a [nombre]", "[nombre] ayudó a [nombre]"],
    ["Mi primo Tomas lee mas.", "mas", "más", "mas", "más"],
    ["Vive en Jesús María es bonito.", "María es", "María, es", "María es", "María, es"],
    ["Ayer vino maria y Maria.", "Maria", "María", "[nombre]", "[nombre]"],
  ])("%s", (texto, fragmento, correccion, nuevo, corregido) => {
    const revision = guardar(texto, fragmento, correccion);
    expect(revision.texto).toBe(anonimizar(texto));
    expect(revision.errores[0]).toEqual({ fragmento: nuevo, correccion: corregido, estado: "pendiente" });
    expect(revision.texto).toContain(nuevo);
    expect(revision.huella).toBe("9123456780000000");
  });

  it.each([
    ["El profesor Garcia dictaron.", "Garcia", "García", "[nombre]"],
    ["Mi amiga Pilar Rojas vino.", "Pilar Rojas", "Pilar, Rojas", "[nombre]"],
    ["El profesor Garcia dictaron.", "Garcia dictaron", "García dictó", "[nombre] dictaron"],
    ["El profesor Carranza dictaron.", "Carranza dictaron", "Carranza dictó", "[nombre] dictó"],
  ])("resuelto, no queda el nombre corregido: %s", (texto, fragmento, correccion, queda) => {
    const pendiente = guardar(texto, fragmento, correccion);
    const [error] = pendiente.errores;
    const cerrar = (estado: string) =>
      (anonimizarSesion({ revision: { ...pendiente, errores: [{ ...error, estado }] } }) as { revision: typeof pendiente }).revision.errores[0];
    expect(cerrar("pendiente")).toEqual(error); // para reconocer la respuesta hace falta la corrección
    expect(cerrar("resuelto").correccion).toBe(queda);
    expect(cerrar("mostrado").correccion).toBe(queda);
  });

  it("la regla y el caso no conservan el nombre del texto", () => {
    const error = { fragmento: "Garcia", correccion: "García", regla: "García es aguda; Pilar García lleva tilde.", caso: "tilde en Garcia", estado: "pendiente" };
    const { revision } = anonimizarSesion({ revision: { huella: "x", texto: "Mi tía Pilar Garcia vino.", errores: [error] } }) as { revision: { errores: (typeof error)[] } };
    expect(revision.errores[0].regla).toBe("[nombre] es aguda; [nombre] lleva tilde.");
    expect(revision.errores[0].caso).toBe("tilde en [nombre]");
  });

  it("la revisión que quedó aparte se limpia con las mismas reglas", () => {
    const error = { fragmento: "Carranza dictaron", correccion: "Carranza dictó", regla: "Carranza es uno solo.", estado: "pendiente" };
    const revision = { huella: "ab912345678cdef0", texto: "El profesor Carranza dictaron.", errores: [error] };
    const sinTexto = { huella: revision.huella, errores: [] };
    const guardado = anonimizarSesion({ revision: sinTexto, revision_aparte: revision }) as Record<string, unknown>;
    expect(guardado).toEqual({ revision: sinTexto, revision_aparte: (anonimizarSesion({ revision }) as { revision: unknown }).revision });
    expect(JSON.stringify(guardado)).not.toContain("Carranza");
  });

  it("sin texto guardado, el filtro de siempre", () => {
    expect(anonimizarSesion({ revision: { errores: [{ fragmento: "Ana ven" }] } })).toEqual({ revision: { errores: [{ fragmento: "[nombre] ven" }] } });
    expect(anonimizarSesion({ revision: null, correo: "a@b.pe" })).toEqual({ revision: null, correo: "[correo]" });
  });
});

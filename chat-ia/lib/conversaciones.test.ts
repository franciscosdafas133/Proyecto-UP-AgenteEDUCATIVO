import { describe, expect, it } from "vitest";
import {
  aplicarEventoHistorial,
  cargarHistorial,
  claveHistorial,
  guardarConversacion,
  limpiarDatosLocales,
  limpiarHistorial,
  leerConversaciones,
} from "./conversaciones";
import type { Conversation } from "./types";

const sana = {
  id: "c1",
  title: "Tilde",
  updatedAt: 1,
  messages: [{ id: "m1", role: "user", content: "hola", createdAt: 1 }],
};

describe("leerConversaciones", () => {
  it("conserva la conversación sana si otra trae un mensaje nulo", () => {
    const raw = JSON.stringify([sana, { ...sana, id: "c2", messages: [null] }]);
    expect(leerConversaciones(raw).map((c) => c.id)).toEqual(["c1"]);
  });

  it("rechaza un mensaje sin id", () => {
    const rota = { ...sana, messages: [{ role: "user", content: "hola", createdAt: 1 }] };
    expect(leerConversaciones(JSON.stringify([rota]))).toEqual([]);
  });

  it("descarta interrumpido de texto y una sesión que no es texto", () => {
    const rara = {
      ...sana,
      sesionId: { fake: true },
      messages: [{ ...sana.messages[0], interrumpido: "false" }],
    };
    expect(leerConversaciones(JSON.stringify([sana, rara])).map((c) => c.id)).toEqual(["c1"]);
  });
});

class Memoria implements Storage {
  private mapa = new Map<string, string>();
  get length() { return this.mapa.size; }
  clear() { this.mapa.clear(); }
  getItem(clave: string) { return this.mapa.has(clave) ? this.mapa.get(clave)! : null; }
  key(indice: number) { return [...this.mapa.keys()][indice] ?? null; }
  removeItem(clave: string) { this.mapa.delete(clave); }
  setItem(clave: string, valor: string) { this.mapa.set(clave, valor); }
}

function conversacion(id: string, title: string): Conversation {
  return {
    id,
    title,
    updatedAt: 1,
    messages: [{ id: `${id}-m`, role: "user", content: title, createdAt: 1 }],
  };
}

describe("historial por conversación", () => {
  it("dos escrituras de conversaciones distintas no se pisan", () => {
    const storage = new Memoria();
    const base = claveHistorial("alumno-1");
    const primera = conversacion("a", "Tilde");
    const segunda = conversacion("b", "Coma");
    guardarConversacion(storage, base, primera);
    const copiaPrimera = storage.getItem(`${base}:a`);
    guardarConversacion(storage, base, segunda);
    expect(storage.getItem(`${base}:a`)).toBe(copiaPrimera);
    expect(cargarHistorial(storage, base).map((fila) => fila.id).sort()).toEqual(["a", "b"]);
  });

  it("una pestaña con copia vieja incorpora la conversación de la otra y conserva la propia", () => {
    const storage = new Memoria();
    const base = claveHistorial("alumno-1");
    const propia = conversacion("a", "Tilde");
    const ajena = conversacion("b", "Coma");
    guardarConversacion(storage, base, propia);
    guardarConversacion(storage, base, ajena);
    const cambio = aplicarEventoHistorial([propia], base, { key: `${base}:b`, storage });
    expect(cambio.lista.map((fila) => fila.id).sort()).toEqual(["a", "b"]);
    expect(cambio.quitarActiva).toBeNull();
  });

  it("ignora la clave de otra cuenta y el borrado de una conversación no arrastra al resto", () => {
    const storage = new Memoria();
    const base = claveHistorial("alumno-1");
    const propia = conversacion("a", "Tilde");
    const ajena = conversacion("b", "Coma");
    guardarConversacion(storage, base, propia);
    guardarConversacion(storage, base, ajena);
    const otraCuenta = `${claveHistorial("alumno-2")}:z`;
    storage.setItem(otraCuenta, "{}");
    const lista = [propia, ajena];
    const ignorada = aplicarEventoHistorial(lista, base, { key: otraCuenta, storage });
    expect(ignorada.lista).toBe(lista);
    storage.removeItem(`${base}:a`);
    const borrada = aplicarEventoHistorial([propia, ajena], base, { key: `${base}:a`, storage });
    expect(borrada.lista.map((fila) => fila.id)).toEqual(["b"]);
    expect(borrada.quitarActiva).toBe("a");
  });

  it("migra la clave única antigua y salir limpia solo la cuenta", () => {
    const storage = new Memoria();
    const base = claveHistorial("alumno-1");
    storage.setItem(base, JSON.stringify([conversacion("a", "Tilde"), conversacion("b", "Coma")]));
    storage.setItem(claveHistorial("alumno-2"), "[]");
    expect(cargarHistorial(storage, base).map((fila) => fila.id).sort()).toEqual(["a", "b"]);
    expect(storage.getItem(base)).toBeNull();
    expect(storage.getItem(`${base}:a`)).toContain("Tilde");
    limpiarHistorial(storage, base);
    expect(cargarHistorial(storage, base)).toEqual([]);
    expect(storage.getItem(claveHistorial("alumno-2"))).toBe("[]");
  });

  it("si la clave única es más reciente que la copia por id, conserva ese mensaje", () => {
    const storage = new Memoria();
    const base = claveHistorial("alumno-1");
    const porId = conversacion("a", "Tilde");
    const unica: Conversation = {
      ...porId,
      updatedAt: 5,
      messages: [
        ...porId.messages,
        { id: "a-nuevo", role: "user", content: "después de migrar", createdAt: 5 },
      ],
    };
    guardarConversacion(storage, base, porId);
    storage.setItem(base, JSON.stringify([unica]));
    const cargado = cargarHistorial(storage, base);
    expect(cargado).toHaveLength(1);
    expect(cargado[0].updatedAt).toBe(5);
    expect(cargado[0].messages.map((m) => m.content)).toEqual(["Tilde", "después de migrar"]);
    expect(storage.getItem(base)).toBeNull();
    expect(storage.getItem(`${base}:a`)).toContain("después de migrar");
  });

  it("si la copia por id es más reciente, no la pisa la clave única", () => {
    const storage = new Memoria();
    const base = claveHistorial("alumno-1");
    const unica = conversacion("a", "vieja");
    const porId: Conversation = {
      ...conversacion("a", "nueva"),
      updatedAt: 5,
      messages: [{ id: "a-m", role: "user", content: "más nuevo", createdAt: 5 }],
    };
    storage.setItem(base, JSON.stringify([unica]));
    guardarConversacion(storage, base, porId);
    const cargado = cargarHistorial(storage, base);
    expect(cargado[0].messages.map((m) => m.content)).toEqual(["más nuevo"]);
    expect(storage.getItem(base)).toBeNull();
    expect(storage.getItem(`${base}:a`)).toContain("más nuevo");
    expect(storage.getItem(`${base}:a`)).not.toContain("vieja");
  });

  it("borra la clave base y las claves por id sin tocar otra cuenta", () => {
    const storage = new Memoria();
    const base = claveHistorial("alumno-1");
    storage.setItem(base, JSON.stringify([conversacion("a", "Tilde")]));
    guardarConversacion(storage, base, conversacion("a", "Tilde"));
    guardarConversacion(storage, base, conversacion("b", "Coma"));
    storage.setItem(claveHistorial("alumno-2"), "[]");
    storage.setItem(`${claveHistorial("alumno-2")}:z`, "{}");
    limpiarHistorial(storage, base);
    expect(storage.getItem(base)).toBeNull();
    expect(storage.getItem(`${base}:a`)).toBeNull();
    expect(storage.getItem(`${base}:b`)).toBeNull();
    expect(storage.getItem(claveHistorial("alumno-2"))).toBe("[]");
    expect(storage.getItem(`${claveHistorial("alumno-2")}:z`)).toBe("{}");
  });

  it("persiste metadatos livianos del adjunto y omite previewUrl efímero sin mutar el objeto en memoria", () => {
    const storage = new Memoria();
    const base = claveHistorial("alumno-1");
    const conv: Conversation = {
      id: "adj-1",
      title: "Foto",
      updatedAt: 10,
      messages: [
        {
          id: "m-adj",
          role: "user",
          content: "Corrige las tildes",
          createdAt: 10,
          adjunto: { nombre: "cuaderno.jpg", tipo: "imagen", tamano: 4096, previewUrl: "blob:efimero" },
        },
      ],
    };
    guardarConversacion(storage, base, conv);
    const crudo = storage.getItem(`${base}:adj-1`) ?? "";
    expect(crudo).toContain("cuaderno.jpg");
    expect(crudo).not.toContain("blob:efimero");
    // El objeto en memoria conserva su miniatura para la sesión actual.
    expect(conv.messages[0].adjunto?.previewUrl).toBe("blob:efimero");
    const recargada = cargarHistorial(storage, base);
    expect(recargada[0].messages[0].adjunto).toEqual({ nombre: "cuaderno.jpg", tipo: "imagen", tamano: 4096 });
  });
});

describe("limpiarDatosLocales", () => {
  it("borra todas las claves chat-ia: de ambos almacenes y deja las demás", () => {
    const local = new Memoria();
    const sesion = new Memoria();
    local.setItem("chat-ia:conversations:u1", "[]");
    local.setItem("chat-ia:conversations:u1:c1", "{}");
    local.setItem("theme", "dark");
    sesion.setItem("chat-ia:borrador", "hola");
    limpiarDatosLocales([local, sesion, null]);
    expect(local.length).toBe(1);
    expect(local.getItem("theme")).toBe("dark");
    expect(sesion.length).toBe(0);
  });
});

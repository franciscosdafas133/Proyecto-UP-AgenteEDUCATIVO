import { describe, expect, it } from "vitest";
import { conversacionesDelServidor, fusionarHistorial, type TurnoGuardado } from "./historial-servidor";
import type { Conversation } from "./types";

const S1 = "11111111-1111-4111-8111-111111111111";
const S2 = "22222222-2222-4222-8222-222222222222";

function turno(fila: Partial<TurnoGuardado> & Pick<TurnoGuardado, "id" | "rol" | "creado">): TurnoGuardado {
  return { sesion_id: S1, texto_anonimizado: `texto ${fila.id}`, pregunta_id: null, valoracion: null, ...fila };
}

describe("conversacionesDelServidor", () => {
  it("arma cada sesión con sus preguntas y respuestas en orden", () => {
    const lista = conversacionesDelServidor(
      [{ id: S1, inicio: "2026-12-07T05:00:00Z" }],
      [
        turno({ id: "r1", rol: "assistant", creado: "2026-12-07T05:00:05Z", pregunta_id: "p1" }),
        turno({ id: "p1", rol: "user", creado: "2026-12-07T05:00:01Z", texto_anonimizado: "¿Qué es una oración simple?", valoracion: 1 }),
        turno({ id: "p2", rol: "user", creado: "2026-12-07T05:01:00Z" }),
        turno({ id: "r2", rol: "assistant", creado: "2026-12-07T05:01:05Z", pregunta_id: "p2" }),
      ],
    );
    expect(lista).toHaveLength(1);
    const [conv] = lista;
    expect(conv.id).toBe(S1);
    expect(conv.sesionId).toBe(S1);
    expect(conv.title).toBe("¿Qué es una oración simple?");
    expect(conv.messages.map((m) => [m.role, m.id])).toEqual([
      ["user", "p1"], ["assistant", "r1"], ["user", "p2"], ["assistant", "r2"],
    ]);
    // La pregunta lleva su turnoId para valorar; el 👍 se ve en la respuesta.
    expect(conv.messages[0].turnoId).toBe("p1");
    expect(conv.messages[1].valoracion).toBe(1);
    expect(conv.updatedAt).toBe(Date.parse("2026-12-07T05:01:05Z"));
  });

  it("si se regeneró, queda la última respuesta", () => {
    const [conv] = conversacionesDelServidor(
      [{ id: S1, inicio: "2026-12-07T05:00:00Z" }],
      [
        turno({ id: "p1", rol: "user", creado: "2026-12-07T05:00:01Z" }),
        turno({ id: "r1", rol: "assistant", creado: "2026-12-07T05:00:05Z", pregunta_id: "p1" }),
        turno({ id: "r1b", rol: "assistant", creado: "2026-12-07T05:00:09Z", pregunta_id: "p1" }),
      ],
    );
    expect(conv.messages.map((m) => m.id)).toEqual(["p1", "r1b"]);
  });

  it("las respuestas viejas sin pregunta_id van con la pregunta anterior", () => {
    const [conv] = conversacionesDelServidor(
      [{ id: S1, inicio: "2026-12-07T05:00:00Z" }],
      [
        turno({ id: "p1", rol: "user", creado: "2026-12-07T05:00:01Z" }),
        turno({ id: "r1", rol: "assistant", creado: "2026-12-07T05:00:05Z" }),
      ],
    );
    expect(conv.messages.map((m) => m.id)).toEqual(["p1", "r1"]);
  });

  it("omite sesiones sin preguntas", () => {
    expect(conversacionesDelServidor([{ id: S2, inicio: "2026-12-07T05:00:00Z" }], [])).toEqual([]);
  });

  it("acorta el título a 40 caracteres", () => {
    const [conv] = conversacionesDelServidor(
      [{ id: S1, inicio: "2026-12-07T05:00:00Z" }],
      [turno({ id: "p1", rol: "user", creado: "2026-12-07T05:00:01Z", texto_anonimizado: "a".repeat(50) })],
    );
    expect(conv.title).toBe(`${"a".repeat(40)}…`);
  });
});

function conv(id: string, sesionId: string | undefined, contenidos: string[], extra: Partial<Conversation> = {}): Conversation {
  return {
    id,
    title: `t-${id}`,
    updatedAt: 1,
    sesionId,
    messages: contenidos.map((content, i) => ({
      id: `${id}-${i}`, role: i % 2 ? "assistant" : "user", content, createdAt: i,
    })),
    ...extra,
  };
}

describe("fusionarHistorial", () => {
  it("con el navegador vacío (tras salir) trae todo del servidor", () => {
    const remota = conv(S1, S1, ["hola", "respuesta"]);
    const { lista, cambiadas } = fusionarHistorial([], [remota]);
    expect(lista).toEqual([remota]);
    expect(cambiadas).toEqual([remota]);
  });

  it("la copia local al día se queda (tiene el texto sin anonimizar)", () => {
    const local = conv("local-1", S1, ["Soy María", "respuesta"]);
    const remota = conv(S1, S1, ["Soy [nombre]", "respuesta"]);
    const resultado = fusionarHistorial([local], [remota]);
    expect(resultado.lista).toEqual([local]);
    expect(resultado.cambiadas).toEqual([]);
  });

  it("si al navegador le faltan mensajes, usa los del servidor con el id y título locales", () => {
    const local = conv("local-1", S1, ["hola", "respuesta"]);
    const remota = conv(S1, S1, ["hola", "respuesta", "otra", "respuesta 2"]);
    const { lista, cambiadas } = fusionarHistorial([local], [remota]);
    expect(lista).toHaveLength(1);
    expect(lista[0].id).toBe("local-1");
    expect(lista[0].title).toBe("t-local-1");
    expect(lista[0].messages).toHaveLength(4);
    expect(cambiadas).toEqual([lista[0]]);
  });

  it("no cuenta respuestas interrumpidas como completas", () => {
    const local = conv("local-1", S1, ["hola", "a medias"]);
    local.messages[1].interrumpido = true;
    const remota = conv(S1, S1, ["hola", "respuesta"]);
    expect(fusionarHistorial([local], [remota]).lista[0].messages[1].content).toBe("respuesta");
  });

  it("mantiene las conversaciones locales que el servidor no tiene", () => {
    const soloLocal = conv("local-x", undefined, ["borrador"]);
    const remota = conv(S2, S2, ["hola", "respuesta"]);
    const { lista } = fusionarHistorial([soloLocal], [remota]);
    expect(lista.map((c) => c.id)).toEqual(["local-x", S2]);
  });
});

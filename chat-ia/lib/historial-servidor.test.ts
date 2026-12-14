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

  it("completa turnoId faltantes y sincroniza valoracion sin perder el texto local sin anonimizar", () => {
    const local = conv("local-1", S1, ["Soy María, ¿qué es sujeto?", "El sujeto es..."]);
    const remota = conv(S1, S1, ["Soy [nombre], ¿qué es sujeto?", "El sujeto es..."]);
    remota.messages[0].turnoId = "p1";
    remota.messages[1].valoracion = 1;

    const { lista, cambiadas } = fusionarHistorial([local], [remota]);
    expect(cambiadas).toHaveLength(1);
    expect(lista[0].messages[0].content).toBe("Soy María, ¿qué es sujeto?");
    expect(lista[0].messages[0].turnoId).toBe("p1");
    expect(lista[0].messages[1].content).toBe("El sujeto es...");
    expect(lista[0].messages[1].valoracion).toBe(1);
  });

  it("sincroniza cambios y borrados de valoracion desde el servidor manteniendo turnoId local", () => {
    const local = conv("local-1", S1, ["p1 local", "r1 local", "p2 local", "r2 local"]);
    local.messages[0].turnoId = "p1";
    local.messages[1].valoracion = 1;
    local.messages[2].turnoId = "p2";

    const remota = conv(S1, S1, ["p1", "r1", "p2", "r2"]);
    remota.messages[0].turnoId = "p1";
    // Valoración quitada en otro equipo para p1, y marcada como -1 para p2.
    remota.messages[2].turnoId = "p2";
    remota.messages[3].valoracion = -1;

    const { lista, cambiadas } = fusionarHistorial([local], [remota]);
    expect(cambiadas).toHaveLength(1);
    expect(lista[0].messages[1].valoracion).toBeUndefined();
    expect("valoracion" in lista[0].messages[1]).toBe(false);
    expect(lista[0].messages[3].valoracion).toBe(-1);
    expect(lista[0].messages[0].content).toBe("p1 local");
  });

  it("empareja por solicitudId y deja intactos los turnos locales aún no guardados", () => {
    const local = conv("local-1", S1, ["hola", "respuesta", "nueva pregunta", ""]);
    local.messages[0].solicitudId = "p1";
    const remota = conv(S1, S1, ["hola", "respuesta"]);
    remota.messages[0].turnoId = "p1";
    remota.messages[1].valoracion = 1;

    const { lista, cambiadas } = fusionarHistorial([local], [remota]);
    expect(cambiadas).toHaveLength(1);
    expect(lista[0].messages[0].turnoId).toBe("p1");
    expect(lista[0].messages[1].valoracion).toBe(1);
    expect(lista[0].messages[2].turnoId).toBeUndefined();
    expect(lista[0].messages[3].content).toBe("");
  });

  it("no desplaza turnoId ni valoracion si hay una pregunta local fallida entre dos guardadas", () => {
    const local: Conversation = {
      id: "local-1",
      title: "t-local-1",
      updatedAt: 10,
      sesionId: S1,
      messages: [
        { id: "u1", role: "user", content: "Pregunta 1", createdAt: 1 },
        { id: "a1", role: "assistant", content: "Respuesta 1", createdAt: 2 },
        // Pregunta fallida que nunca llegó al servidor (sin respuesta completa).
        { id: "uF", role: "user", content: "Pregunta fallida", createdAt: 3 },
        { id: "u2", role: "user", content: "Pregunta 2", createdAt: 4 },
        { id: "a2", role: "assistant", content: "Respuesta 2", createdAt: 5 },
        { id: "u3", role: "user", content: "Pregunta 3", createdAt: 6 },
        { id: "a3", role: "assistant", content: "Respuesta 3", createdAt: 7 },
      ],
    };
    const remota = conv(S1, S1, ["Pregunta 1", "Respuesta 1", "Pregunta 2", "Respuesta 2", "Pregunta 3", "Respuesta 3"]);
    remota.messages[0].turnoId = "t1";
    remota.messages[1].valoracion = 1;
    remota.messages[2].turnoId = "t2";
    remota.messages[3].valoracion = -1;
    remota.messages[4].turnoId = "t3";

    const { lista, cambiadas } = fusionarHistorial([local], [remota]);
    expect(cambiadas).toHaveLength(1);
    const msgs = lista[0].messages;
    expect(msgs[0].turnoId).toBe("t1");
    expect(msgs[1].valoracion).toBe(1);
    // La pregunta fallida no recibe ningún turnoId ajeno.
    expect(msgs[2].turnoId).toBeUndefined();
    expect(msgs[3].turnoId).toBe("t2");
    expect(msgs[4].valoracion).toBe(-1);
    expect(msgs[5].turnoId).toBe("t3");
    expect(msgs[6].valoracion).toBeUndefined();
  });

  it("si un mensaje tiene solicitudId ausente en el servidor, no se empareja por posición", () => {
    const local = conv("local-1", S1, ["fallida", "Respuesta 1", "real", "Respuesta 1"]);
    local.messages[0].solicitudId = "no-guardada";
    const remota = conv(S1, S1, ["real", "Respuesta 1"]);
    remota.messages[0].turnoId = "t1";
    remota.messages[1].valoracion = 1;

    const { lista } = fusionarHistorial([local], [remota]);
    expect(lista[0].messages[0].turnoId).toBeUndefined();
    expect(lista[0].messages[1].valoracion).toBeUndefined();
    expect(lista[0].messages[2].turnoId).toBe("t1");
    expect(lista[0].messages[3].valoracion).toBe(1);
  });

  it("no sobrescribe la valoracion de mensajes recién votados localmente", () => {
    const local = conv("local-1", S1, ["hola", "respuesta"]);
    local.messages[0].turnoId = "t1";
    local.messages[1].valoracion = 1;
    const remota = conv(S1, S1, ["hola", "respuesta"]);
    remota.messages[0].turnoId = "t1";

    const { lista, cambiadas } = fusionarHistorial([local], [remota], new Set([local.messages[1].id]));
    expect(cambiadas).toEqual([]);
    expect(lista[0].messages[1].valoracion).toBe(1);
  });

  it("tras votar, regenerar (valoracion=null en servidor) y sincronizar, la respuesta regenerada queda sin voto", () => {
    const local = conv("local-reg", S1, ["¿Qué es un verbo?", "Respuesta regenerada"]);
    local.messages[0].turnoId = "t1";
    const remota = conversacionesDelServidor(
      [{ id: S1, inicio: "2026-12-07T05:00:00Z" }],
      [
        turno({ id: "t1", rol: "user", creado: "2026-12-07T05:00:01Z", texto_anonimizado: "¿Qué es un verbo?", valoracion: null }),
        turno({ id: "r1", rol: "assistant", creado: "2026-12-07T05:00:02Z", texto_anonimizado: "Respuesta inicial", pregunta_id: "t1" }),
        turno({ id: "r2", rol: "assistant", creado: "2026-12-07T05:00:05Z", texto_anonimizado: "Respuesta regenerada", pregunta_id: "t1" }),
      ],
    )[0];

    const { lista, cambiadas } = fusionarHistorial([local], [remota]);
    expect(cambiadas).toEqual([]);
    expect(lista[0].messages[1].valoracion).toBeUndefined();
  });

  it("al reemplazar una copia local incompleta por la del servidor conserva el voto local pendiente en omitirValoracion", () => {
    const local = conv("local-1", S1, ["hola", "respuesta 1"]);
    local.messages[0].turnoId = "t1";
    local.messages[1].valoracion = 1;
    const remota = conv(S1, S1, ["hola", "respuesta 1", "segunda", "respuesta 2"]);
    remota.messages[0].turnoId = "t1";
    remota.messages[1].valoracion = -1;
    remota.messages[2].turnoId = "t2";

    const { lista, cambiadas } = fusionarHistorial([local], [remota], new Set([local.messages[1].id]));
    expect(cambiadas).toHaveLength(1);
    expect(lista[0].messages).toHaveLength(4);
    expect(lista[0].messages[1].valoracion).toBe(1);
  });

  it("no asigna turnoId por texto a una respuesta antigua anonimizada que contenía el nombre del alumno", () => {
    const local = conv("local-nombre", S1, ["Corrige mi oración", "Hola Ana, revisa el sujeto."]);
    const remota = conv(S1, S1, ["Corrige mi oración", "Hola [nombre], revisa el sujeto."]);
    remota.messages[0].turnoId = "t-anon";

    const { lista, cambiadas } = fusionarHistorial([local], [remota]);
    expect(cambiadas).toEqual([]);
    expect(lista[0].messages[0].turnoId).toBeUndefined();
  });
});

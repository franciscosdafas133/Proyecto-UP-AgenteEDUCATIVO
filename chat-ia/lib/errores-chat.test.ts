import { describe, expect, it } from "vitest";
import { MAX_MENSAJE, errorDeRespuesta, largoMensaje, textoContador } from "./errores-chat";
import { validarCuerpo } from "./validar";

const acepta = (content: string) => validarCuerpo({ messages: [{ role: "user", content }] }).ok;

describe("largo del mensaje", () => {
  it.each(["a", "ñ", "e\u0301", "😀", "👍🏽", "👨‍👩‍👧", "👩🏽‍🏫", "🏳️‍🌈", "🇵🇪"])(
    "el navegador y el servidor ponen el límite en el mismo sitio con %s", (signo) => {
      const veces = Math.floor(MAX_MENSAJE / largoMensaje(signo));
      const justo = signo.repeat(veces) + "a".repeat(MAX_MENSAJE - veces * largoMensaje(signo));
      expect(textoContador(largoMensaje(justo))).toBe("4000 de 4000 caracteres");
      expect(acepta(justo)).toBe(true);
      expect(textoContador(largoMensaje(`${justo}a`))).toBe("Sobra 1 carácter");
      expect(acepta(`${justo}a`)).toBe(false);
    },
  );

  it("el contador aparece desde 3500 y dice cuánto sobra", () => {
    expect([3499, 3500, 4000, 4025].map(textoContador)).toEqual([
      "", "3500 de 4000 caracteres", "4000 de 4000 caracteres", "Sobran 25 caracteres",
    ]);
  });
});

describe("lo que devuelve /api/chat", () => {
  it.each([
    [413, "", "El archivo adjunto es demasiado grande."],
    [409, "Vuelve a adjuntar el archivo para reintentar.", "Vuelve a adjuntar el archivo para reintentar."],
    [409, "Todavía estoy respondiendo tu mensaje anterior.", "Todavía estoy respondiendo tu mensaje anterior."],
    [409, "La pregunta no coincide con la guardada", "No se pudo obtener respuesta."],
    [503, "Esta función está en pausa por mantenimiento. Intenta más tarde.", "Esta función está en pausa por mantenimiento. Intenta más tarde."],
    [503, '{"error":"No pude comprobar tu cuenta."}', "No se pudo obtener respuesta."],
    [502, "<html>Bad Gateway</html>", "No se pudo obtener respuesta."],
  ])("%i «%s»", async (status, cuerpo, mensaje) => {
    expect(await errorDeRespuesta(new Response(cuerpo, { status }))).toBe(mensaje);
  });

  it("una respuesta buena no es un error", async () => {
    expect(await errorDeRespuesta(new Response("hola"))).toBeNull();
  });
});

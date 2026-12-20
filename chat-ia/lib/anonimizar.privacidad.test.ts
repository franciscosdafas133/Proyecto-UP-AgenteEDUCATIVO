import { describe, expect, it } from "vitest";
import { anonimizar, anonimizarEstado, SIN_TERCEROS } from "./anonimizar";

// Datos que antes se escapaban.
const detecta: Array<[string, string]> = [
  ["hola soy rodrigo huaman", "hola soy [nombre]"],
  ["hola soy rodrigo y tengo una duda", "hola soy [nombre] y tengo una duda"],
  ["me llamo kevin rojas", "me llamo [nombre]"],
  ["mi nombre es fiorella", "mi nombre es [nombre]"],
  ["Atte. Fernando Paredes Rojas", "Atte. [nombre]"],
  ["Saludos, Kevin", "Saludos, [nombre]"],
  ["Firmado: Luis Alberto Chávez", "Firmado: [nombre]"],
  ["Atentamente,\nGabriela Soto", "Atentamente,\n[nombre]"],
  ["Cordialmente, Piero Salas", "Cordialmente, [nombre]"],
  ["Mi compañera Milagros Vargas no entiende", "Mi compañera [nombre] no entiende"],
  ["La profesora Elena Torres dijo que sí", "La profesora [nombre] dijo que sí"],
  ["mi amigo Kevin me ayudó", "mi amigo [nombre] me ayudó"],
  ["mi mamá Rocío Huamán me revisa", "mi mamá [nombre] me revisa"],
  ["el profesor Ricardo de la Cruz", "el profesor [nombre]"],
  ["45678912 es mi número de identidad", "[dni] es mi número de identidad"],
  ["Identificación 70123456", "Identificación [dni]"],
  ["carné de extranjería 001234567", "carné de extranjería [documento]"],
  ["ana quispe arroba gmail punto com", "[correo]"],
  ["escríbeme a ana arroba gmail punto com", "escríbeme a [correo]"],
  ["ana(at)gmail.com", "[correo]"],
  ["luis [at] hotmail [dot] com", "[correo]"],
  ["mi código es 20231234", "mi código es [codigo]"],
  ["código de alumno 20231234", "código de alumno [codigo]"],
  ["Vivo en Av. Salaverry 2020", "Vivo en [direccion]"],
  ["Jr. de la Unión 345, Lima", "[direccion], Lima"],
  ["Calle Los Pinos 123", "[direccion]"],
  ["BCP 193-12345678-0-12", "BCP [cuenta]"],
  ["CCI 002-193-001234567890-12", "CCI [cuenta]"],
  ["cuenta de ahorros 19312345678012", "cuenta de ahorros [cuenta]"],
];

// Texto que debe quedar igual.
const conserva: string[] = [
  "Soy de Lima",
  "Soy estudiante de Derecho",
  "soy alumno del primer ciclo",
  "soy un poco lento con las tildes",
  "soy nueva en el curso",
  "Soy de Jesús María",
  "Vivo en Jesús María",
  "Estudio en San Juan de Lurigancho",
  "Saludos a todos",
  "Saludos cordiales",
  "mi amigo me ayudó",
  "La profesora dijo que sí",
  "el profesor de Lenguaje explicó",
  "Los niños juegan en el parque",
  "El sujeto de «Los niños juegan» es «Los niños»",
  "El año 2026 tiene 365 días",
  "La página 123 del manual",
  "En 1492 llegó Colón",
  "la calle estaba vacía",
  "Calle arriba se ve el mar",
  "el símbolo arroba es @",
  "Soy EDÜKA, tu tutor de lenguaje.",
  "Atentamente, Pluma",
  "soy feliz con mi nota",
  "Nota: 18.5 de 20",
  "La cifra 3,14159265 es pi",
  "me llamo así por mi abuelo",
  "Mi tío S/P fue a la fiesta sin su esposa.",
  "Tus amigas S/P son muy altas.",
];

describe("anonimizar: datos que detecta", () => {
  it.each(detecta)("%s", (entrada, esperado) => {
    expect(anonimizar(entrada)).toBe(esperado);
  });
});

describe("anonimizar: texto que conserva", () => {
  it.each(conserva)("%s", (entrada) => {
    expect(anonimizar(entrada)).toBe(entrada);
  });
});

describe("anonimizar sin terceros (respuestas del tutor y estado de la práctica)", () => {
  it("no toca los ejemplos del manual con «el profesor» o «mi tío»", () => {
    const ejemplo = "El próximo semestre, el profesor Carranza dictará un seminario. Mi tío Mario escribió.";
    expect(anonimizar(ejemplo, SIN_TERCEROS)).toBe("El próximo semestre, el profesor Carranza dictará un seminario. Mi tío Mario escribió.");
    expect(anonimizar(ejemplo)).toBe("El próximo semestre, el profesor [nombre] dictará un seminario. Mi tío [nombre] escribió.");
  });

  it("el estado de la práctica conserva el ejemplo y anonimiza la presentación", () => {
    const guardado = anonimizarEstado({ pregunta: "Consulta con el profesor Núñez.", respuesta: "hola soy rodrigo" }) as Record<string, string>;
    expect(guardado.pregunta).toBe("Consulta con el profesor Núñez.");
    expect(guardado.respuesta).toBe("hola soy [nombre]");
  });
});

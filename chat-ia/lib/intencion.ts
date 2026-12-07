// Qué actividad pide el alumno antes de llegar al tutor: quiz, revisión de una foto o práctica guiada.
// Las reglas están en intencion.json, que también lee el servidor Python (material/intencion.py):
// un solo criterio para los dos niveles. Ambos se prueban con los mismos casos (intencion-casos.json).
import datos from "./intencion.json";
import { normalizar } from "./temas";

export type Canal = "guiada" | "foto" | "quiz";
type Regla = { max_caracteres: number; si: string[]; no: string[] };
const { piezas, reglas } = datos as unknown as { piezas: Record<string, string>; reglas: Record<Canal, Regla> };

/** Reemplaza {NOMBRE} por la pieza de ese nombre; una pieza puede usar otra. */
function expandir(patron: string): string {
  let salida = patron;
  for (let vuelta = 0; vuelta < 5; vuelta++) {
    const nuevo = salida.replace(/\{([A-Z_]+)\}/g, (todo, nombre: string) => piezas[nombre] ?? todo);
    if (nuevo === salida) break;
    salida = nuevo;
  }
  return salida;
}

const compiladas = Object.fromEntries(
  (Object.keys(reglas) as Canal[]).map((canal) => {
    const { max_caracteres, si, no } = reglas[canal];
    const compilar = (patron: string) => new RegExp(expandir(patron));
    return [canal, { max_caracteres, si: si.map(compilar), no: no.map(compilar) }];
  }),
) as Record<Canal, { max_caracteres: number; si: RegExp[]; no: RegExp[] }>;

function pide(canal: Canal, texto: string): boolean {
  const limpio = normalizar(texto);
  const regla = compiladas[canal];
  // Se cuentan caracteres como en Python (un emoji es uno, no dos).
  if (!limpio || Array.from(limpio).length > regla.max_caracteres) return false;
  return regla.si.some((r) => r.test(limpio)) && !regla.no.some((r) => r.test(limpio));
}

/** Palabra de quiz tolerante a erratas («quizz», «kiz», «exámen»…). Una mención, no un pedido. */
// El lookahead final de la pieza evita que «quizás» cuente como «quiz» (en JS, \b no ve la «á» como letra).
export const PALABRA_QUIZ = new RegExp(String.raw`\b${piezas.QUIZ}\b`, "i");

/** «Hazme un quiz», «quiero practicar para mi parcial», «PC2». No: «¿qué es el punto final?». */
export const pideQuiz = (texto: string) => pide("quiz", texto);
/** «Quiero revisar una foto de mi párrafo». No: «en la foto del manual, ¿el gerundio…?». */
export const pideFoto = (texto: string) => pide("foto", texto);
/** «Practiquemos la coma paso a paso». No: «Explícame paso a paso qué es el objeto directo». */
export const pidePracticaGuiada = (texto: string) => pide("guiada", texto);

/** Mismo orden que Chat.tsx: práctica guiada, foto, quiz. null = la pregunta va al tutor. */
export function canalPedido(texto: string): Canal | null {
  return (["guiada", "foto", "quiz"] as const).find((canal) => pide(canal, texto)) ?? null;
}

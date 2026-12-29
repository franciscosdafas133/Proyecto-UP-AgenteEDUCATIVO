import type { ReactNode } from "react";
import { palabrasDeOracion, type EstadoGrupo } from "@/lib/analisis-grupos";
import { paginasImpresasEnTexto } from "@/lib/pagina-impresa";
import type { ItemQuiz, ResultadoQuiz } from "@/lib/quiz-practico";
import { palabrasDeValor } from "@/lib/quiz-sopa";
import { temaPorId } from "@/lib/temas";
import { ResultadoGrupos } from "./AnalisisGrupos";
import { ImagenQuiz, etiquetaOpcion } from "./RespuestaQuiz";
import "./analisis-grupos.css";
import "./resultado-pregunta.css";

export const numero = new Intl.NumberFormat("es-PE", { maximumFractionDigits: 2 });

const ETIQUETA: Record<EstadoGrupo, string> = { bien: "✓ Correcto", medias: "~ A medias", mal: "✗ Incorrecto" };
const CASI_CERO = 1e-6;
type Respuesta = Record<string, string>;

/** Solo quita la tilde (´): la ñ y la diéresis son otra letra. */
const sinTildes = (texto: string) => texto.normalize("NFD").replace(/\u0301/g, "").normalize("NFC");
const juntar = (texto: string) => texto.normalize("NFC").trim().replace(/\s+/g, " ").replace(/ ?\.$/, "");

/** Cuántas palabras fallan solo por la tilde; 0 si hay otra diferencia o si las palabras no se corresponden. */
export function tildesFalladas(escrita: string, correcta: string): number {
  const [a, b] = [juntar(escrita), juntar(correcta)];
  if (sinTildes(a) !== sinTildes(b)) return 0;
  // Por palabra, no por espacio: «ético-político» lleva dos tildes.
  const [escritas, correctas] = [a, b].map((texto) => texto.match(/[\p{L}\p{M}\p{N}]+/gu) ?? []);
  return escritas.length === correctas.length ? escritas.filter((palabra, i) => palabra !== correctas[i]).length : 0;
}

function contiene(texto: string, palabra: string): boolean {
  const literal = palabra.normalize("NFC").replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  return new RegExp(`(?<![\\p{L}\\p{N}])${literal}(?![\\p{L}\\p{N}])`, "u").test(texto.normalize("NFC"));
}

/** El corrector no guarda de qué campo es cada falta: lo es si aparece en él, y es seguro si no hay más campos que faltas iguales. */
function ubicarFaltas(item: ItemQuiz, respuesta: Respuesta, { clave = {}, faltas }: ResultadoQuiz) {
  const escritos = item.campos.filter((c) => c.id in clave && respuesta[c.id]?.trim() && !c.opciones.length).map((c) => c.id);
  return faltas.map((falta) => {
    const campos = escritos.filter((id) => contiene(respuesta[id], falta.escrita) && contiene(clave[id], falta.correcta));
    const iguales = faltas.filter((f) => f.escrita === falta.escrita && f.correcta === falta.correcta).length;
    return { falta, campos, segura: campos.length > 0 && campos.length <= iguales };
  });
}

/** Los campos que el corrector califica por elementos (`_ETIQUETA_LISTA` en ejercicios.py). */
const esLista = (etiqueta: string) => /sep[aá]ral[oa]s\s+con\s+comas/i.test(etiqueta);

/**
 * Cómo salió cada campo, según lo que guardó el corrector. `mal` junta los errores y los aciertos parciales, y una tilde
 * perdonada solo está en `faltas`. Un campo en null no se puede saber; null en vez del mapa: los datos no cuadran con la nota.
 */
export function estadosCampos(item: ItemQuiz, respuesta: Respuesta, resultado: ResultadoQuiz): Record<string, EstadoGrupo | null> | null {
  const { clave, mal, faltas, fraccion } = resultado;
  if (!clave) return null;
  const campos = new Map(item.campos.map((c) => [c.id, c]));
  const ids = Object.keys(clave);
  const extras = mal.filter((id) => !(id in clave));
  const bien = ids.filter((id) => !mal.includes(id));
  if (fraccion >= 1) return Object.fromEntries(ids.map((id) => [id, "bien"]));

  const respondidos = ids.filter((id) => respuesta[id]?.trim());
  const escritos = respondidos.filter((id) => !campos.get(id)?.opciones.length);
  const ubicadas = ubicarFaltas(item, respuesta, resultado);
  const conFalta = new Set(ubicadas.flatMap((u) => u.campos));
  // Sin dueño puede ser de cualquiera, también de una opción: el corrector anterior al 24/12/2026 perdonaba ahí la tilde.
  const sinDueno = respondidos.filter((id) => escritos.includes(id) || !mal.includes(id));
  const dudosos = new Set(ubicadas.flatMap((u) => u.segura ? [] : u.campos.length ? u.campos : sinDueno));
  const listas = escritos.filter((id) => mal.includes(id) && esLista(campos.get(id)?.etiqueta ?? ""));
  const parciales = new Set([...listas, ...escritos.filter((id) => mal.includes(id) && conFalta.has(id))]);

  // Puntos que quedan para los campos de `mal`. Sin faltas es exacto; con faltas es lo mínimo, porque también descuentan.
  const resto = fraccion * ids.length + extras.length - bien.length;
  const exacto = !faltas.length && !(extras.length && !fraccion);
  if (exacto && (resto < -CASI_CERO || (!listas.length && resto > CASI_CERO))) return null;

  const estado = (id: string): EstadoGrupo | null => {
    if (extras.includes(id)) return "mal";
    if (dudosos.has(id)) return null;
    if (!mal.includes(id)) return conFalta.has(id) ? "medias" : "bien";
    if (listas.includes(id)) {
      if (exacto && resto <= CASI_CERO) return "mal";
      return resto > CASI_CERO && parciales.size === 1 ? "medias" : null;
    }
    return conFalta.has(id) ? "medias" : "mal";
  };
  return Object.fromEntries([...ids, ...extras].map((id) => [id, estado(id)]));
}

function EstadoPregunta({ resultado, sinResponder }: { resultado: ResultadoQuiz; sinResponder: boolean }) {
  const { fraccion } = resultado;
  if (sinResponder && fraccion <= 0) return <p className="rp-estado"><span className="ag-estado rp-neutro">– Sin respuesta</span></p>;
  const estado = fraccion >= 1 ? "bien" : fraccion > 0 ? "medias" : "mal";
  return <p className="rp-estado"><span className="ag-estado" data-estado={estado}>{ETIQUETA[estado]}</span></p>;
}

const SIGNO_PARENTESIS: Record<string, string> = { "": " ", "(": " (", ")(": ") (" };

/** Las dos palabras del límite `id` con el signo puesto: «mañana, iremos». */
function conSigno(palabras: string[], id: string, signo: string): string {
  const i = Number(id);
  return `«${`${palabras[i - 1] ?? ""}${SIGNO_PARENTESIS[signo] ?? `${signo} `}${palabras[i] ?? ""}`.trim()}»`;
}

function Campos({ item, respuesta, resultado, estados, sinResponder }: {
  item: ItemQuiz; respuesta: Respuesta; resultado: ResultadoQuiz; estados: Record<string, EstadoGrupo | null>; sinResponder: boolean;
}) {
  const clave = resultado.clave ?? {};
  const palabras = palabrasDeOracion(item.texto);
  const porLimite = item.formato === "puntuacion" || item.formato === "proposiciones";
  const ubicadas = ubicarFaltas(item, respuesta, resultado).filter((u) => u.segura);
  return <ul className="ag-res-lista">{item.campos.filter((c) => c.id in estados).map(({ id, etiqueta, opciones }) => {
    const estado = estados[id];
    const escrita = respuesta[id]?.trim() ?? "";
    const correcta = clave[id];
    const ver = (valor: string) => porLimite ? conSigno(palabras, id, valor) : opciones.length ? etiquetaOpcion(item, valor) : valor;
    // La falta que es el campo entero ya se lee en la respuesta correcta.
    const suyas = new Set(ubicadas.filter((u) => u.campos.includes(id) && juntar(u.falta.escrita) !== juntar(escrita))
      .map(({ falta }) => `${falta.escrita} → ${falta.correcta}`));
    let frase = "";
    if (estado && estado !== "bien") {
      if (correcta === undefined) frase = `Marcaste de más: ${porLimite ? `«${escrita}»` : etiqueta}.`;
      else if (!escrita) frase = porLimite ? `Faltó marcar: «${correcta}».` : "Faltó responder.";
      else {
        const tildes = tildesFalladas(escrita, correcta);
        if (tildes) frase = tildes > 1 ? "Solo fallaron las tildes." : "Solo falló la tilde.";
      }
    }
    const dicho = escrita || porLimite ? ver(escrita) : estado === "bien" ? "En blanco" : "";
    return <li className="ag-res-linea" data-estado={(!sinResponder && estado) || undefined} key={id}>
      {!sinResponder && estado && <span className="ag-estado" data-estado={estado}>{ETIQUETA[estado]}</span>}
      <div className="ag-res-texto rp-campo">
        {!porLimite && <span className="rp-etiqueta">{etiqueta}</span>}
        {!sinResponder && dicho && <span className="rp-dicho">{dicho}</span>}
        {estado !== "bien" && (correcta !== undefined || porLimite) && <span>Respuesta correcta: <strong>{ver(correcta ?? "")}</strong></span>}
        {[...suyas].map((falta) => <span className="rp-falta" key={falta}>{falta}</span>)}
        {!sinResponder && frase && <span className="rp-frase">{frase}</span>}
      </div>
    </li>;
  })}</ul>;
}

type Marca = "bien" | "sobra" | "falta";
const MARCAS: Record<Marca, { signo: string; estado: EstadoGrupo; una: string; frase?: string }> = {
  bien: { signo: "✓", estado: "bien", una: "bien marcada" },
  sobra: { signo: "✗", estado: "mal", una: "marcada de más", frase: "Marcaste de más" },
  falta: { signo: "+", estado: "medias", una: "faltó marcarla", frase: "Faltó marcar" },
};

function Palabras({ palabras }: { palabras: { texto: string; marca?: Marca }[] }) {
  return <>
    <p className="rp-palabras">{palabras.map(({ texto, marca }, i) => marca
      ? <span className="rp-palabra" data-marca={marca} key={i}>
        <span aria-hidden="true">{MARCAS[marca].signo} </span>{texto}<span className="sr-only"> ({MARCAS[marca].una})</span>
      </span> : <span key={i}>{texto}</span>)}</p>
    {(["falta", "sobra"] as const).map((marca) => {
      const suyas = palabras.filter((p) => p.marca === marca)
        .map((p) => p.texto.replace(/^[^\p{L}\p{N}]+|[^\p{L}\p{N}]+$/gu, "") || p.texto);
      const { signo, estado, frase } = MARCAS[marca];
      return suyas.length > 0 && <p className="rp-resumen" data-estado={estado} key={marca}>
        <strong><span aria-hidden="true">{signo} </span>{frase}:</strong> {suyas.join(", ")}
      </p>;
    })}
  </>;
}

function palabrasMarcadas(item: ItemQuiz, { clave = {}, mal }: ResultadoQuiz) {
  return item.campos.map(({ id, etiqueta }) => {
    const falla = mal.includes(id);
    const marca: Marca | undefined = id in clave ? (falla ? "falta" : "bien") : falla ? "sobra" : undefined;
    return { texto: etiqueta, marca };
  });
}

/** Igual que `_letras` en ejercicios.py: así compara la sopa las palabras. */
const letras = (palabra: string) => palabra.toUpperCase().normalize("NFD").replace(/[^\p{L}]/gu, "");

function palabrasSopa(respuesta: Respuesta, { clave = {} }: ResultadoQuiz) {
  const mapa = (valor: string | undefined) => new Map(palabrasDeValor(valor).map((p) => [letras(p), p]));
  const [pedidas, halladas] = [mapa(clave["0"]), mapa(respuesta["0"])];
  return [
    ...[...pedidas].map(([k, texto]) => ({ texto, marca: (halladas.has(k) ? "bien" : "falta") as Marca })),
    ...[...halladas].filter(([k]) => !pedidas.has(k)).map(([, texto]) => ({ texto, marca: "sobra" as Marca })),
  ];
}

/** Sin colores: redacciones, correcciones pendientes y resultados cuyos datos no cuadran con la nota. */
function SinColores({ item, respuesta, resultado }: { item: ItemQuiz; respuesta: Respuesta; resultado: ResultadoQuiz }) {
  const etiqueta = (id: string) => item.campos.find((c) => c.id === id)?.etiqueta ?? id;
  const ver = (id: string, valor: string) => item.campos.find((c) => c.id === id)?.opciones.length ? etiquetaOpcion(item, valor) : valor;
  return <>
    {resultado.mal.length > 0 && <ul>{resultado.mal.map((id) => <li key={id}>
      {etiqueta(id)} · {ver(id, respuesta[id] ?? "") || "Sin respuesta"}
    </li>)}</ul>}
    <Faltas faltas={resultado.faltas} />
    {resultado.clave && <div><h3>Respuesta correcta</h3><ul>
      {Object.entries(resultado.clave).map(([id, valor]) => <li key={id}>{etiqueta(id)} · {ver(id, valor)}</li>)}
    </ul></div>}
  </>;
}

function Faltas({ faltas }: Pick<ResultadoQuiz, "faltas">) {
  return faltas.length > 0 && <ul>{faltas.map((falta, i) => <li key={i}>{falta.escrita} → {falta.correcta}</li>)}</ul>;
}

export default function ResultadoPregunta({ item, respuesta = {}, resultado, children }: {
  item: ItemQuiz; respuesta?: Respuesta; resultado: ResultadoQuiz; children?: ReactNode;
}) {
  const { formato } = item;
  const sinResponder = !Object.values(respuesta).some((valor) => valor.trim());
  const porPalabras = Boolean(resultado.clave) && (formato === "marcar" || formato === "sopa");
  const estados = resultado.pendiente || formato === "redaccion" ? null : estadosCampos(item, respuesta, resultado);
  return <article className="practica-tarjeta">
    {!resultado.pendiente && <EstadoPregunta resultado={resultado} sinResponder={sinResponder} />}
    <p className="practica-fase">{temaPorId(resultado.tema)?.nombre} · {numero.format(resultado.puntos)} / {numero.format(resultado.maximo)}</p>
    <h2>{item.enunciado}</h2>
    <ImagenQuiz item={item} />
    {item.texto && !(porPalabras && formato === "marcar") && <p className="practica-cita quiz-texto">{item.texto}</p>}
    {resultado.pendiente === "redaccion" && <p>Esta redacción todavía no tiene corrección.</p>}
    {resultado.pendiente === "alternativas" && <p>Esta nota es la corrección por clave. La revisión de otras respuestas quedó pendiente.</p>}
    {formato === "sintaxis" && resultado.grupos ? <ResultadoGrupos item={item} respuesta={respuesta} resultado={resultado} />
      : porPalabras ? <Palabras palabras={formato === "marcar" ? palabrasMarcadas(item, resultado) : palabrasSopa(respuesta, resultado)} />
        : estados ? <>
          <Campos item={item} respuesta={respuesta} resultado={resultado} estados={estados} sinResponder={sinResponder} />
          <Faltas faltas={ubicarFaltas(item, respuesta, resultado).filter((u) => !u.segura).map((u) => u.falta)} />
        </> : <SinColores item={item} respuesta={respuesta} resultado={resultado} />}
    {resultado.explicacion && <p className="quiz-texto">{paginasImpresasEnTexto(resultado.explicacion)}</p>}
    {children}
  </article>;
}

import Link from "next/link";
import { Aviso, Tarjeta } from "@/components/desarrollador/Vistas";
import { Decidir, type Boton } from "@/components/diagnostico/Decidir";
import {
  avance, conteos, formaDe, minutos, nombreContenido, numero, PARTES, resumir, situacion,
  type Acierto, type Correccion, type Decision, type FormaPrueba, type Item, type Persona, type Situacion,
} from "@/lib/diagnostico";
import type { Momento } from "@/lib/diagnostico-datos";

// Lo que pinta la página de resultados de la prueba. Se dibuja en el servidor; solo Decidir corre en el navegador.

export type Corregida = { persona: Persona; correccion: Correccion | null };

const hora = new Intl.DateTimeFormat("es-PE", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", hourCycle: "h23", timeZone: "America/Lima" });
const cuando = (valor: string) => hora.format(new Date(valor));
const cuantos = (n: number, uno: string, varios: string) => `${n} ${n === 1 ? uno : varios}`;
const suave = "text-sm leading-6 text-[#44608f]";
const enlaceTexto = "inline-flex min-h-11 items-center text-sm font-semibold text-[#0061ff] hover:underline";

function Marca({ children, tono = "neutro" }: { children: React.ReactNode; tono?: "neutro" | "bien" | "mal" | "duda" }) {
  const color = { neutro: "bg-[#eef3fc] text-[#00286b]", bien: "bg-[#e3f6ea] text-[#11623a]", mal: "bg-[#fdeaea] text-[#a11d1d]", duda: "bg-[#fff1d6] text-[#8a5a00]" }[tono];
  return <span className={`inline-block rounded-full px-2.5 py-0.5 text-xs font-semibold ${color}`}>{children}</span>;
}

export function FaltanClaves({ momento, formas }: { momento: Momento; formas: string[] }) {
  return (
    <section className="rounded-3xl border border-[#f3d9a4] bg-[#fffaf0] p-4 text-sm leading-6 sm:p-6">
      <h2 className="text-lg font-bold">Faltan las claves</h2>
      <p className="mt-1">
        No están las respuestas correctas de {formas.join(" ni de ")}. Sin ellas no hay puntajes; lo demás ya se ve.
      </p>
      <ol className="mt-3 list-decimal space-y-1 pl-5">
        <li>En la computadora que guarda las preguntas, repite el comando con que se preparó la prueba y agrega <code className="whitespace-nowrap rounded bg-white px-1">--solo-claves</code> al final{momento === "salida" && <>, con <code className="whitespace-nowrap rounded bg-white px-1">--momento salida</code></>}.</li>
        <li>Abre el archivo que termina en <code className="whitespace-nowrap rounded bg-white px-1">-CLAVES.sql</code>, cópialo entero y ejecútalo en Supabase, en SQL Editor.</li>
        <li>Recarga esta página: este aviso desaparece.</li>
      </ol>
      <p className="mt-3">El paso a paso está en «Cargar las claves», en <code className="break-all">workflow/formato-prueba-entrada.md</code>.</p>
    </section>
  );
}

export function ComoVa({ personas, activa }: { personas: Persona[]; activa: boolean }) {
  const { inscritos, empezaron, entregaron, faltan } = conteos(personas);
  return (
    <Tarjeta titulo="Cómo va" ayuda={`La prueba está ${activa ? "abierta" : "cerrada"}. «Faltan» son los inscritos que no han entregado.`}>
      <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {[["Inscritos", inscritos], ["Empezaron", empezaron], ["Entregaron", entregaron], ["Faltan", faltan]].map(([nombre, n]) => (
          <div key={nombre} className="rounded-2xl bg-[#f5f8ff] px-4 py-3">
            <dt className="text-sm text-[#44608f]">{nombre}</dt>
            <dd className="text-2xl font-bold tabular-nums">{n}</dd>
          </div>
        ))}
      </dl>
    </Tarjeta>
  );
}

function Barra({ parte }: { parte: number }) {
  return (
    <span aria-hidden className="mt-1 block h-2 rounded-full bg-[#eef3fc]">
      <span className="block h-2 rounded-full bg-[#0061ff]" style={{ width: `${parte * 100}%` }} />
    </span>
  );
}

function FilaAcierto({ titulo, detalle, fila }: { titulo: React.ReactNode; detalle?: React.ReactNode; fila: Acierto | undefined }) {
  const parte = fila?.posible ? fila.logrado / fila.posible : null;
  return (
    <li className="py-3">
      <span className="flex justify-between gap-3 text-sm">
        <span className="min-w-0 break-words leading-6">{titulo}</span>
        <span className="shrink-0 font-semibold tabular-nums">{parte === null ? "—" : `${Math.round(parte * 100)} %`}</span>
      </span>
      {detalle && <span className="block break-words text-sm leading-6 text-[#44608f]">{detalle}</span>}
      {parte !== null && <Barra parte={parte} />}
      {!!fila?.sinSaber && <span className="mt-1 block text-xs text-[#8a5a00]">{cuantos(fila.sinSaber, "respuesta por revisar, que no cuenta aquí", "respuestas por revisar, que no cuentan aquí")}</span>}
    </li>
  );
}

const lista = "divide-y divide-[#eef3fc]";

export function Resultados({ pruebas, formas }: { pruebas: Corregida[]; formas: FormaPrueba[] }) {
  const corregidas = pruebas.flatMap(({ persona, correccion }) => correccion ? [{ forma: persona.intento!.forma, correccion }] : []);
  if (corregidas.length === 0) return <Tarjeta titulo="Puntajes"><Aviso texto="Todavía no hay ninguna prueba entregada que se pueda corregir." /></Tarjeta>;
  const { maximo, promedio, hasta, barras, porRevisar, temas, items } = resumir(corregidas);
  const mayor = Math.max(...barras);
  const conClaves = formas.filter(({ claves }) => claves);
  return (
    <>
      <Tarjeta titulo="Puntajes">
        <p className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
          <span className="text-3xl font-bold tabular-nums">{numero(promedio)}</span>
          <span className="text-sm">promedio de {numero(maximo)}, en {cuantos(corregidas.length, "prueba", "pruebas")}</span>
          {porRevisar > 0 && <Marca tono="duda">Provisional</Marca>}
        </p>
        {porRevisar > 0 && (
          <p className={`mt-1 ${suave}`}>
            Falta revisar {cuantos(porRevisar, "respuesta", "respuestas")}. {hasta > promedio && `Si está bien lo que el programa no supo corregir, el promedio llega a ${numero(hasta)}.`}
          </p>
        )}
        <ul className="mt-5 space-y-2 text-sm" aria-label="Cuántas pruebas hay en cada tramo de puntaje">
          {barras.map((n, i) => (
            <li key={i}>
              <span className="flex justify-between gap-3">
                <span>De {numero(maximo / PARTES * i)} a {i === PARTES - 1 ? numero(maximo) : `menos de ${numero(maximo / PARTES * (i + 1))}`}</span>
                <span className="tabular-nums">{n}</span>
              </span>
              <Barra parte={n / mayor} />
            </li>
          ))}
        </ul>
      </Tarjeta>
      <Tarjeta titulo="Acierto por tema" ayuda="Puntos logrados sobre los posibles, con las preguntas y el párrafo. Primero lo que más falla.">
        <ul className={lista}>{temas.map((fila) => <FilaAcierto key={fila.clave} titulo={nombreContenido(fila.clave)} fila={fila} />)}</ul>
      </Tarjeta>
      <Tarjeta titulo="Acierto por pregunta">
        {conClaves.map(({ forma, contenido, claves }) => (
          <div key={forma} className="mb-6 last:mb-0">
            <h3 className="font-semibold">Forma {forma}</h3>
            <ol className={lista}>
              {contenido.preguntas.map((pregunta, i) => (
                <FilaAcierto key={pregunta.id} titulo={`${i + 1}. ${pregunta.consigna}`} fila={items.get(`${forma} ${pregunta.id}`)}
                  detalle={nombreContenido(claves!.preguntas.find(({ id }) => id === pregunta.id)!.contenido)} />
              ))}
            </ol>
          </div>
        ))}
      </Tarjeta>
      <Tarjeta titulo="Errores del párrafo" ayuda="Cuántos corrigieron cada uno. Mientras nadie lo confirme, es lo que propone el programa.">
        {conClaves.map(({ forma, claves }) => (
          <div key={forma} className="mb-6 last:mb-0">
            <h3 className="font-semibold">Forma {forma}</h3>
            <ul className={lista}>
              {claves!.parrafo.errores.map((error) => (
                <FilaAcierto key={error.id} titulo={`${error.fragmento} → ${error.correccion.join(" o ")}`} detalle={nombreContenido(error.contenido)}
                  fila={items.get(`${forma} parrafo:${error.id}`)} />
              ))}
            </ul>
          </div>
        ))}
      </Tarjeta>
    </>
  );
}

const GRUPOS: [Situacion, string][] = [["curso", "Dando la prueba"], ["entrego", "Entregaron"], ["ingreso", "Entraron a EDÜKA, sin empezar"], ["falta", "Todavía no entran"]];

function Puntaje({ correccion }: { correccion: Correccion | null }) {
  if (!correccion) return <Marca tono="duda">Sin claves</Marca>;
  return (
    <span className="flex flex-wrap items-center gap-2">
      <b className="tabular-nums">{numero(correccion.puntos)} de {numero(correccion.maximo)}</b>
      {correccion.porRevisar > 0 && <Marca tono="duda">Provisional</Marca>}
    </span>
  );
}

export function Alumnos({ pruebas, formas, enlace }: { pruebas: Corregida[]; formas: FormaPrueba[]; enlace: (intento: string) => string }) {
  return GRUPOS.map(([clave, titulo]) => {
    const suyos = pruebas.filter(({ persona }) => situacion(persona) === clave);
    if (suyos.length === 0) return null;
    return (
      <Tarjeta key={clave} titulo={`${titulo}: ${suyos.length}`}>
        <ul className={lista}>
          {suyos.map(({ persona: { etiqueta, correo, inscrito, intento }, correccion }, i) => (
            <li key={intento?.id ?? i} className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 py-3 text-sm">
              <span className="min-w-0">
                {intento ? <Link href={enlace(intento.id)} className={`${enlaceTexto} break-words`}>{etiqueta}</Link> : <span className="break-all font-semibold">{etiqueta}</span>}
                {correo && correo !== etiqueta && <span className="block break-all text-xs text-[#44608f]">{correo}</span>}
              </span>
              <span className="flex flex-wrap items-center gap-x-3 gap-y-1">
                {!inscrito && <Marca>Fuera de la lista</Marca>}
                {intento && <span className="text-[#44608f]">Forma {intento.forma}</span>}
                {intento && !intento.entregado && <span>{avance(intento, formaDe(formas, intento))} · guardó {cuando(intento.actualizado)}</span>}
                {intento?.entregado && <span className="text-[#44608f]">{minutos(intento.empezado, intento.entregado)} min</span>}
                {intento?.entregado && <Puntaje correccion={correccion} />}
              </span>
            </li>
          ))}
        </ul>
      </Tarjeta>
    );
  });
}

function decision(item: Item, acierto: boolean | null) {
  return { item: item.item, acierto, visto: item.decision?.cuando ?? null };
}

const pie = ({ quien, cuando: c }: Decision) => `Lo decidió ${quien ?? "alguien que ya no está en el equipo"}, ${cuando(c)}.`;

/** Cómo quedó y los botones para decidirlo. `si` y `no` son los textos de cada opción. */
function Estado({ intento, item, si, no }: { intento: string; item: Item; si: string; no: string }) {
  const { acierto, porRevisar } = item;
  const resuelto = acierto === null ? null : acierto ? si : no;
  const parrafo = item.item.startsWith("parrafo:");
  const botones: Boton[] = item.decision ? [{ texto: "Deshacer", decisiones: [decision(item, null)] }]
    : [
      ...(porRevisar ? [{ texto: si, decisiones: [decision(item, true)] }] : []),
      { texto: porRevisar ? no : `Cambiar a ${no.toLowerCase()}`, decisiones: [decision(item, false)] },
    ];
  return (
    <div className="mt-2 space-y-2">
      <p className="flex flex-wrap items-center gap-2 text-sm">
        {porRevisar ? <Marca tono="duda">Por revisar</Marca> : <Marca tono={acierto ? "bien" : "mal"}>{resuelto}</Marca>}
        <span className="text-[#44608f]">
          {item.decision ? pie(item.decision)
            : !porRevisar ? "Coincide con la clave."
              : !parrafo ? "No coincide con ninguna clave: decide tú."
                : resuelto ? `El programa propone: ${resuelto.toLowerCase()}.` : "El programa no pudo saberlo."}
        </span>
      </p>
      <Decidir intento={intento} botones={botones} />
    </div>
  );
}

function Escrito({ children }: { children: React.ReactNode }) {
  return <p className="mt-1 whitespace-pre-wrap break-words rounded-xl bg-[#f5f8ff] px-3 py-2 text-[15px] leading-7">{children}</p>;
}

function Clave({ valores }: { valores: string[] }) {
  return <p className="mt-2 break-words text-sm leading-6"><span className="text-[#44608f]">{valores.length === 1 ? "Correcta: " : "Correctas: "}</span><b>{valores.join(" · ")}</b></p>;
}

function Parrafo({ intento, forma, correccion, escrito }: { intento: string; forma: FormaPrueba; correccion: Correccion; escrito: string | null }) {
  const { tramos, otros, items } = correccion;
  const errores = forma.claves!.parrafo.errores.map((error) => ({ error, item: items.find(({ item }) => item === `parrafo:${error.id}`)! }));
  const propuestos = errores.filter(({ item }) => item.porRevisar && item.acierto !== null);
  return (
    <Tarjeta titulo="Párrafo" ayuda="Tachado, lo que quitó. Subrayado, lo que puso. En naranja, los cambios que no eran uno de los errores.">
      <p className="whitespace-pre-wrap break-words rounded-2xl bg-[#f5f8ff] px-4 py-3 text-[15px] leading-8">
        {tramos.map(({ tipo, texto, otro }, i) => {
          const color = otro ? "bg-[#ffe3c2] text-[#7a3d00]" : tipo === "puesto" ? "bg-[#d9f2e2] text-[#11623a]" : "bg-[#fdeaea] text-[#a11d1d]";
          const [, espacio, resto] = /^(\s*)([\s\S]*)$/.exec(texto)!;
          return tipo === "igual" ? <span key={i}>{texto}</span>
            : <span key={i}>{espacio}{tipo === "puesto" ? <ins className={`rounded px-0.5 ${color}`}>{resto}</ins> : <del className={`rounded px-0.5 ${color}`}>{resto}</del>}</span>;
        })}
      </p>
      {otros.length > 0 && (
        <div className="mt-4 rounded-2xl border border-[#f3d9a4] bg-[#fffaf0] px-4 py-3 text-sm leading-6">
          <p className="font-semibold">Cambió algo que no era uno de los errores: puede haberlo dañado. No cambia el puntaje.</p>
          <ul className="mt-1 list-disc pl-5">
            {otros.map(({ antes, ahora }, i) => (
              <li key={i} className="break-words">{!antes ? `Agregó «${ahora}»` : !ahora ? `Quitó «${antes}»` : `«${antes}» → «${ahora}»`}</li>
            ))}
          </ul>
        </div>
      )}
      {propuestos.length > 0 && (
        <div className="mt-4">
          <Decidir intento={intento} botones={[{
            texto: `Confirmar lo que propone el programa (${propuestos.length})`, decisiones: propuestos.map(({ item }) => decision(item, item.acierto)),
          }]} />
        </div>
      )}
      <ol className={`mt-3 ${lista}`}>
        {errores.map(({ error, item }) => (
          <li key={error.id} className="py-4">
            <p className="text-xs text-[#44608f]">{nombreContenido(error.contenido)} · {numero(item.puntos)} {item.puntos === 1 ? "punto" : "puntos"}</p>
            <p className="break-words text-sm leading-6"><b>{error.fragmento}</b> → <b>{error.correccion.join(" o ")}</b></p>
            <Estado intento={intento} item={item} si="Lo corrigió" no="No lo corrigió" />
          </li>
        ))}
      </ol>
      <details className="mt-3 text-sm">
        <summary className="min-h-11 cursor-pointer py-2 font-semibold text-[#0061ff]">Ver el párrafo original y el que entregó, sin marcas</summary>
        <p className="mt-2 font-semibold">Original</p>
        <Escrito>{forma.contenido.parrafo.texto}</Escrito>
        <p className="mt-3 font-semibold">El que entregó</p>
        <Escrito>{escrito}</Escrito>
      </details>
    </Tarjeta>
  );
}

export function Alumno({ prueba: { persona, correccion }, formas }: { prueba: Corregida; formas: FormaPrueba[] }) {
  const intento = persona.intento!;
  const forma = formaDe(formas, intento);
  const { respuestas, entregado, empezado } = intento;
  return (
    <>
      <div className="space-y-1">
        <h2 className="break-words text-xl font-bold">{persona.etiqueta}</h2>
        <p className={suave}>
          Forma {intento.forma} · empezó {cuando(empezado)} · {entregado ? `entregó ${cuando(entregado)} · tardó ${minutos(empezado, entregado)} min` : avance(intento, forma)}
        </p>
        {entregado && <Puntaje correccion={correccion} />}
        {!!correccion?.porRevisar && (
          <p className={suave}>Falta revisar {cuantos(correccion.porRevisar, "respuesta", "respuestas")}.{correccion.hasta > correccion.puntos && ` Puede llegar a ${numero(correccion.hasta)}.`}</p>
        )}
      </div>
      {!forma ? <Aviso error texto={`Las preguntas de la forma ${intento.forma}, versión ${intento.version}, ya no están en la base: no se puede corregir.`} /> : (
        <Tarjeta titulo="Preguntas" ayuda={entregado ? undefined : "Todavía no entrega: esto es lo último que se guardó."}>
          <ol className={lista}>
            {forma.contenido.preguntas.map((pregunta, i) => {
              const item = correccion?.items.find((x) => x.item === pregunta.id);
              const clave = correccion && forma.claves!.preguntas.find(({ id }) => id === pregunta.id)!;
              const texto = (id: string) => pregunta.opciones?.find((opcion) => opcion.id === id)?.texto ?? id;
              const respuesta = respuestas.preguntas[pregunta.id];
              return (
                <li key={pregunta.id} className="py-4 first:pt-0">
                  <p className="text-xs text-[#44608f]">Pregunta {i + 1}{clave && ` · ${nombreContenido(clave.contenido)} · ${numero(clave.puntos)} ${clave.puntos === 1 ? "punto" : "puntos"}`}</p>
                  <p className="break-words font-semibold leading-6">{pregunta.consigna}</p>
                  {pregunta.texto && <p className="mt-1 whitespace-pre-wrap break-words text-sm leading-6">{pregunta.texto}</p>}
                  <p className="mt-2 text-sm text-[#44608f]">{pregunta.tipo === "opcion" ? "Marcó" : "Escribió"}</p>
                  <Escrito>{!respuesta ? "Sin responder" : texto(respuesta)}</Escrito>
                  {clave && <Clave valores={clave.clave.map(texto)} />}
                  {clave && <p className={suave}>{clave.porque}</p>}
                  {item && (pregunta.tipo === "opcion"
                    ? <p className="mt-2"><Marca tono={item.acierto ? "bien" : "mal"}>{item.acierto ? "Correcta" : "Incorrecta"}</Marca></p>
                    : <Estado intento={intento.id} item={item} si="Correcta" no="Incorrecta" />)}
                </li>
              );
            })}
          </ol>
        </Tarjeta>
      )}
      {forma && (correccion ? (
        <div id="parrafo" className="scroll-mt-4"><Parrafo intento={intento.id} forma={forma} correccion={correccion} escrito={respuestas.parrafo} /></div>
      ) : (
        <Tarjeta titulo="Párrafo"><Escrito>{respuestas.parrafo ?? "Todavía no lo cambia."}</Escrito></Tarjeta>
      ))}
    </>
  );
}

/** Lo que falta decidir, junto por pregunta: así se juzga igual a todos. */
export function PorRevisar({ pruebas, formas, enlace }: { pruebas: Corregida[]; formas: FormaPrueba[]; enlace: (intento: string) => string }) {
  const pendientes = pruebas.flatMap(({ persona, correccion }) => (correccion?.items ?? []).filter(({ porRevisar }) => porRevisar)
    .map((item) => ({ item, etiqueta: persona.etiqueta, intento: persona.intento! })));
  if (pendientes.length === 0) return <Aviso texto="No hay nada por revisar." />;
  const parrafos = [...Map.groupBy(pendientes.filter(({ item }) => item.item.startsWith("parrafo:")), ({ intento }) => intento.id).values()];
  return (
    <>
      {formas.flatMap((forma) => forma.contenido.preguntas.map((pregunta, i) => {
        const suyas = pendientes.filter(({ item, intento }) => item.item === pregunta.id && formaDe([forma], intento));
        if (suyas.length === 0) return null;
        return (
          <Tarjeta key={`${forma.forma}-${pregunta.id}`} titulo={`Forma ${forma.forma}, pregunta ${i + 1}`}>
            <p className="break-words font-semibold leading-6">{pregunta.consigna}</p>
            {pregunta.texto && <p className="mt-1 whitespace-pre-wrap break-words text-sm leading-6">{pregunta.texto}</p>}
            <Clave valores={forma.claves!.preguntas.find(({ id }) => id === pregunta.id)!.clave} />
            <ul className={`mt-3 ${lista}`}>
              {suyas.map(({ item, etiqueta, intento }) => (
                <li key={intento.id} className="py-3">
                  <Link href={enlace(intento.id)} className={`${enlaceTexto} break-words`}>{etiqueta}</Link>
                  <Escrito>{intento.respuestas.preguntas[pregunta.id] || "Sin responder"}</Escrito>
                  <Estado intento={intento.id} item={item} si="Correcta" no="Incorrecta" />
                </li>
              ))}
            </ul>
          </Tarjeta>
        );
      }))}
      {parrafos.length > 0 && (
        <Tarjeta titulo="Párrafos por confirmar" ayuda="Abre cada uno para ver los cambios y confirmar lo que propone el programa.">
          <ul className={lista}>
            {parrafos.map((suyos) => (
              <li key={suyos[0].intento.id} className="flex flex-wrap items-center justify-between gap-x-4 py-2">
                <Link href={`${enlace(suyos[0].intento.id)}#parrafo`} className={`${enlaceTexto} break-words`}>{suyos[0].etiqueta}</Link>
                <span className={suave}>{cuantos(suyos.length, "error por confirmar", "errores por confirmar")}</span>
              </li>
            ))}
          </ul>
        </Tarjeta>
      )}
    </>
  );
}

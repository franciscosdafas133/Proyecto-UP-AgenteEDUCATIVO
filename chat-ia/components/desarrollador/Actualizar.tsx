"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useLayoutEffect, useRef, useState, useTransition } from "react";

const CADA = 15_000;
const hace = (segundos: number) => segundos < 60 ? `${segundos} s` : `${Math.floor(segundos / 60)} min`;
const sinGuardar = () => document.querySelector("[data-sin-guardar]") !== null;
const alto = (elemento: Element) => elemento.getBoundingClientRect().top + window.scrollY;

// Pregunta cada 15 s si hay algo nuevo y solo entonces vuelve a pintar la página. No pregunta con la pestaña oculta
// ni mientras haya un formulario a medias ([data-sin-guardar]). La lista de conversaciones ([data-mensajes]) relee todos
// los textos: ahí solo avisa, y la persona decide.
export function Actualizar() {
  const router = useRouter();
  const [refrescando, refrescar] = useTransition();
  const [segundos, setSegundos] = useState(0);
  const [estado, setEstado] = useState<"bien" | "pausa" | "error" | "nuevos">("bien");
  const ultima = useRef(0);
  const anclas = useRef<{ elemento: Element; alto: number }[]>([]);

  const pintar = useCallback(() => {
    // Lo que se está leyendo: si entra algo más arriba, se compensa. Al principio de la página no: ahí se ve llegar.
    const visibles = (selector: string) => [...document.querySelectorAll(selector)].filter((e) => {
      const { top, height } = e.getBoundingClientRect();
      return height > 0 && top + height > 0 && top < window.innerHeight;
    });
    const filas = visibles("main li");
    anclas.current = window.scrollY > 0 ? (filas.length ? filas : visibles("main section")).map((elemento) => ({ elemento, alto: alto(elemento) })) : [];
    refrescar(() => router.refresh());
  }, [router]);

  useEffect(() => {
    // La primera vez no hay con qué comparar y se vuelve a pintar: cubre lo que llegó mientras cargaba la página.
    let visto = "";
    // Las huellas con que se pintó la lista, si ya se sabe que hay otros mensajes. Al volver a pintarla dejan de coincidir.
    let atrasada: string | null = null;
    let intento = ultima.current = Date.now();
    let ocupado = false;
    let fallo = false;
    const lista = () => document.querySelector<HTMLElement>("[data-mensajes]")?.dataset.mensajes;

    const revisar = async () => {
      ocupado = true;
      intento = Date.now();
      try {
        const respuesta = await fetch("/api/desarrollador/pulso", { cache: "no-store", signal: AbortSignal.timeout(10_000) });
        // Si la sesión terminó, la respuesta es la página de ingreso.
        if (!respuesta.ok || respuesta.redirected) throw new Error("pulso");
        const { pulso } = await respuesta.json();
        // Alguien pudo empezar a escribir mientras llegaba: se queda para la próxima.
        if (sinGuardar()) return;
        fallo = false;
        const pintada = lista();
        if (pintada !== undefined) {
          const [mensajes, senales] = pintada.split(" ");
          const huellas: string[] = pulso.split(" ");
          if (!huellas.includes(mensajes)) atrasada = pintada;
          // Con un pulgar, un error o una marca nuevos no avisa, pero tampoco dice que la lista está al día.
          if (!huellas.includes(mensajes) || !huellas.includes(senales)) return;
        } else if (pulso !== visto) {
          visto = pulso;
          pintar();
        }
        ultima.current = Date.now();
      } catch {
        fallo = true;
      } finally {
        ocupado = false;
      }
    };

    const reloj = setInterval(() => {
      if (document.hidden) return;
      const pausa = sinGuardar();
      if (!pausa && !ocupado && Date.now() - intento >= CADA) void revisar();
      setEstado(pausa ? "pausa" : fallo ? "error" : atrasada !== null && lista() === atrasada ? "nuevos" : "bien");
      setSegundos(Math.max(0, Math.round((Date.now() - ultima.current) / 1000)));
    }, 1000);
    return () => clearInterval(reloj);
  }, [pintar]);

  useLayoutEffect(() => {
    if (refrescando) return;
    const saltos = anclas.current.filter(({ elemento }) => elemento.isConnected).map(({ elemento, alto: antes }) => alto(elemento) - antes).sort((a, b) => a - b);
    anclas.current = [];
    // El salto mayor: quien acaba de escribir sube al principio de la lista, da uno negativo y no se le sigue.
    if (saltos.length) window.scrollBy(0, saltos[saltos.length - 1]);
  }, [refrescando]);

  return (
    <p className="text-xs text-[#44608f]">
      Actualizado hace {hace(segundos)}
      {/* Va bajo la cabecera, sin ocupar sitio: si la hiciera crecer, movería lo que se está escribiendo. */}
      <span role="status" className="absolute left-0 top-full px-4 leading-5 sm:px-6">
        {estado === "error" && <b className="text-[#9a3412]">No se pudo actualizar. Se intenta de nuevo.</b>}
        {estado === "pausa" && "En pausa: hay cambios sin guardar."}
        {/* Al pie de la pantalla, para verlo también a media lista. */}
        {estado === "nuevos" && (
          <span className="fixed inset-x-0 bottom-4 z-10 mx-auto flex w-fit items-center rounded-full bg-[#0e1f45] pl-5 pr-2 text-sm text-white shadow-lg">
            Hay mensajes nuevos ·
            <button type="button" disabled={refrescando} onClick={() => {
              ultima.current = Date.now();
              // Lo nuevo entra arriba de la página 1: se va ahí, con los mismos filtros, en vez de guardar el sitio.
              const url = new URL(window.location.href);
              const otraPagina = url.searchParams.has("pagina");
              url.searchParams.delete("pagina");
              refrescar(() => otraPagina ? router.push(url.pathname + url.search, { scroll: false }) : router.refresh());
              document.querySelector("[data-mensajes]")?.scrollIntoView();
            }}
              className="min-h-11 px-3 font-semibold underline underline-offset-4 disabled:opacity-60">Actualizar</button>
          </span>
        )}
      </span>
    </p>
  );
}

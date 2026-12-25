"use client";

import { useRouter } from "next/navigation";
import { useEffect, useLayoutEffect, useRef, useState, useTransition } from "react";

const CADA = 15_000;
const hace = (segundos: number) => segundos < 60 ? `${segundos} s` : `${Math.floor(segundos / 60)} min`;
const sinGuardar = () => document.querySelector("[data-sin-guardar]") !== null;
const alto = (elemento: Element) => elemento.getBoundingClientRect().top + window.scrollY;

// Pregunta cada 15 s si hay algo nuevo y solo entonces vuelve a pintar la página. No pregunta con la pestaña oculta
// ni mientras haya un formulario a medias ([data-sin-guardar]).
export function Actualizar() {
  const router = useRouter();
  const [refrescando, refrescar] = useTransition();
  const [segundos, setSegundos] = useState(0);
  const [estado, setEstado] = useState<"bien" | "pausa" | "error">("bien");
  const ancla = useRef<{ elemento: Element; alto: number } | null>(null);

  useEffect(() => {
    // La primera vez no hay con qué comparar y se vuelve a pintar: cubre lo que llegó mientras cargaba la página.
    let visto = "";
    let ultima = Date.now();
    let intento = ultima;
    let ocupado = false;
    let fallo = false;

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
        if (pulso !== visto) {
          visto = pulso;
          // Lo que está justo encima de lo que se lee: si entra algo más arriba, se compensa.
          const elemento = [...document.querySelectorAll("main li, main section")].findLast((e) => {
            const caja = e.getBoundingClientRect();
            return caja.height > 0 && caja.top <= 0;
          });
          ancla.current = elemento ? { elemento, alto: alto(elemento) } : null;
          refrescar(() => router.refresh());
        }
        ultima = Date.now();
        fallo = false;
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
      setEstado(pausa ? "pausa" : fallo ? "error" : "bien");
      setSegundos(Math.max(0, Math.round((Date.now() - ultima) / 1000)));
    }, 1000);
    return () => clearInterval(reloj);
  }, [router]);

  useLayoutEffect(() => {
    if (refrescando || !ancla.current) return;
    const { elemento, alto: antes } = ancla.current;
    ancla.current = null;
    if (elemento.isConnected) window.scrollBy(0, alto(elemento) - antes);
  }, [refrescando]);

  return (
    <p className="text-xs text-[#44608f]">
      Actualizado hace {hace(segundos)}
      {/* Va bajo la cabecera, sin ocupar sitio: si la hiciera crecer, movería lo que se está escribiendo. */}
      <span role="status" className="absolute left-0 top-full px-4 leading-5 sm:px-6">
        {estado === "error" && <b className="text-[#9a3412]">No se pudo actualizar. Se intenta de nuevo.</b>}
        {estado === "pausa" && "En pausa: hay cambios sin guardar."}
      </span>
    </p>
  );
}

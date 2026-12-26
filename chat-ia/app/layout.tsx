import type { Metadata, Viewport } from "next";
import { cookies, headers } from "next/headers";
import localFont from "next/font/local";
import BotonPruebas from "@/components/pruebas/BotonPruebas";
import Franja from "@/components/pruebas/Franja";
import TerminarPrueba from "@/components/pruebas/TerminarPrueba";
import { modoPrueba } from "@/lib/probador";
import "./globals.css";

// Fuentes en el repo (subconjunto latin, licencia OFL: ver app/fonts/LICENCIAS.md).
// next/font/google las descargaba en cada build y el build de Render falló cuando
// Google respondió con otro formato.
const display = localFont({
  src: [
    { path: "./fonts/barlow-condensed-500.woff2", weight: "500", style: "normal" },
    { path: "./fonts/barlow-condensed-600.woff2", weight: "600", style: "normal" },
    { path: "./fonts/barlow-condensed-700.woff2", weight: "700", style: "normal" },
  ],
  variable: "--font-display-face",
  display: "swap",
  fallback: ["Arial Narrow", "Arial", "sans-serif"],
});

const body = localFont({
  // Figtree es variable: un solo archivo cubre 400–600 (el rango que se descargó).
  src: [{ path: "./fonts/figtree-latin.woff2", weight: "400 600", style: "normal" }],
  variable: "--font-body-face",
  display: "swap",
  fallback: ["system-ui", "Arial", "sans-serif"],
});

export const metadata: Metadata = {
  title: "EDÜKA",
  description: "Tu copiloto universitario. Tutor de Propedéutico en Lenguaje de la Universidad del Pacífico.",
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  interactiveWidget: "resizes-content",
};

export default async function RootLayout({ children }: { children: React.ReactNode }) {
  // El middleware pone el nonce de la CSP. Leer headers() vuelve dinámicas todas las páginas.
  const nonce = (await headers()).get("x-nonce") ?? undefined;
  const prueba = modoPrueba((await cookies()).getAll());
  return (
    <html lang="es" suppressHydrationWarning className={`${display.variable} ${body.variable}`}>
      <head>
        {/* Aplica el tema guardado antes de pintar para evitar parpadeo */}
        <script
          nonce={nonce}
          dangerouslySetInnerHTML={{
            __html: `try{var t=localStorage.getItem('theme');if(t==='dark'||(!t&&matchMedia('(prefers-color-scheme: dark)').matches))document.documentElement.classList.add('dark')}catch(e){}`,
          }}
        />
      </head>
      <body className="bg-[#f5f8ff] text-[#00286b] antialiased dark:bg-[#0a1428] dark:text-[#e7f0ff]">
        {prueba === "terminar" ? <TerminarPrueba /> : prueba === "boton" ? <BotonPruebas /> : prueba && <Franja nombre={prueba.nombre} />}
        {children}
      </body>
    </html>
  );
}

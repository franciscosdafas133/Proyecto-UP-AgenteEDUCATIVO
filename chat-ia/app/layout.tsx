import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Pluma Académica",
  description: "Tutor de Nivelación en Lenguaje",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="es" suppressHydrationWarning>
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
        <link
          href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@500;600;700&family=Figtree:wght@400;500;600&display=swap"
          rel="stylesheet"
        />
        {/* Aplica el tema guardado antes de pintar para evitar parpadeo */}
        <script
          dangerouslySetInnerHTML={{
            __html: `try{var t=localStorage.getItem('theme');if(t==='dark'||(!t&&matchMedia('(prefers-color-scheme: dark)').matches))document.documentElement.classList.add('dark')}catch(e){}`,
          }}
        />
      </head>
      <body className="bg-[#f5f8ff] text-[#00286b] antialiased dark:bg-[#0a1428] dark:text-[#e7f0ff]">
        {children}
      </body>
    </html>
  );
}

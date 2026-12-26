import { INTRODUCCION, POLITICA } from "./politica";

/** El texto completo de politica.ts. Quien lo muestra elige el nivel de los títulos y el tamaño de la letra. */
export default function Terminos({ nivel: Titulo }: { nivel: "h2" | "h3" }) {
  return (
    <>
      <p>{INTRODUCCION}</p>
      {POLITICA.map(({ titulo, texto }) => (
        <section key={titulo} className="mt-[0.75em]">
          <Titulo className="font-bold">{titulo}</Titulo>
          <p>{texto}</p>
        </section>
      ))}
    </>
  );
}

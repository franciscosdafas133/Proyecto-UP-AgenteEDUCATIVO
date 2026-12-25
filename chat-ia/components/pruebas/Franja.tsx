import FormCuenta from "./FormCuenta";
import { SALA } from "@/lib/probador";
import "./franja.css";

const BOTON = "min-h-11 whitespace-nowrap rounded-full border border-[#d9a441] bg-white px-3 text-xs font-semibold hover:bg-[#fff8ea] disabled:opacity-60 md:min-h-10 md:px-4 md:text-sm";

/** Dice que se está usando una cuenta simulada y cómo salir de ella. Sin nombre: la sala de la profesora. */
export default function Franja({ nombre }: { nombre: string | null }) {
  return (
    <aside aria-label="Modo prueba" className="franja-prueba flex flex-col justify-center gap-1 border-b border-[#e8c47a] bg-[#ffe9bd] px-3 text-[#5c3c00] md:flex-row md:items-center md:justify-between md:gap-4 md:px-6">
      <p className="truncate text-sm">
        <strong>Modo prueba</strong> · {nombre ? <>Alumno simulado: {nombre}</> : "Sala de la profesora"}
      </p>
      <div className="flex gap-2">
        {nombre && <FormCuenta cuenta={SALA} className={BOTON}>Ver la sala</FormCuenta>}
        {/* Los alumnos se eligen en /pruebas, que se abre con la cuenta propia. */}
        <FormCuenta cuenta="propia" className={BOTON}>{nombre ? "Otro alumno" : "Elegir alumno"}</FormCuenta>
        <FormCuenta cuenta="propia" className={BOTON}>Volver a mi cuenta</FormCuenta>
      </div>
    </aside>
  );
}

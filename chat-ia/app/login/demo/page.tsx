import { cookies } from "next/headers";
import { GALLETA_DESTINO } from "@/lib/ingreso";
import { siguienteSeguro } from "@/lib/siguiente";
import FormularioDemo from "./formulario";

// Cuentas de prueba con contraseña. Ninguna pantalla enlaza aquí.
export default async function LoginDemoPage() {
  const pedido = (await cookies()).get(GALLETA_DESTINO)?.value ?? null;
  return <FormularioDemo destino={siguienteSeguro(pedido)} />;
}

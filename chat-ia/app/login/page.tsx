import FormularioIngreso from "./formulario";

export default async function LoginPage({
  searchParams,
}: {
  searchParams: Promise<{ error?: string | string[] }>;
}) {
  const { error } = await searchParams;
  return <FormularioIngreso errorInicial={typeof error === "string" ? error : null} />;
}

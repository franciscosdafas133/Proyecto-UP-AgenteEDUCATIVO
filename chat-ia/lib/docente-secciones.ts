type Seccion = { id: string; nombre: string };

export function seleccionarSeccion(solicitada: string | string[] | undefined, propias: Seccion[]) {
  if (solicitada === undefined || solicitada === "") return undefined;
  return propias.find(({ id }) => id === solicitada)?.id ?? null;
}

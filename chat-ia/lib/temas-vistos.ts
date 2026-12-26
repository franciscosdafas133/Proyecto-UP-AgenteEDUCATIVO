import calendario from "./calendario-2027-0.json";
import { vistos } from "./calendario";
import { TEMAS, type Tema } from "./temas";

/** Los temas de la práctica: primero lo visto en clase. Sin fecha o sin nada visto, un solo grupo sin título. */
export function gruposDeTemas(fecha?: string): { titulo?: string; temas: Tema[] }[] {
  const ids = new Set(fecha ? vistos(fecha).map(([tema]) => tema) : []);
  if (!fecha || !ids.size) return [{ temas: TEMAS }];
  // Estos dos no están en «contenidos» del calendario. El correo no tiene clase: nunca cuenta como visto.
  if (calendario.analisis_de_texto.some((clase) => clase < fecha)) ids.add("lecturas");
  if (calendario.repaso_general < fecha) ids.add("repaso");
  return [
    { titulo: "Visto en clase", temas: TEMAS.filter((t) => ids.has(t.id)) },
    { titulo: "Más adelante", temas: TEMAS.filter((t) => !ids.has(t.id)) },
  ];
}

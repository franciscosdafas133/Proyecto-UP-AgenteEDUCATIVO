// Lecturas del panel que no deben mezclarse: ventanas, omisiones del quiz,
// fallos de foto y el aviso de una tarjeta cuando la base no responde.

export const DIAS_PANEL = 120;
export const DIAS_ACTIVOS = 7;
export const DIAS_FOTO = 7;
const DIA_MS = 24 * 60 * 60 * 1000;

export type EstadoModulo = "error" | "vacio" | "datos";

export function mensajeModulo(nombre: string, error: boolean, cantidad: number, vacio: string): { tipo: EstadoModulo; texto: string } {
  if (error) {
    return { tipo: "error", texto: `No se pudo leer ${nombre}. No significa que no haya casos: falló la lectura.` };
  }
  if (cantidad === 0) return { tipo: "vacio", texto: vacio };
  return { tipo: "datos", texto: "" };
}

export function anuncioLectura(que: string, filas: number, completo: boolean, dias: number, falloParcial = false): string {
  if (falloParcial) {
    return `${que}: se leyeron ${filas} filas de los últimos ${dias} días y hubo un fallo parcial a mitad de página. El resumen puede estar incompleto.`;
  }
  if (!completo) {
    return `${que}: se leyeron ${filas} filas de los últimos ${dias} días y la lectura llegó al tope. El resumen puede estar incompleto.`;
  }
  return `${que}: lectura completa de los últimos ${dias} días (${filas} filas).`;
}

export function notaDemo(conDemo: boolean, aplicado: boolean, dias: number, que: string): string {
  if (conDemo && !aplicado) {
    return `${que}: últimos ${dias} días, sin cuentas de prueba. Esta lectura aún no puede incluir las cuentas demo.`;
  }
  return `${que}: últimos ${dias} días, ${conDemo ? "con" : "sin"} cuentas demo.`;
}

export function alumnosRecientes(
  filas: { alumno: string; de_demo: boolean; creado: string }[],
  conDemo: boolean,
  ahora: number,
  dias = DIAS_ACTIVOS,
): string[] {
  const desde = ahora - dias * DIA_MS;
  const nombres = new Set<string>();
  for (const fila of filas) {
    if (!conDemo && fila.de_demo) continue;
    const tiempo = new Date(fila.creado).getTime();
    if (Number.isFinite(tiempo) && tiempo >= desde) nombres.add(fila.alumno);
  }
  return [...nombres];
}

// Misma regla que quiz_practico_docente en 20261206300000: si la clave no está
// en respuestas, el ítem está omitido. Un objeto vacío o en blanco también.
// «La respuesta está en blanco.» solo cuenta cuando la respuesta no es un objeto.
export function esOmitidoQuiz(item: { respuesta?: Record<string, unknown> | null; explicacion?: string | null }): boolean {
  if (item.respuesta === undefined) return true;
  const respuesta = item.respuesta;
  if (typeof respuesta === "object" && respuesta !== null && !Array.isArray(respuesta)) {
    const valores = Object.values(respuesta);
    if (valores.length === 0) return true;
    return valores.every((valor) => !String(valor ?? "").trim());
  }
  return (item.explicacion ?? "") === "La respuesta está en blanco.";
}

export type ItemQuiz = {
  tema: string;
  formato: string;
  tipoError: string;
  puntos: number;
  maximo: number;
  respuesta?: Record<string, unknown> | null;
  explicacion?: string | null;
};

export type FilaQuizVista = {
  tema: string;
  formato: string;
  categoria: string;
  presentados: number;
  respondidos: number | null;
  omitidos: number | null;
  conDescuento: number | null;
  mezcla: number | null;
  puntos: number;
  maximo: number;
};

export function agregarResultadosQuiz(items: ItemQuiz[]): FilaQuizVista[] {
  const grupos = new Map<string, FilaQuizVista>();
  for (const item of items) {
    const clave = `${item.tema}\u0000${item.formato}\u0000${item.tipoError}`;
    const fila = grupos.get(clave) ?? {
      tema: item.tema,
      formato: item.formato,
      categoria: item.tipoError,
      presentados: 0,
      respondidos: 0,
      omitidos: 0,
      conDescuento: 0,
      mezcla: null,
      puntos: 0,
      maximo: 0,
    };
    const omitido = esOmitidoQuiz(item);
    fila.presentados += 1;
    if (omitido) fila.omitidos = (fila.omitidos ?? 0) + 1;
    else {
      fila.respondidos = (fila.respondidos ?? 0) + 1;
      if (item.puntos < item.maximo) fila.conDescuento = (fila.conDescuento ?? 0) + 1;
    }
    fila.puntos += item.puntos;
    fila.maximo += item.maximo;
    grupos.set(clave, fila);
  }
  return [...grupos.values()];
}

export type FilaQuizCruda = {
  tema?: string | null;
  formato?: string | null;
  tipo_error?: string | null;
  respuestas?: number | null;
  con_error?: number | null;
  presentados?: number | null;
  respondidos?: number | null;
  omitidos?: number | null;
  con_descuento?: number | null;
  puntos?: number | null;
  maximo?: number | null;
};

export function normalizarQuiz(filas: FilaQuizCruda[], detalle: boolean): FilaQuizVista[] {
  return filas.map((fila) => ({
    tema: fila.tema ?? "",
    formato: fila.formato ?? "",
    categoria: fila.tipo_error ?? "",
    presentados: Number(detalle ? fila.presentados : fila.respuestas) || 0,
    respondidos: detalle ? Number(fila.respondidos) || 0 : null,
    omitidos: detalle ? Number(fila.omitidos) || 0 : null,
    conDescuento: detalle ? Number(fila.con_descuento) || 0 : null,
    mezcla: detalle ? null : Number(fila.con_error) || 0,
    puntos: Number(fila.puntos) || 0,
    maximo: Number(fila.maximo) || 0,
  }));
}

export type ResumenFotos = {
  subidas: number;
  primera: number;
  corregida: number;
  ilegible: number;
  pendienteConfirmacion: number;
  falloLectura: number;
};

export function resumirFotos(filas: { estado: string; total: number }[]): ResumenFotos {
  const cantidad = (estado: string) => filas.find((fila) => fila.estado === estado)?.total ?? 0;
  const primera = cantidad("primera");
  const corregida = cantidad("corregida");
  const ilegible = cantidad("ilegible");
  // 'revisando' es la confirmación reclamada mientras el motor revisa: sigue sin confirmar.
  const pendienteConfirmacion = cantidad("pendiente") + cantidad("revisando");
  const falloLectura = cantidad("fallo_lectura");
  const conocidos = new Set(["primera", "corregida", "ilegible", "pendiente", "revisando", "fallo_lectura"]);
  const otros = filas.filter((fila) => !conocidos.has(fila.estado)).reduce((suma, fila) => suma + fila.total, 0);
  return {
    subidas: primera + corregida + ilegible + pendienteConfirmacion + otros,
    primera,
    corregida,
    ilegible,
    pendienteConfirmacion,
    falloLectura,
  };
}

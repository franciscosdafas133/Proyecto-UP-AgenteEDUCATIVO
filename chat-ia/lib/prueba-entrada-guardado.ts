// Guardado automático de la prueba de entrada y de su encuesta, aparte de la pantalla para poder probarlo.
// Regla: solo se dice «guardado» o «entregada» cuando el servidor lo confirmó. Mientras tanto hay una copia en
// este navegador, que «chat-ia:» hace borrar al cerrar sesión (lib/conversaciones.ts).
import { faltaAviso } from "@/lib/aviso-cliente";
import type { Abierta } from "@/lib/prueba-entrada";

const RUTA = "/api/prueba";
const ESPERA_GUARDAR = 3_000;
const REINTENTO_MIN = 2_000;
const REINTENTO_MAX = 30_000;
const PLAZO = 15_000;

export type EstadoGuardado = "guardado" | "pendiente" | "guardando" | "fallo" | "sesion" | "conflicto";
export type Respondido =
  | { tipo: "ok"; estado: number; cuerpo: Record<string, unknown> }
  | { tipo: "sesion" }
  /** `servidor`: contestó con un error, así que la conexión del alumno está bien. */
  | { tipo: "fallo"; servidor: boolean };

/** Pide a la ruta y distingue lo que contestó ella de una sesión vencida o de una conexión caída. */
export async function pedirPrueba(cuerpo?: unknown, alCerrar = false): Promise<Respondido> {
  const corte = new AbortController();
  const reloj = setTimeout(() => corte.abort(), PLAZO);
  let servidor = false;
  try {
    // Sin sesión el middleware manda a /login: seguir esa redirección parecería una respuesta buena.
    const res = await fetch(RUTA, {
      redirect: "manual", cache: "no-store", signal: corte.signal, keepalive: alCerrar,
      ...(cuerpo === undefined ? {} : {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(cuerpo),
      }),
    });
    if (res.type === "opaqueredirect" || res.status === 401) return { tipo: "sesion" };
    servidor = res.status >= 500;
    if (servidor || await faltaAviso(res)) return { tipo: "fallo", servidor };
    const datos: unknown = await res.json();
    if (typeof datos !== "object" || datos === null) return { tipo: "fallo", servidor };
    return { tipo: "ok", estado: res.status, cuerpo: datos as Record<string, unknown> };
  } catch {
    return { tipo: "fallo", servidor };
  } finally {
    clearTimeout(reloj);
  }
}

/** `enviados`: el último número que mandó cada carga de esta página en este navegador. */
type Copia = {
  version: number; editor: string; paso: number; posicion: number; respuestas: unknown; enviados: Record<string, number>;
};

function leerCopia(clave: string): Partial<Copia> | null {
  try {
    const copia: unknown = JSON.parse(localStorage.getItem(clave) ?? "null");
    return typeof copia === "object" && copia !== null ? copia : null;
  } catch {
    return null;
  }
}

function escribirCopia(clave: string, copia: Partial<Copia>) {
  try {
    localStorage.setItem(clave, JSON.stringify(copia));
  } catch {}
}

function borrarCopia(clave: string) {
  try {
    localStorage.removeItem(clave);
  } catch {}
}

export type Entrega = "entregada" | "faltan" | "conflicto" | "sesion" | "fallo";

export class Guardador<R> {
  estado: EstadoGuardado = "guardado";
  respuestas: R;
  posicion: number;
  /** Lo que se escribió aquí y se dejó de lado al elegir lo del otro equipo. */
  aparte: { respuestas: R; posicion: number } | null = null;
  private version: number;
  private paso = 0;
  private readonly editor = crypto.randomUUID();
  private readonly clave: string;
  private enviados: Record<string, number> = {};
  private cambios = 0;
  private guardados = 0;
  private espera: ReturnType<typeof setTimeout> | undefined;
  private reintento = REINTENTO_MIN;
  private enVuelo: Promise<void> | null = null;
  private entregando: Promise<Entrega> | null = null;
  private cerrado = true;
  private entregada = false;
  /** La versión que dejó el otro equipo. No pasa a ser la nuestra hasta que el alumno elija. */
  private ajena = 0;

  constructor(
    private readonly parte: "prueba" | "encuesta", private readonly abierta: Abierta<R>,
    private readonly validar: (crudo: unknown) => R | null,
    private readonly avisar: () => void, private readonly alEntregar: () => void,
  ) {
    this.clave = `chat-ia:${parte}:${abierta.id}`;
    this.version = abierta.version;
    this.respuestas = abierta.respuestas;
    this.posicion = abierta.posicion;
    this.recuperar();
    this.aparte = this.leer(this.claveAparte);
  }

  private get claveAparte() {
    return `${this.clave}:aparte`;
  }

  private leer(clave: string): { respuestas: R; posicion: number } | null {
    const copia = leerCopia(clave);
    const respuestas = copia && this.validar(copia.respuestas);
    if (!respuestas) return null;
    const { posicion } = copia;
    return { respuestas, posicion: typeof posicion === "number" && Number.isInteger(posicion) && posicion >= 0 ? posicion : this.posicion };
  }

  // Lo que quedó sin mandar la última vez (se cerró la pestaña, venció la sesión, no había red).
  private recuperar() {
    const { version, editor, paso, pasos } = this.abierta;
    const copia = leerCopia(this.clave);
    const local = this.leer(this.clave);
    // Si esa copia ya había llegado, no queda nada por mandar, aunque después se haya seguido en otro equipo.
    if (!copia || !local || Number(copia.paso) <= (pasos[String(copia.editor)] ?? 0)) return borrarCopia(this.clave);
    this.respuestas = local.respuestas;
    this.posicion = local.posicion;
    this.enviados = { ...copia.enviados };
    this.cambios = 1;
    // Si nadie más guardó, sigue de frente. Si otro equipo avanzó, decide el alumno.
    if (copia.version === version || this.esMio(editor, paso)) {
      this.estado = "pendiente";
    } else {
      this.estado = "conflicto";
      this.ajena = version;
      this.version = Number(copia.version);
    }
  }

  // Un guardado que mandó esta misma página antes de recargar y que llegó tarde: es más viejo que lo de aquí. Lo que
  // otra pestaña mande después de esa copia lleva un número mayor y sí es un conflicto.
  private esMio(editor: unknown, paso: unknown) {
    return typeof editor === "string" && Number(paso) <= (this.enviados[editor] ?? 0);
  }

  abrir() {
    this.cerrado = false;
    if (this.estado === "pendiente") this.programar(0);
  }

  get sinGuardar() {
    return this.cambios !== this.guardados;
  }

  cambiar(respuestas: R, posicion = this.posicion) {
    if (this.cerrado) return;
    this.respuestas = respuestas;
    this.posicion = posicion;
    this.cambios += 1;
    this.copiar();
    if (this.estado === "guardado") this.poner("pendiente");
    if (this.estado === "pendiente") this.programar(ESPERA_GUARDAR);
  }

  /** Guarda ya: al cambiar de pantalla, al volver la red o la pestaña, o cuando el alumno lo pide. */
  async guardar(alCerrar = false): Promise<void> {
    if (this.cerrado || this.entregando || this.estado === "conflicto" || !this.sinGuardar) return;
    if (this.enVuelo) return this.enVuelo;
    this.enVuelo = this.mandar(alCerrar).finally(() => { this.enVuelo = null; });
    return this.enVuelo;
  }

  private async mandar(alCerrar: boolean) {
    clearTimeout(this.espera);
    this.espera = undefined;
    // Con un problema a la vista, el aviso se queda hasta que un guardado salga bien.
    if (this.estado === "pendiente") this.poner("guardando");
    const cambios = this.cambios;
    const res = await pedirPrueba(this.pedido("guardar"), alCerrar);
    if (this.cerrado) return;
    const estado = res.tipo === "ok" ? res.cuerpo.estado : null;
    if (estado === "guardado") {
      this.version = Number(res.tipo === "ok" && res.cuerpo.version);
      this.guardados = cambios;
      this.reintento = REINTENTO_MIN;
      if (this.sinGuardar) {
        this.copiar();
        this.poner("pendiente");
        this.programar(ESPERA_GUARDAR);
      } else {
        borrarCopia(this.clave);
        this.poner("guardado");
      }
    } else if (estado === "entregada") {
      this.terminar();
    } else if (this.sigueMio(res)) {
      this.poner("pendiente");
      this.programar(0);
    } else if (!this.siConflicto(res)) {
      this.fallar(res.tipo === "sesion" ? "sesion" : "fallo");
    }
  }

  /** Solo «entregada» quiere decir entregada. Pedirlo dos veces a la vez manda una sola entrega. */
  entregar(): Promise<Entrega> {
    this.entregando ??= this.mandarEntrega().finally(() => { this.entregando = null; });
    return this.entregando;
  }

  private async mandarEntrega(): Promise<Entrega> {
    clearTimeout(this.espera);
    this.espera = undefined;
    await this.enVuelo;
    if (this.cerrado) return this.entregada ? "entregada" : "fallo";
    if (this.estado === "conflicto") return "conflicto";
    const res = await pedirPrueba(this.pedido("entregar"));
    const estado = res.tipo === "ok" ? res.cuerpo.estado : null;
    if (estado === "entregada") {
      this.terminar();
      return "entregada";
    }
    if (this.sigueMio(res)) return this.mandarEntrega();
    if (this.siConflicto(res)) return "conflicto";
    // El avance se sigue guardando aunque la entrega no haya salido.
    this.cambios += 1;
    this.copiar();
    if (estado === "faltan") {
      this.poner("pendiente");
      this.programar(0);
      return "faltan";
    }
    const motivo = res.tipo === "sesion" ? "sesion" : "fallo";
    this.fallar(motivo);
    return motivo;
  }

  /** Otro equipo guardó después: seguir con lo de aquí lo reemplaza. Con lo de allá, la pantalla se vuelve a cargar y lo de aquí queda aparte. */
  seguirConEsto() {
    if (this.estado !== "conflicto") return;
    this.version = this.ajena;
    this.cambios += 1;
    this.copiar();
    this.poner("pendiente");
    void this.guardar();
  }

  dejarAparte() {
    this.cerrar();
    escribirCopia(this.claveAparte, { respuestas: this.respuestas, posicion: this.posicion });
    borrarCopia(this.clave);
  }

  /** Cambia lo que está en pantalla por lo que quedó aparte, y al revés: ninguna de las dos versiones se borra. */
  traerAparte() {
    if (!this.aparte || this.cerrado) return;
    const { respuestas, posicion } = this.aparte;
    this.aparte = { respuestas: this.respuestas, posicion: this.posicion };
    escribirCopia(this.claveAparte, this.aparte);
    this.cambiar(respuestas, posicion);
    void this.guardar();
  }

  cerrar() {
    this.cerrado = true;
    clearTimeout(this.espera);
  }

  private pedido(accion: "guardar" | "entregar") {
    this.paso += 1;
    this.enviados[this.editor] = this.paso;
    this.copiar(this.paso);
    return {
      accion, id: this.abierta.id, parte: this.parte, version: this.version, editor: this.editor, paso: this.paso,
      posicion: this.posicion, respuestas: this.respuestas,
    };
  }

  private sigueMio(res: Respondido) {
    if (res.tipo !== "ok" || res.cuerpo.estado !== "conflicto" || !this.esMio(res.cuerpo.editor, res.cuerpo.paso)) return false;
    this.version = Number(res.cuerpo.version);
    return true;
  }

  private siConflicto(res: Respondido) {
    if (res.tipo !== "ok" || (res.cuerpo.estado !== "conflicto" && res.cuerpo.estado !== "atrasado")) return false;
    this.ajena = Number(res.cuerpo.version);
    this.poner("conflicto");
    return true;
  }

  private fallar(estado: "sesion" | "fallo") {
    this.poner(estado);
    this.programar(this.reintento);
    this.reintento = Math.min(this.reintento * 2, REINTENTO_MAX);
  }

  private terminar() {
    this.entregada = true;
    this.cerrar();
    borrarCopia(this.clave);
    borrarCopia(this.claveAparte);
    this.alEntregar();
  }

  private programar(ms: number) {
    this.espera ??= setTimeout(() => {
      this.espera = undefined;
      void this.guardar();
    }, ms);
  }

  private poner(estado: EstadoGuardado) {
    if (this.estado === estado) return;
    this.estado = estado;
    this.avisar();
  }

  /** `paso`: el del guardado que lleva justo esto. Si hay algo sin mandar, irá en el siguiente. */
  private copiar(paso = this.paso + 1) {
    escribirCopia(this.clave, {
      version: this.version, editor: this.editor, paso,
      posicion: this.posicion, respuestas: this.respuestas, enviados: this.enviados,
    });
  }
}

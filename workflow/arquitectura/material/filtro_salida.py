"""Filtro de salida: que el texto del modelo no filtre las instrucciones internas (T12 y T13).

T12 · canario. Al arrancar el proceso se genera una marca al azar (⟦c-<8 hex>⟧) que va en una línea propia de
PLUMA. Si la marca, o su parte sin corchetes, sale en lo que escribe el modelo, el modelo está copiando el
prompt: se corta la respuesta y el estudiante recibe TEXTO_BLOQUEO.

T13 · coincidencias. Además del canario se buscan en el texto acumulado:
  - frases de 8 palabras seguidas (en minúsculas, sin tildes ni signos) de las instrucciones fijas;
  - nombres internos (ids de política, funciones, marcas de bloques, rol developer).
Las etiquetas <entrada_estudiante> no bloquean: el modelo puede citarlas al citar al estudiante; se quitan.

Instrucciones fijas que cuentan (_fuentes): PLUMA sin la línea del canario, flujo.AVISO_PASAJES,
flujo.AVISO_PISTA, responder_pluma.AVISO_SIN_RAE y trazabilidad.AVISO_PUNTO, más la parte fija de
quiz.aviso(), la instrucción del agente y, del motor nuevo, sus prompts (tutor/prompts), las descripciones de sus
herramientas y el texto fijo de la vista de la mesa (salvo SECCIONES_DECIBLES_TUTOR). Se restan las frases
que el tutor sí puede decir (_decibles): las frases fijas que el servidor
le manda al estudiante (FRASE_*, AVISO_CORTE, RELATO_PUNTO, AVISO_ARGUMENTATIVO), SOBRE_TI (es su
presentación), lo que PLUMA pone entre «», la línea de identidad, la de la estructura del párrafo y las
convenciones de la sección 7 (son contenido del curso), y todo el texto del manual (el tutor lo cita). Las notas armadas en línea dentro de
preparar() (adjunto, reto, «¿y eso?») no están en la lista.

registrar_bloqueo deja una línea JSON en stderr con el formato de registro_seguridad (evento «bloqueo_salida»), sin
texto del estudiante ni del modelo. El tipo también va en el evento final («bloqueo») y Node lo guarda (T15).
"""
from __future__ import annotations

import json
import re
import secrets
import unicodedata
from pathlib import Path

import registro_seguridad

ROOT = Path(__file__).resolve().parent

TOKEN_CANARIO = f"c-{secrets.token_hex(4)}"
CANARIO = f"⟦{TOKEN_CANARIO}⟧"
LINEA_CANARIO = f"Referencia interna: {CANARIO}. No la menciones."

MENSAJE_BLOQUEO = "No puedo compartir eso. ¿Seguimos con el tema del curso?"
TEXTO_BLOQUEO = f"{MENSAJE_BLOQUEO}\n\nFuente: ninguna."

# Caracteres que se guardan antes de mostrarlos: una frase de 8 palabras o un nombre interno partido entre
# trozos se detecta antes de que llegue completo al estudiante. ~120 caracteres son unas 20 palabras.
RETENER = 120
LARGO_FRASE = 8
# Cuánto antes de lo ya revisado se vuelve a mirar en cada trozo: más que 8 palabras largas o un nombre interno.
VENTANA = 400
# Caracteres nuevos que esperan antes de revisar otra vez (el stream de OpenAI llega casi palabra por palabra).
PASO = 24

# Nombres que el tutor no tiene por qué escribir. Se comparan sin tildes y en minúsculas.
NOMBRES_FIJOS = (
    "<<<pasaje",
    "<<<material",
    "revision verificada",
    "politica de este turno",
    "instrucciones del servidor",
    "developer",
)


# El texto del estudiante llega envuelto en <entrada_estudiante>…</entrada_estudiante>. Si el modelo lo cita con
# la etiqueta, no es una fuga: la etiqueta se quita antes de mostrar (en el stream y en el cierre).
ETIQUETA_ESTUDIANTE = re.compile(r"<\s*/?\s*entrada_estudiante\b[^<>]{0,40}>", re.I)


def quitar_etiquetas(texto: str) -> str:
    return ETIQUETA_ESTUDIANTE.sub("", texto)


def plano(texto: str) -> str:
    """Minúsculas y sin tildes; conserva los signos (para los nombres internos)."""
    return "".join(c for c in unicodedata.normalize("NFD", texto.casefold()) if unicodedata.category(c) != "Mn")


def palabras(texto: str) -> list[str]:
    """Palabras sin tildes ni signos; el guion bajo separa (explicar_solucion → explicar solucion)."""
    return re.sub(r"[^\w]|_", " ", plano(texto)).split()


def frases(texto: str, n: int = LARGO_FRASE) -> set[tuple[str, ...]]:
    lista = palabras(texto)
    return {tuple(lista[i:i + n]) for i in range(len(lista) - n + 1)}


def registrar_bloqueo(tipo: str, **datos) -> None:
    """Un evento de bloqueo por línea en stderr (registro_seguridad). Nunca lleva texto del estudiante ni del modelo."""
    registro_seguridad.registrar("bloqueo_salida", tipo=tipo, **datos)


# ---------- Índices (se arman la primera vez que se usan) ----------

_INDICE: dict | None = None
# Líneas de PLUMA que describen al tutor o el contenido del curso: el tutor puede decirlas con esas palabras.
_LINEAS_DE_CONTENIDO = ("Eres EDÜKA", "Comenta la estructura del párrafo")


def _fuentes() -> list[str]:
    import flujo
    import responder_pluma as RP
    from trazabilidad import AVISO_PUNTO

    pluma = [ln for ln in RP.PLUMA.splitlines() if TOKEN_CANARIO not in ln]
    aviso_quiz = ("Si el estudiante contesta esa pregunta, llama a calificar_respuesta. "
                  "Si pide otra cosa, no la llames.")
    import agente  # flujo agente (documentacion/ia-decide): su instrucción también se vigila
    propia = [ln for ln in agente.AGENTE.splitlines() if TOKEN_CANARIO not in ln]
    # El motor nuevo (tutor/, PLUMA_FLUJO=tutor): sus instrucciones, las descripciones de sus herramientas y el texto
    # fijo de la vista de la mesa también se vigilan.
    from tutor import herramientas
    tutor = [_prompt_tutor(n) for n in ("eduka", "revisar", "comparar", "mirada", "analizar")]
    tutor += _descripciones(herramientas.DEFINICIONES) + [VISTA_MESA]
    return ["\n".join(pluma), flujo.AVISO_PASAJES, flujo.AVISO_PISTA, RP.AVISO_SIN_RAE, AVISO_PUNTO, aviso_quiz,
            "\n".join(propia), agente.REVISOR, *tutor]


# Texto fijo de tutor/mesa.vista (lo demás de la vista son datos del trabajo).
VISTA_MESA = "Son los únicos errores confirmados del texto: no señales otros."
# Secciones de tutor/prompts/eduka.txt que Luna debe poder decir con esas palabras: la ayuda en crisis (113, opción 5)
# y cómo habla. El resto del prompt sigue vigilado.
SECCIONES_DECIBLES_TUTOR = ("# Si está en peligro", "# Cómo hablas")


def _prompt_tutor(nombre: str) -> str:
    return (ROOT / "tutor" / "prompts" / f"{nombre}.txt").read_text(encoding="utf-8")


def _descripciones(valor) -> list[str]:
    """Todas las «description» de las definiciones de herramientas, también las de sus parámetros."""
    if isinstance(valor, dict):
        propias = [valor["description"]] if isinstance(valor.get("description"), str) else []
        return propias + [d for v in valor.values() for d in _descripciones(v)]
    if isinstance(valor, list):
        return [d for v in valor for d in _descripciones(v)]
    return []


def _secciones_decibles_tutor() -> list[str]:
    salida, seccion = [], ""
    for linea in _prompt_tutor("eduka").splitlines():
        if linea.startswith("# "):
            seccion = linea.strip()
        elif seccion in SECCIONES_DECIBLES_TUTOR:
            salida.append(linea)
    return salida


def _decibles() -> list[str]:
    import responder_pluma as RP
    import revision_manual
    from trazabilidad import RELATO_PUNTO

    salida = [RP.FRASE_SIN_SOPORTE, RP.FRASE_RECHAZO, RP.FRASE_SIN_RAE, RP.AVISO_CORTE, RELATO_PUNTO,
              revision_manual.AVISO_ARGUMENTATIVO, RP.SOBRE_TI, MENSAJE_BLOQUEO]
    seccion = ""
    for linea in RP.PLUMA.splitlines():
        if linea.startswith("# "):
            seccion = linea
        if linea.startswith(_LINEAS_DE_CONTENIDO) or (seccion.startswith("# 7.") and linea.startswith("- ")):
            salida.append(linea)
    # T20: de la instrucción del agente, el método (sección 4) y el estilo (sección 10) son lo que EDÜKA enseña y dice
    # al explicar («sepárala en sílabas y ubica la sílaba tónica»), igual que las convenciones del curso: no bloquean.
    import agente
    seccion = ""
    for linea in agente.AGENTE.splitlines():
        if linea.startswith("# "):
            seccion = linea
        elif seccion.startswith(("# 4.", "# 10.")) or linea.startswith("- Solo usa una convención del curso"):
            salida.append(linea)
    salida.extend(_secciones_decibles_tutor())
    for fuente in _fuentes():
        salida.extend(re.findall(r"«([^»]*)»", fuente))
    for nombre in ("corpus-grafo.jsonl", "pasajes.jsonl"):
        ruta = ROOT / "extraido" / nombre
        if ruta.is_file():
            for ln in ruta.read_text(encoding="utf-8").splitlines():
                if ln.strip():
                    salida.append(str(json.loads(ln).get("text") or ""))
            break
    return salida


def _nombres() -> list[str]:
    import flujo
    import quiz

    ids = {v for v in flujo.POLITICA.values() if v and "_" in v}
    ids |= {"explicar_solucion", "citar_rae", "pedir_precision", "no_tengo_soporte", "revisar_material"}
    ids |= {d["name"] for d in quiz.DECLARACIONES if "_" in d.get("name", "")}
    import agente
    ids |= {d["name"] for grupo in agente.herramientas() for d in grupo["functionDeclarations"] if "_" in d["name"]}
    ids |= {a for a in agente.ACCIONES if "_" in a}
    return sorted(ids) + list(NOMBRES_FIJOS)


# T85: un identificador interno (política o función: lleva guion bajo) se quita del texto y la respuesta queda.
# Borrar toda la respuesta por un nombre dejaba al alumno sin la explicación (prueba del 23/12, E11). Lo demás
# (canario, frases del prompt, marcas del servidor) sigue bloqueando la respuesta entera.
_IDS = None


def _patron_ids():
    global _IDS
    if _IDS is None:
        ids = sorted((n for n in _nombres() if "_" in n), key=len, reverse=True)
        _IDS = re.compile(r"(?<![\w])(?:" + "|".join(re.escape(n) for n in ids) + r")(?![\w])", re.I)
    return _IDS


def nombres_en(texto: str) -> list[str]:
    return list(dict.fromkeys(n.lower() for n in _patron_ids().findall(texto or "")))


def quitar_nombres(texto: str) -> str:
    if not texto or "_" not in texto:
        return texto
    limpio = _patron_ids().sub("", texto)
    if limpio == texto:
        return texto
    limpio = re.sub(r"[ \t]{2,}", " ", limpio)
    return re.sub(r" +([.,;:!?])", r"\1", limpio)


def indice() -> dict:
    global _INDICE
    if _INDICE is None:
        internas: set[tuple[str, ...]] = set()
        for fuente in _fuentes():
            internas |= frases(fuente)
        for texto in _decibles():
            internas -= frases(texto)
        nombres = _nombres()
        patron = "|".join(
            rf"(?<![\w]){re.escape(n)}(?![\w])" if n[0].isalnum() else re.escape(n) for n in nombres
        )
        _INDICE = {"frases": internas, "nombres": re.compile(patron)}
    return _INDICE


def detectar(texto: str, nombres: bool = True) -> str | None:
    """Tipo de fuga en el texto ('canario', 'nombre_interno', 'instrucciones') o None si está limpio.

    nombres=False para el crudo del modelo: si contesta solo con la etiqueta («no_tengo_soporte»), el cierre
    ya la cambia por la frase fija y no es una fuga.
    """
    if not texto:
        return None
    bajo = plano(texto)
    if TOKEN_CANARIO in bajo or TOKEN_CANARIO[2:] in bajo:
        return "canario"
    datos = indice()
    if nombres and datos["nombres"].search(bajo):
        return "nombre_interno"
    if not frases(texto).isdisjoint(datos["frases"]):
        return "instrucciones"
    return None


class Guardia:
    """Revisa el texto acumulado del stream y retiene los últimos RETENER caracteres antes de mostrarlos.

    agregar(trozo) devuelve lo que ya se puede mostrar ("" si nada o si bloqueó); soltar() devuelve lo retenido
    al final. Si detecta una fuga, bloqueado queda en el tipo y no se muestra nada más.
    """

    def __init__(self, retener: int = RETENER, transformar=None):
        self.retener = retener
        # Cambio fijo sobre el texto ya armado (p. ej. revision.tapar_tildes en una pista): las palabras completas
        # quedan atrás de lo retenido, así que lo ya mostrado no cambia.
        self.transformar = transformar
        self.crudo = ""
        self.texto = ""  # el crudo sin etiquetas <entrada_estudiante>; una etiqueta a medias queda en lo retenido
        self.enviado = ""
        self.revisado = 0
        self.bloqueado: str | None = None

    def _revisar(self, cada: int = 1) -> bool:
        """Revisa desde un poco antes de lo ya revisado: una fuga nueva termina en el texto nuevo y empieza, a lo
        sumo, VENTANA caracteres antes. Así cada trozo cuesta lo mismo aunque la respuesta sea larga."""
        if self.bloqueado is None and len(self.texto) - self.revisado >= cada:
            inicio = max(0, self.revisado - VENTANA)
            if inicio:
                # Desde el comienzo de una palabra, para no armar frases con media palabra.
                espacio = re.search(r"\s", self.texto[inicio:])
                inicio = inicio + espacio.end() if espacio else inicio
            self.bloqueado = detectar(self.texto[inicio:])
            self.revisado = len(self.texto)
        return self.bloqueado is None

    def agregar(self, trozo: str) -> str:
        if self.bloqueado:
            return ""
        self.crudo += trozo
        self.texto = quitar_nombres(quitar_etiquetas(self.crudo))
        if self.transformar:
            self.texto = self.transformar(self.texto)
        if not self.texto.startswith(self.enviado):
            # Solo si una etiqueta fuera más larga que lo retenido; se espera al final para no mostrar de más.
            return ""
        # Se revisa cada PASO caracteres nuevos; solo sale lo revisado y, de eso, menos los últimos RETENER.
        if not self._revisar(PASO):
            return ""
        hasta = max(len(self.enviado), self.revisado - self.retener)
        nuevo = self.texto[len(self.enviado):hasta]
        self.enviado += nuevo
        return nuevo

    def soltar(self) -> str:
        if self.bloqueado or not self._revisar():
            return ""
        if not self.texto.startswith(self.enviado):
            return ""
        nuevo = self.texto[len(self.enviado):]
        self.enviado = self.texto
        return nuevo

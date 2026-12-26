#!/usr/bin/env python3
"""Verifica y convierte a ejercicios de quiz los solucionarios pasados a JSON.

Lee Solucionarios/_quiz/<n>.json (formato en workflow/formato-solucionarios-quiz.md) y comprueba, sin
llamar a ningún modelo:
  1. forma: los campos que pide cada formato;
  2. conversión: que el ejercicio se pueda armar como pregunta del quiz (posiciones calculadas aquí);
  3. fidelidad: que la consigna, los requisitos, la oración y todas las claves estén en el tramo del Word
     (Solucionarios/_texto) que señala `fuente`. En texto, conjunciones y normativa la clave tiene que
     estar a no más de dos líneas de la oración de ese ítem; si no, va a revisión humana.

Escribe, solo en local (el repositorio es público), una edición nueva en cada corrida:
  Solucionarios/_quiz/_ediciones/<fecha>/<tema>.json     ejercicios que pasaron las tres comprobaciones
  Solucionarios/_quiz/_ediciones/<fecha>/manifiesto.json archivos, conteos y hashes (lo único que se publica)
  Solucionarios/_quiz/_ediciones/<fecha>/_reporte.md     resumen, caída de cobertura y revisión humana
"""

import argparse
import base64
import itertools
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

import auditar_banco_quiz as auditor
import ediciones_banco as ed
import ejercicios as e

SIGNO = re.compile(r"^(.*?)\[([,;:.](?:/[,;:.])*)(\?)?\]$")  # «[,]», «[,?]» opcional, «[,/;]» cualquiera de los dos
MARCA = re.compile(r"⟦\w+:(.*?)⟧", re.S)
SINTAXIS = re.compile(r"(\|[SP]/[SP]\|)|(\S+?)\[([^\]→]+)\](\S*)|(\S+)")
RELACION = re.compile(r"(\S+?)\[→([^\]#]+)(?:#(\d+))?\](\S*)|(\S+)")
LIMITES_SOLOS = {"ST/P": "ST/P", "OU – P": "OU – P", "OU - P": "OU – P", "OU-P": "OU – P", "OU — P": "OU – P"}


class Problema(Exception):
    pass


# ---------- normalización para comparar con el Word ----------

def sin_tildes(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn")


def palabras(texto: str) -> str:
    """Solo letras y números, sin tildes ni mayúsculas: para ubicar la oración en el Word."""
    return " ".join(re.findall(r"[a-z0-9ñ]+", sin_tildes(texto.casefold()).replace("ñ", "n")))


def unir_encliticos(texto: str) -> str:
    """«Salúda -las» → «Salúdalas»: en sintaxis, el enclítico que el Word separa con «|» va como palabra aparte."""
    return re.sub(r"(?<=\w) -(?=\w)", "", texto)


def con_tildes(texto: str) -> str:
    """Palabras con tildes: para comprobar una respuesta de acentuación."""
    return " ".join(re.findall(r"\w+", unicodedata.normalize("NFC", texto.casefold())))


def con_signos(texto: str) -> str:
    return " ".join(re.findall(r"\w+|[,;:.()]", unicodedata.normalize("NFC", texto.casefold())))


def contiene(fuente: str, buscado: str) -> bool:
    return bool(buscado) and f" {buscado} " in f" {fuente} "


# ---------- conversión por formato ----------

def puntuacion(marcado: str) -> tuple[str, list[dict]]:
    texto, claves, _ = puntuacion_completa(marcado)
    return texto, claves


def puntuacion_completa(marcado: str) -> tuple[str, list[dict], dict]:
    """Texto, claves aceptadas y la clave tal como la escribe el Word (con «,/;» en las alternativas)."""
    palabras_, fijos, opcionales = [], {}, {}
    for token in marcado.split():
        m = SIGNO.match(token)
        if m:
            if m.group(1):
                palabras_.append(m.group(1))
            posicion = str(len(palabras_))
            if posicion in fijos or posicion in opcionales:
                raise Problema("dos signos en la misma posición")
            (opcionales if m.group(3) else fijos)[posicion] = m.group(2)
        elif token in ("[…]", "[...]"):
            palabras_.append(token)  # omisión del propio texto del Word («Le escribo… […]»), no un signo
        elif "[" in token or "]" in token:
            raise Problema(f"marca de signo no reconocida: {token}")
        else:
            palabras_.append(token)
    if not fijos and not opcionales:
        raise Problema("no hay signos marcados")
    for posicion in {**fijos, **opcionales}:
        if not 1 <= int(posicion) < len(palabras_):
            raise Problema("signo al inicio o al final de la oración")
    if len(opcionales) > 4:
        raise Problema("más de cuatro signos opcionales")
    claves = []
    for elegidos in itertools.product([False, True], repeat=len(opcionales)):
        base = dict(fijos)
        base.update({p: s for (p, s), usar in zip(opcionales.items(), elegidos) if usar})
        # Cada posición con alternativas («,/;») vale con cualquiera de sus signos.
        for signos in itertools.product(*[v.split("/") for v in base.values()]):
            clave = dict(zip(base, signos))
            if clave and clave not in claves:
                claves.append(clave)
    if len(claves) > MAX_SOLUCIONES:
        raise Problema("demasiadas combinaciones de signos")
    # La última clave es la completa (todos los opcionales), con la primera alternativa de cada posición.
    claves.sort(key=lambda c: len(c))
    return " ".join(palabras_), claves, {**fijos, **opcionales}


def proposiciones(marcado: str) -> tuple[str, dict]:
    palabras_, clave = [], {}

    def poner(posicion: int, signo: str):
        actual = clave.get(str(posicion), "")
        nuevo = actual + signo
        if nuevo not in ("(", ")", ")("):
            raise Problema(f"paréntesis no válidos en la posición {posicion}")
        clave[str(posicion)] = nuevo

    for token in marcado.split():
        # «¿(Lo habrá…» : el signo de apertura va con la palabra y el paréntesis, antes de ella.
        m = re.fullmatch(r"([¿¡«“]?)(\(*)(.*?)(\)*)([.,;:!?»”\"]*)", token)
        inicial, abre, nucleo, cierra, cola = m.groups()
        if len(abre) > 1 or len(cierra) > 1 or "(" in nucleo or ")" in nucleo:
            raise Problema(f"paréntesis anidados o pegados: {token}")
        if not nucleo:
            raise Problema(f"paréntesis sueltos: {token}")
        if abre:
            poner(len(palabras_), "(")
        palabras_.append(inicial + nucleo + cola)
        if cierra:
            poner(len(palabras_), ")")
    if not clave:
        raise Problema("no hay paréntesis")
    return " ".join(palabras_), clave


def sintaxis(marcado: str, limite_solo: str | None) -> tuple[str, dict]:
    marcado = re.sub(r"\s*(\|[SP]/[SP]\|)\s*", r" \1 ", marcado)
    palabras_, clave, limites = [], {}, []
    for m in SINTAXIS.finditer(marcado):
        limite, palabra, sigla, cola, sola = m.groups()
        if limite:
            limites.append((len(palabras_), limite.strip("|")))
        elif palabra is not None:
            sigla = sigla.strip()
            if sigla not in e.SIGLAS:
                raise Problema(f"sigla no válida: {sigla}")
            clave[str(len(palabras_))] = sigla
            palabras_.append(palabra + cola)
        else:
            if "[" in sola or "]" in sola:
                raise Problema(f"marca no reconocida: {sola}")
            palabras_.append(sola)
    if limite_solo:
        if limites:
            raise Problema("tiene a la vez límite marcado y ST/P u OU – P")
        if limite_solo not in LIMITES_SOLOS:
            raise Problema(f"límite no válido: {limite_solo}")
        clave["limite"] = LIMITES_SOLOS[limite_solo]
    else:
        if not limites:
            raise Problema("falta el límite entre sujeto y predicado")
        if len(limites) > 2:
            raise Problema("más de dos límites")
        (pos, tipo), *resto = limites
        if not 1 <= pos < len(palabras_):
            raise Problema("límite al inicio o al final")
        clave["limite"] = f"{pos} {tipo}"
        if resto:
            pos2, tipo2 = resto[0]
            if tipo != "P/S" or tipo2 != "S/P" or not pos < pos2 < len(palabras_):
                raise Problema("el segundo límite solo vale tras P/S")
            clave["limite2"] = f"{pos2} S/P"
    # Con sujeto tácito u oración unimembre no hay sujeto que analizar: la clave es solo el límite.
    if not any(k.isdigit() for k in clave) and not limite_solo:
        raise Problema("no hay siglas")
    return " ".join(palabras_), clave


def relaciones(marcado: str) -> tuple[str, dict]:
    palabras_, marcas = [], []
    for m in RELACION.finditer(marcado):
        palabra, destino, numero, cola, sola = m.groups()
        if palabra is not None:
            marcas.append((len(palabras_), destino.strip(), int(numero or 0)))
            palabras_.append(palabra + cola)
        else:
            if "[" in sola or "]" in sola:
                raise Problema(f"marca no reconocida: {sola}")
            palabras_.append(sola)
    if not marcas:
        raise Problema("no hay relaciones marcadas")
    limpias = [palabras(p) for p in palabras_]
    clave = {}
    for origen, destino, numero in marcas:
        lugares = [i for i, p in enumerate(limpias) if p == palabras(destino)]
        if not lugares:
            raise Problema(f"«{destino}» no está en la oración")
        if len(lugares) > 1 and not numero:
            raise Problema(f"«{destino}» aparece varias veces: falta #n")
        if numero > len(lugares):
            raise Problema(f"no hay {numero} apariciones de «{destino}»")
        j = lugares[(numero or 1) - 1]
        if j == origen:
            raise Problema("una palabra no puede modificarse a sí misma")
        clave[str(origen)] = str(j)
    return " ".join(palabras_), clave


def combinaciones(listas: list[list[str]], emparejadas: bool = False) -> list[dict]:
    """Claves alternativas completas. `emparejadas`: la alternativa n de un campo solo vale con la n de los demás
    («sea… sea», «el margen → los márgenes»); los campos con una sola respuesta valen con todas."""
    if emparejadas:
        largo = max(len(o) for o in listas)
        if any(len(o) not in (1, largo) for o in listas):
            raise Problema("las alternativas emparejadas no tienen el mismo número de opciones")
        return [{str(i): (o[n] if len(o) > 1 else o[0]) for i, o in enumerate(listas)} for n in range(largo)]
    total = 1
    for opciones in listas:
        total *= len(opciones)
    if total > 20:
        raise Problema("demasiadas combinaciones de respuestas alternativas")
    return [{str(i): v for i, v in enumerate(combo)} for combo in itertools.product(*listas)]


# Consignas que remiten a una tabla del Word: en el quiz cada fila es una pregunta aparte.
SIN_TABLA = {
    "Conjugue los infinitivos de la tabla de acuerdo con los accidentes indicados.":
        ("Conjugue el infinitivo de acuerdo con los accidentes indicados.", {"verbo": "Forma conjugada"}),
    "Reconozca los verbos irregulares de la tabla y consigne una conjugación que ejemplifique su irregularidad.":
        ("Consigne una conjugación de este verbo irregular que ejemplifique su irregularidad.", {}),
    "Consigne los tres tipos de verboides a partir de los verbos conjugados de la tabla.":
        ("Consigne los tres verboides del verbo conjugado.",
         {"infinitivo": "Infinitivo", "participio": "Participio", "gerundio": "Gerundio"}),
}

# Consignas del Word que en el quiz piden otra cosa o quedan mal en singular: (formato, consigna) → la que ve el
# alumno. Un ejercicio del quiz trae una sola palabra u oración, y solo pide lo que el quiz corrige.
CONSIGNA_QUIZ = {
    ("texto", "Reglas generales de acentuación. Clasifique las siguientes palabras en agudas, graves, esdrújulas, "
              "sobresdrújulas y monosílabos, y añada tildes en los casos en que sea necesario."):
        "Reglas generales de acentuación. Escriba la palabra con tilde si la necesita y clasifíquela según su acento.",
    ("texto", "Diptongos y hiatos. Separe silábicamente las siguientes palabras, indique si presentan diptongo o hiato, "
              "y añada tildes en los casos en que sea necesario."):
        "Diptongos y hiatos. Separe la palabra en sílabas, con tilde si la necesita, e indique si presenta diptongo o hiato.",
    ("texto", "Triptongos. Separe silábicamente las siguientes palabras, indique si presentan diptongo, hiato o triptongo, "
              "y añada tildes en los casos en que sea necesario."):
        "Triptongos. Separe la palabra en sílabas, con tilde si la necesita, e indique si presenta diptongo, hiato o triptongo.",
    ("texto", "Clasifique por la forma las siguientes oraciones (simples o compuestas)."):
        "Clasifique la siguiente oración por su forma: simple o compuesta.",
    ("texto", "Clasifique las siguientes frases o locuciones en sustantivas, adjetivas, adverbiales, verbales, conjuntivas "
              "o preposicionales."):
        "Clasifique la siguiente locución: sustantiva, adjetiva, adverbial, verbal, conjuntiva o preposicional.",
    ("texto", "Clasifique las siguientes oraciones según la forma en bimembres o unimembres."):
        "Clasifique la siguiente oración en bimembre o unimembre, e indique cómo es su sujeto.",
    ("proposiciones", "Proposiciones coordinadas. Identifique las conjunciones o elementos coordinantes presentes en las "
                      "siguientes oraciones, y encierre entre paréntesis las proposiciones coordinadas (  )."):
        "Encierre entre paréntesis las proposiciones coordinadas de la siguiente oración. El elemento coordinante queda fuera.",
    ("proposiciones", "Proposiciones subordinadas. Identifique las conjunciones o pronombres subordinantes presentes en las "
                      "siguientes oraciones, y encierre entre paréntesis las proposiciones subordinadas (  )."):
        "Encierre entre paréntesis la proposición subordinada de la siguiente oración. El elemento subordinante queda dentro.",
    ("proposiciones", "Identifique los elementos coordinantes y subordinantes (conjunciones, pronombres, signos de puntuación) "
                      "en las siguientes oraciones, y encierre entre paréntesis las proposiciones coordinadas y subordinadas (  )."):
        "Encierre entre paréntesis las proposiciones coordinadas o subordinadas de la siguiente oración.",
    ("proposiciones", "Distinga en el siguiente párrafo entre oraciones y proposiciones. Use para las primeras corchetes [  ]; "
                      "para las segundas, paréntesis (  )."):
        "Encierre entre paréntesis las proposiciones coordinadas y subordinadas del siguiente párrafo. "
        "Las oraciones simples quedan sin paréntesis.",
    ("sintaxis", "Analice sintácticamente las siguientes oraciones activas, y conviértalas a la primera y a la segunda forma "
                 "de la voz pasiva."):
        "Analice sintácticamente la siguiente oración activa.",
    ("sintaxis", "Distinga las oraciones en segunda forma de la voz pasiva de las unimembres, y corrija la concordancia verbal "
                 "en los casos en que sea necesario."):
        "Analice sintácticamente la siguiente oración. Distinga si está en la segunda forma de la voz pasiva (MP) "
        "o si es unimembre (M.Imp.).",
    ("texto", "Corrección. Añada b o v a las palabras incompletas de las siguientes oraciones."):
        "Corrección. Añada b o v a las palabras incompletas de la siguiente oración. En un espacio puede faltar más de una letra.",
    ("texto", "Corrección. Añada c, s, z o x a las palabras incompletas de las siguientes oraciones."):
        "Corrección. Añada c, s, z o x a las palabras incompletas de la siguiente oración. "
        "En un espacio puede faltar más de una letra.",
}
CONSIGNA_QUIZ = {(formato, " ".join(consigna.split())): nueva for (formato, consigna), nueva in CONSIGNA_QUIZ.items()}

# Frases que mandan a escribir en la tabla del Word: en el quiz la respuesta va en los campos.
TABLA_EN_CONSIGNA = [
    (r"\s*(?:Solo se considerará la información que anote|No escriba fuera de)[^.]*\b(?:tabla|cuadro)\b[^.]*\.", ""),
    (r",\s*transcr[ií]bal[oa]s\s+en\s+(?:la|el)\s+(?:tabla|cuadro)\s+y\b", " y"),
    (r"\bPara ello, consigne\b", "Consigne"),
    (r"\s+en\s+(?:la|el)\s+(?:tabla|cuadro)\b", ""),
]

# Plural de la consigna → singular, cuando el ítem muestra una sola unidad.
SINGULAR = [
    (r"\bcuál\(es\) de los siguientes enunciados presenta\(n\)", "si el siguiente enunciado presenta"),
    (r"\blas siguientes oraciones\b", "la siguiente oración"),
    (r"\blas oraciones siguientes\b", "la oración siguiente"),
    (r"\blas siguientes palabras\b", "la siguiente palabra"),
    (r"\blos siguientes textos\b", "el siguiente texto"),
    (r"\blos siguientes sustantivos\b", "el siguiente sustantivo"),
    (r"\blos siguientes enunciados\b", "el siguiente enunciado"),
]


def _unidades(texto: str) -> int:
    """Cuántas oraciones o palabras muestra el ítem (para decidir si la consigna va en singular)."""
    lineas = [l for l in texto.splitlines() if l.strip()]
    if len(lineas) != 1:
        return len(lineas)
    linea = lineas[0].strip()
    # Una línea con dos oraciones («… investigación. De no ser así, …») sigue siendo plural.
    return 1 + len(re.findall(r"[.!?…]\s+(?=[¿¡«\"]?[A-ZÁÉÍÓÚÑ])", linea))


def _palabra_entera(etiqueta: str, texto: str) -> str:
    """«cobrándo» → «cobrándote»: el Word resalta solo la base del verboide con su pronombre pegado."""
    cabeza, _, cola = etiqueta.partition(" · ")
    if not cabeza or " " in cabeza.strip():
        return etiqueta
    palabras_texto = [w.strip(".,;:¡!¿?«»\"()—") for w in texto.split()]
    if any(w.casefold() == cabeza.casefold() for w in palabras_texto):
        return etiqueta
    completas = [w for w in palabras_texto if w.casefold().startswith(cabeza.casefold()) and len(w) > len(cabeza)]
    if len(set(completas)) != 1:
        return etiqueta
    return completas[0] + (f" · {cola}" if cola else "")


def ajustar_consigna(convertido: dict) -> dict:
    """Consigna y etiquetas como las verá el alumno: sin tablas del Word y en singular si hay una sola unidad.

    Se aplica después de la fidelidad, que compara el enunciado original con el Word.
    """
    enunciado = convertido.get("enunciado") or ""
    salida = dict(convertido)
    # «y», «ya que»: el solucionario anota solo el enlace; suelto como explicación no se entiende.
    if convertido.get("formato") == "proposiciones" and 0 < len(str(convertido.get("explicacion") or "").split()) <= 4:
        salida["explicacion"] = f"Elemento de enlace: «{str(convertido['explicacion']).strip()}»."
    propia = CONSIGNA_QUIZ.get((convertido.get("formato"), " ".join(enunciado.split())))
    if propia:
        salida["enunciado"] = propia
        return salida
    if enunciado in SIN_TABLA:
        nuevo, etiquetas = SIN_TABLA[enunciado]
        salida["enunciado"] = nuevo
        if etiquetas and isinstance(salida.get("campos"), list):
            salida["campos"] = [{**c, "etiqueta": etiquetas.get(c.get("etiqueta"), c.get("etiqueta"))}
                                for c in salida["campos"]]
        return salida
    if salida.get("formato") in ("texto", "normativa", "conjunciones") and isinstance(salida.get("campos"), list):
        texto_item = str(salida.get("texto") or "")
        salida["campos"] = [{**c, "etiqueta": _palabra_entera(str(c.get("etiqueta") or ""), texto_item)}
                            for c in salida["campos"]]
    for patron, cambio in TABLA_EN_CONSIGNA:
        enunciado = re.sub(patron, cambio, enunciado)
    enunciado = enunciado.strip()
    salida["enunciado"] = enunciado
    if salida.get("formato") != "redaccion" and _unidades(str(salida.get("texto") or "")) == 1:
        for patron, singular in SINGULAR:
            def conservar_mayuscula(m: re.Match, singular=singular) -> str:
                return singular[0].upper() + singular[1:] if m.group(0)[0].isupper() else singular
            enunciado = re.sub(patron, conservar_mayuscula, enunciado, flags=re.I)
        # «de los siguientes textos» → «de el siguiente texto» → «del siguiente texto».
        enunciado = re.sub(r"\b([Dd]e|[Aa]) el\b", lambda m: m.group(1) + "l", enunciado)
        salida["enunciado"] = enunciado
    return salida


# ---------- clases cerradas: el campo se responde con un selector, sin modelo ----------

CONJUNTOS = {
    "numeral": ["cardinal", "ordinal", "partitivo", "múltiplo", "distributivo"],
    "grado": ["positivo", "comparativo", "superlativo relativo", "superlativo absoluto"],
    "verboide": ["infinitivo", "participio", "gerundio"],
    "clase_pronombre": ["personal", "posesivo", "demostrativo", "indefinido", "relativo", "interrogativo", "exclamativo"],
    "funcion_pronombre": ["sustantiva", "adjetiva", "adverbial"],
    "conjuncion": ["conjunción coordinante", "conjunción subordinante"],
    "modo": ["indicativo", "subjuntivo", "imperativo", "condicional"],
    "persona_numero": ["primera singular", "segunda singular", "tercera singular",
                       "primera plural", "segunda plural", "tercera plural"],
    "persona": ["primera", "segunda", "tercera"],
    "numero": ["singular", "plural"],
    "forma_oracion": ["simple", "compuesta"],
    "si_no": ["sí", "no"],
    "locucion": ["sustantiva", "adjetiva", "adverbial", "verbal", "conjuntiva", "preposicional"],
    "clase_adverbio": ["tiempo", "lugar", "modo", "cantidad", "duda", "afirmación", "negación"],
    "categoria": ["sustantivo", "adjetivo", "verbo", "verboide", "adverbio"],
    "acento": ["aguda", "grave", "esdrújula", "sobresdrújula", "monosílabo"],
    "vocales": ["diptongo", "hiato", "triptongo", "ninguno", "diptongo e hiato", "dos diptongos", "dos hiatos",
                "dos hiatos y un diptongo"],
}
# Qué conjuntos se prueban en cada tema, en orden: gana el primero que contiene todas las claves del campo.
CONJUNTOS_TEMA = {
    "adjetivo": ["numeral", "grado"],
    "acentuacion": ["acento", "vocales"],
    "verboides": ["verboide"],
    "pronombres": ["clase_pronombre", "funcion_pronombre"],
    "nexos": ["conjuncion"],
    "verbo": ["modo", "persona_numero", "persona", "numero"],
    "oracion": ["forma_oracion", "locucion", "si_no"],
    "adverbio": ["clase_adverbio", "categoria"],
    "repaso": ["verboide", "clase_pronombre", "funcion_pronombre", "categoria", "modo", "persona", "numero"],
}
# Formas del solucionario que nombran la misma opción (plural, grado abreviado).
SINONIMOS = {"absoluto": "superlativo absoluto", "relativo superlativo": "superlativo relativo",
             "llana": "grave", "monosílaba": "monosílabo"}


# Códigos del Word que solo valen dentro de un tema: [d], [h], [hd]… de diptongos y hiatos.
SINONIMOS_TEMA = {"acentuacion": {"d": "diptongo", "h": "hiato", "t": "triptongo", "-": "ninguno",
                                  "hd": "diptongo e hiato", "dh": "diptongo e hiato", "dd": "dos diptongos",
                                  "hh": "dos hiatos", "hhd": "dos hiatos y un diptongo"}}


def _canonica(valor: str, conjunto: list[str], tema: str) -> str | None:
    limpio = " ".join(valor.casefold().strip(" ").split())
    limpio = SINONIMOS_TEMA.get(tema, {}).get(limpio, limpio.strip("."))
    if tema == "adjetivo" and limpio == "relativo":
        limpio = "superlativo relativo"
    limpio = SINONIMOS.get(limpio, limpio)
    plano = {sin_tildes(o): o for o in conjunto}
    for candidato in (limpio, limpio[:-1] if limpio.endswith("s") else limpio,
                      limpio[:-2] if limpio.endswith("es") else limpio):
        if sin_tildes(candidato) in plano:
            return plano[sin_tildes(candidato)]
    return None


def opciones_cerradas(valores: list[str], tema: str) -> tuple[list[str], dict[str, str]] | None:
    """Opciones del selector y el paso de cada clave a su opción, si todas caben en una clase cerrada del tema."""
    for nombre in CONJUNTOS_TEMA.get(tema, []):
        conjunto = CONJUNTOS[nombre]
        mapa = {v: _canonica(v, conjunto, tema) for v in valores}
        if valores and all(mapa.values()):
            return conjunto, mapa
    return None


MAX_SOLUCIONES = 20  # el mismo tope que ejercicios.preparar()


def soluciones_normativa(grupos: dict) -> list[dict]:
    """Claves de normativa: los errores de una misma oración valen en cualquier orden.

    Primero va el orden del solucionario con todas sus alternativas; después, los otros órdenes.
    Si se pasa del tope, los otros órdenes se recortan antes que las alternativas del orden original.
    """
    def armar(ordenes: list[list[tuple[str, str]]]) -> list[dict]:
        listas = []
        for pares in ordenes:
            for error, correccion in pares:
                listas += [_expandir_opciones([error]), _expandir_opciones([correccion])]
        return combinaciones(listas)

    bloques = [pares for _, pares in grupos.values()]
    salida = armar(bloques)
    vistas = {json.dumps(s, sort_keys=True) for s in salida}
    for ordenes in itertools.product(*[list(itertools.permutations(p)) for p in bloques]):
        for clave in armar([list(o) for o in ordenes]):
            firma = json.dumps(clave, sort_keys=True)
            if firma not in vistas and len(salida) < MAX_SOLUCIONES:
                vistas.add(firma)
                salida.append(clave)
    return salida


def _es_identificacion(etiqueta: str) -> bool:
    return etiqueta.strip().casefold() in ("identificación", "identificacion")


def _es_respuesta_generica(etiqueta: str) -> bool:
    return bool(re.fullmatch(r"respuesta(?:\s+\d+)?", etiqueta.strip(), re.I))


def _etiqueta_identificacion(enunciado: str, tema: str, plural: bool) -> str:
    en = sin_tildes(enunciado.casefold())
    if "preposicion" in en or "preposiciones" in en:
        return "Preposiciones y locuciones encontradas (sepáralas con comas)" if plural else "Preposición o locución encontrada"
    if "articulo" in en or tema == "articulo":
        return "Artículos encontrados (sepáralos con comas)" if plural else "Artículo encontrado"
    if "sustantivo" in en or tema == "sustantivo":
        return "Sustantivos encontrados (sepáralos con comas)" if plural else "Sustantivo encontrado"
    if "adverbio" in en or tema == "adverbio":
        return "Adverbios y locuciones encontrados (sepáralos con comas)" if plural else "Adverbio o locución encontrado"
    if "verbo" in en or tema == "verbo":
        return "Verbos encontrados (sepáralos con comas)" if plural else "Verbo encontrado"
    if "pronombre" in en or tema == "pronombres":
        return "Pronombres encontrados (sepáralos con comas)" if plural else "Pronombre encontrado"
    if "conjuncion" in en or tema == "nexos":
        return "Conjunciones encontradas (sepáralas con comas)" if plural else "Conjunción encontrada"
    return "Elementos identificados (sepáralos con comas)" if plural else "Elemento identificado"


def _etiqueta_respuesta(enunciado: str, tema: str) -> str:
    en = enunciado.casefold()
    if "errores" in en:
        return "Errores identificados"
    if "oración completa" in en or "oracion completa" in en:
        return "Evaluación del enunciado"
    if "silábicamente" in en or "silabicamente" in en or tema == "acentuacion":
        return "Separación silábica y clase"
    if "preguntas" in en:
        return "Pregunta formulada"
    return "Respuesta del ejercicio"


def _deduplicar_etiquetas(etiquetas: list[str]) -> list[str]:
    totales = Counter(et.casefold() for et in etiquetas)
    vistas: Counter[str] = Counter()
    salida = []
    for et in etiquetas:
        clave = et.casefold()
        if totales[clave] > 1:
            vistas[clave] += 1
            salida.append(f"{et} ({vistas[clave]}.ª aparición)")
        else:
            salida.append(et)
    return salida


def _expandir_opciones(valores: list[str], con_guion_silaba: bool = False) -> list[str]:
    salida: list[str] = []
    for valor in valores:
        for alternativa in e.expandir_alternativas(valor):
            if alternativa not in salida:
                salida.append(alternativa)
            if con_guion_silaba and "|" in alternativa and "||" not in alternativa:
                con_guion = alternativa.replace("|", "-")
                if con_guion not in salida:
                    salida.append(con_guion)
    return salida


def convertir(crudo: dict) -> tuple[dict, list[str], list[str]]:
    """Devuelve el ejercicio para preparar(), las oraciones que ve el alumno y las respuestas escritas."""
    formato = crudo.get("formato")
    tema = str(crudo.get("tema") or "")
    enunciado = str(crudo.get("enunciado") or "").strip()
    base = {"formato": formato, "enunciado": enunciado, "explicacion": crudo.get("explicacion") or ""}
    if crudo.get("imagen"):
        base["imagen"] = crudo["imagen"]
    if crudo.get("parte"):
        base["parte"] = crudo["parte"]
    if formato == "marcar":
        texto = str(crudo.get("texto") or "")
        marcadas = crudo.get("marcadas") or []
        if not marcadas:
            raise Problema("no hay palabras marcadas")
        return {**base, "texto": texto, "soluciones": [{str(i): e.MARCA for i in marcadas}]}, [texto], []
    if formato == "texto":
        base["revision"] = crudo.get("revision") or "abierta"
        respuestas = crudo.get("respuestas")
        if not isinstance(respuestas, list) or not respuestas:
            raise Problema("faltan respuestas")
        listas, todas, etiquetas_crudas = [], [], []
        for r in respuestas:
            if not isinstance(r, dict) or not str(r.get("correcta") or "").strip():
                raise Problema("respuesta sin «correcta»")
            escritas = [str(r["correcta"]).strip(), *[str(v).strip() for v in r.get("tambien_valen") or [] if str(v).strip()]]
            # Separación en sílabas: la barra del solucionario es difícil de teclear; vale también el guion.
            listas.append(_expandir_opciones(escritas, con_guion_silaba=True))
            todas += escritas
            etiquetas_crudas.append(str(r.get("pregunta") or "").strip())
        texto = str(crudo.get("texto") or "")
        # Múltiples «Identificación» se colapsan en un único campo de lista separada por comas.
        if len(respuestas) >= 2 and all(_es_identificacion(et) for et in etiquetas_crudas):
            combos_lista = combinaciones(listas)
            soluciones = list({", ".join(c[str(i)] for i in range(len(listas))): {"0": ", ".join(c[str(i)] for i in range(len(listas)))}
                               for c in combos_lista}.values())
            campos = [{"etiqueta": _etiqueta_identificacion(enunciado, tema, plural=True)}]
            return {**base, "texto": texto, "campos": campos, "soluciones": soluciones}, [texto], todas
        etiquetas = []
        for et in etiquetas_crudas:
            if _es_identificacion(et):
                etiquetas.append(_etiqueta_identificacion(enunciado, tema, plural=False))
            elif not et or _es_respuesta_generica(et):
                etiquetas.append(_etiqueta_respuesta(enunciado, tema))
            else:
                etiquetas.append(et)
        campos = [{"etiqueta": et} for et in _deduplicar_etiquetas(etiquetas)]
        # Clases cerradas (cardinal / ordinal…, indicativo / subjuntivo…): el campo pasa a ser un selector.
        for i, valores in enumerate(listas):
            if respuestas[i].get("opciones"):  # selector propio de la revisión
                campos[i]["opciones"] = [str(o) for o in respuestas[i]["opciones"]]
                continue
            cerrado = opciones_cerradas(valores, tema)
            if cerrado:
                opciones, mapa = cerrado
                campos[i]["opciones"] = opciones
                listas[i] = list(dict.fromkeys(mapa[v] for v in valores))
        # Se comprueban todas las claves escritas (la principal y las alternativas), no solo la primera.
        # Una pregunta escrita en el Word («¿Cuántos párrafos…?») también ancla su clave, que va debajo.
        preguntas = [et for et in etiquetas_crudas if "?" in et and len(et.split()) >= 3]
        soluciones = combinaciones(listas, bool(crudo.get("emparejadas")))
        return ({**base, "texto": texto, "campos": campos, "soluciones": soluciones}, [texto, *preguntas], todas)
    if formato == "normativa":
        casos = crudo.get("casos")
        if not isinstance(casos, list) or not casos:
            raise Problema("faltan casos")
        # El extractor repite la oración una vez por error: se agrupan para mostrarla una sola vez.
        grupos: dict[str, tuple[str, list[tuple[str, str]]]] = {}
        respuestas_fiel = []
        for caso in casos:
            if not all(str(caso.get(k) or "").strip() for k in ("oracion", "error", "correccion")):
                raise Problema("caso incompleto")
            oracion = str(caso["oracion"]).strip()
            error = str(caso["error"]).strip()
            correccion = str(caso["correccion"]).strip()
            grupos.setdefault(palabras(oracion), (oracion, []))[1].append((error, correccion))
            for valor in (error, correccion):
                if valor != "CORRECTA":
                    respuestas_fiel.append(valor)
        oraciones = [oracion for oracion, _ in grupos.values()]
        varias = len(oraciones) > 1
        campos = []
        for n, (_, pares) in enumerate(grupos.values(), 1):
            sufijo = f" de la oración {n}" if varias else ""
            for k in range(1, len(pares) + 1):
                numero = f" {k}" if len(pares) > 1 else ""
                campos += [{"etiqueta": f"Error{numero}{sufijo}"}, {"etiqueta": f"Corrección{numero}{sufijo}"}]
        texto = "\n".join(f"{n}. {o}" for n, o in enumerate(oraciones, 1)) if varias else oraciones[0]
        return ({**base, "texto": texto, "campos": campos, "soluciones": soluciones_normativa(grupos)},
                oraciones, respuestas_fiel)
    if formato == "eleccion":
        opciones = [str(o).strip() for o in crudo.get("opciones") or []]
        correcta = str(crudo.get("correcta") or "").strip()
        if correcta not in opciones:
            raise Problema("la respuesta correcta no está entre las opciones")
        texto = str(crudo.get("texto") or "")
        # «I.», «II.»… los pone la lista automática del Word: el alumno los ve (las opciones los citan),
        # pero no están en el texto del Word, así que se comparan las oraciones sin ellos.
        oraciones = [re.sub(r"^[IVXLC]+\.\s+", "", l.strip()) for l in texto.splitlines() if l.strip()] or [texto]
        # Una pregunta propia (de la revisión: «¿El que es pronombre relativo?») reemplaza la etiqueta genérica.
        etiqueta = str(crudo.get("pregunta") or "").strip() or "Elige la opción correcta"
        return ({**base, "texto": texto, "campos": [{"etiqueta": etiqueta, "opciones": opciones}],
                 "soluciones": [{"0": correcta}]}, oraciones, opciones)
    if formato == "sopa":
        # La cuadrícula viene como tabla markdown del Word («| U | N | I |…»): una fila por línea, sin barras.
        filas = ["".join(c.strip() for c in linea.strip().strip("|").split("|"))
                 for linea in str(crudo.get("texto") or "").splitlines() if linea.strip()]
        palabras_sopa = [str(r.get("correcta") or "").strip() for r in crudo.get("respuestas") or []]
        if not filas or not all(palabras_sopa):
            raise Problema("sopa de letras sin cuadrícula o sin palabras")
        return ({**base, "texto": "\n".join(filas), "soluciones": [{"0": ", ".join(palabras_sopa)}]},
                [], palabras_sopa)
    if formato == "conjunciones":
        texto = str(crudo.get("texto") or "")
        respuestas = [str(r).strip() for r in crudo.get("respuestas") or []]
        if texto.count("___") != len(respuestas) or not respuestas:
            raise Problema("la cantidad de espacios no coincide con las respuestas")
        campos = [{"etiqueta": f"Espacio {i + 1}"} for i in range(len(respuestas))]
        listas = [_expandir_opciones([r]) for r in respuestas]
        # Clase y tipo de la conjunción que pide la consigna: selectores que agrega la revisión.
        for extra in crudo.get("selectores") or []:
            campos.append({"etiqueta": extra["pregunta"], "opciones": extra["opciones"]})
            listas.append([extra["correcta"]])
        return ({**base, "texto": texto, "campos": campos,
                 "soluciones": combinaciones(listas, bool(crudo.get("emparejadas")))}, [texto], respuestas)
    if formato == "puntuacion":
        texto, claves, completa = puntuacion_completa(str(crudo.get("marcado") or ""))
        return {**base, "texto": texto, "soluciones": claves, "signos_word": completa}, [texto], []
    if formato == "proposiciones":
        texto, clave = proposiciones(str(crudo.get("marcado") or ""))
        return {**base, "texto": texto, "soluciones": [clave]}, [texto], []
    if formato == "sintaxis":
        texto, clave = sintaxis(str(crudo.get("marcado") or ""), crudo.get("limite"))
        return {**base, "texto": texto, "soluciones": [clave]}, [texto], []
    if formato in ("adjetivos", "adverbios"):
        texto, clave = relaciones(str(crudo.get("marcado") or ""))
        return {**base, "texto": texto, "soluciones": [clave]}, [texto], []
    if formato == "redaccion":
        consigna = str(crudo.get("consigna") or enunciado).strip()
        # Si la consigna trae el texto de lectura pegado («…?\n\nCuando la mayor parte…»), va como texto.
        pasaje = ""
        if "\n\n" in consigna:
            consigna, pasaje = (p.strip() for p in consigna.split("\n\n", 1))
        # Un requisito que ya está dicho en la consigna no se repite debajo de ella.
        requisitos = [str(r).strip() for r in crudo.get("requisitos") or []
                      if str(r).strip() and palabras(str(r)) not in palabras(consigna)]
        texto_consigna = consigna + ("\n" + "\n".join(f"- {r}" for r in requisitos) if requisitos else "")
        modelo = str(crudo.get("respuesta_modelo") or "").strip()
        return ({**base, "enunciado": texto_consigna, "texto": pasaje, "explicacion": modelo or base["explicacion"]},
                [], [])
    raise Problema(f"formato desconocido: {formato}")


# ---------- fidelidad con el Word ----------

SIGLA_O_LIMITE = re.compile(r"⟦cu:\s*(?:[SP]/[SP]|ST/P|OU\s*[–-]\s*P|" + "|".join(re.escape(s) for s in e.SIGLAS) + r")\s*⟧")


def sin_silabas(texto: str) -> str:
    # El Word separa sílabas con barras pegadas a la palabra (pie|dad, alu|si|ón); las de tabla llevan espacios.
    return re.sub(r"(?<=\w)\|", "", texto)


SIGLA_EN_WORD = re.compile(r"(?<![\w.(])(" + "|".join(re.escape(s) for s in sorted(e.SIGLAS, key=len, reverse=True))
                           + r")(?![\w(])")
LIMITE_EN_WORD = re.compile(r"⟦cu?:\s*(S/P|P/S|ST/P|OU\s*[–—-]\s*P)\s*⟧")


def con_parentesis(texto: str) -> str:
    return " ".join(re.findall(r"[a-z0-9ñ]+|[()]", sin_tildes(texto.casefold())))


def frases(texto: str) -> list[str]:
    """Frases de una consigna: el conversor a veces une un subtítulo del Word con la instrucción."""
    return [f for f in re.split(r"(?<=[.:;?!])\s+|\n+", texto) if palabras(f)]


def sin_marcas(linea: str) -> str:
    return sin_silabas(MARCA.sub(r"\1", linea)).strip()


class Fuente:
    def __init__(self, texto: str):
        plano = sin_silabas(MARCA.sub(r"\1", texto))
        # Lo agregado por el alumno (color) y las siglas o límites del docente no están en la oración que ve.
        alumno = SIGLA_O_LIMITE.sub(" ", texto)
        alumno = re.sub(r"⟦c:(.*?)⟧", "", alumno, flags=re.S)
        alumno = sin_silabas(MARCA.sub(r"\1", alumno))
        self.lineas = plano.splitlines()
        self.crudas = texto.splitlines()
        self.palabras = palabras(plano)
        self.palabras_alumno = palabras(alumno)
        self.tildes = con_tildes(plano)
        self.signos = con_signos(plano.replace("[", " ").replace("]", " "))

    def frase(self, texto: str) -> bool:
        return contiene(self.palabras, palabras(texto))

    def parentesis(self, marcado: str) -> bool:
        """La oración con sus paréntesis, entera, tal como está en una línea del Word (sin cortar un paréntesis)."""
        pedidas = con_parentesis(marcado).split()
        solo = [t for t in pedidas if t not in ("(", ")")]
        if not solo:
            return False
        for linea in self.lineas:
            tokens = con_parentesis(linea).split()
            lugares = [i for i, t in enumerate(tokens) if t not in ("(", ")")]
            for j in range(len(lugares) - len(solo) + 1):
                if [tokens[i] for i in lugares[j:j + len(solo)]] != solo:
                    continue
                a, b = lugares[j], lugares[j + len(solo) - 1]
                while a > 0 and tokens[a - 1] == "(":
                    a -= 1
                while b + 1 < len(tokens) and tokens[b + 1] == ")":
                    b += 1
                if tokens[a:b + 1] == pedidas:
                    return True
        return False

    def analisis(self, oracion: str) -> tuple[Counter, Counter] | None:
        """Siglas y límites que el Word escribe en la línea de la oración y en las líneas de siglas debajo."""
        buscada = palabras(oracion)
        for i, linea in enumerate(self.crudas):
            alumno = re.sub(r"⟦c:(.*?)⟧", "", SIGLA_O_LIMITE.sub(" ", linea), flags=re.S)
            if palabras(sin_silabas(MARCA.sub(r"\1", alumno))) != buscada:
                continue
            limites = Counter(re.sub(r"\s*[–—-]\s*", " – ", m) for m in LIMITE_EN_WORD.findall(linea))
            siglas = Counter(SIGLA_EN_WORD.findall(" ".join(m.group(1) for m in re.finditer(r"⟦cu:(.*?)⟧", linea)
                                                            if not LIMITE_EN_WORD.fullmatch(m.group(0)))))
            for siguiente in self.crudas[i + 1:]:
                if not siguiente.strip() or "⟦u:" in siguiente:
                    break
                siglas.update(SIGLA_EN_WORD.findall(MARCA.sub(r" \1 ", siguiente)))
            return siglas, limites
        return None

    def oracion(self, texto: str) -> bool:
        # Con espacios en blanco (___): o el hueco está dentro de una palabra (De___es → Dees, sin la letra
        # que agrega el alumno) o cada trozo está en el Word.
        if contiene(self.palabras_alumno, palabras(texto.replace("___", ""))):
            return True
        trozos = [palabras(t) for t in texto.split("___") if palabras(t)]
        return bool(trozos) and all(contiene(self.palabras, t) or contiene(self.palabras_alumno, t) for t in trozos)

    def _ubicar_oracion(self, texto: str) -> tuple[int, int] | None:
        """Primera y última línea de la oración del ítem, no de otra oración de la sección."""
        tokens: list[tuple[str, int]] = []
        for i, cruda in enumerate(self.crudas):
            for w in palabras(_linea_alumno(cruda)).split():
                tokens.append((w, i))
        junta = palabras(texto.replace("___", "")).split()
        if junta:
            n = len(junta)
            for j in range(len(tokens) - n + 1):
                if [t[0] for t in tokens[j:j + n]] == junta:
                    return tokens[j][1], tokens[j + n - 1][1]
        trozos = [palabras(t) for t in texto.split("___") if palabras(t)]
        if not trozos:
            return None
        for i, cruda in enumerate(self.crudas):
            alumno = palabras(_linea_alumno(cruda))
            pleno = palabras(sin_silabas(MARCA.sub(r"\1", cruda)))
            if all(contiene(alumno, t) or contiene(pleno, t) for t in trozos):
                return i, i
        return None

    def junto_a_oracion(self, oracion: str) -> str | None:
        """Línea de la oración y, como mucho, las dos siguientes.

        La de al lado puede ser la corrección. Si es otro ítem, no entra: su clave no valida este.
        """
        lugar = self._ubicar_oracion(oracion)
        if lugar is None:
            return None
        inicio, fin = lugar
        hasta = min(fin + 2, len(self.crudas) - 1)
        lineas = list(self.crudas[inicio:fin + 1])
        for i in range(fin + 1, hasta + 1):
            if _es_otra_oracion(self.crudas[i]):
                break
            lineas.append(self.crudas[i])
        return "\n".join(lineas)

    def respuesta(self, texto: str, oracion: str | None = None) -> bool:
        # Con la oración del ítem, la clave que está más abajo en la sección (otro ítem) no vale.
        if oracion is not None:
            cercano = self.junto_a_oracion(oracion)
            return cercano is not None and Fuente(cercano).respuesta(texto)
        buscado = con_tildes(sin_silabas(texto))
        if not buscado:
            # Una clave sin letras («—»): basta con que el símbolo esté en el tramo.
            return bool(texto.strip()) and texto.strip() in "\n".join(self.lineas)
        if contiene(self.tildes, buscado):
            return True
        # El Word escribe alternativas con barra («hubiera/hubiese dado»): cada palabra puede ser una de ellas.
        pedidas = buscado.split()
        grupos = self.alternativas()
        return any(all(pedidas[k] in grupos[j + k] for k in range(len(pedidas)))
                   for j in range(len(grupos) - len(pedidas) + 1))

    def filas(self) -> list[list[str]]:
        """Filas de las tablas del Word (líneas «| … | … |»), con cada celda sin marcas."""
        salida = []
        for cruda in self.crudas:
            linea = cruda.strip()
            if linea.startswith("|") and linea.count("|") >= 3:
                salida.append([sin_marcas(c).strip() for c in linea.strip("|").split("|")])
        return salida

    def en_tabla(self, texto: str, oraciones: list[str]) -> bool:
        """La clave está en una tabla del Word, en la fila de una palabra del ítem.

        Dos formas: «| palabra | clave |» (la clave en otra celda de la fila) o «| palabra |  | X |»
        con la clave como encabezado de la columna marcada con X.
        """
        buscado = con_tildes(sin_silabas(texto))
        simbolo = texto.strip() if not buscado else ""
        if not buscado and not simbolo:
            return False
        frases_item = [palabras(o) for o in oraciones if o.strip()]
        filas = self.filas()

        def es_del_item(celda: str) -> bool:
            plana = palabras(celda)
            return bool(plana) and any(contiene(f, plana) for f in frases_item)

        def vale(celda: str) -> bool:
            if simbolo:
                return any(parte.strip() == simbolo for parte in [celda, *celda.split("/")])
            opciones = [celda, *[p.strip() for p in celda.split("/")]]
            return any(con_tildes(sin_silabas(o)) == buscado for o in opciones if o.strip()) or (
                " / " not in celda and "/" not in celda and contiene(con_tildes(celda), buscado) and len(buscado.split()) > 1)

        for fila in filas:
            if not fila or not es_del_item(fila[0]):
                continue
            if any(vale(c) for c in fila[1:]):
                return True
            marcadas = [j for j, c in enumerate(fila) if j and c.strip().casefold() == "x"]
            for cabecera in filas:
                if any(j < len(cabecera) and con_tildes(cabecera[j]) == buscado for j in marcadas):
                    return True
        return False

    def alternativas(self) -> list[set[str]]:
        plano = unicodedata.normalize("NFC", "\n".join(self.lineas).casefold())
        return [set(re.findall(r"\w+", t)) for t in re.findall(r"\w+(?:\s*/\s*\w+)*", plano)]

    def puntuada(self, texto: str, clave: dict) -> bool:
        partes = texto.split()
        armada = " ".join(p + (clave.get(str(i + 1), "") if i + 1 < len(partes) else "") for i, p in enumerate(partes))
        return contiene(self.signos, con_signos(armada))


ROMANOS = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}
ENCABEZADO = {True: re.compile(r"([IVXLC]+)[.)]\s*\S"), False: re.compile(r"(\d+)[.)]\s*\S")}
BLOQUE = re.compile(r"[A-ZÑ-]+(?:/[A-ZÑ-]+)+")


def valor(numeral: str) -> int:
    if numeral.isdigit():
        return int(numeral)
    total = 0
    for i, letra in enumerate(numeral):
        v = ROMANOS[letra]
        total += -v if i + 1 < len(numeral) and ROMANOS[numeral[i + 1]] > v else v
    return total


def tramo(texto: str, fuente: str) -> tuple[str, str] | None:
    """Tramo del Word que señala `fuente` («11, ejercicio I.2.3», «19, ejercicio B/V II.1», «1, ejercicio 3.2»).

    Devuelve (sección, ejercicio): la sección entera sirve para la consigna; el ejercicio (el subapartado
    numerado si `fuente` lo indica y el Word lo tiene; si no, la sección) para oraciones y claves.
    None si el Word no tiene esa sección: entonces el ejercicio va a revisión humana.
    """
    m = re.search(r"ejercicio\s+(.+)$", fuente or "")
    if not m:
        return None
    resto = m.group(1).strip()
    bloque = None
    primero = resto.split()[0]
    if "/" in primero:
        bloque, resto = primero, resto[len(primero):].strip()
    ms = re.match(r"([IVXLC]+|\d+)(?!\w)", resto)
    if not ms:
        return None
    romano = not ms.group(1).isdigit()
    seccion = valor(ms.group(1))
    numeros = [int(n) for n in re.findall(r"\.(\d+)", resto[ms.end():])]
    crudas = texto.splitlines()
    planas = [sin_marcas(linea) for linea in crudas]

    def numero(i: int, en_romanos: bool) -> int | None:
        encontrado = ENCABEZADO[en_romanos].match(planas[i])
        return valor(encontrado.group(1)) if encontrado else None

    inicio, fin = 0, len(crudas)
    encabezado = None
    if bloque:
        lugares = [i for i, p in enumerate(planas) if p.casefold() == bloque.casefold()]
        if len(lugares) != 1:
            return None
        inicio = lugares[0] + 1
        fin = next((i for i in range(inicio, len(planas)) if BLOQUE.fullmatch(planas[i])), len(planas))
    else:
        # La teoría numera sus apartados en romanos: para ejercicios en romanos se exige «EJERCICIOS».
        # En documentos sin «EJERCICIOS» con ejercicios intercalados en arábigos (p. ej. 1. Estructura),
        # empezamos después del primer encabezado romano si existe, evitando listas numeradas al inicio.
        encabezado = next((i for i, p in enumerate(planas) if p.startswith("EJERCICIOS")), None)
        if encabezado is None:
            if romano:
                return None
            primer_romano = next((i for i in range(len(planas)) if numero(i, True) is not None), None)
            inicio = primer_romano + 1 if primer_romano is not None else 0
        else:
            inicio = encabezado + 1
    candidatos = [i for i in range(inicio, fin) if numero(i, romano) == seccion]
    if not candidatos:
        return None
    # Sin «EJERCICIOS», si hay más de un apartado arábigo con el mismo número (p. ej. teoría numerada +
    # ejercicios), es ambiguo: devolver None envía el ítem a revisión humana en vez de adivinar.
    if not romano and bloque is None and encabezado is None and len(candidatos) > 1:
        return None
    desde = candidatos[0]
    # La sección termina en la siguiente (n + 1): un «I.» dentro de unas alternativas no la corta.
    hasta = next((i for i in range(desde + 1, fin) if numero(i, romano) == seccion + 1), fin)
    seccion_txt = "\n".join(crudas[desde:hasta])
    ejercicio_txt = seccion_txt
    if romano and len(numeros) >= 2:
        sub = numeros[0]
        d2 = next((i for i in range(desde + 1, hasta) if numero(i, False) == sub), None)
        if d2 is not None:
            h2 = next((i for i in range(d2 + 1, hasta) if numero(i, False) == sub + 1), hasta)
            ejercicio_txt = "\n".join(crudas[d2:h2])
    return seccion_txt, ejercicio_txt


def normalizar_limite(limite: str) -> str:
    return re.sub(r"\s*[–—-]\s*", " – ", limite.strip())


def _linea_alumno(cruda: str) -> str:
    alumno = SIGLA_O_LIMITE.sub(" ", cruda)
    alumno = re.sub(r"⟦c:(.*?)⟧", "", alumno, flags=re.S)
    return sin_silabas(MARCA.sub(r"\1", alumno))


def _es_otra_oracion(cruda: str) -> bool:
    """Otro ítem de la sección, no la corrección (la clave sola, o con un rótulo corto)."""
    plana = sin_marcas(cruda)
    if not plana:
        return False
    if ENCABEZADO[False].match(plana) or ENCABEZADO[True].match(plana):
        return True
    sin_clave = re.sub(r"⟦[chux]+:(.*?)⟧", "", cruda, flags=re.S)
    fuera = palabras(sin_silabas(MARCA.sub(r"\1", sin_clave)))
    tiene_marca = re.search(r"⟦[chux]+:", cruda) is not None
    # Con la clave incrustada quedan las palabras de la otra oración; sin marca, una oración vecina es más larga.
    if tiene_marca:
        return len(fuera.split()) >= 2
    return len(fuera.split()) >= 4


def huecos_verificados(convertido: dict, fuente: "Fuente") -> set[str]:
    """Claves de un texto con huecos (___) que se comprueban rellenando la oración.

    Una letra suelta («b») no se puede buscar como palabra: «De⟦c:b⟧es» es «Debes» en el Word. Si al
    poner las claves en sus huecos la oración completa está en el Word, esas claves son fieles.
    """
    texto = str(convertido.get("texto") or "")
    if convertido.get("formato") not in ("texto", "conjunciones") or "___" not in texto:
        return set()
    trozos = texto.split("___")
    verificadas: set[str] = set()
    for solucion in convertido.get("soluciones") or []:
        valores = [solucion.get(str(i), "") for i in range(len(trozos) - 1)]
        if len(solucion) != len(trozos) - 1 or not all(valores):
            continue
        llena = "".join(t + v for t, v in zip(trozos, valores)) + trozos[-1]
        if contiene(fuente.palabras, palabras(llena)):
            verificadas.update(valores)
    return verificadas


def fiel(original: dict, convertido: dict, oraciones: list[str], respuestas: list[str],
         seccion: Fuente, fuente: Fuente, documento: Fuente | None = None, revisada: bool = False) -> list[str]:
    """Faltas de fidelidad del ejercicio contra su tramo del Word. `original` es el JSON tal como vino
    (antes de adaptarlo); su consigna y sus requisitos se comprueban contra la sección.

    El texto de lectura de una redacción («…?\n\nCuando la mayor parte…») suele estar al inicio del
    documento, no en la sección: se comprueba contra el documento entero."""
    faltas = []
    redaccion = original.get("formato") == "redaccion"
    consigna = str((original.get("consigna") if redaccion else None) or original.get("enunciado") or "")
    if redaccion and "\n\n" in consigna:
        consigna, pasaje = consigna.split("\n\n", 1)
        lector = documento or seccion
        for frase in frases(pasaje):
            if not lector.frase(frase):
                faltas.append(f"el texto de lectura no está en el Word: «{frase[:90]}»")
    for frase in frases(consigna):
        if not seccion.frase(frase):
            faltas.append(f"la consigna no está en la sección del Word: «{frase[:90]}»")
    if redaccion:
        for requisito in original.get("requisitos") or []:
            if str(requisito).strip() and not seccion.frase(str(requisito)):
                faltas.append(f"el requisito no está en la sección del Word: «{str(requisito)[:60]}»")
        modelo = str(original.get("respuesta_modelo") or "").strip()
        if modelo and not fuente.respuesta(modelo):
            faltas.append(f"la respuesta modelo no está literal en el Word: «{modelo[:60]}»")
    for oracion in oraciones:
        if oracion.strip() and not fuente.oracion(unir_encliticos(oracion)):
            faltas.append(f"la oración no está en el Word: «{oracion[:90]}»")
    formato = convertido["formato"]
    anclas = [o for o in oraciones if o.strip()]
    rellenas = huecos_verificados(convertido, fuente)
    for respuesta in respuestas:
        if not respuesta.strip() or respuesta in rellenas:
            continue
        if redaccion:
            # Redacción adaptada a texto («Redacte una oración con…»): su clave es la oración modelo del
            # solucionario, que tiene que estar literal en el tramo del ejercicio (puede estar en una tabla).
            vale = fuente.respuesta(respuesta)
        elif formato in e.ESCRITOS:
            # Texto, conjunciones y normativa: la clave a más de dos líneas, o en otro ítem, no entra al banco.
            # También vale en la fila de la tabla del Word que corresponde a una palabra del ítem.
            vale = bool(anclas) and (any(fuente.respuesta(respuesta, o) for o in anclas)
                                     or fuente.en_tabla(respuesta, anclas))
        else:
            vale = fuente.respuesta(respuesta)
        # Con revisión (`_revision.json`), la clave la verificó una persona o Claude: el texto que ve el
        # alumno se sigue comprobando contra el Word, pero la clave puede no estar escrita en él.
        if not vale and not revisada:
            faltas.append(f"la respuesta no está literal en el Word: «{respuesta[:60]}»")
    if formato == "puntuacion":
        # La clave con todos los signos (fijos y opcionales) tiene que ser la oración del Word.
        if not fuente.puntuada(convertido["texto"], convertido.get("signos_word") or convertido["soluciones"][-1]):
            faltas.append("los signos no coinciden con el Word")
    elif formato == "proposiciones":
        if not fuente.parentesis(str(original.get("marcado") or "")):
            faltas.append("los paréntesis no coinciden con el Word")
    elif formato == "sintaxis":
        hallado = fuente.analisis(unir_encliticos(convertido["texto"]))
        clave = convertido["soluciones"][0]
        if hallado is None:
            faltas.append("no se ubicó la oración con sus siglas en el Word")
        else:
            siglas, limites = hallado
            pedidas = Counter(v for k, v in clave.items() if k.isdigit())
            if pedidas != siglas:
                faltas.append("las siglas no coinciden con el Word: "
                              f"clave {sorted(pedidas.elements())}, Word {sorted(siglas.elements())}")
            tipos = Counter(normalizar_limite(clave[k].split(" ", 1)[-1] if clave[k][0].isdigit() else clave[k])
                            for k in ("limite", "limite2") if k in clave)
            if tipos != limites:
                faltas.append("el límite sujeto-predicado no coincide con el Word")
    elif formato in ("adjetivos", "adverbios") and not revisada:
        faltas.append("a qué palabra modifica (→) no está en el texto del Word: requiere revisión humana")
    return faltas


# ---------- ejercicios que se adaptan a lo que el solucionario sí responde ----------

CONSIGNA_MARCAR = {
    "adjetivos": "Marque los adjetivos calificativos, numerales y gentilicios de la oración.",
    "adverbios": "Marque los adverbios de la oración.",
}


def _marcar_trozo(m: re.Match) -> str:
    cuerpo = m.group(1)
    izq = cuerpo[:len(cuerpo) - len(cuerpo.lstrip())]
    der = cuerpo[len(cuerpo.rstrip()):]
    return izq + " ".join("\x01" + p for p in cuerpo.split()) + der


def marcadas_en_word(oracion: str, fuente: "Fuente") -> tuple[str, list[int]] | None:
    """Busca la oración en el Word y devuelve sus palabras resaltadas (⟦h:…⟧, ⟦hu:…⟧), por posición."""
    buscada = palabras(oracion)
    for linea in fuente.crudas:
        if palabras(MARCA.sub(r"\1", linea)) != buscada:
            continue
        # Cada palabra resaltada lleva un aviso pegado; después se quitan las demás marcas.
        avisada = re.sub(r"⟦[a-z]*h[a-z]*:(.*?)⟧", _marcar_trozo, linea)
        tokens = MARCA.sub(r"\1", avisada).split()
        marcadas = [i for i, t in enumerate(tokens) if "\x01" in t]
        texto = " ".join(t.replace("\x01", "") for t in tokens)
        return (texto, marcadas) if marcadas else None
    return None


def formas_en_modelo(palabra: str, modelo: str) -> list[str]:
    """Formas de la palabra pedida dentro de la oración del solucionario (álbum → álbumes; bisturíes/bisturís)."""
    raiz = palabras(palabra)[:4]
    formas = []
    for token in re.findall(r"[\wáéíóúüñÁÉÍÓÚÜÑ/]+", modelo):
        for forma in token.split("/"):
            # El plural nunca es más corto que el singular: evita tomar «para» como plural de «paraguas».
            if (forma and palabras(forma)[:4] == raiz and len(palabras(forma)) >= len(palabras(palabra))
                    and forma not in formas):
                formas.append(forma)
    return formas


def adaptar(crudo: dict, fuente: "Fuente") -> dict | None:
    formato = crudo.get("formato")
    if formato in CONSIGNA_MARCAR and crudo.get("marcado"):
        oracion = re.sub(r"\[→[^\]]*\]", "", str(crudo["marcado"]))
        hallado = marcadas_en_word(oracion, fuente)
        if hallado:
            texto, marcadas = hallado
            return {"formato": "marcar", "enunciado": CONSIGNA_MARCAR[formato], "texto": texto, "marcadas": marcadas}
    if formato == "texto":
        enunciado = str(crudo.get("enunciado") or "").strip()
        texto = str(crudo.get("texto") or "").strip()
        respuestas = crudo.get("respuestas") if isinstance(crudo.get("respuestas"), list) else []
        # Ejercicios de reconocimiento/subrayado con marcas «Identificación»: si el Word ya resalta
        # las palabras exactas (⟦h:…⟧ / ⟦hu:…⟧) y la oración cabe en `marcar` (2–60 palabras), el
        # alumno puede subrayar/marcar directamente haciendo clic en las palabras de la oración.
        tema = str(crudo.get("tema") or "")
        if (respuestas and "marcar" in e.FORMATOS.get(tema, ())
                and all(isinstance(r, dict) and _es_identificacion(str(r.get("pregunta") or "")) for r in respuestas)):
            hallado = marcadas_en_word(texto, fuente)
            if hallado:
                texto_w, marcadas = hallado
                if 2 <= len(texto_w.split()) <= 60:
                    consigna_marcar = (
                        "Marque el pronombre relativo «que» en la oración."
                        if tema == "pronombres" and "pronombre relativo" in enunciado.casefold()
                        else enunciado
                    )
                    return {
                        "formato": "marcar",
                        "enunciado": consigna_marcar,
                        "texto": texto_w,
                        "marcadas": marcadas,
                        "explicacion": crudo.get("explicacion") or "",
                    }
        # «Identifique los pronombres indefinidos…»: si la clave de cada palabra es la clase que ya da la
        # consigna (o no hay claves), el ejercicio es encontrar las palabras, que el Word resalta → marcar.
        consigna_plana = sin_tildes(enunciado.casefold())
        clases_dadas = respuestas and all(
            isinstance(r, dict) and sin_tildes(str(r.get("correcta") or "").casefold().strip(" .")) in consigna_plana
            and str(r.get("pregunta") or "").strip() for r in respuestas)
        if (clases_dadas or not respuestas) and "marcar" in e.FORMATOS.get(tema, ()) and texto:
            hallado = marcadas_en_word(texto, fuente)
            if hallado and 2 <= len(hallado[0].split()) <= 60 and hallado[1]:
                return {"formato": "marcar", "enunciado": enunciado, "texto": hallado[0], "marcadas": hallado[1],
                        "explicacion": crudo.get("explicacion") or ""}
        # Tabla de clasificación derivada de la sopa de letras: cada adverbio ya viene dado en `texto`.
        if ("sopa de letras" in enunciado.casefold() and "siguiente tabla" in enunciado.casefold()
                and texto and " " not in texto and len(respuestas) == 1
                and isinstance(respuestas[0], dict) and str(respuestas[0].get("pregunta") or "").strip().casefold() == "clase"):
            return {**crudo, "enunciado": "Indique la clase del siguiente adverbio."}
        # El Word decía «palabra resaltada», pero el campo ya nombra explícitamente «palabra».
        if ("palabra resaltada" in enunciado.casefold() and len(respuestas) == 1
                and isinstance(respuestas[0], dict) and "«" in str(respuestas[0].get("pregunta") or "")):
            return {**crudo, "enunciado": re.sub(r"\bresaltada\b", "indicada", enunciado, flags=re.I)}
        # Consignas de papel («Subraye…», «Encierre en un círculo…») adaptadas a identificación escrita.
        if (respuestas and all(isinstance(r, dict) and _es_identificacion(str(r.get("pregunta") or "")) for r in respuestas)
                and re.match(r"^(?:encierre\s+(?:en|con)\s+un\s+c[ií]rculo|subraye)\b", enunciado, re.I)):
            limpio = re.sub(r"^(?:encierre\s+(?:en|con)\s+un\s+c[ií]rculo|subraye)\b", "Identifique",
                            enunciado, count=1, flags=re.I)
            return {**crudo, "enunciado": limpio}
        return None
    if formato != "redaccion" or not crudo.get("respuesta_modelo"):
        return None
    consigna = str(crudo.get("consigna") or "")
    requisitos = [str(r).strip() for r in crudo.get("requisitos") or []]
    modelo = str(crudo["respuesta_modelo"]).strip()
    explicacion = f"Oración del solucionario: {modelo}"
    if "plural" in consigna.casefold() and len(requisitos) == 1:
        formas = formas_en_modelo(requisitos[0], modelo)
        if formas:
            # Se evalúa el plural: basta con que la oración del alumno lo contenga.
            return {"formato": "texto", "revision": "contiene", "texto": requisitos[0],
                    "enunciado": f"Redacte una oración simple con el plural de «{requisitos[0]}».",
                    "respuestas": [{"pregunta": "Tu oración", "correcta": formas[0], "tambien_valen": formas[1:]}],
                    "explicacion": explicacion}
    if "grado" in consigna.casefold() and len(requisitos) == 2:
        # Hay varias formas válidas (bellísimo, muy bello…): si no coincide, decide el modelo.
        adjetivo, grado = requisitos
        return {"formato": "texto", "revision": "abierta", "texto": "",
                "enunciado": f"Redacte una oración simple con el adjetivo «{adjetivo}» en grado {grado}.",
                "respuestas": [{"pregunta": "Tu oración", "correcta": modelo, "tambien_valen": []}],
                "explicacion": explicacion}
    return None


# ---------- principal ----------

def tramos_del_solucionario(carpeta: Path, numero: str) -> dict:
    """Índice de los análisis ya guardados a partir de las páginas del Word."""
    por_oracion = defaultdict(list)
    for archivo in carpeta.glob(f"{numero}.*.json"):
        paginas = json.loads(archivo.read_text(encoding="utf-8"))
        for filas in paginas.values():
            for fila in filas:
                por_oracion[tuple(fila["texto"].split())].append(fila)
    return por_oracion


def agregar_tramos(item: dict, indice: dict) -> None:
    if item["formato"] != "sintaxis":
        return
    palabras = tuple(item["texto"].split())
    clave = item["soluciones"][0]
    candidatos = []
    for fila in indice.get(palabras, []):
        limites = [f"{c['posicion']} {c['sigla']}" if c["sigla"] in e.LIMITES else c["sigla"]
                   for c in fila["limites"]]
        if limites != [clave[k] for k in ("limite", "limite2") if k in clave]:
            continue
        marcas = sorted(fila["marcas"], key=lambda marca: marca["inicio"])
        if e.tramos_validos(marcas, clave, len(palabras)):
            candidatos.append(marcas)
    if candidatos and all(marcas == candidatos[0] for marcas in candidatos):
        item["tramos"] = candidatos[0]


COLUMNAS = ["total", "listo", "nuevas", "partes extra", "verificado por revisión", "dudoso", "no se pudo convertir", "no pasa la validación del quiz",
            "no se ubicó en el Word", "no coincide con el Word", "problemas de calidad", "repetido", "tema no válido"]


MAX_CAMPOS = 12      # ejercicios.preparar(): campos por ítem
MAX_PALABRAS = 60    # ejercicios.preparar(): palabras de un ítem por palabra (marcar)
FIN_ORACION = re.compile(r"(?<=[.!?…])\s+|\n+")


def _oraciones_de(texto: str) -> list[str]:
    return [o.strip() for o in FIN_ORACION.split(texto) if o.strip()]


def partir(crudo: dict) -> list[dict]:
    """Un ejercicio largo del Word se parte en ítems de una oración cada uno.

    - texto con más de 12 respuestas (accidentes de todos los verbos de un texto): cada respuesta va con
      la oración donde aparece su palabra («Espero · persona» → «Espero»).
    - marcar con más de 60 palabras: oraciones con sus palabras marcadas, renumeradas.
    Si algo no se puede ubicar, se devuelve el ejercicio entero y la validación lo rechaza como antes.
    """
    formato = crudo.get("formato")
    texto = str(crudo.get("texto") or "")
    if formato == "texto" and len(crudo.get("respuestas") or []) > MAX_CAMPOS:
        oraciones = _oraciones_de(texto)
        grupos: dict[int, list[dict]] = defaultdict(list)
        actual = 0
        for respuesta in crudo["respuestas"]:
            palabra = re.sub(r"\s*\([^)]*\)$", "", str(respuesta.get("pregunta") or "").split(" · ")[0]).strip()
            patron = re.compile(rf"(?<!\w){re.escape(palabra)}", re.I)
            lugar = next((i for i in range(actual, len(oraciones)) if palabra and patron.search(oraciones[i])), None)
            if lugar is None:
                return [crudo]
            actual = lugar
            grupos[lugar].append(respuesta)
        piezas = []
        for lugar, respuestas in grupos.items():
            # Si una sola oración tiene más de 12, se reparte por palabra (los 4 accidentes de un verbo juntos).
            tandas, tanda = [], []
            for respuesta in respuestas:
                if len(tanda) >= MAX_CAMPOS:
                    tandas.append(tanda)
                    tanda = []
                tanda.append(respuesta)
            tandas.append(tanda)
            for numero, tanda in enumerate(tandas, 1):
                # Dos tandas de la misma oración tendrían el mismo id: la segunda lleva su número de parte.
                parte = {"parte": numero} if numero > 1 else {}
                piezas.append({**crudo, "texto": oraciones[lugar], "respuestas": tanda, **parte})
        return piezas
    if formato == "marcar" and len(texto.split()) > MAX_PALABRAS:
        tokens = texto.split()
        marcadas = set(crudo.get("marcadas") or [])
        piezas, inicio = [], 0
        for i, token in enumerate(tokens):
            if re.search(r"[.!?…]$", token) or i == len(tokens) - 1:
                trozo = list(range(inicio, i + 1))
                inicio = i + 1
                propias = [j - trozo[0] for j in trozo if j in marcadas]
                if len(trozo) < 2 or len(trozo) > MAX_PALABRAS or not propias:
                    continue
                piezas.append({**crudo, "texto": " ".join(tokens[j] for j in trozo), "marcadas": propias})
        return piezas or [crudo]
    marcado = str(crudo.get("marcado") or "")
    if formato in ("puntuacion", "proposiciones") and len(marcado.split()) > MAX_PALABRAS:
        # Un párrafo marcado se corta en oraciones (sin cortar un paréntesis abierto) y se juntan
        # oraciones seguidas hasta 60 palabras; las que no tienen ninguna marca no se preguntan solas.
        oraciones, actual, abiertos = [], [], 0
        for token in marcado.split():
            actual.append(token)
            abiertos += token.count("(") - token.count(")")
            if abiertos <= 0 and re.search(r"[.!?…][»”)]*$", token):
                oraciones.append(" ".join(actual))
                actual, abiertos = [], 0
        if actual:
            oraciones.append(" ".join(actual))
        marca = re.compile(r"[()\[\]]")
        piezas, grupo = [], []
        for oracion in oraciones:
            if grupo and len(" ".join(grupo + [oracion]).split()) > MAX_PALABRAS:
                piezas.append(" ".join(grupo))
                grupo = []
            grupo.append(oracion)
        if grupo:
            piezas.append(" ".join(grupo))
        piezas = [p for p in piezas if marca.search(p)]
        if len(piezas) > 1:
            return [{**crudo, "marcado": p} for p in piezas]
    return [crudo]


def procesar(crudo: dict, original: dict, tema: str, seccion: "Fuente", fuente: "Fuente",
             documento: "Fuente | None" = None, revision: dict | None = None) -> tuple[str, object]:
    """Convierte, valida y comprueba una pieza. Devuelve ("listo", ítem) o (columna del reporte, motivo)."""
    try:
        convertido, oraciones, respuestas = convertir(crudo)
    except Problema as exc:
        return "no se pudo convertir", f"no se pudo convertir ({exc})"
    convertido = ajustar_consigna(convertido)
    item = e.preparar(convertido, tema)
    if not item:
        motivo = "formato no permitido en el tema" if convertido["formato"] not in e.FORMATOS[tema] else "forma no válida"
        return "no pasa la validación del quiz", f"no pasa la validación del quiz ({motivo})"
    revisada = bool(revision and revision.get("claves"))
    # La clave tal como la escribe el Word («,/;») no entra al ítem, pero se compara con el Word.
    comparado = {**item, "signos_word": convertido["signos_word"]} if "signos_word" in convertido else item
    faltas = fiel(original, comparado, oraciones, respuestas, seccion, fuente, documento, revisada)
    if faltas:
        return "no coincide con el Word", "; ".join(faltas)
    hallazgos = [h for h in auditor.auditar_item(item, tema) if h["severidad"] == "error"]
    if hallazgos:
        return "problemas de calidad", "calidad (" + "; ".join(f"{h['regla']}: {h['detalle']}" for h in hallazgos) + ")"
    # Erratas del Word que corrige la revisión: el texto ya se comparó con el Word; el alumno ve el corregido.
    erratas = [e_ for e_ in (revision or {}).get("erratas") or [] if e_[0] in str(convertido.get("texto") or "")]
    if erratas:
        for mal, bien in erratas:
            convertido["texto"] = convertido["texto"].replace(mal, bien)
        if convertido["formato"] in e.POR_PALABRA and len(convertido["texto"].split()) != len(item["texto"].split()):
            return "no pasa la validación del quiz", "la errata cambia el número de palabras y desplaza la clave"
        item = e.preparar(convertido, tema)
        if not item:
            return "no pasa la validación del quiz", "no pasa la validación después de corregir la errata"
    if revision:
        item["origen"] = "revision"
    return "listo", item


def cargar_revision(entrada: Path) -> dict:
    """Capa de revisión (`_quiz/_revision.json`): claves verificadas y transcripciones corregidas por fuente.

    {"ejercicios": {"4, ejercicio II.1": {"motivo": "…", "claves": true, "quitar_dudoso": true,
                                          "reemplazo": {campos del JSON del solucionario}}}}
    - reemplazo: corrige la transcripción (marcado, respuestas, formato…); el texto que ve el alumno se
      sigue comprobando contra el Word.
    - claves: la clave no está escrita en el Word (la clase la indica el resaltado) y se aceptó en revisión.
    - quitar_dudoso: el extractor lo marcó dudoso y la revisión lo resolvió.
    - erratas: [["texto del Word", "texto corregido"]], se aplica después de comparar con el Word.
    En un reemplazo, «emparejadas» une la alternativa n de cada campo (sea… sea) y «selectores» agrega
    campos con opciones a los ejercicios de conjunciones.
    """
    ruta = entrada / "_revision.json"
    if not ruta.is_file():
        return {}
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    ejercicios = datos.get("ejercicios") if isinstance(datos, dict) else None
    if not isinstance(ejercicios, dict):
        raise SystemExit(f"{ruta}: falta el objeto «ejercicios»")
    for fuente, entrada_rev in ejercicios.items():
        if not isinstance(entrada_rev, dict) or not str(entrada_rev.get("motivo") or "").strip():
            raise SystemExit(f"{ruta}: «{fuente}» necesita un motivo")
        if "reemplazo" in entrada_rev and not isinstance(entrada_rev["reemplazo"], (dict, list)):
            raise SystemExit(f"{ruta}: «{fuente}».reemplazo tiene que ser un objeto o una lista de objetos")
    return ejercicios


def imagen_de_revision(entrada: Path, imagen: dict) -> dict:
    """«imagen»: {"archivo": "_imagenes/16.jpg", "alt": "…"} → data URI. La imagen se extrae del .docx
    (word/media) y se guarda recortada y comprimida junto a los solucionarios, que no se publican."""
    ruta = entrada / str(imagen.get("archivo") or "")
    if not ruta.is_file() or ruta.suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp"):
        raise SystemExit(f"{entrada / '_revision.json'}: no existe la imagen «{imagen.get('archivo')}»")
    tipo = {".jpg": "jpeg", ".jpeg": "jpeg"}.get(ruta.suffix.lower(), ruta.suffix.lower()[1:])
    return {"src": f"data:image/{tipo};base64," + base64.b64encode(ruta.read_bytes()).decode(),
            "alt": str(imagen.get("alt") or "")}


def importar(local: Path, nuevas: bool = True) -> tuple[dict, dict, dict]:
    """Bancos por tema, conteos por tema y problemas por solucionario (lo que va a revisión humana).

    Con `nuevas`, agrega las preguntas propias de `_quiz/_nuevas` (preguntas_nuevas.py)."""
    entrada = local / "_quiz"
    resumen = defaultdict(Counter)
    problemas = defaultdict(list)
    bancos = defaultdict(dict)
    revisiones = cargar_revision(entrada)
    for ruta in sorted(entrada.glob("*.json"), key=lambda r: int(r.stem) if r.stem.isdigit() else 999):
        if not ruta.stem.isdigit():
            continue
        textos = list((local / "_texto").glob(f"{ruta.stem}.*.txt"))
        documento = textos[0].read_text(encoding="utf-8") if textos else None
        tramos = tramos_del_solucionario(local / "_siglas", ruta.stem)
        completo = Fuente(documento) if documento else None
        for crudo in json.loads(ruta.read_text(encoding="utf-8")):
            original = crudo
            tema = crudo.get("tema")
            lugar = f"{crudo.get('fuente') or ruta.stem}"
            cuenta = resumen[tema]
            cuenta["total"] += 1
            revision = revisiones.get(lugar)
            if revision:
                cuenta["verificado por revisión"] += 1
                reemplazo = revision.get("reemplazo")
                if isinstance(reemplazo, dict):
                    crudo = {**crudo, **reemplazo}
                if revision.get("quitar_dudoso"):
                    crudo = {k: v for k, v in crudo.items() if k not in ("dudoso", "nota")}
                if revision.get("imagen"):
                    crudo = {**crudo, "imagen": imagen_de_revision(entrada, revision["imagen"])}
            if tema not in e.TEMAS:
                cuenta["tema no válido"] += 1
                problemas[ruta.stem].append(f"{lugar}: tema no válido «{tema}»")
                continue
            # Cada ejercicio se compara solo con su tramo del Word, no con todo el documento.
            ubicado = tramo(documento, str(crudo.get("fuente") or "")) if documento else None
            if not ubicado:
                cuenta["no se ubicó en el Word"] += 1
                motivo = "no hay texto del Word" if not documento else "la sección que indica «fuente» no está en el Word"
                problemas[ruta.stem].append(f"{lugar}: {motivo}")
                continue
            seccion, fuente = Fuente(ubicado[0]), Fuente(ubicado[1])
            # Un reemplazo de la revisión ya viene en su forma final: no se vuelve a adaptar.
            adaptado = None if (revision or {}).get("reemplazo") else adaptar(crudo, fuente)
            if adaptado:
                crudo = {**adaptado, "tema": tema, "fuente": crudo.get("fuente")}
            if crudo.get("dudoso"):
                cuenta["dudoso"] += 1
                problemas[ruta.stem].append(f"{lugar}: dudoso. {str(crudo.get('nota') or '')[:200]}")
                continue
            # Un reemplazo en lista convierte un ejercicio del Word en varios ítems ya preparados por revisión.
            reemplazo = (revision or {}).get("reemplazo")
            piezas = [{**crudo, **r} for r in reemplazo] if isinstance(reemplazo, list) else partir(crudo)
            cuenta["partes extra"] += len(piezas) - 1
            for pieza in piezas:
                estado, detalle = procesar(pieza, original, tema, seccion, fuente, completo, revision)
                if estado != "listo":
                    cuenta[estado] += 1
                    if detalle:
                        problemas[ruta.stem].append(f"{lugar}: {detalle}")
                    continue
                item = detalle
                if item["id"] in bancos[tema]:
                    cuenta["repetido"] += 1
                    continue
                item["fuente"] = lugar
                agregar_tramos(item, tramos)
                bancos[tema][item["id"]] = item
                cuenta["listo"] += 1
    if nuevas and (entrada / "_nuevas").is_dir():
        import preguntas_nuevas
        textos = [i["texto"] for items in bancos.values() for i in items.values()]
        propias, faltas = preguntas_nuevas.cargar(entrada / "_nuevas", textos)
        if faltas:
            raise SystemExit("preguntas nuevas con problemas (python preguntas_nuevas.py):\n" + "\n".join(faltas[:20]))
        for tema, items in propias.items():
            for item in items:
                if item["id"] not in bancos[tema]:
                    bancos[tema][item["id"]] = item
                    resumen[tema]["nuevas"] += 1
    salida = {tema: {"estado": "aprobado", "tema": tema, "origen": "solucionarios del curso",
                     "ejercicios": list(items.values())}
              for tema, items in bancos.items() if items}
    return salida, resumen, problemas


def reporte(resumen: dict, problemas: dict, comparar: list[str], caidas: list[str], anterior: str) -> list[str]:
    lineas = ["# Importación de solucionarios al quiz", "", "| Tema | " + " | ".join(COLUMNAS) + " |",
              "|---|" + "---|" * len(COLUMNAS)]
    total = Counter()
    for tema in e.TEMAS:
        if tema in resumen:
            total.update(resumen[tema])
            lineas.append(f"| {tema} | " + " | ".join(str(resumen[tema][c]) for c in COLUMNAS) + " |")
    lineas.append("| **total** | " + " | ".join(f"**{total[c]}**" for c in COLUMNAS) + " |")
    lineas += ["", f"## Cobertura respecto a la edición anterior ({anterior})", ""]
    lineas += comparar or ["Sin edición anterior para comparar."]
    if caidas:
        lineas += ["", "**Caída de cobertura** (revisar antes de publicar):", ""] + [f"- {c}" for c in caidas]
    lineas += ["", "## Revisión humana: problemas por solucionario", ""]
    for numero in sorted(problemas, key=int):
        lineas.append(f"### {numero}")
        lineas += [f"- {p}" for p in problemas[numero]]
        lineas.append("")
    return lineas


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--local", type=Path, default=e.ROOT.parents[2] / "Solucionarios")
    parser.add_argument("--ediciones", type=Path, default=None,
                        help="carpeta donde se crea la edición nueva (por defecto <local>/_quiz/_ediciones)")
    parser.add_argument("--anterior", type=Path, default=None,
                        help="edición con la que comparar la cobertura (por defecto la última de --ediciones; "
                             "si no hay, la carpeta antigua <local>/_quiz/_banco)")
    args = parser.parse_args()
    ediciones = args.ediciones or args.local / "_quiz" / "_ediciones"

    bancos, resumen, problemas = importar(args.local)
    anterior = args.anterior or ed.ultima_edicion(ediciones)
    if anterior is None and (args.local / "_quiz" / "_banco").is_dir():
        anterior = args.local / "_quiz" / "_banco"
    nueva = {tema: len(b["ejercicios"]) for tema, b in bancos.items()}
    previa = ed.conteos(anterior) if anterior else {}
    caidas = ed.caidas(previa, nueva)
    carpeta = ed.nueva_carpeta(ediciones)
    revision = sum(len(p) for p in problemas.values())
    ed.escribir_edicion(carpeta, bancos, {"origen": "solucionarios del curso", "revision_humana": revision,
                                          "anterior": str(anterior.name) if anterior else None})
    lineas = reporte(resumen, problemas, ed.comparacion(previa, nueva) if anterior else [], caidas,
                     str(anterior) if anterior else "ninguna")
    (carpeta / "_reporte.md").write_text("\n".join(lineas) + "\n", encoding="utf-8")
    print("\n".join(lineas[:len(e.TEMAS) + 5]))
    print(f"\nedición {carpeta} · {sum(nueva.values())} ejercicios en {len(nueva)} temas · "
          f"{revision} a revisión humana (ver _reporte.md)")
    if caidas:
        print("caída de cobertura respecto a la edición anterior:\n  " + "\n  ".join(caidas))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

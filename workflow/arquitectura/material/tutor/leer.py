"""Leer un texto con el manual delante: una lectura con razonamiento alto propone errores (PLAN, tarea 08).

Va aparte de revisar.py para que ningún archivo pase de 300 líneas; usa su `oraciones`.

La lectura recibe siempre las mismas instrucciones (prompts/revisar.txt) y, en este orden, el MANUAL (las páginas de
teoría de lo que se puede corregir ese día) y el TEXTO numerado por oraciones y marcado con saneo: lo que cambia con el
texto va al final, para aprovechar la caché. El esquema solo admite los temas enviados. No se le dice cuántos errores
buscar. Lo propuesto no es seguro todavía: lo comprueba la tarea 09.

Solo entra lo ya visto, como lo define `calendario_curso.corregibles`. De un tema visto a medias entran las páginas que
no enseñan un subtema aún no visto. «letras» no se revisa aquí porque no tiene páginas de teoría que citar.

Un error sin una página del MANUAL enviado, o con una cita que no está en esa página, no se acepta: cuenta como dudoso,
para que nunca se diga «bien escrito» sin estar seguro. La etiqueta de tema que pone la lectura no decide: el tema del
error es el de la página que cita (medición del 29/12: la concordancia venía etiquetada «sujeto» con su regla en «voz
pasiva» y se perdía).
"""
from __future__ import annotations

import re
import unicodedata
from datetime import date
from pathlib import Path

import calendario_curso
import citas
import saneo
import temas_manual
from tutor import manual, modelo
from tutor.revisar import oraciones

INSTRUCCIONES = (Path(__file__).resolve().parent / "prompts" / "revisar.txt").read_text(encoding="utf-8")
TIPOS = ["tilde", "signo", "concordancia", "otro"]
CAMPOS = ["oracion", "fragmento", "correccion", "tipo", "tema", "pagina", "cita", "por_que"]
PLAZO_S = 25.0       # 29/12: con el MANUAL completo (~20.000 tokens) una lectura de una oración pasó de 15 s; cortarla perdía el error
PLAZO_MAX = 32.0     # un párrafo largo tarda más (29/12: P09 de 400 letras pasó de 15 s); el turno es de 45 s
LETRAS_POR_SEGUNDO = 25


def plazo_para(texto: str) -> float:
    """El plazo de una lectura crece con el largo del texto: 25 s para una oración, hasta 32 s para un párrafo."""
    return min(PLAZO_MAX, max(PLAZO_S, PLAZO_S + (len(texto) - 200) / LETRAS_POR_SEGUNDO))
ESTRUCTURA = "estructura"   # temas_manual.SIN_FRAGMENTO: la regla del punto y seguido
MAX_SALIDA = 16000   # el razonamiento cuenta dentro de la salida
FALLOS = (modelo.SinTiempo, modelo.Limite, modelo.Caida, manual.IndiceCaido, manual.TemaDesconocido)
# Secciones de temas_manual.secciones() que enseña cada subtema del calendario, en los temas que el calendario parte en
# varios. Una sección cubre desde su página hasta la página en que empieza la siguiente (la compartida, incluida). Si
# un subtema no visto no está aquí, o una de sus secciones ya no existe, su tema entra solo cuando se vio entero.
SECCIONES_DEL_SUBTEMA = {
    ("acentuacion", "reglas generales, diptongos, hiatos y triptongos"): (
        "acentuacion:reglas-generales-de-acentuacion", "acentuacion:diptongos-hiatos-y-triptongos"),
    ("acentuacion", "tilde diacrítica y palabras compuestas"): (
        "acentuacion:palabras-compuestas", "acentuacion:tilde-diacritica"),
    ("adjetivo", "clases"): ("adjetivo:clases",),
    ("adjetivo", "grados"): ("adjetivo:grados",),
    ("nexos", "conjunciones"): ("nexos:conjunciones", "nexos:normativa-de-conjunciones"),
    ("nexos", "preposiciones"): ("nexos:preposiciones", "nexos:queismo-y-dequeismo"),
    ("predicativos", "predicativo subjetivo"): ("predicativos:predicativo-subjetivo",),
    ("predicativos", "predicativo objetivo"): ("predicativos:predicativo-objetivo",),
}


# --- Qué se envía del manual ---

def _temas(fecha: date) -> list[str]:
    """Los temas de un fragmento con algo corregible ese día, en el orden del manual."""
    vistos = {tema for tema, _ in calendario_curso.corregibles(fecha)}
    return [t for t in temas_manual.temas_detectables() if t in vistos]


def _no_vistas(tema: str, paginas: list[int], fecha: date) -> set[int] | None:
    """Páginas del tema que enseñan un subtema aún no visto, o None si no se sabe cuáles son."""
    corregibles = calendario_curso.corregibles(fecha)
    faltan = [(c["tema"], c["subtema"]) for c in calendario_curso.CALENDARIO["contenidos"]
              if c["tema"] == tema and (c["tema"], c["subtema"]) not in corregibles]
    secciones = temas_manual.secciones()
    inicios = sorted({s["pagina"] for s in secciones.values() if s["tema"] == tema})
    bloqueadas: set[int] = set()
    for par in faltan:
        ids = SECCIONES_DEL_SUBTEMA.get(par)
        if not ids or any(i not in secciones for i in ids):
            return None
        for i in ids:
            desde = secciones[i]["pagina"]
            hasta = next((p for p in inicios if p > desde), max(paginas, default=desde))
            bloqueadas |= set(range(desde, hasta + 1))
    return bloqueadas


def _manual(fecha: date) -> tuple[dict[int, dict], str]:
    """({página: {tema, texto}} enviadas, MANUAL). Un tema sin páginas que enviar no se envía."""
    enviadas, partes = {}, []
    for tema in _temas(fecha):
        paginas = manual.teoria_de([tema])
        fuera = _no_vistas(tema, [p["pagina"] for p in paginas], fecha)
        paginas = [p for p in paginas if fuera is not None and p["pagina"] not in fuera]
        if not paginas:
            continue
        partes.append(f"## Tema: {tema}")
        for p in paginas:
            enviadas[p["pagina"]] = {"tema": tema, "texto": p["texto"]}
            partes.append(f'<pagina numero="{p["pagina"]}" titulo="{p["titulo"]}">\n{p["texto"]}\n</pagina>')
    if any(v["tema"] == "coma" for v in enviadas.values()):
        partes += _punto_y_seguido(enviadas)
    return enviadas, "MANUAL\n\n" + "\n\n".join(partes)


def _punto_y_seguido(enviadas: dict[int, dict]) -> list[str]:
    """Quien revisa la puntuación también necesita la regla del punto y seguido, que vive en «estructura» (un tema sin
    errores de fragmento, que no se detecta solo). Sin ella, unas oraciones pegadas con comas salían «bien escritas»
    (29/12). Solo las páginas de ese tema que la enseñan."""
    salida = []
    for p in manual.teoria_de([ESTRUCTURA]):
        if "punto y seguido" in p["texto"].lower() and p["pagina"] not in enviadas:
            enviadas[p["pagina"]] = {"tema": ESTRUCTURA, "texto": p["texto"]}
            salida.append(f'<pagina numero="{p["pagina"]}" titulo="{p["titulo"]}">\n{p["texto"]}\n</pagina>')
    return [f"## Tema: {ESTRUCTURA}", *salida] if salida else []


def paginas(fecha: date) -> dict[int, dict]:
    """Las páginas que la lectura envía ese día, {página: {tema, texto}}: con ellas se comprueban las citas (09)."""
    return _manual(fecha)[0] if _temas(fecha) else {}


def _esquema(temas: list[str]) -> dict:
    texto = {"type": "string"}
    error = {"type": "object", "additionalProperties": False, "required": list(CAMPOS), "properties": {
        "oracion": {"type": "integer"}, "fragmento": texto, "correccion": texto,
        "tipo": {"type": "string", "enum": list(TIPOS)}, "tema": {"type": "string", "enum": list(temas)},
        "pagina": {"type": ["integer", "null"]}, "cita": texto, "por_que": texto}}
    return {"type": "object", "additionalProperties": False, "required": ["errores"],
            "properties": {"errores": {"type": "array", "items": error}}}


# --- El texto como lo ve la IA, con el lugar de cada letra en el original ---

def _visible(trozo: str) -> str:
    """Lo que saneo hace letra a letra (NFKC, sin invisibles), y sin «<» ni «>» para no abrir ni cerrar etiquetas."""
    limpio = saneo._INVISIBLES.sub("", unicodedata.normalize("NFKC", trozo))
    return limpio.replace("<", "‹").replace(">", "›")


def _como_lo_ve(texto: str) -> tuple[str, list[tuple[int, int]]]:
    """(texto visible, para cada una de sus letras el tramo del original de donde sale). Cada letra va con sus marcas
    combinadas, para que «a» + tilde suelta sea «á» como en NFKC."""
    visto, lugares, i = [], [], 0
    while i < len(texto):
        j = i + 1
        while j < len(texto) and unicodedata.combining(texto[j]):
            j += 1
        for letra in _visible(texto[i:j]):
            visto.append(letra)
            lugares.append((i, j))
        i = j
    return "".join(visto), lugares


def _texto(partes: list[dict]) -> str:
    return "TEXTO\n\n" + saneo.marcar("\n".join(f"[{o['n']}] {_como_lo_ve(o['texto'])[0]}" for o in partes))


def _lugar(fragmento: str, oracion: dict | None) -> tuple[int | None, int | None, int]:
    """(inicio, fin) en el texto del alumno de la primera aparición tal cual en su oración, y cuántas veces está.

    Se busca en la oración como la vio la IA. Solo cede en los espacios y nunca corta una palabra."""
    piezas = _visible(fragmento).split()
    if oracion is None or not piezas:
        return None, None, 0
    visto, lugares = _como_lo_ve(oracion["texto"])
    patron = (r"(?<!\w)" if re.match(r"\w", piezas[0]) else "") + r"\s+".join(map(re.escape, piezas))
    patron += r"(?!\w)" if re.search(r"\w$", piezas[-1]) else ""
    halladas = list(re.finditer(patron, visto))
    if not halladas:
        return None, None, 0
    primera = halladas[0]
    base = oracion["inicio"]
    return base + lugares[primera.start()][0], base + lugares[primera.end() - 1][1], len(halladas)


# --- La lectura ---

def _pagina_de_la_cita(error: dict, enviadas: dict[int, dict]) -> int | None:
    """La página enviada donde está la cita: la que dio la lectura o, si no está ahí, una página enviada vecina (±1)
    que la contenga (29/12: la lectura citaba bien la regla con la página de al lado y el error se perdía como
    dudoso). Nunca otra página lejana: un error de coma no puede «citar» la regla de las tildes."""
    cita = citas.plano(error["cita"])
    if not cita or type(error["pagina"]) is not int:
        return None
    dada = error["pagina"]
    for numero in (dada, dada - 1, dada + 1):
        if numero not in enviadas:
            continue
        if f" {cita} " in f" {citas.plano(enviadas[numero]['texto'])} ":
            return numero
    return None


def _aceptable(error, enviadas: dict[int, dict]) -> bool:
    """Cumple el esquema y su regla está en una página enviada, con la cita dentro de esa página. La etiqueta de tema
    de la lectura no decide (no es confiable): el tema del error pasa a ser el de su página."""
    if not isinstance(error, dict) or any(c not in error for c in CAMPOS):
        return False
    if not all(isinstance(error[c], str) for c in ("fragmento", "correccion", "cita", "por_que")):
        return False
    if not isinstance(error["oracion"], int) or error["tipo"] not in TIPOS:
        return False
    return _pagina_de_la_cita(error, enviadas) is not None


def leer(texto: str, fecha: date) -> dict:
    """Errores propuestos, aún sin comprobar.

    {"errores": [{oracion, fragmento, correccion, tipo, tema, pagina, cita, por_que, inicio, fin, veces}],
    "dudosos": int, "temas": [enviados]}; {"sin_temas_vistos": True} si ese día no hay nada que corregir (no se llama
    a la IA); {"no_se_pudo": True, "motivo": str, "por_tiempo": bool} si la IA o el manual fallan (`por_tiempo`: se
    cortó por el plazo; la tarea 21 la relee una vez si queda tiempo). `inicio` y `fin` son posiciones en
    `texto`, o None si el fragmento no está tal cual en su oración; `veces` dice cuántas veces está en ella.
    """
    if not _temas(fecha):
        return {"sin_temas_vistos": True}
    partes = oraciones(texto)
    try:
        enviadas, de_manual = _manual(fecha)
        temas = list(dict.fromkeys(p["tema"] for p in enviadas.values()))
        if not temas:
            return {"sin_temas_vistos": True}
        respuesta = modelo.objeto(INSTRUCCIONES, [modelo.usuario(de_manual), modelo.usuario(_texto(partes))],
                                  "errores", _esquema(temas), uso="revisar", plazo=plazo_para(texto), max_salida=MAX_SALIDA)
    except FALLOS as exc:
        return {"no_se_pudo": True, "motivo": f"{type(exc).__name__}: {exc}"[:300],
                "por_tiempo": isinstance(exc, modelo.SinTiempo)}
    propuestos = respuesta.get("errores") if isinstance(respuesta, dict) else None
    if not isinstance(propuestos, list):
        return {"no_se_pudo": True, "motivo": "la respuesta no trae la lista de errores"}
    por_numero = {o["n"]: o for o in partes}
    errores, dudosos = [], 0
    for error in propuestos:
        if not _aceptable(error, enviadas):
            dudosos += 1
            continue
        inicio, fin, veces = _lugar(error["fragmento"], por_numero.get(error["oracion"]))
        pagina = _pagina_de_la_cita(error, enviadas)
        errores.append({**{c: error[c] for c in CAMPOS}, "pagina": pagina, "tema": enviadas[pagina]["tema"],
                        "inicio": inicio, "fin": fin, "veces": veces})
    return {"errores": errores, "dudosos": dudosos, "temas": temas}

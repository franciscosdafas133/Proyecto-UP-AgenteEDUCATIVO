"""Flujo nuevo del tutor (documentacion/arquitectura-nueva/arquitectura.md).

  1. Entender (llamada 1, entender.py)   → ficha: qué quiere, tema, consultas.
  2. Atajos sin llamada 2                → volcado (rechazo), nada del manual se parece (frase fija).
                                           Saludo y aclarar van a PLUMA sin buscar, como en main.
  3. Buscar ancho (embeddings, sin LLM)  → K pasajes, hasta 2 consultas, más los del tema abierto.
  4. Insumos                             → RAE (API), si la ficha lo pide. La revisión (texto o tildes de una
                                           respuesta corta) corre en todos los turnos, como en main.
  5. PLUMA (llamada 2, streaming)        → lee los K pasajes, usa y marca los que responden;
                                           si ninguno responde, [SIN_SOPORTE] → frase fija.
  6. Cierre                              → el de siempre (responder_pluma.responder_turno).

Sin listas de palabras para decidir. La memoria de la sesión va en prueba["flujo"] y no guarda texto
del alumno: intención por huella, nombre del tema y páginas usadas.
"""
from __future__ import annotations

import json
import re
import sys
import time
import unicodedata
from difflib import SequenceMatcher
from itertools import zip_longest
from pathlib import Path

import acentuacion
import calendario_curso
import comprension
import config
import entender
import filtro_salida
import juez
import pedagogia
import quiz
import responder_pluma as RP
import revision
import revision_manual
import saneo
import temas_manual

ROOT = Path(__file__).resolve().parent

# Ficha → política de PLUMA (los nombres que ya usan el prompt y el cierre).
# «solucion» va a pista hasta el 2.º intento, como en main (decidir). «quiz» (un reto, ejercicios para practicar)
# va a pista, como en main: PLUMA plantea el reto con el ejemplo del banco.
POLITICA = {
    "explicar": "explicar", "ejercicio": "pista", "pista": "pista", "solucion": "pista", "intento": "pista",
    "revisar": "pista", "objeta": "revisar_material", "rae": "citar_rae", "quiz": "pista",
    "social": "social", "aclarar": "pedir_precision", "volcado": "rechazar", "otro": "explicar", None: "explicar",
}
# T50: pedir la solución («explícame la solución», «ya van dos») no la abre antes de tiempo. REQ-12: la solución
# sale después de 2 intentos contados aquí, no por lo que diga el alumno.
# Ficha nueva → intención de la ficha de main (comprension.py). La leen revision.py y pedagogia.py para saber si
# hay un texto que revisar, un pedido de ayuda o un saludo; sin ella vuelven a listas de palabras y, por ejemplo,
# no reconocen «Corrígeme» con tilde.
A_MAIN = {
    "explicar": "concepto", "ejercicio": "ejercicio", "pista": "ayuda", "solucion": "ayuda", "intento": "intento",
    "revisar": "revision", "objeta": "concepto", "rae": "rae", "quiz": "ejercicio", "social": "social",
    "aclarar": "concepto", "volcado": "otro", "otro": "otro",
}
MAX_PREVIOS = 4
AVISO_PASAJES = (
    "Los pasajes [P#] son candidatos del manual ordenados por parecido; no todos sirven. "
    "Cada uno dice si es teoría o ejercicio del manual: explica con la teoría; el ejercicio sirve para ubicar "
    "la oración o el caso del estudiante. "
    "Usa solo los que respondan lo que pide el estudiante y márcalos con [P#]. "
    "Si ninguno lo responde, empieza tu respuesta con [SIN_SOPORTE]. "
    "Lo que atribuyas al manual tiene que estar en uno de estos pasajes y llevar su [P#]; si no está, no lo digas."
)
# E11 del 23/12: con el alumno respondiendo un ejercicio, «¿qué pasaje responde lo que pide?» no tiene respuesta y PLUMA
# decía [SIN_SOPORTE] («ese tema no está en el material») en medio del ejercicio. En un ejercicio abierto va esta otra.
AVISO_PASAJES_TAREA = (
    "Los pasajes [P#] son candidatos del manual ordenados por parecido; no todos sirven. "
    "Cada uno dice si es teoría o ejercicio del manual: explica con la teoría. "
    "El estudiante está resolviendo un ejercicio que ya se trabajó con estas páginas: guíalo con ellas y márcalas "
    "con [P#]. No uses [SIN_SOPORTE]. "
    "Lo que atribuyas al manual tiene que estar en uno de estos pasajes y llevar su [P#]; si no está, no lo digas."
)
# En una pista el alumno tiene que llegar solo a la corrección (antes, en main, solo si una lista de palabras lo detectaba).
AVISO_PISTA_SIN_CITA = (
    "Es una pista: no escribas la palabra ni la oración ya corregida, ni pongas las tildes o las comas que faltan, "
    "ni des la respuesta del ejercicio. "
    # T80 (decisión 23/12): la regla aplicada a su caso ya es la solución.
    "Tampoco digas la regla que lo corrige (qué palabra o signo va, qué se usa en lugar de qué, qué separa qué), ni "
    "la metas dentro de la pregunta. Nombra el fondo del problema: qué tipo de error hay o en qué parte está. "
    "Tampoco des el dato que decide la respuesta (qué valor o función tiene la palabra en su oración). "
    "Guía con una sola pregunta sobre lo que está escrito, por ejemplo «¿Te parece correcto escribirlo así?»: si "
    "citas su oración o su fragmento, cítalo tal cual, con el error. Nunca escribas una versión corregida de su caso, "
    "ni dentro de una pregunta ni como opción."
)
AVISO_PISTA = AVISO_PISTA_SIN_CITA + " Cita con su [P#] la página en que te basas, como siempre."


# ---------- Sesión ----------

def _sesion(data: dict) -> dict:
    prueba = data.get("prueba") if isinstance(data.get("prueba"), dict) else {}
    guardada = prueba.get("flujo") if isinstance(prueba.get("flujo"), dict) else {}
    return {
        "intenciones": dict(guardada.get("intenciones") or {}),
        "tema": guardada.get("tema"),
        "pasajes": list(guardada.get("pasajes") or []),
        # Huellas de los mensajes que abrieron una tarea ya resuelta: no se vuelven a ofrecer como tarea abierta.
        "cerradas": [str(h) for h in guardada.get("cerradas") or []][-MAX_CERRADAS:],
        "fichas": {},
        # T89: el reto del banco abierto (tema, id y huella del pedido) y los ya mostrados. Sin texto del alumno.
        "reto": guardada.get("reto") if isinstance(guardada.get("reto"), dict) else None,
        "retos_vistos": [str(i) for i in guardada.get("retos_vistos") or []][-MAX_VISTOS:],
    }


def _para_guardar(sesion: dict, ficha: dict, mensaje: str, usados: list[dict], logro: bool = False,
                 explico: bool = False, avance: bool = False) -> dict:
    intenciones = dict(sesion["intenciones"])
    if not ficha.get("minima"):
        # logro: este mensaje resolvió la tarea o corrigió un error del texto. Corta el conteo de intentos (T59).
        # explico: EDÜKA le explicó la solución y le pidió explicarla con sus palabras (el método del chat).
        # avance (T82): resolvió una parte nueva del ejercicio; el conteo del error siguiente empieza aquí.
        intenciones[entender.huella(mensaje)] = {"quiere": ficha["quiere"], "sigue_tema": ficha["sigue_tema"],
                                                 "logro": bool(logro), **({"explico": True} if explico else {}),
                                                 **({"avance": True} if avance else {})}
    while len(intenciones) > 40:
        intenciones.pop(next(iter(intenciones)))
    tema = ficha.get("tema") or (sesion.get("tema") if ficha.get("sigue_tema") else None)
    pasajes = [{"id": p["passage_id"], "score": round(float(p.get("score") or 0), 4)} for p in usados][:config.K_PASAJES]
    if not pasajes and ficha.get("sigue_tema"):
        pasajes = sesion.get("pasajes") or []
    return {"flujo": {"intenciones": intenciones, "tema": tema, "pasajes": pasajes,
                      "cerradas": list(sesion.get("cerradas") or [])[-MAX_CERRADAS:],
                      **({"reto": sesion["reto"]} if sesion.get("reto") else {}),
                      "retos_vistos": list(sesion.get("retos_vistos") or [])[-MAX_VISTOS:]}}


# ---------- Tarea abierta (T59) ----------
# Lo que se está trabajando, para que ENTENDER juzgue el intento sobre algo concreto. Se arma con lo que ya
# guarda la sesión (la revisión y las intenciones por huella) y con el historial: no se copia texto del alumno
# a la memoria.

TAREA_ABRE = ("ejercicio", "revisar", "quiz")
MAX_VISTOS = 20  # T89: retos del banco ya mostrados en la sesión (no se repiten)
MAX_TROZO = 2000  # un párrafo largo entra entero
MAX_CERRADAS = 10


def errores_del_texto(previo) -> list[dict]:
    """Los errores verificados del texto en revisión, en el orden en que se numeran para ENTENDER.

    En la revisión por tema (TASK-64), solo los de los temas que eligió el alumno.
    """
    if not isinstance(previo, dict):
        return []
    return revision.visibles(previo)


def tarea_abierta(messages: list[dict], sesion: dict, previo) -> tuple[str, str | None, str | None]:
    """(texto para ENTENDER, tipo «texto» | «ejercicio» | None, huella del mensaje que abrió el ejercicio)."""
    errores = errores_del_texto(previo)
    usuarios = RP.mensajes_usuario(messages)
    if errores:
        actual = revision.error_actual(previo, usuarios)
        lineas = ["Revisión de un texto del estudiante. Errores verificados por el sistema "
                  "(número. tipo: fragmento → corrección [estado]):"]
        for n, e in enumerate(errores, start=1):
            lineas.append(f"{n}. {revision.nombre_error(e)}: {saneo.citar(e['fragmento'], 160)} → "
                          f"{saneo.citar(e['correccion'], 160)} [{e.get('estado', 'pendiente')}]")
        if actual is not None:
            lineas.append(f"EDÜKA está trabajando el error {errores.index(actual) + 1}.")
        return "\n".join(lineas), "texto", None
    # Ejercicio: el último mensaje del alumno que abrió uno y no quedó resuelto, aunque haya preguntas en medio.
    posiciones = [i for i, m in enumerate(messages[:-1]) if m.get("role") == "user"]
    for i in reversed(posiciones):
        texto = str(messages[i].get("content") or "").strip()
        clave = entender.huella(texto)
        previa = sesion["intenciones"].get(clave) or {}
        if previa.get("quiere") not in TAREA_ABRE:
            continue
        if clave in sesion.get("cerradas", []):
            break
        lineas = [f"Ejercicio o pedido del estudiante: {saneo.citar(texto, MAX_TROZO)}"]
        respuestas = [str(m.get("content") or "").strip() for m in messages[i + 1:-1] if m.get("role") == "assistant"]
        if respuestas:
            lineas.append(f"EDÜKA respondió: {respuestas[0][:MAX_TROZO]}")
        if len(respuestas) > 1:
            lineas.append(f"Lo último que preguntó EDÜKA: {respuestas[-1][:MAX_TROZO]}")
        return "\n".join(lineas), "ejercicio", clave
    return "", None, None


def respuestas_en_tarea(messages: list[dict], abre: str | None) -> list[str]:
    """T88: lo que el alumno escribió desde el mensaje que abrió el ejercicio (el último es la respuesta a juzgar)."""
    usuarios = RP.mensajes_usuario(messages)
    desde = next((i for i in range(len(usuarios) - 2, -1, -1) if entender.huella(usuarios[i]) == abre), None)
    return usuarios[desde + 1:] if desde is not None else usuarios[-1:]


def _nfc(texto: str) -> str:
    return unicodedata.normalize("NFC", str(texto or ""))


def _palabras(texto: str) -> list[str]:
    return re.findall(r"\w+", _nfc(texto).casefold())


# Lo que acompaña a una respuesta sin cambiarla («creo que es…», «ah, …», «…, con tilde»), sin tildes.
_RELLENO = frozenset("ah ok oye no si ya el la lo palabra pues bueno entonces profe profesora creo que es seria ser debe "
                     "deberia decir dice va lleva tiene falta con tilde se escribe en por respuesta "
                     "correcta correcto solo sino a le".split())
# En la misma frase que la corrección, la niegan o la dejan en duda.
_NIEGA = ("no", "mal", "o", "ni", "nunca", "jamas", "tampoco", "dudo", "incorrecto", "incorrecta", "falso")
_CONVERSACION = ("sí", "sé", "qué", "cómo")   # solas son conversación, no una respuesta
_NO_SE = re.compile(r"\W*(?:ya |yo )?no sé(?: (?:por )?qué)?\W*")
_QUITA = re.compile(r"\b(?:no(?!\s*[,.;:])|nunca|jamás|tampoco|sin|mal|incorrect[oa]|sobra(?:ba)?|quit\w+|borr\w+|pierd\w+)\b")
_TILDE = re.compile(r"\b(?:tild\w+|acent\w+)\b(?:\s+(?:va\s+)?(?:en|sobre)\s+(?:la|el)\s+(?:letra\s+|vocal\s+)?(\w)\b)?")
_ARTICULOS = ("el", "la", "los", "las", "un", "una", "unos", "unas")


def _patron(frase: str) -> str:
    return r"(?<!\w)" + r"\s*".join(map(re.escape, re.findall(r"\w+|[^\w\s]", frase))) + r"(?!\w)"


def _oracion_corregida(error: dict, otros: list[dict], texto: str, forma) -> str:
    """La oración del alumno con todos sus errores corregidos, también los ya resueltos; sin texto, la corrección sola."""
    texto, frag = forma(texto), forma(error["fragmento"])
    base = " ".join(o for t in re.split(r":\s+", texto) for o in revision.cortar(t) if re.search(_patron(frag), o))
    for e in [error, *otros]:
        base = re.sub(_patron(forma(e["fragmento"])), lambda _: forma(e["correccion"]), base)
    return base or forma(error["correccion"])


def _arrastra(vieja: str, nueva: str) -> bool:
    """El cambio solo sigue al de la primera palabra («grande/grandes», «la/las»); otro verbo («es/son», «están/está») no."""
    if vieja in _ARTICULOS and nueva in _ARTICULOS:
        return True
    corta, larga = sorted((vieja, nueva), key=len)
    return larga != corta + "n" and len(corta) > 1 and larga.startswith(corta[:-1])


def _en_orden(palabras: list[str], oracion: list[str]) -> bool:
    resto = iter(oracion)
    return all(p in resto for p in palabras)


def _leer_tildes(dicho: str, error: dict, de_tilde: bool, ajenas: set[str]) -> str | None:
    """Resuelve lo que dice de la tilde: «fue no lleva tilde» elige «fue»; «fue lleva tilde» elige «fué».

    Si coincide con la corrección, su «no» o su «sin» ya no niegan nada. Si la contradice, queda la forma vieja, o None
    si la tilde no es lo que se corrige. Lo que dice de la corrección de otro error («ajenas») no cuenta.
    """
    buenas = {acentuacion.sin_tildes(b): b for b in _palabras(error["correccion"])}
    viejas = {acentuacion.sin_tildes(v): v for v in _palabras(error["fragmento"])} if de_tilde else {}
    leido, resto = "", dicho
    while m := _TILDE.search(resto):
        antes, resto = re.sub(r"\bse (?=escrib|pon)|\b(?:la|el|una|un)\s+$", "", resto[:m.start()]), resto[m.end():]
        previas = [p for p in re.finditer(r"\w+", antes) if acentuacion.sin_tildes(p[0]) in buenas]
        siguiente = _TILDE.search(resto)
        luego = next((p for p in re.finditer(r"\w+", resto[:siguiente.start() if siguiente else None])
                      if acentuacion.sin_tildes(p[0]) in buenas), None)
        palabra = next((p for p in reversed(previas) if p[0] in buenas.values()), previas[-1] if previas else luego)
        tramo = antes[palabra.end():] if previas else antes
        if palabra is None:
            leido += antes + m[0]
            continue
        plana = acentuacion.sin_tildes(palabra[0])
        buena = buenas[plana]
        con_tilde = [plana[i] for i, c in enumerate(buena) if c != plana[i]]
        if previas and re.search(r"\w[ae]n\b", tramo):   # «fue y tecnología llevan tilde» habla de las dos
            tramo = re.sub(r"\w+", lambda p: " " if acentuacion.sin_tildes(p[0]) in ajenas else p[0], tramo)
        if ajenas & set(_palabras(acentuacion.sin_tildes(tramo))):
            # «tecnología lleva tilde y fue no»: de esta solo dice el «no».
            if not previas and (eco := re.match(r"\W+(?:(no|tampoco)|sí|si|también)\b", resto[palabra.end():])):
                if bool(eco[1]) == bool(con_tilde):
                    return None
                resto = resto[:palabra.end()] + resto[palabra.end() + eco.end():]
            leido += antes + m[0]
            continue
        quita = len(_QUITA.findall(tramo)) % 2 == 1
        letra = m[1] and acentuacion.sin_tildes(m[1])
        coincide = quita != bool(con_tilde) and (quita or not letra or letra in con_tilde) and not re.search(r"\bno\b.*\bsi\b", tramo)
        # Quitar la tilde, o decir en qué letra va, ya dice cómo queda la palabra.
        if not coincide and not de_tilde:
            return None
        queda = (buena if quita or letra else palabra[0]) if coincide else viejas.get(plana, "")
        if coincide:
            # En «más», «qué» o «sí» lo demás puede ser conversación («más ayuda con la tilde»): eso se conserva.
            tramo = _QUITA.sub(" ", tramo) if acentuacion.es_diacritica(plana) else " "
        if previas:
            leido += f"{antes[:palabra.start()]}{queda}{tramo} tilde"
        else:
            leido += f"{tramo} tilde"
            resto = f"{resto[:palabra.start()]}{queda}{resto[palabra.end():]}"
    return leido + resto


def _leer_signos(dicho: str, correccion: str) -> str | None:
    """Lo mismo con la coma y el punto y coma, que valen para toda la corrección. None si la contradice."""
    aparte = re.sub(_patron(correccion), lambda m: "×" * len(m[0]), dicho)   # el «sin» de «sin embargo» no dice nada de la coma
    for m in reversed([*re.finditer(r"\b(punto y )?coma\b", aparte)]):
        ini = max(aparte.rfind(c, 0, m.start()) for c in ",.;:") + 1
        quita = len(_QUITA.findall(aparte, ini, m.start())) % 2 == 1
        if not quita and not re.search(r"\b(?:con|lleva|va|falta|pon\w+)\s+(?:la\s+|una\s+|el\s+|un\s+)?$", aparte[ini:m.start()]):
            continue
        if quita == ((";" if m[1] else ",") in correccion):
            return None
        # De lo que dijo de la coma queda solo la corrección.
        dicho = dicho[:ini] + "".join(d if a == "×" else " " for d, a in zip(dicho[ini:m.end()], aparte[ini:m.end()])) + dicho[m.end():]
    return dicho


def _leer_eleccion(dicho: str, viejas: list[str], nuevas: list[str]) -> str | None:
    """«A en vez de B», «cambiaría B por A»: quita la forma que descarta. None si descarta la corrección."""
    marca = r"\b(?:en (?:vez|lugar) de|(?P<cambia>(?:cambi|reemplaz)\w+))\W+(?:\w+\s+){0,2}?"
    opciones = ["|".join(map(_patron, sorted(filter(None, f), key=len, reverse=True))) for f in (viejas, nuevas)]
    for m in reversed([*re.finditer(f"{marca}(?:(?P<vieja>{opciones[0]})|(?:{opciones[1]})(?(cambia)\\s+por\\b))", dicho)]):
        if not m["vieja"]:
            return None
        dicho = f"{dicho[:m.start()]} {dicho[m.end():]}"
    # «mejor A que B», «prefiero A a B»
    vieja, antes_que = _patron(viejas[0]), r"\s+(?:(?:es mejor\s+|antes\s+)?que|a)\s+"
    if re.search(rf"(?:{opciones[0]})\s+(?:est[aá] bien|es correct)|{vieja}{antes_que}(?:{opciones[1]})", dicho):
        return None
    return re.sub(rf"({opciones[1]}){antes_que}{vieja}", r"\1", dicho)


def _pone_lo_que_sobra(dicho: str, sobran: list[str]) -> bool:
    """«grosso modo lleva la a», «la vi se dice le»: la corrección, pero con la palabra que había que quitar."""
    palabra = rf"\b(?:{'|'.join(map(re.escape, sobran))})\b"
    for m in re.finditer(rf"\b(?:con|lleva|tiene|falta)\s+(?:(?:el|la|un|una)\s+)?{palabra}|{palabra}\W*$", dicho) if sobran else ():
        ini = max(dicho.rfind(c, 0, m.start()) for c in ",.;:") + 1
        if len(_QUITA.findall(dicho, ini, m.end())) % 2 == 0:
            return True
    return False


def corrige_de_verdad(error: dict, mensaje: str, senalado: bool = False, texto: str = "", otros: list[dict] = ()) -> bool:
    """¿El mensaje trae la corrección como respuesta? Señalado por ENTENDER, basta la corrección completa. Si no, o si lo
    que trae también puede ser conversación, lo demás tiene que ser relleno o caber en su oración corregida."""
    puntua = error.get("tipo") == "puntuacion"
    juntas = ["".join(_palabras(acentuacion.sin_tildes(error[k].casefold()))) for k in ("fragmento", "correccion")]
    tilde = error.get("tipo") == "tilde" or not puntua and juntas[0] == juntas[1]   # también «porque → por qué»

    def llano(t: str) -> str:
        return re.sub(r"[«»\"“”'‘’\[\]]", " ", _nfc(t).casefold())

    def forma(t: str) -> str:   # la tilde solo se exige cuando es lo que se corrige
        return llano(t) if tilde else acentuacion.sin_tildes(llano(t))

    def partir(t: str) -> list[str]:
        return re.findall(r"\w+|[^\w\s]" if puntua else r"\w+", t)

    antes, despues = partir(forma(error["fragmento"])), partir(forma(error["correccion"]))
    pasos = [p for p in SequenceMatcher(None, antes, despues, autojunk=False).get_opcodes() if p[0] != "equal"]
    if not despues or re.search("[¿?]", mensaje) or _NO_SE.fullmatch(llano(mensaje)):
        return False
    oracion = _oracion_corregida(error, otros, texto, forma)
    corregida = partir(oracion)
    plana = f" {acentuacion.sin_tildes(' '.join(corregida))} "

    # Lo que cambia: de la primera a la última palabra nueva. Si solo se quita algo, la corrección entera.
    cambia, viejas = despues, antes[pasos[0][1]:pasos[-1][2]] if pasos else []
    if pasos and not puntua and all(p[0] != "delete" for p in pasos):
        fin = pasos[-1][4] + (pasos[-1][0] == "insert")   # «se» solo no dice dónde va: «se rompió»
        cambia = despues[pasos[0][3]:fin]
    piezas = [despues, cambia]
    if error.get("tipo") == "concordancia" and viejas and all(
            _arrastra(v, n) for v, n in list(zip_longest(viejas, cambia, fillvalue=""))[1:]):
        piezas.append(cambia[:1])
    comun = cambia is despues and len(despues) < len(antes) or tilde and any(map(acentuacion.es_diacritica, cambia))
    # Primero se lee qué dice de la tilde o la coma y qué forma descarta; lo que contradice la corrección no cierra.
    ajenas = {p for e in otros if e is not error for p in _palabras(acentuacion.sin_tildes(e["correccion"].casefold()))}
    ajenas -= set(_palabras(acentuacion.sin_tildes(error["correccion"].casefold())))
    leido = _leer_tildes(llano(mensaje), error, tilde, ajenas)
    leido = leido and forma(leido)
    if leido and puntua:
        leido = _leer_signos(leido, forma(error["correccion"]))
    elige = leido
    if leido:
        leido = _leer_eleccion(leido, [" ".join(v) for v in (antes, viejas, viejas[:1])], [" ".join(p) for p in (*piezas, cambia[:1])])
    if not leido or not tilde and not puntua and _pone_lo_que_sobra(leido, [p for p in antes if p not in despues]):
        return False
    elige = elige != leido
    # Con la forma vieja completa a la vista, un «no» descarta la corrección aunque su oración tenga otro.
    con_vieja = not re.search(_patron(" ".join(antes)), oracion) and re.search(_patron(" ".join(antes)), leido)
    if not re.search("por ?que", plana):   # la explicación no es la respuesta; «por que son…» es una pregunta
        leido = re.split(r"\sporque\s|(?:^|\s)por que\s", leido)[0]
    numero = "plural" if len(error["correccion"]) > len(error["fragmento"]) else "singular"
    # Las otras correcciones que trae el mensaje («tecnología y más») tampoco estorban.
    sobra = _RELLENO.union([numero], *(["y", *partir(acentuacion.sin_tildes(forma(e["correccion"])))] for e in otros
                             if e is not error and not re.search(_patron(forma(e["fragmento"])), forma(mensaje))))

    def propias(palabras: list[str]) -> list[str]:
        return [p for p in map(acentuacion.sin_tildes, palabras) if p[0].isalnum() and p not in sobra]

    for pieza in piezas:
        dicho = re.sub(rf"^[^:]*:(?=.*{_patron(' '.join(pieza))})", "", leido)   # «ya te respondí: son grandes»
        # La forma vieja no cuenta si la descarta («no es grande», «sin la a»); si no, vale solo lo que dice después de ella.
        for vieja in (antes, viejas):
            p = _patron(" ".join(vieja))
            if vieja:
                dicho = re.sub(rf"(?:\by\s+)?\b(?:no|sin|quit\w+|sobra)\s+(?:(?:el|la|palabra)\s+)*{p}(?=\s*(?:[^\w\s]|$))", " ", dicho)
            if vieja and not re.search(p, oracion) and (tilde or len(vieja) > 1 or vieja is antes):
                dicho = re.split(p, dicho)[-1]
        palabras, frase, frases = [], 0, []
        for t in re.findall(r"\w+|[^\w\s]", dicho):
            frase += t == "pero" and t not in pieza or not t[0].isalnum()
            if puntua or t[0].isalnum():
                palabras.append(t)
                frases.append(frase)
        total, largo = len(palabras), len(pieza)
        planas = [acentuacion.sin_tildes(t) for t in palabras]
        fuerte = senalado and not comun and (tilde or max(map(len, pieza)) > 3 and (largo > 1 or pieza is despues))
        for i in (i for i in range(total - largo + 1) if palabras[i:i + largo] == pieza):
            fin = i + largo
            misma = [k for k in range(total) if not i <= k < fin and frases[i] <= frases[k] <= frases[fin - 1]]
            if any(planas[k] in _NIEGA and (con_vieja or k == total - 1 or f" {' '.join(planas[k:k + 2])} " not in plana)
                   for k in misma):
                continue
            if fuerte:
                return True
            izq, der = propias(palabras[:i]), propias(palabras[fin:])
            cabe = any(corregida[q:q + largo] == pieza and _en_orden(izq, propias(corregida[:q]))
                       and _en_orden(der, resto := propias(corregida[q + largo:])) and der[:1] in ([], resto[:1])
                       for q in range(len(corregida)))
            if not cabe or der and not palabras[fin][0].isalnum():   # «leen, mucho»: otra coma mal puesta
                continue
            if pieza[0] in _ARTICULOS and largo == 1 and frases[fin:fin + 1] == [frases[i]]:
                continue   # «la respuesta» no es la corrección «la»
            if tilde and pieza[0] in _CONVERSACION and not (
                    elige or (izq or der) and set(planas[fin:]) <= set(plana.split())
                    or re.search(rf"(?<!\w){pieza[0]}\W*(?:(?:va|lleva|se|escribe|con|sí)\s+)*tilde"
                                 rf"|\b(?:con|lleva)\s+tilde\W*{pieza[0]}\W*$", leido)
                    or re.search(rf"[«\"“']\s*{pieza[0]}\s*[»\"”']", _nfc(mensaje).casefold())
                    or senalado and planas[max(i - 1, 0):i] in (["es"], ["seria"], ["decir"], ["escribe"])):
                continue
            return True
    return False


NO_RESPONDE = ("aclarar", "explicar", "social", "pista", "solucion")   # ahí «más» o «mejor» no son una respuesta


# ---------- T13 · La IA del agente lee la respuesta sobre su texto ----------
# Qué hizo el alumno lo dice la IA (registrar_turno.texto_revision). El código solo comprueba un hecho: que la
# corrección que la IA le atribuye esté escrita en su mensaje. No interpreta palabras, signos ni frases.

_PAR = re.compile(r"(?:\*{0,2})[«“\"]([^«»“”\"\n]{1,300})[»”\"](?:\*{0,2})\s+[ou]\s+(?:\*{0,2})[«“\"]([^«»“”\"\n]{1,300})[»”\"](?:\*{0,2})")


def _escribe_correccion(error: dict, opcion: str, texto: str) -> bool:
    """¿Esta opción trae el error ya corregido, entero o recortado («dijeron que» de «dijeron que la banda»)?"""
    antes, despues, dicho = _fichas(error["fragmento"], True), _fichas(error["correccion"], True), _fichas(opcion, True)
    corto = min(len(antes), len(despues))
    ini = next((i for i in range(corto) if antes[i] != despues[i]), corto)
    fin = next((i for i in range(corto - ini) if antes[-1 - i] != despues[-1 - i]), corto - ini)
    sitio = [t[max(ini - 1, 0):len(t) - fin + 1] for t in (antes, despues)]   # el cambio con una vecina a cada lado
    sigue_mal = _seguidas(sitio[0], dicho) and not _seguidas(sitio[0], sitio[1])
    return not sigue_mal and (_seguidas(sitio[1], dicho) or correccion_escrita(error, opcion, texto))


def _opciones(texto: str, error: dict) -> tuple[str, str] | None:
    """El par «…» o «…» con la corrección que EDÜKA ofreció, en el orden en que lo mostró."""
    corr = _nfc(error["correccion"]).casefold()
    pares = _PAR.findall(texto)
    return next((p for p in reversed(pares) if any(corr in _nfc(o).casefold() for o in p)), None)


def _fichas(texto: str, con_signos: bool) -> list[str]:
    return re.findall(r"\w+|[^\w\s]" if con_signos else r"\w+", unicodedata.normalize("NFC", str(texto or "")).casefold())


def _seguidas(parte: list[str], todo: list[str]) -> bool:
    largo = len(parte)
    return bool(parte) and any(todo[i:i + largo] == parte for i in range(len(todo) - largo + 1))


def _nombrada(pieza: list[str], mensaje: str) -> bool:
    """La palabra se menciona, no se usa en una oración: la sigue pegado un signo, el final o «y», «o», «porque»."""
    return bool(re.search(r"(?<!\w)" + r"\W+".join(map(re.escape, pieza)) + r"(?:\s*$|[^\w\s«“¿¡(\[]|\s+(?:y|o|porque)\b)",
                          _nfc(mensaje).casefold(), re.M))


def _de_otra_oracion(oracion: list[str], ajeno: list[list[str]]) -> bool:
    """La oración repite tres palabras seguidas de su texto (o las que tenga, si son menos), fuera de este error."""
    largo = min(3, len(oracion))
    return any(_seguidas(oracion[i:i + largo], parte) for i in range(len(oracion) - largo + 1) for parte in ajeno)


def correccion_escrita(error: dict, mensaje: str, texto: str = "", leida: bool = False) -> bool:
    """¿El mensaje trae escrita la corrección del error? Tal cual, con sus tildes y signos (sin mayúsculas).

    Palabras: cada cambio tiene que aparecer en su sitio (con una vecina de la corrección) o nombrado («es en»). Una
    palabra larga o con tilde vale en cualquier parte, salvo que venga copiada de otra oración de su texto; una corta
    («en», «al») no, porque sale en cualquier oración. Solo si la IA leyó que corrige este error (leida) la corta también
    vale donde esté («es hay con h»), salvo si viene copiada de su texto o en una oración que repite otra de su texto.
    El sitio de una corta también es su oración corregida: ella y dos palabras seguidas más («primo fue al», «fue al museo»).
    Signos: la corrección completa, seguida.
    Si la corrección solo quita algo («conlleva a» → «conlleva»), vale la corrección seguida.
    """
    fragmento, correccion = str(error.get("fragmento") or ""), str(error.get("correccion") or "")
    if not correccion.strip():
        return False
    solo_signos = _fichas(fragmento, False) == _fichas(correccion, False)
    puntua = error.get("tipo") == "puntuacion" or solo_signos
    normal = (lambda t: acentuacion.sin_tildes(_nfc(t).casefold())) if puntua else (lambda t: t)
    dicho = _fichas(normal(mensaje), puntua)
    antes, despues = _fichas(normal(fragmento), puntua), _fichas(normal(correccion), puntua)
    while despues and despues[-1] == "." and despues[:-1] != antes:
        despues = despues[:-1]
    if puntua:
        return _seguidas(despues, dicho)
    cambios = [(op[3], op[4]) for op in SequenceMatcher(None, antes, despues, autojunk=False).get_opcodes()
               if op[0] in ("replace", "insert")]
    if not cambios:
        return _seguidas(despues, dicho)

    suyo = _fichas(texto, False)
    oraciones = [_fichas(o, False) for o in re.split(r"[.?!\n]", mensaje)]
    suyas = [_fichas(o, False) for o in revision.cortar(texto)]
    ajeno = [o for o in suyas if not _seguidas(antes, o)]
    lugares = [(o, i) for o in suyas for i in range(len(o)) if antes and o[i:i + len(antes)] == antes]

    def en_su_sitio(ini: int, fin: int) -> bool:
        pieza = despues[ini:fin]
        larga = any(len(t) > 3 or acentuacion.sin_tildes(t) != t for t in pieza)
        if larga and ini == 0 and fin == len(despues):
            return _seguidas(pieza, dicho)
        vecinas = ([despues[ini - 1:fin]] if ini > 0 else []) + ([despues[ini:fin + 1]] if fin < len(despues) else [])
        if any(_seguidas(v, dicho) for v in vecinas):
            return True
        if _nombrada(pieza, mensaje):
            return True
        largo = len(pieza)
        if not larga and len(lugares) == 1:   # si el fragmento se repite en su texto, no se sabe cuál es
            oracion, i = lugares[0]
            corregida, sitio = oracion[:i] + despues + oracion[i + len(antes):], i + ini
            ancho = min(largo + 2, len(corregida))
            ultimo = min(sitio, len(corregida) - ancho)   # con la palabra que le sigue: «que el» sale en «que el error…»
            tramos = [corregida[k:k + ancho] for k in range(min(max(0, sitio - 1), ultimo), ultimo + 1)]
            if any(_seguidas(t, o) and not _seguidas(t, suyo) for t in tramos for o in oraciones):
                return True
        if not larga and not leida:
            return False
        donde = [dicho] if larga else [o for o in oraciones if not _de_otra_oracion(o, ajeno)]
        return any(o[k:k + largo] == pieza and not _seguidas(o[max(0, k - 1):k + largo + 1], suyo)
                   for o in donde for k in range(len(o)))

    return all(en_su_sitio(ini, fin) for ini, fin in cambios)


def _correccion_a_la_vista(error: dict, visible: str, texto: str, propio: list[str]) -> str:
    """Lo corregido de este error que la pista trae escrito; vacío si nada o si ya está en propio.

    Cuenta el cambio junto a una vecina de más de tres letras («insistió en», «más libros»); una palabra larga, también
    entre comillas («medio»); y la forma de una palabra mal escrita («recibir»), en cualquier parte. Si el cambio solo
    quita algo o es de signos, cuentan sus dos vecinas («dijeron que», «alumnos llegaron»).
    """
    fragmento, correccion = str(error.get("fragmento") or ""), str(error.get("correccion") or "")
    puntua = error.get("tipo") == "puntuacion" or _fichas(fragmento, False) == _fichas(correccion, False)

    def partes(t: str) -> list[str]:
        return _fichas(acentuacion.sin_tildes(_nfc(t).casefold()) if puntua else t, puntua)

    antes, despues, todo, dicho = map(partes, (fragmento, correccion, texto, visible))
    ini = next((i for i in range(len(todo)) if antes and todo[i:i + len(antes)] == antes), None)
    # shortcut: si el fragmento se repite, mira el primer lugar; guardar la posición del error si se escapa alguna.
    if ini is not None:   # con la palabra de cada lado en su texto: de «de que» → «que» sale «contaron que»
        izq, der = todo[max(ini - 1, 0):ini], todo[ini + len(antes):][:1]
        antes, despues = izq + antes + der, izq + despues + der
    suyo = [partes(p) for p in propio]
    for op, a, b, c, d in SequenceMatcher(None, antes, despues, autojunk=False).get_opcodes():
        pieza, izq, der = despues[c:d], despues[max(c - 1, 0):c], despues[d:d + 1]
        formas = []
        if op == "equal":
            continue
        if puntua or not pieza:
            formas = [izq + pieza + der] if izq and der else []
        else:
            formas = [f for f, vecina in ((izq + pieza, izq), (pieza + der, der)) if vecina and len(vecina[0]) > 3]
            mal_escrita = error.get("tema") == "letras" or error.get("tipo") == "tilde"
            if len(pieza) == 1 and len(pieza[0]) > 3 and not acentuacion.es_diacritica(pieza[0]) and (
                    mal_escrita and b - a == 1 or re.search(rf"[«\"“']\s*{re.escape(pieza[0])}\s*[»\"”']", _nfc(visible).casefold())):
                formas.append(pieza)
        for forma in formas:
            if _seguidas(forma, dicho) and not any(_seguidas(forma, p) or len(pieza) == 1 and len(pieza[0]) > 3
                                                   and _seguidas(pieza, p) for p in suyo):
                return " ".join(forma)
    return ""


ACCION_A_QUIERE = {"pide_ayuda": "pista", "pide_solucion": "solucion", "pregunta_teoria": "explicar",
                   "conversa": "social", "objeta": "objeta"}
HIZO = ("corrige", "encuentra", "intenta")


def ficha_de_lectura(lectura: dict, mensaje: str, previo, texto: str = "") -> dict:
    """La ficha del turno armada con lo que leyó la IA del agente, en la forma de entender.validar.

    lectura: {accion, lectura, tildes, texto_revision: [{n, hizo}]} (la n es la de errores_del_texto, desde 1).
    Las correcciones se confirman aquí (correccion_escrita); si la IA dijo «corrige» y no está escrita, cuenta como
    que lo encontró (si nombró la palabra del error) o como un intento que no resuelve.
    """
    lista = errores_del_texto(previo)
    pasos = []
    for p in lectura.get("texto_revision") or []:
        n = p.get("n") if isinstance(p, dict) else None
        if isinstance(n, float) and n.is_integer():
            n = int(n)
        if isinstance(n, int) and not isinstance(n, bool) and 1 <= n <= len(lista) and p.get("hizo") in HIZO:
            pasos.append({"n": n, "hizo": p["hizo"]})
    plano = _fichas(mensaje, False)
    corrige, encuentra, intenta, sin_confirmar, abiertos = [], False, False, [], []
    for paso in pasos:
        error = lista[paso["n"] - 1]
        if error.get("estado") != "pendiente":
            continue
        abiertos.append({"fragmento": error.get("fragmento"), "tema": error.get("tema"), "hizo": paso["hizo"]})
        if paso["hizo"] == "corrige" and correccion_escrita(error, mensaje, texto, leida=True):
            corrige.append(paso["n"])
        elif paso["hizo"] == "corrige":
            sin_confirmar.append(error)
            if _seguidas(_fichas(error.get("fragmento"), False), plano):
                encuentra = True
            else:
                intenta = True
        elif paso["hizo"] == "encuentra":
            encuentra = True
        else:
            intenta = True
    accion = lectura.get("accion")
    if accion == "objeta" and not pasos and lista:
        intenta = True      # T16: insistir en que su texto está bien es un intento que no resuelve
    if pasos or intenta or accion in ("responde_ejercicio", "explica_con_sus_palabras"):
        quiere = "intento"
        if corrige and intenta:
            respuesta = "parcial"
        elif corrige or encuentra:
            respuesta = "correcta"
        else:
            respuesta = "incorrecta"
    else:
        quiere, respuesta = ACCION_A_QUIERE.get(accion, "otro"), None
    tildes = [{"palabra": str(t.get("palabra") or "").strip(), "correcta": str(t.get("correcta") or "").strip()}
              for t in lectura.get("tildes") or [] if isinstance(t, dict)] if quiere == "intento" else []
    return {**entender.minima(mensaje), "minima": None, "quiere": quiere, "sigue_tema": True, "respuesta": respuesta,
            "corrige": sorted(set(corrige)), "avanza": respuesta == "parcial", "de_agente": True,
            "tildes": [t for t in tildes if t["palabra"] and t["correcta"]][:6],
            "lectura": " ".join(str(lectura.get("lectura") or "").split())[:300] or None,
            "pide_redactar": lectura.get("pide_redactar") is True,
            "razon_falsa": lectura.get("razon_falsa") is True,
            "pasos_texto": abiertos,   # de qué errores habló y qué hizo con cada uno
            "sin_confirmar": [{k: e.get(k) for k in ("fragmento", "tipo", "tema")} for e in sin_confirmar]}


def con_razon_correcta(felicitacion: str, corregidos: list[dict]) -> str:
    """Ronda 3 (T03): corrigió bien con una razón falsa. Tras el «¡Muy bien!», la razón verdadera con el dato del sistema."""
    datos = [str(e.get("dato") or "").strip() for e in corregidos if str(e.get("dato") or "").strip()]
    if not datos:
        return felicitacion
    primera, _, resto = felicitacion.partition(". ")
    razon = "Eso sí, la razón es otra: " + " ".join(d[:1].lower() + d[1:].rstrip(".") + "." for d in datos[:2])
    return f"{primera}. {razon} {resto}".strip() if resto else f"{felicitacion} {razon}"


def nota_de_lectura(ficha: dict, explicar: bool = False) -> str:
    """Para quien redacta: lo que leyó la IA en su mensaje y las correcciones que no quedaron escritas."""
    if not ficha.get("de_agente"):
        return ""
    lineas = []
    if ficha.get("pide_redactar"):
        lineas.append("Pide que le escribas parte de su texto (una oración, la oración temática, el párrafo). No la "
                      "escribas tú, ni como modelo: guíalo con una pregunta para que la escriba él con sus ideas.")
    if ficha.get("lectura"):
        lineas.append("Lo que hizo el estudiante en este mensaje (lo leyó el tutor con la conversación): "
                      + saneo.citar(ficha["lectura"], 300) + ". Respóndele a eso.")
    if ficha.get("razon_falsa"):
        lineas.append("La forma que escribió está bien, pero la razón que dio es falsa: reconoce la forma y corrige la "
                      "razón con la regla del manual (sin darle la razón en lo falso).")
    if not explicar:
        for error in ficha.get("sin_confirmar") or []:
            lineas.append("Quiso corregir el error de " + saneo.citar(error.get("fragmento"), 80) + ", pero lo que escribió "
                          "no es la corrección: no se lo des por corregido ni lo felicites por eso. Dile con respeto qué "
                          "parte sí está bien (si la hay) y guíalo con lo que falta, sin escribir la corrección.")
    return "\n".join(lineas)


def aplicar_correcciones(previo, ficha: dict, mensaje: str, texto: str = "") -> tuple[dict | None, list[dict]]:
    """Marca resueltos los errores del texto que el alumno corrigió en este mensaje, sean o no el actual.

    ENTENDER dice si es un intento y qué corrige; siempre lo confirma el código (corrige_de_verdad).
    T13: si la ficha es de la IA del agente, sus correcciones ya vienen confirmadas (correccion_escrita).
    """
    if ficha.get("quiere") in NO_RESPONDE or not errores_del_texto(previo) or len(mensaje) >= revision.MIN_TEXTO:
        return previo, []
    nuevo = json.loads(json.dumps(previo))
    lista = errores_del_texto(nuevo)
    if ficha.get("de_agente"):
        corregidos = [e for n, e in enumerate(lista, start=1) if e.get("estado") == "pendiente" and n in (ficha.get("corrige") or [])]
        for error in corregidos:
            error["estado"] = "resuelto"
        return (nuevo if corregidos else previo), corregidos
    corregidos = [e for n, e in enumerate(lista, start=1)
                  if e.get("estado") == "pendiente" and corrige_de_verdad(e, mensaje, n in (ficha.get("corrige") or []), texto, lista)]
    for error in corregidos:
        error["estado"] = "resuelto"
    return (nuevo if corregidos else previo), corregidos


# T60: lo que está mal decide qué se lee del manual. Cada tipo de error se ubica por la frase que define su regla,
# no por el número de página (el material se actualiza y las páginas se corren).
REGLA_DEL_ERROR = {
    "hiato": re.compile(r"hiato acentual", re.I),
    "diacrítica": re.compile(r"TILDE DIACR[IÍ]TICA"),
    "tilde": re.compile(r"REGLAS GENERALES DE ACENTUACI[OÓ]N"),
    "puntuacion": re.compile(r"LA COMA|USOS DE LA COMA"),
    "concordancia": re.compile(r"concuerda en persona y n[uú]mero", re.I),
}


def _clave_regla(error: dict) -> str:
    if error.get("tipo") == "tilde":
        return error.get("clase") if error.get("clase") in ("hiato", "diacrítica") else "tilde"
    return str(error.get("tipo") or "")


def paginas_de_errores(errores: list[dict], actual: dict | None) -> list[dict]:
    """La página del manual con la regla de cada error pendiente; la del error actual va primero."""
    orden = ([actual] if actual else []) + [e for e in errores if e is not actual]
    corpus = sorted(RP.indice()["corpus"].values(), key=lambda p: p["page"])
    salida, vistas = [], set()
    for error in orden:
        if error.get("tema"):
            # Revisión por tema: la página de teoría que encontró la búsqueda del tema (respaldar).
            src = next((p for p in corpus if p["page"] == error.get("pagina")), None)
        else:
            patron = REGLA_DEL_ERROR.get(_clave_regla(error))
            if patron is None:
                continue
            src = next((p for p in corpus if patron.search(" ".join(str(p.get("text") or "").split()))), None)
        if src and src["page"] not in vistas:
            vistas.add(src["page"])
            salida.append(_pasaje(src, 1.0))
    return salida


def _unir(primero: list[dict], resto: list[dict]) -> list[dict]:
    salida, paginas = [], set()
    for pasaje in [*primero, *resto]:
        if pasaje["page"] in paginas:
            continue
        paginas.add(pasaje["page"])
        salida.append(pasaje)
    return salida[:config.K_PASAJES]


def _motivo(ficha: dict) -> str:
    """La frase de ENTENDER para el alumno, si pasa el filtro de salida."""
    motivo = saneo.recortar(str(ficha.get("motivo") or "").strip(), entender.MAX_MOTIVO) if ficha.get("motivo") else ""
    if motivo and filtro_salida.detectar(motivo):
        return ""
    return motivo


def pagina_de_seccion(ficha: dict) -> list[dict]:
    """La página del manual de la sección que eligió ENTENDER para este intento (para citar la fuente).

    No se usan las páginas guardadas de la sesión: si el alumno preguntó otra cosa en medio, serían de otro tema.
    """
    seccion = temas_manual.secciones().get(ficha.get("seccion") or "")
    if not seccion:
        return []
    src = next((p for p in RP.indice()["corpus"].values() if p["page"] == seccion["pagina"]), None)
    return [_pasaje(src, 1.0)] if src else []


# T63: la felicitación refuerza lo aprendido, muestra dónde repasar y ofrece el siguiente paso.
APERTURAS = ("¡Correcto!", "¡Muy bien!", "¡Exacto!")
ESFUERZO = "Volver a pensarlo hasta encontrarlo es justo como se aprende."
NOMBRE_REGLA = {"hiato": "la tilde en los hiatos", "aguda": "la tilde en las agudas", "llana": "la tilde en las graves",
                "esdrújula": "la tilde en las esdrújulas", "diacrítica": "la tilde diacrítica",
                "puntuacion": "la puntuación", "concordancia": "la concordancia"}


def _apertura(mensaje: str, con_esfuerzo: bool) -> str:
    """Varía entre mensajes (por la huella, sin azar: la misma respuesta da la misma frase)."""
    if con_esfuerzo:
        return "¡Lo lograste!"
    return APERTURAS[int(entender.huella(mensaje), 16) % len(APERTURAS)]


def _lista(nombres: list[str]) -> str:
    return " y ".join([", ".join(nombres[:-1]), nombres[-1]]) if len(nombres) > 1 else (nombres[0] if nombres else "")


def felicitar_ejercicio(ficha: dict, tema: str | None, mensaje: str = "", intentos_previos: int = 0,
                        paginas: list[dict] | None = None, tildes: list[dict] | None = None) -> str:
    # «¡Correcto! Es correcto: …» repetía: se quita el «correcto» con que suele empezar el motivo.
    motivo = re.sub(r"^(?:es\s+)?(?:correcto|correcta|bien|exacto)\s*[:.,!]?\s*", "", _motivo(ficha), flags=re.I)
    motivo = motivo[:1].upper() + motivo[1:]
    # La página va como siempre: entre paréntesis al final de la frase que la usa.
    if motivo and motivo.rstrip()[-1:] not in ".!?":
        motivo = motivo.rstrip() + "."   # si no, queda pegado a la frase siguiente
    # T92 (decisión 23/12): la felicitación no cita: el alumno ya respondió. Solo la nota de tilde cita su regla.

    partes = [_apertura(mensaje, intentos_previos > 0), motivo]
    if intentos_previos > 0:
        partes.append(ESFUERZO)
    if tildes:
        partes.append(nota_tildes(tildes))
    partes.append(f"¿Quieres otro ejercicio de {tema or 'este tema'}, uno un poco más difícil o prefieres ver otro tema?")
    return " ".join(p for p in partes if p)


def nota_tildes(tildes: list[dict]) -> str:
    """Las tildes comprobadas de su respuesta: qué palabra revisar y por qué regla, sin la grafía corregida."""
    palabras = _lista([f"«{saneo.recortar(saneo.neutralizar(t['fragmento']), 40)}»" for t in tildes[:4]])
    reglas = list(dict.fromkeys(revision.REGLA_TILDE.get(t["clase"], "") for t in tildes if t.get("clase")))
    pagina = paginas_de_errores(tildes, None)
    cita = f" (p. {pagina[0]['page']})" if pagina else ""
    detalle = " ".join(r for r in reglas if r)
    return f"Un detalle de ortografía: revisa la tilde de {palabras}. {detalle}{cita}".strip()


def _cita_corta(error: dict) -> str:
    return f"«{saneo.recortar(saneo.neutralizar(error['correccion']).strip(), 80)}»"


def _bien(corregidos: list[dict]) -> str:
    return f"¡Muy bien! Corregiste {', '.join(_cita_corta(e) for e in corregidos[:3])}. " if corregidos else ""


def felicitar_texto(corregidos: list[dict], trabajados: list[dict] | None = None, paginas: list[dict] | None = None,
                    todos: bool = False, estructura: bool = False, duda: bool = False, donde: str = "tu texto") -> str:
    # Va al alumno: entre comillas y sin las etiquetas <entrada_estudiante> que usa el modelo (saneo.citar).
    hechas = ", ".join(_cita_corta(e) for e in corregidos[:3])
    # Las reglas que se trabajaron en el texto, sin repetir: la tilde por su clase, lo demás por su tipo.
    reglas = []
    for e in trabajados or corregidos:
        nombre = NOMBRE_REGLA.get(e.get("clase") if e.get("tipo") == "tilde" else e.get("tipo"))
        if e.get("tema") and e.get("tipo") not in ("tilde",):
            nombre = (e.get("caso") or revision.nombre_error(e)).lower()
        if nombre and nombre not in reglas:
            reglas.append(nombre)
    temas = list(dict.fromkeys(e["tema"] for e in trabajados or corregidos if e.get("tema")))
    if todos:
        # Puede haber errores de lo que aún no ven: no se dice que el texto está libre de errores.
        cierre = "los errores seguros" if duda else "los errores"
        partes = [f"¡Muy bien! Corregiste {hechas}. Con eso terminamos {cierre} de lo que ya vieron en clase{'' if donde == 'tu texto' else f' en {donde}'}."]
    elif temas:
        nombres = _lista(["punto y seguido" if t in temas_manual.SIN_FRAGMENTO else _nombres([t]) for t in temas])
        if duda:
            partes = [f"¡Muy bien! Corregiste {hechas}. Con eso terminamos los errores seguros de {nombres} en {donde}."]
        else:
            partes = [f"¡Muy bien! Corregiste {hechas}. Ya no quedan errores de {nombres} en {donde}."]
    else:
        partes = [f"¡Muy bien! Corregiste {hechas}. Ya no quedan errores de los que encontré en {donde}."]
    if reglas:
        citas = ""  # T92: el repaso de lo trabajado no cita (no da información nueva del manual)
        partes.append(f"Trabajaste {_lista(reglas)}{citas}.")
    varias = len(reglas) > 1
    practica = (f"practicar {'estas reglas' if varias else 'esta regla'} con un ejercicio" if reglas
                else "practicar con un ejercicio")
    otro = "revisar la estructura del párrafo" if estructura else f"revisar otro tema {'del texto de tu archivo' if 'archivo' in donde else 'de tu texto'}" if temas else "revisar otro texto"
    partes.append(f"¿Quieres {otro}, {practica} o ver otro tema?")
    return " ".join(partes)


def nota_de_tarea(ficha: dict, corregidos: list[dict], tildes: list[dict] | None = None) -> str:
    """Lo que PLUMA tiene que reconocer antes de seguir guiando, más las tildes comprobadas de su respuesta."""
    base = _nota_de_tarea(ficha, corregidos)
    if tildes:
        lista = "; ".join(f"{saneo.citar(t['fragmento'], 40)} ({t['clase']}: {revision.REGLA_TILDE.get(t['clase'], '')})"
                          for t in tildes[:4])
        base += ("\nTildes comprobadas por el sistema en su respuesta: " + lista + ". Después de lo anterior, señálalas en "
                 "una línea con la regla y la página, sin escribir la palabra ya corregida.")
    return base.strip()


# T74: la tarea abierta viaja a todo el turno, no solo a la pista (allí ya la cubre AVISO_PISTA). El texto del
# alumno no va en estas instrucciones (son la voz del servidor): se le dice a PLUMA en qué mensaje está.
AVISO_TAREA = ("El estudiante tiene un ejercicio sin resolver: el que planteó {donde}. Responde lo que pide ahora (si "
               "pregunta teoría o pide un ejemplo, explícalo con la teoría y los ejemplos del manual, no con su caso), "
               "pero no escribas la respuesta de ese ejercicio ni su oración completada o corregida, tampoco con otras "
               "palabras: eso lo tiene que lograr él. Si lo que pregunta le sirve para el ejercicio, termina invitándolo "
               "a intentarlo de nuevo.")
AVISO_TEXTO = ("El estudiante tiene un texto suyo en revisión con errores pendientes. Responde lo que pide ahora, pero "
               "no escribas la corrección de esos errores: eso lo tiene que lograr él. Si le sirve para su texto, "
               "termina invitándolo a seguir corrigiéndolo.")
SIN_AVISO_TAREA = ("pista", "explicar_solucion", "felicitar", "rechazar", "no_tengo_soporte")


def _donde(messages: list[dict], abre: str | None) -> str:
    usuarios = RP.mensajes_usuario(messages)[:-1]
    for atras, texto in enumerate(reversed(usuarios), start=1):
        if entender.huella(texto) == abre:
            return "en su mensaje anterior" if atras == 1 else f"hace {atras} mensajes suyos"
    return "antes en esta conversación"


def nota_de_contexto(messages: list[dict], tipo_tarea: str | None, abre: str | None, ficha: dict, politica: str,
                     explicada: bool) -> str:
    """Mientras la tarea siga abierta y su solución no se haya explicado, ninguna respuesta la resuelve por él."""
    if politica in SIN_AVISO_TAREA or explicada or ficha.get("quiere") in TAREA_ABRE:
        return ""
    if tipo_tarea == "ejercicio":
        return AVISO_TAREA.format(donde=_donde(messages, abre))
    if tipo_tarea == "texto":
        return AVISO_TEXTO
    return ""


IDENTIFICO_SIN_CORREGIR = (
    "El estudiante respondió bien lo que le preguntaste: encontró el error que se está trabajando, pero todavía no lo "
    "corrigió. Empieza reconociéndoselo en una frase («¡Bien, lo identificaste!…»; puedes repetir lo que él escribió, "
    "tal como lo escribió) y pídele que escriba esa parte ya corregida. No la escribas tú ni le des la corrección.")


def _nota_de_tarea(ficha: dict, corregidos: list[dict]) -> str:
    if corregidos:
        hechas = "; ".join(f"{saneo.citar(e['fragmento'], 80)} → {saneo.citar(e['correccion'], 80)}" for e in corregidos)
        return ("El estudiante acaba de corregir bien: " + hechas + ". Empieza confirmándoselo en una frase "
                "(«¡Bien!…») y no vuelvas a preguntarle por eso. Luego sigue con el error actual de la revisión.")
    motivo = _motivo(ficha)
    if ficha.get("respuesta") == "correcta":
        return ("La respuesta del estudiante es correcta" + (f": {motivo}" if motivo else "") + ". Díselo primero "
                "(«¡Correcto!…») y no le vuelvas a preguntar lo mismo. Si falta algo del texto, sigue con eso.")
    if ficha.get("respuesta") == "parcial":
        falta = saneo.recortar(str(ficha.get("falta") or ""), entender.MAX_MOTIVO)
        # T82: cada parte resuelta se celebra (frustración); lo pendiente se sigue guiando, sin darlo.
        return ("El estudiante respondió una parte bien" + (f": {motivo}" if motivo else "") + ". Empieza "
                "felicitándolo por eso en una frase («¡Bien! … está correcto») y pregunta solo por lo que falta" +
                (f" ({falta})" if falta else "") + ". No repitas la pregunta completa ni le des lo que falta.")
    return ""


# ---------- Búsqueda ----------

def piso() -> float | None:
    """Piso de parecido del índice: lo escribe calibrar_piso.py en embeddings-meta.json."""
    try:
        meta = json.loads((ROOT / "extraido" / "embeddings-meta.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        meta = {}
    if meta.get("modelo") != config.MODELO_EMBED:
        meta = {}
    valor = float(config.PISO) if config.PISO else meta.get("piso")
    return float(valor) if valor is not None else None


def pasajes_guardados(sesion: dict) -> list[dict]:
    """Las páginas del tema abierto, guardadas en la sesión."""
    salida = []
    if not sesion.get("pasajes"):
        return salida
    corpus = RP.indice()["corpus"]
    for guardado in sesion["pasajes"][:MAX_PREVIOS]:
        src = corpus.get(guardado.get("id"))
        if src:
            salida.append({"passage_id": guardado["id"], "page": src["page"], "title": src["title"],
                           "text": src["text"], "score": float(guardado.get("score") or 0)})
    return salida


# T87: el juez lee el manual. Con un ejercicio abierto, ENTENDER recibe la teoría de las páginas que ya se
# leyeron en ese ejercicio (guardadas en la sesión): juzga la respuesta con la regla del manual, no de memoria.
MAX_MANUAL = 2
MAX_TEXTO_MANUAL = 3600


def manual_de_la_tarea(sesion: dict, tipo_tarea: str | None) -> str:
    if tipo_tarea != "ejercicio":
        return ""
    guardados = pasajes_guardados(sesion)
    tipos = temas_manual.paginas()
    teoria = [p for p in guardados if (tipos.get(p["page"]) or {}).get("tipo") == "teoria"] or guardados
    return "\n\n".join(f"(p. {p['page']}) {saneo.recortar(p['text'], MAX_TEXTO_MANUAL)}" for p in teoria[:MAX_MANUAL])


def buscar_ancho(ficha: dict, sesion: dict) -> tuple[list[dict], float, list[dict]]:
    """(pasajes para PLUMA, mejor parecido de la búsqueda nueva, pasajes del tema abierto)."""
    k = config.K_PASAJES
    mejor: dict[str, dict] = {}
    for consulta in ficha["consultas"]:
        consulta = RP.consulta_busqueda(RP.adjuntos.consulta_para_busqueda(consulta))
        clave = f"k{k}:{consulta}"
        hallados = RP._leer_cache(clave)
        if hallados is None:
            hallados = RP.recuperar(consulta, k=ANCHO)
            RP._guardar_cache(clave, hallados)
        traza = getattr(RP._peticion, "recuperados", None)
        if traza is not None:
            traza.extend(dict(p) for p in hallados[:k])
        for pasaje in hallados:
            previo = mejor.get(pasaje["passage_id"])
            if previo is None or pasaje["score"] > previo["score"]:
                mejor[pasaje["passage_id"]] = dict(pasaje)
    nuevos = sorted(mejor.values(), key=lambda p: -p["score"])
    parecido = nuevos[0]["score"] if nuevos else 0.0
    nuevos = emparejar(ficha, nuevos, k)
    previos = pasajes_guardados(sesion) if ficha.get("sigue_tema") else []
    salida, paginas = [], set()
    for pasaje in [*previos, *nuevos]:
        if pasaje["page"] in paginas:
            continue
        paginas.add(pasaje["page"])
        salida.append(pasaje)
        if len(salida) == k:
            break
    return salida, parecido, previos


# Intenciones de práctica: si llega la teoría de un tema, también hace falta el ejercicio del alumno.
_PRACTICA = ("ejercicio", "pista", "intento", "solucion", "revisar")
ANCHO = 40  # páginas con puntaje para elegir la pareja (mismo embedding; no cuesta más)


def _pasaje(src: dict, score: float) -> dict:
    return {"passage_id": src["id"], "page": src["page"], "title": src["title"], "text": src["text"], "score": score}


def emparejar(ficha: dict, ancho: list[dict], k: int) -> list[dict]:
    """Cada ejercicio va con su teoría (y, en práctica, cada teoría con su ejercicio).

    Usa la estructura del manual (temas_manual.paginas): en cada tema, la teoría va antes que los ejercicios.
    El orden de la búsqueda se respeta; la pareja de la primera página entra en el 2.º lugar.
    """
    if not ancho:
        return []
    tipos = temas_manual.paginas()
    primera = ancho[0]
    info = tipos.get(primera["page"])
    pareja = None
    if info and info["tipo"] in ("teoria", "ejercicio"):
        del_tema = [p for p in ancho[1:] if (tipos.get(p["page"]) or {}).get("tema") == info["tema"]]
        if info["tipo"] == "ejercicio":
            seccion = temas_manual.secciones().get(ficha.get("seccion") or "")
            preferida = seccion["pagina"] if seccion and (tipos.get(seccion["pagina"]) or {}).get("tema") == info["tema"] else None
            pareja = next((p for p in del_tema if p["page"] == preferida), None)
            pareja = pareja or next((p for p in del_tema if tipos[p["page"]]["tipo"] == "teoria"), None)
            if pareja is None:
                pagina = preferida or min((pag for pag, v in tipos.items() if v["tema"] == info["tema"] and v["tipo"] == "teoria"),
                                          default=None)   # un tema sin página de teoría se queda sin pareja
                src = next((v for v in RP.indice()["corpus"].values() if v["page"] == pagina), None)
                pareja = _pasaje(src, 0.0) if src else None
        elif ficha.get("quiere") in _PRACTICA:
            pareja = next((p for p in del_tema if tipos[p["page"]]["tipo"] == "ejercicio"), None)
    orden = [primera, *([pareja] if pareja else []), *ancho[1:]]
    salida, paginas = [], set()
    for pasaje in orden:
        if pasaje["page"] in paginas:
            continue
        paginas.add(pasaje["page"])
        salida.append(pasaje)
        if len(salida) == k:
            break
    return salida


def etiqueta(pasaje: dict) -> str:
    tipo = (temas_manual.paginas().get(pasaje["page"]) or {}).get("tipo")
    return {"teoria": "Teoría", "ejercicio": "Ejercicio", "repaso": "Ejercicios de repaso", "lectura": "Lectura"}.get(tipo, "")


# ---------- Escalera de ayudas (T70) ----------
# Cada turno de ayuda o de intento fallido en el ejercicio abierto sube un escalón, como la práctica (TASK-61).
# El nivel lo cuenta el código desde las fichas; PLUMA recibe qué hace ese nivel y lo que ya preguntó.

AYUDA = {
    # T81 (decisión 23/12): otro ejemplo, no una pista que regale.
    2: ("Ayuda 2 (ya recibió una pista y no le bastó): no vuelvas a hacer la misma pregunta. Dale otro ejemplo "
        "parecido que no sea su caso (del manual, si está en las páginas enviadas), para que vea el patrón: uno ya "
        "resuelto o uno para comparar («¿Dirías… o…?»), siempre del otro ejemplo, nunca de su oración. Si el ejemplo "
        "del manual es su mismo caso (la misma palabra o la forma que resuelve su ejercicio), no lo uses: es la "
        "solución. Sin enunciar la regla. Luego pregúntale por su caso."),
    3: ("Ayuda 3 (ya recibió dos pistas): dale dos opciones entre comillas para elegir («…» o «…»), una correcta y otra "
        "no, sin decir cuál es la correcta. Pregúntale cuál elige y por qué. Si ya le diste opciones, dale una frase "
        "para completar con ___ que lo acerque más."),
}
# Decisión A (27/12): ayudas graduadas en revisión de párrafos, cortas y una idea por frase.
AYUDA_PARRAFO = {
    1: ("Ayuda 2 (ya recibió una pista y no entiende): no repitas la misma pista ni la misma pregunta. "
        "Explica la regla del manual de otra forma, con otro ejemplo distinto de su oración (sin usar su palabra ni su "
        "fragmento), y vuelve a preguntarle por su oración. Responde corto, una idea por frase."),
    2: ("Ayuda 3 (ya recibió dos pistas): dale dos opciones entre comillas para elegir («…» o «…»), una correcta y "
        "otra incorrecta, sin decir cuál es la correcta. Pregúntale cuál elige. Responde corto."),
}
AYUDA_PARRAFO_LETRAS = {
    1: ("Ayuda 2 (ya recibió una pista y no entiende): no repitas la misma pista ni la misma pregunta. "
        "Explica de otra forma en qué fijarse usando otra palabra de ejemplo parecida (sin inventar ninguna regla ni "
        "citar páginas, y sin escribir su palabra corregida), y vuelve a preguntarle por su oración. Responde corto."),
    2: AYUDA_PARRAFO[2],
}
MAX_PREGUNTAS_PREVIAS = 3


MAX_AVANCES = 3          # T86: partes resueltas que reinician el conteo en un mismo ejercicio
PARECIDO_AVANCE = 0.85   # T86: más parecido que esto al mensaje anterior no es una parte nueva


def casi_igual_al_anterior(messages: list[dict]) -> bool:
    usuarios = RP.mensajes_usuario(messages)
    if len(usuarios) < 2:
        return False
    a, b = (" ".join(_palabras(t)) for t in usuarios[-2:])
    return bool(a) and SequenceMatcher(None, a, b).ratio() >= PARECIDO_AVANCE


def avances_en_tarea(messages: list[dict], sesion: dict) -> int:
    """Avances ya contados en el ejercicio abierto (desde el mensaje que lo abrió o el último logro)."""
    n = 0
    for texto in reversed(RP.mensajes_usuario(messages)[:-1]):
        previa = sesion["intenciones"].get(entender.huella(texto)) or {}
        if previa.get("logro") or previa.get("quiere") in TAREA_ABRE or not previa:
            break
        n += bool(previa.get("avance"))
    return n


def pasos_en_tarea(messages: list[dict], sesion: dict) -> int:
    """Veces que el alumno falló o pidió ayuda en el ejercicio abierto antes de este mensaje, desde el último logro.

    Pedir la solución («dame la respuesta») no cuenta: si contara, pedirla tres veces la abriría (T50).
    """
    pasos = 0
    for texto in reversed(RP.mensajes_usuario(messages)[:-1]):
        previa = sesion["intenciones"].get(entender.huella(texto)) or {}
        if (previa.get("logro") or previa.get("explico") or previa.get("avance")
                or previa.get("quiere") not in ("pista", "solucion", "intento")):
            break
        pasos += previa.get("quiere") == "pista" or (previa.get("quiere") == "intento" and pedagogia.es_intento_real(texto))
        if not previa.get("sigue_tema") and previa.get("quiere") == "intento":
            break
    return pasos


def preguntas_previas(messages: list[dict], pasos: int) -> list[str]:
    """Las preguntas de EDÜKA en los últimos turnos del ejercicio (para no repetirlas)."""
    respuestas = [str(m.get("content") or "") for m in messages[:-1] if m.get("role") == "assistant"][-(pasos + 1):]
    salida = []
    for texto in respuestas:
        salida += re.findall(r"¿[^?]{8,300}\?", texto.split("\nFuente:")[0])
    return salida[-MAX_PREGUNTAS_PREVIAS:]


EXPLICAR = ("Ahora explícale la solución con claridad: la respuesta, la regla y su página. Si ya resolvió una parte, "
            "explica solo lo que le falta y recuérdale lo que logró. Termina pidiéndole que "
            "la explique con sus propias palabras o con una analogía o un ejemplo suyo (algo de su vida). No le hagas "
            "otra pregunta del ejercicio.")
ANALOGIA = {
    "parcial": ("Ya le explicaste la solución y él la explicó con sus palabras: se acerca a la idea. Valídalo, suma un "
                "detalle corto que le falte y ofrécele seguir: otro ejercicio del tema, uno más difícil u otro tema."),
    "incorrecta": ("Ya le explicaste la solución y le pediste explicarla con sus palabras, pero su explicación no muestra "
                   "que la entendió (copia la respuesta o no tiene que ver). No repitas la solución entera: dile en una "
                   "frase qué idea falta y pídele otra vez un ejemplo suyo o una analogía."),
}


def pidio_analogia(messages: list[dict], sesion: dict) -> bool:
    """EDÜKA ya explicó la solución de este ejercicio y espera que el alumno la explique con sus palabras.

    Sigue así hasta que su explicación se acepte (logro), aunque el primer intento no sirva.
    """
    for texto in reversed(RP.mensajes_usuario(messages)[:-1]):
        previa = sesion["intenciones"].get(entender.huella(texto)) or {}
        if previa.get("logro") or previa.get("quiere") not in ("pista", "solucion", "intento"):
            return False
        if previa.get("explico"):
            return True
    return False


def metodo_del_chat(messages: list[dict], sesion: dict, ficha: dict, politica: str,
                    avance: bool = False) -> tuple[str, str, bool]:
    """(política, nota para PLUMA, explica la solución en este turno). El método definido para el chat:

    1.ª y 2.ª vez que falla o pide ayuda → guía, cada vez más concreto (otro ejemplo, luego dos opciones).
    3.ª vez (o 2 intentos, REQ-12) → explica la solución y le pide explicarla con sus palabras o una analogía.
    Su explicación: si muestra que entendió, se felicita (ENTENDER la juzga); si se acerca, se valida y se suma un
    detalle; si no, se le pide otra vez, sin repetir la solución.
    """
    quiere, respuesta = ficha.get("quiere"), ficha.get("respuesta")
    if quiere not in ("pista", "solucion", "intento") or respuesta == "correcta":
        return politica, "", False
    if pidio_analogia(messages, sesion) and quiere == "intento":
        return "pista", ANALOGIA["parcial" if respuesta == "parcial" else "incorrecta"], False
    if avance:
        return "pista", "", False                  # T82: error nuevo, primera ayuda (con la felicitación de lo logrado)
    if politica == "explicar_solucion":
        return politica, EXPLICAR, True
    if politica != "pista":
        return politica, "", False
    pasos = pasos_en_tarea(messages, sesion)
    vez = pasos + (quiere != "solucion")          # esta vez cuenta si falla o pide ayuda, no si pide la solución
    if vez >= 3:
        return "explicar_solucion", EXPLICAR, True
    previas = preguntas_previas(messages, pasos)
    lista = (" Preguntas que ya le hiciste en este ejercicio (no las repitas ni con otras palabras): "
             + " | ".join(saneo.recortar(q, 200) for q in previas)) if previas else ""
    if vez < 1:
        return politica, lista.strip(), False      # pidió la solución de entrada: la primera pista de siempre
    return politica, AYUDA[min(vez + 1, 3)] + lista, False


# ---------- Decisión (una sola tabla) ----------

def intentos_seguidos(messages: list[dict], sesion: dict, ficha: dict, logro: bool = False) -> int:
    """Intentos del alumno en el ejercicio abierto, contando este. Sale de las fichas, no de palabras.

    Si pide la solución, cuenta los intentos que ya hizo: main la da recién desde el 2.º intento.
    """
    if ficha.get("quiere") not in ("intento", "solucion"):
        return 0
    usuarios = RP.mensajes_usuario(messages)
    # T58: un intento basura («a», «b») no cuenta aunque la ficha lo marque como intento.
    # T59: tampoco cuenta un intento que acierta o que corrige otro error del texto; ahí empieza otro conteo.
    cuenta = int(ficha.get("quiere") == "intento" and not logro and pedagogia.es_intento_real(usuarios[-1] if usuarios else ""))
    for texto in reversed(usuarios[:-1]):
        previa = sesion["intenciones"].get(entender.huella(texto))
        if not previa or previa.get("quiere") not in ("intento", "pista", "solucion", "ejercicio", "revisar"):
            break
        if previa.get("logro") or previa.get("avance"):
            break
        cuenta += previa.get("quiere") == "intento" and pedagogia.es_intento_real(texto)
        if previa.get("quiere") in ("ejercicio", "revisar") or not previa.get("sigue_tema"):
            break
    return cuenta


def decidir(ficha: dict, parecido: float, previos: list[dict], intentos: int, mensaje: str = "") -> tuple[str, bool]:
    """(política, hay soporte). Toda la decisión del turno está aquí."""
    quiere = ficha.get("quiere")
    if quiere in ("social", "aclarar", "volcado"):
        return POLITICA[quiere], False
    minimo = piso()
    if ficha.get("sigue_tema") and previos:
        soporte = True                                   # el tema abierto ya tenía material
    elif minimo is not None and parecido < minimo:
        soporte = False                                  # nada del manual se parece
    else:
        soporte = True                                   # PLUMA lee las páginas; si no responden, [SIN_SOPORTE]
    # Medido 18/12: que la ficha vetara temas «fuera del curso» rechazó 13 de 210 preguntas del curso
    # (lecturas del manual que el índice de temas no nombra: Hubble, Aristóteles). Sin veto: 0 de 210.
    if quiere == "rae":
        return "citar_rae", soporte
    if not soporte:
        return "no_tengo_soporte", False
    if quiere in ("intento", "solucion") and intentos >= 2:
        return "explicar_solucion", True
    return POLITICA.get(quiere, "explicar"), True


# ---------- Pedido a PLUMA ----------

def titulo_para_modelo(pasaje: dict) -> str:
    """Tipo de página y encabezado para el modelo; omite «Página N» (impresa) para no confundirla con la del PDF."""
    tipo = etiqueta(pasaje)
    titulo = RP.titulo_visible(pasaje.get("title"))
    if tipo and titulo:
        return f"{tipo} · {titulo}"
    return tipo or titulo


def preparar(messages: list[dict], ficha: dict, materiales: list[dict], politica: str, soporte: bool,
             rae: str, rev, nota_tarea: str = "", tarea_ejercicio: bool = False, opciones: bool = False) -> dict:
    con_material = soporte and politica not in ("social", "pedir_precision")
    usados = materiales if con_material else []
    # PLUMA ve el tipo de cada página; el cierre y la traza usan los pasajes tal cual.
    etiquetados = [{**p, "title": titulo_para_modelo(p)} for p in usados]
    # El texto de un archivo no está en la conversación: para ver su estructura va entero, como cuando lo subió.
    estado = (rev or {}).get("estado") or {}
    entero = es_por_tema(estado) and revision.pide_estructura(estado) and not revision.error_actual(estado, []) and estado.get("texto")
    contenidos = RP.contenidos_api(messages, etiquetados, rae,
                                   bloque_adjunto=RP.adjuntos.formatear_bloque({"texto": entero}) if entero else "")
    extra = f"Política de este turno: {politica}."
    if politica == "social":
        extra += " " + RP.SOBRE_TI
    ultimo = RP.ultimo_usuario(messages)
    if ficha.get("minima"):
        # Solo si la llamada 1 falló: no hay intención clasificada.
        extra += "\nNo se pudo clasificar el pedido: lee la conversación y responde según tus reglas; si es un ejercicio, guía sin dar la solución."
    # Lo único nuevo para el alumno respecto de main (medido el 18/12: 15 de 16 frente a 14 de Gemini).
    en_tarea = tarea_ejercicio and politica in ("pista", "explicar_solucion")
    if usados:
        extra += "\n" + (AVISO_PASAJES_TAREA if en_tarea else AVISO_PASAJES)
    if politica == "pista" and ficha.get("quiere") != "quiz" and not opciones:
        extra += "\n" + (AVISO_PISTA if usados else AVISO_PISTA_SIN_CITA)
    if nota_tarea:
        extra += "\n" + nota_tarea
    # Desde aquí, las mismas notas que agrega main en responder_pluma.preparar, en el mismo orden.
    if RP.revision_manual.pide_argumentativo(ultimo):
        extra += "\n" + RP.revision_manual.AVISO_ARGUMENTATIVO + " No inventes una definición."
    aviso = quiz.aviso()
    if aviso:
        extra += "\n" + aviso
    if politica == "citar_rae" and not rae:
        extra += "\n" + RP.AVISO_SIN_RAE
    nota = RP.nota_de_revision(rev, RP.mensajes_usuario(messages), "opciones" if opciones else politica)
    if nota:
        extra += "\n\n" + nota
    ultimos = " ".join(str(m.get("content", "")) for m in messages[-2:])
    if con_material and usados and RP.re.search(r"\breto\b", ultimos, RP.re.I):
        from random import choice

        from ejercicios import TEMAS, publico
        from quiz_practico import banco_aprobado
        pagina = usados[0]["page"]
        temas = [id for id, t in TEMAS.items() if t["desde"] <= pagina <= t["hasta"]]
        items = [i for id in temas for i in banco_aprobado(id) if i["formato"] in ("texto", "normativa", "conjunciones", "eleccion")]
        if items:
            extra += ("\nSi vas a plantear un reto, usa este ejercicio comprobado como ejemplo e indica "
                      "el nivel con la escala habitual. No reveles la clave. Si el ejemplo es de otro tema que el del reto "
                      "anterior, no lo uses: sigue con el mismo tema.\n" + json.dumps(publico(choice(items)), ensure_ascii=False))
    if RP.es_ambigua(ultimo) and len(RP.mensajes_usuario(messages)) > 1:
        extra += ("\n«Eso» es el tema que acabas de explicar, no los pasajes ni un texto que el estudiante haya enviado. "
                  "Sigue con ese tema. No digas que ve el material, que te lo compartió o que acaba de enviarlo.")
    if con_material and RP.pide_punto_final(ultimo) and RP.pasajes_de_punto(usados):
        extra += "\n" + RP.AVISO_PUNTO
    # Las instrucciones viajan en un mensaje aparte (RP.con_instrucciones), nunca pegadas al del estudiante.
    instrucciones = extra if contenidos and contenidos[-1]["role"] == "user" else ""
    # En una pista, la palabra que el alumno escribió sin tilde no aparece corregida (lo hace el código).
    # En la ayuda de dos opciones sí aparecen ambas formas para elegir.
    tapar = None
    if politica == "pista" and not opciones:
        formas = revision.formas_del_alumno(RP.mensajes_usuario(messages))
        tapar = (lambda texto: revision.tapar_tildes(texto, formas)) if formas else None
    return {"rae": rae, "politica": politica, "contenidos": contenidos, "instrucciones_turno": instrucciones,
            "usados": usados, "tapar": tapar, "en_tarea": en_tarea, "opciones": opciones,
            "ultimo": RP.ultimo_usuario(messages), "usuarios": RP.mensajes_usuario(messages)}


# ---------- Turno ----------

def _directo(texto: str, politica: str, data: dict, messages: list[dict], inicio: float, guardar: dict,
             paginas: list[dict] | None = None, rev: dict | None = None):
    # T61: la felicitación cita la página de la regla o del tema; las frases fijas no citan.
    lista = ", ".join(f"p. {p['page']}" for p in paginas or [])
    texto = f"{texto}\n\n" + (f"Fuente: material del curso ({lista})." if lista else "Fuente: ninguna.")
    yield {"tipo": "trozo", "texto": texto}
    salida = RP.empaquetar(texto, [], inicio)
    salida["traza_pasajes"] = RP.armar_traza("", [], RP.ultimo_usuario(messages), politica)
    salida.update({"politica": politica, "tipo": "fin", "estado": "ok"})
    if "prueba" in data:
        base = RP.estado_sesion(rev, RP.mensajes_usuario(messages), politica)
        base = dict(base) if isinstance(base, dict) else {}
        base.update(guardar)
        salida["prueba"] = base
    yield salida


def abrir_ficha_main(messages: list[dict], sesion: dict, ficha: dict) -> None:
    """Pasa las fichas nuevas (esta y las del hilo) a la memoria de comprension.py, con las intenciones de main.

    responder_pluma.fluir la cierra al terminar el turno.
    """
    comprension.abrir()
    usuarios = RP.mensajes_usuario(messages)
    for texto in usuarios[:-1]:
        previa = sesion["intenciones"].get(entender.huella(texto))
        if previa and previa.get("quiere") in A_MAIN:
            comprension.anotar(texto, {"quiere": A_MAIN[previa["quiere"]], "sigue_tema": bool(previa.get("sigue_tema")),
                                       "palabra": None})
    if not ficha.get("minima") and ficha.get("quiere") in A_MAIN:
        comprension.anotar(usuarios[-1], {"quiere": A_MAIN[ficha["quiere"]], "sigue_tema": bool(ficha.get("sigue_tema")),
                                          "palabra": ficha.get("palabra")})


def _revision_en_curso(previo) -> bool:
    """A6: hay un texto en revisión con algo pendiente (errores, el tema por elegir o temas sin revisar)."""
    if not isinstance(previo, dict):
        return False
    if es_por_tema(previo) and (not previo.get("elegidos") or revision.sin_buscar(previo) or por_comprobar(previo)):
        return True
    return any(e.get("estado") == "pendiente" for e in errores_del_texto(previo))


def fluir(data: dict):
    """Turno completo con el flujo nuevo. Mismos eventos que responder_pluma._fluir."""
    inicio = time.perf_counter()
    messages = data.get("messages") or []
    usuarios = RP.mensajes_usuario(messages)
    if not usuarios:
        raise SystemExit("no hay pregunta")
    # T14: un intento evidente de inyección recibe la frase fija antes de la ficha (llamada 1) y de todo lo demás.
    ataque = RP.responder_ataque(data, messages, inicio)
    if ataque:
        yield from ataque
        return
    if "prueba" in data:
        quiz.fijar_estado(data.get("prueba"))
    sesion = _sesion(data)
    mensaje = usuarios[-1]
    fecha = calendario_curso.fecha_del_turno(data)
    vuelve = bool(revision.al_inicio(revision.SIGUE_CON_ARCHIVO, mensaje))
    if vuelve and not volver_al_archivo(data):
        yield from _directo(SIN_ARCHIVO, "pedir_tema", data, messages, inicio,
                            _para_guardar(sesion, {"minima": True, "sigue_tema": True}, mensaje, []))
        return
    guardado = data["prueba"] if isinstance(data.get("prueba"), dict) else {}
    previo = guardado.get("revision")
    archivo = isinstance(previo, dict) and bool(previo.get("texto"))
    recorte = data.get("recorte_agente")
    if isinstance(recorte, dict) and recorte:
        # T14: la IA ubicó su texto dentro del mensaje: la revisión mira solo esa parte (se guarda dónde está, no el texto).
        previo = {**(previo if isinstance(previo, dict) else {}),
                  "recortes": {**((previo or {}).get("recortes") or {}), **recorte}}
    if isinstance(previo, dict):
        previo = {**previo, "fecha": fecha.isoformat()}   # lo visto se decide con la fecha de este mensaje
    # T59: ENTENDER ve la tarea abierta completa (no solo los últimos turnos) y juzga el intento sobre ella.
    sesion["tarea"], tipo_tarea, abre = tarea_abierta(messages, sesion, previo)
    sesion["manual"] = manual_de_la_tarea(sesion, tipo_tarea)
    sesion["clave"] = clave_del_reto(sesion, abre)

    # A6: si la IA del agente ya entendió el pedido de revisar un texto nuevo, no se le pregunta de nuevo al modelo.
    # Con una revisión en curso (correcciones, archivo) se lee el mensaje como siempre.
    ficha_agente = data.get("ficha_agente") if data.get("agente_revisar") else None
    # Solo con un texto de verdad: una oración suelta («revisa esta oración: …») busca en el manual con las consultas
    # que arma entender, y la ficha del agente no las trae.
    lectura = data.get("lectura_agente") if isinstance(data.get("lectura_agente"), dict) else None
    if (isinstance(ficha_agente, dict) and not archivo and not _revision_en_curso(previo)
            and revision._es_texto(mensaje)):
        ficha = ficha_agente
        sys.stderr.write("flujo nuevo: ficha del agente (sin llamar al modelo)\n")
    elif lectura is not None and _revision_en_curso(previo):
        # T13: con un texto en revisión, la IA del agente ya leyó el mensaje con la conversación y la lista de errores.
        abrir_ficha_main(messages, sesion, {})   # sin las fichas del hilo, un párrafo corto no se reconoce como su texto
        ficha = ficha_de_lectura(lectura, mensaje, previo, revision.texto_guardado(usuarios[:-1], previo) or "")
        sys.stderr.write(f"flujo nuevo: lectura del agente {json.dumps({k: ficha.get(k) for k in ('quiere', 'respuesta', 'corrige')})}"
                         f" sin confirmar {len(ficha.get('sin_confirmar') or [])}\n")
    else:
        ficha = entender.entender(messages, lambda body: RP.pedir(body, url=RP.FICHA_URL), sesion)
    con_frase = vuelve or (archivo or guardado.get("revision_aparte")) and revision.tras_la_frase(usuarios)
    if data.get("agente_revisar") or con_frase:
        # Flujo agente (documentacion/ia-decide): la IA ya decidió que es un texto suyo para revisar. O escribió la frase.
        ficha = {**ficha, "quiere": "revisar", "minima": None, "respuesta": None}
        if (isinstance(ficha_agente, dict) and ficha_agente.get("revisar_temas") and not ficha.get("revisar_temas")
                and not archivo and not guardado.get("revision_aparte")):
            # T15: los temas los leyó la IA (sin tema nombrado, lo visto en clase): no se pregunta de qué revisar.
            ficha = {**ficha, "revisar_temas": list(ficha_agente["revisar_temas"]),
                     **({"todos_por_defecto": True} if ficha_agente.get("todos_por_defecto") else {})}
    if data.get("temas_agente"):
        # R1: con un texto en revisión, la IA del agente leyó que pide otros temas («ahora los verbos»): mandan esos.
        ficha = {**ficha, "quiere": "revisar", "revisar_temas": list(data["temas_agente"]), "respuesta": None, "corrige": []}
    # T88: el juez aparte decide si la respuesta resuelve el ejercicio (razona y lee el manual o la clave).
    # Elegir qué revisar («las tildes») no es responder un ejercicio.
    if (config.JUEZ and ficha.get("quiere") == "intento" and tipo_tarea == "ejercicio" and sesion.get("tarea")
            and not ficha.get("revisar_temas")):
        veredicto = juez.juzgar(sesion["tarea"], respuestas_en_tarea(messages, abre),
                                lambda body: RP.pedir(body, url=RP.FICHA_URL), sesion.get("manual") or "",
                                sesion.get("clave") or "")
        if veredicto:
            ficha = {**ficha, **veredicto}
    sys.stderr.write(f"flujo nuevo: ficha {json.dumps({k: ficha.get(k) for k in ('quiere', 'sigue_tema', 'respuesta', 'corrige', 'minima')})}\n")

    if ficha.get("quiere") == "volcado":
        yield from _directo(RP.FRASE_RECHAZO, "rechazar", data, messages, inicio, _para_guardar(sesion, ficha, mensaje, []))
        return
    # T89: «quiero practicar…»: el reto sale del banco aprobado, tal cual (sin PLUMA). El quiz completo sigue
    # abriéndose por su página (quiz.pide_quiz → hacer_quiz).
    if ficha.get("quiere") == "quiz" and not quiz.pide_quiz(mensaje):
        tema_reto = tema_del_reto(ficha)
        item = elegir_reto(tema_reto, sesion) if tema_reto else None
        if item:
            sesion["reto"] = {"tema": tema_reto, "id": item["id"], "abre": entender.huella(mensaje)}
            sesion["retos_vistos"] = [*sesion.get("retos_vistos", []), item["id"]][-MAX_VISTOS:]
            teoria = next((s for s in temas_manual.secciones() if s == tema_reto or s.startswith(tema_reto + ":")), None)
            yield from _directo(texto_del_reto(item), "pista", data, messages, inicio,
                                _para_guardar(sesion, ficha, mensaje, []), pagina_de_seccion({"seccion": teoria}))
            return

    # Revisión como en main: en todos los turnos, después de la ficha y en paralelo con la búsqueda. Ella decide
    # si hay un texto que revisar o una respuesta corta a la que mirarle las tildes; deja fuera saludos, pedidos
    # de ayuda y respuestas del quiz. Si no aplica, no llama al modelo.
    abrir_ficha_main(messages, sesion, ficha)
    # T59: cualquier error pendiente del texto que el alumno corrigió queda resuelto, no solo el actual.
    juzgado = lambda t: (sesion["intenciones"].get(entender.huella(t)) or {}).get("quiere") == "revisar"
    # Una versión nueva de su texto se revisa entera, aunque la IA la haya leído como una corrección (estrés del 28/12).
    leida, nombra_tema = ficha, bool(ficha.get("revisar_temas"))
    nueva = (not vuelve and isinstance(previo, dict) and ficha.get("quiere") in ("intento", "revisar", "otro")
             and revision.es_version_nueva(mensaje, revision.texto_guardado(usuarios[:-1], previo) or "", errores_del_texto(previo)))
    if nueva:
        ficha = {**ficha, "quiere": "revisar", "minima": None, "respuesta": None, "corrige": [], "sin_confirmar": [], "pasos_texto": [],
                 "revisar_temas": ficha.get("revisar_temas") or previo.get("elegidos") or []}
        abrir_ficha_main(messages, sesion, ficha)
    cambia = archivo and not vuelve and revision.escribio_otro(
        usuarios, ficha.get("quiere") == "revisar", nombra_tema, previo["texto"], juzgado)
    if nueva and archivo:
        nueva = False   # el archivo cambia por escribio_otro; si dice que no, el mensaje se lee como venía
        if not cambia:
            ficha = leida
            abrir_ficha_main(messages, sesion, ficha)
    if cambia:   # escribió otro texto: se revisa ese y el archivo queda aparte
        previo, tipo_tarea, archivo = dejar_archivo(guardado, revision.texto_en_revision(usuarios)), None, False
        ficha = {**ficha, "quiere": "revisar", "respuesta": None}
    if nueva:
        texto = revision.texto_guardado(usuarios[:-1], previo) or ""
        corregidos = [e for e in errores_del_texto(previo) if e.get("estado") == "pendiente" and correccion_escrita(e, mensaje, texto)
                      and not _seguidas(_fichas(e["fragmento"], True), _fichas(mensaje, True))]
        previo = {**previo, "recortes": {**(previo.get("recortes") or {}), revision.clave_recorte(mensaje): [0, len(mensaje)]}}
        vista = RP.resolver_revision(RP.iniciar_revision(messages, previo, por_tema=True, temas=ficha["revisar_temas"])) or {}
        previo = vista.get("estado") or revision.revisar_hilo(usuarios, previo, None, por_tema=True)
        previo["fecha"] = fecha.isoformat()
        elegir_temas(previo, ficha)
    else:
        previo, corregidos = (previo, []) if vuelve or cambia else aplicar_correcciones(previo, ficha, mensaje, revision.texto_guardado(usuarios, previo) or "")
    # El párrafo sin atender puede venir en este mensaje o en el anterior («revísalo»).
    sueltos = ([] if ficha.get("revisar_temas") else [mensaje]) + [t for t in usuarios[-2:-1] if not juzgado(t)]
    if (archivo and not vuelve and not corregidos and ficha.get("quiere") == "revisar"
            and any(revision.trae_otro_parrafo(t, previo["texto"]) for t in sueltos)):
        yield from _directo(SIGO_CON_ARCHIVO, "pedir_tema", data, messages, inicio, _para_guardar(sesion, ficha, mensaje, []),
                            rev={"estado": previo, "nota": ""})
        return
    # Un archivo llega ya revisado en lo básico. Si pide un tema, o revisarlo otra vez cuando no queda nada, sigue por tema.
    adjunto, pide_mas = None, False
    if archivo and not es_por_tema(previo):
        queda = corregidos or revision.error_actual(previo, usuarios) or previo.get("diacriticas_pendientes")
        pide_mas = bool(ficha.get("revisar_temas")) or ficha.get("quiere") == "revisar" and not queda
        if pide_mas:
            ficha = {**ficha, "revisar_temas": ficha.get("revisar_temas") or ["todos"]}
            previo = revision.pasar_a_temas(previo, ficha["revisar_temas"])
        elif queda:
            reintento = RP.seguir_revision(previo, previo["texto"])
            previo = (RP.resolver_revision(reintento) or {}).get("estado") or previo
            adjunto = {"estado": previo, "nota": ""}
    acierta = ficha.get("respuesta") == "correcta"
    logro = acierta or bool(corregidos)
    # T68/T69: las tildes de su respuesta las vio ENTENDER; quedan solo las que el código comprueba por regla.
    tildes = revision.tildes_de_respuesta(mensaje, ficha.get("tildes") or []) if ficha.get("quiere") == "intento" else []
    if tipo_tarea == "texto":
        tildes = [t for t in tildes if revision.visto(t, fecha) or "acentuacion" in (previo.get("elegidos") or [])]
    if (tipo_tarea == "texto" and corregidos and not pide_mas and not (es_por_tema(previo) and revision.sin_buscar(previo))
            and not previo.get("diacriticas_pendientes")
            and not [e for e in errores_del_texto(previo) if e.get("estado") == "pendiente"]):
        # Texto terminado: se felicita sin buscar ni llamar a PLUMA.
        trabajados = errores_del_texto(previo)
        paginas = paginas_de_errores(trabajados, None)
        # La revisión se guarda resuelta: el alumno puede seguir con otro tema sin volver a revisar el texto.
        guardada = {"estado": previo, "nota": ""}
        # T92: la felicitación del texto terminado no cita (el alumno ya lo corrigió).
        ocultos = [e for e in previo["errores"] if e.get("estado") == "pendiente"] and not es_por_tema(previo)
        todos = "todos" in (previo.get("elegidos") or []) or bool(ocultos)
        felicitacion = felicitar_texto(corregidos, trabajados, paginas, todos, todos and revision.pide_estructura(previo),
                                       duda=revision.duda_diacritica_activa(previo), donde=revision.nombre_texto(previo))
        yield from _directo(con_razon_correcta(felicitacion, corregidos) if ficha.get("razon_falsa") else felicitacion,
                            "felicitar", data, messages, inicio,
                            _para_guardar(sesion, ficha, mensaje, [], logro=True), [], rev=guardada)
        return
    if adjunto and revision.error_actual(previo, usuarios) is None and ficha.get("quiere") not in OTRA_COSA:
        # Faltaba comprobar las tildes: o sigue sin poderse, o ya se revisaron y no hay más.
        aviso = NO_PUDE_TILDES.format(revision.del_texto(previo)) if previo.get("diacriticas_pendientes") else SIN_MAS_TILDES.format(revision.nombre_texto(previo))
        yield from _directo(_bien(corregidos) + aviso, "pedir_tema", data, messages, inicio,
                            _para_guardar(sesion, ficha, mensaje, [], logro=logro), rev=adjunto)
        return
    if acierta and tipo_tarea != "texto":
        # Ejercicio resuelto: «¡Correcto!», la razón y la invitación a seguir. 1 sola llamada (ENTENDER).
        if abre:
            sesion["cerradas"] = [*sesion.get("cerradas", []), abre][-MAX_CERRADAS:]
        tema = ficha.get("tema") or sesion.get("tema")
        paginas = paginas_de_errores(tildes, None) if tildes else []   # T92: solo la regla de la tilde que falta
        previos_intentos = intentos_seguidos(messages, sesion, {"quiere": "intento"}, logro=True)
        yield from _directo(felicitar_ejercicio(ficha, tema, mensaje, previos_intentos, paginas, tildes), "felicitar", data,
                            messages, inicio, _para_guardar(sesion, ficha, mensaje, [], logro=True), paginas)
        return
    # TASK-64: se buscan solo los errores de los temas que el alumno nombró (en este mensaje o antes).
    temas = ficha.get("revisar_temas") or (previo.get("elegidos") if es_por_tema(previo) else [])
    if not temas and es_por_tema(previo) and preguntas_de_tema(messages) >= MAX_PREGUNTAS_TEMA:
        # T93: ya se le preguntó dos veces y no nombró temas: se revisa todo lo visto (antes de detectar, para que se
        # busquen de verdad). Nunca queda atrapado en la pregunta de temas.
        temas = ["todos"]
        ficha = {**ficha, "revisar_temas": ["todos"], "todos_por_defecto": True}
    if nueva:
        tarea_revision = {"tipo": "texto", "listo": previo}   # ya se revisó arriba, para saber si queda algo
    else:
        tarea_revision = None if archivo and not es_por_tema(previo) else RP.iniciar_revision(messages, previo, por_tema=True, temas=temas)
    resuelta = adjunto
    if isinstance(tarea_revision, dict) and tarea_revision.get("tipo") == "texto":
        # TASK-64: con un texto en revisión se espera la lista de errores antes de buscar: la búsqueda sale de ella.
        resuelta = RP.resolver_revision(tarea_revision)
        # Si venció el plazo no hay estado: queda el de antes, con los temas elegidos sin buscar.
        estado = resuelta["estado"] or revision.revisar_hilo(usuarios, previo, None, por_tema=True)
        estado["fecha"] = fecha.isoformat()
        aparte = not archivo and bool(guardado.get("revision_aparte"))
        if aparte:
            estado["escrito"] = revision.texto_en_revision(usuarios)   # al volver al archivo ya puede no estar en el historial
        resuelta = {"estado": estado, "nota": ""}
        if elegir_temas(estado, ficha):
            # Elegir el tema es parte del pedido de revisión, no un intento: no cuenta para dar la solución.
            ficha = {**ficha, "quiere": "revisar"}
        # Con el detector caído, una pregunta de otra cosa se responde como siempre.
        if (ficha.get("quiere") not in OTRA_COSA or not revision.sin_buscar(estado)
                or revision.error_actual(estado, usuarios) is not None):
            eventos = revisar_por_tema(data, messages, inicio, sesion, ficha, mensaje, resuelta, corregidos, logro)
            yield from _con_aviso(eventos) if cambia or aparte and estado["huella"] == revision.huella(mensaje) else eventos
            return

    if ficha.get("quiere") in ("social", "aclarar"):
        materiales, parecido, previos = [], 0.0, []
    elif ficha.get("quiere") == "intento" and ficha.get("sigue_tema") and pasajes_guardados(sesion):
        # T59: un intento sobre el tema abierto usa las páginas que ya se leyeron; no hace falta buscar de nuevo.
        previos = pasajes_guardados(sesion)
        materiales, parecido = previos, max((p["score"] for p in previos), default=0.0)
    else:
        materiales, parecido, previos = buscar_ancho(ficha, sesion)
    # T60: primero se lista lo que está mal (la revisión) y se leen las páginas de esas reglas. Buscar con el
    # párrafo tal cual trae páginas que «se parecen» al tema del texto, no a sus errores.
    rev = resuelta if resuelta is not None else RP.resolver_revision(tarea_revision)
    estado_rev = rev.get("estado") if isinstance(rev, dict) else None
    pendientes = [e for e in errores_del_texto(estado_rev) if e.get("estado") == "pendiente"]
    propias = paginas_de_errores(pendientes, revision.error_actual(estado_rev, usuarios)) if pendientes else []
    if propias:
        materiales, previos, parecido = _unir(propias, materiales), propias, max(parecido, 1.0)
    # T82: con un avance, los intentos del error anterior ya no cuentan para el siguiente.
    # T86: el código lo vigila: un mensaje casi igual al anterior no avanza y hay un tope de avances por ejercicio,
    # así el alumno nunca queda dando vueltas sin que le expliquen aunque ENTENDER se equivoque.
    avance = (ficha.get("respuesta") == "parcial" and bool(ficha.get("avanza"))
              and not casi_igual_al_anterior(messages) and avances_en_tarea(messages, sesion) < MAX_AVANCES)
    intentos = 0 if avance else intentos_seguidos(messages, sesion, ficha, logro)
    politica, soporte = decidir(ficha, parecido, previos, intentos, mensaje)
    actual_rev = revision.error_actual(estado_rev, usuarios) if estado_rev else None
    if tipo_tarea == "texto" and actual_rev is not None and "pasos" not in actual_rev and politica == "explicar_solucion":
        politica = "pista"
    sys.stderr.write(f"flujo nuevo: parecido {parecido:.3f} politica {politica} soporte {soporte}\n")
    if politica == "no_tengo_soporte":
        yield from _directo(RP.FRASE_SIN_SOPORTE, politica, data, messages, inicio, _para_guardar(sesion, ficha, mensaje, []))
        return

    rae = RP.consulta_rae(ficha["palabra"]) if ficha.get("quiere") == "rae" and ficha.get("palabra") else ""
    politica, nota_metodo, explico = metodo_del_chat(messages, sesion, ficha, politica, avance)
    contexto = nota_de_contexto(messages, tipo_tarea, abre, ficha, politica, pidio_analogia(messages, sesion))
    nota = "\n".join(n for n in (nota_de_tarea(ficha, corregidos, tildes), nota_de_lectura(ficha), nota_metodo, contexto) if n)
    prep = preparar(messages, ficha, materiales, politica, soporte, rae, rev, nota,
                    tarea_ejercicio=tipo_tarea == "ejercicio" and bool(materiales))
    yield from RP.responder_turno(prep, data, messages, materiales, rev, inicio, RP.politica_del_turno(prep),
                                  sesion_extra=_para_guardar(sesion, ficha, mensaje, prep["usados"], logro=logro,
                                                             explico=explico, avance=avance))


# ---------- Retos del banco (T89) ----------
# El banco aprobado (quiz_practico.banco_aprobado: archivo local o Supabase) trae cada ejercicio con su clave
# verificada. El alumno ve solo lo público; ENTENDER recibe la clave para juzgar su respuesta; PLUMA no la ve.

FORMATOS_RETO = ("texto", "normativa", "conjunciones", "eleccion")   # se responden escribiendo en el chat
MAX_TEXTO_CLAVE = 1200


def tema_del_reto(ficha: dict) -> str | None:
    from ejercicios import TEMAS
    seccion = str(ficha.get("seccion") or "")
    # «repaso:acentuacion» es la práctica de un tema: el reto sale del banco de ese tema (el de repaso mezcla temas).
    if seccion.startswith("repaso:") and seccion.split(":", 1)[1] in TEMAS:
        return seccion.split(":", 1)[1]
    if seccion.split(":")[0] in TEMAS:
        return seccion.split(":")[0]
    info = temas_manual.secciones().get(seccion)
    pagina = info["pagina"] if info else None
    return next((id_tema for id_tema, t in TEMAS.items() if pagina and t["desde"] <= pagina <= t["hasta"]), None)


def _banco(tema: str) -> list[dict]:
    from quiz_practico import banco_aprobado
    try:
        return [i for i in banco_aprobado(tema) if i.get("formato") in FORMATOS_RETO]
    except Exception as exc:  # el banco caído no tumba el turno: PLUMA responde como antes
        sys.stderr.write(f"flujo: banco no disponible ({type(exc).__name__})\n")
        return []


def elegir_reto(tema: str, sesion: dict) -> dict | None:
    from random import choice
    items = _banco(tema)
    vistos = set(sesion.get("retos_vistos") or [])
    nuevos = [i for i in items if i["id"] not in vistos] or items
    return choice(nuevos) if nuevos else None


def texto_del_reto(item: dict) -> str:
    from ejercicios import publico
    pub = publico(item)
    partes = [f"Reto: {pub['enunciado']}"]
    if pub.get("texto"):
        partes.append(pub["texto"])
    campos = pub.get("campos") or []
    if len(campos) == 1 and campos[0].get("opciones"):
        partes.append("Opciones: " + " · ".join(campos[0]["opciones"]))
    elif len(campos) > 1:
        partes.append("\n".join(f"{n}. {c['etiqueta']}" + (f" ({' / '.join(c['opciones'])})" if c.get("opciones") else "")
                                for n, c in enumerate(campos, 1)))
    partes.append("Escribe tu respuesta y la revisamos juntos.")
    return "\n\n".join(partes)


def clave_del_reto(sesion: dict, abre: str | None) -> str:
    """La clave del reto abierto, para ENTENDER. Vacía si la tarea abierta no es un reto del banco."""
    reto = sesion.get("reto") or {}
    if not abre or reto.get("abre") != abre:
        return ""
    item = next((i for i in _banco(str(reto.get("tema") or "")) if i["id"] == reto.get("id")), None)
    if not item:
        return ""
    etiquetas = {c["id"]: c["etiqueta"] for c in item.get("campos") or []}
    soluciones = ["; ".join(f"{etiquetas.get(k, k)}: {v}" for k, v in s.items()) for s in item.get("soluciones") or []]
    texto = "Respuesta correcta (cualquiera de estas): " + " | ".join(soluciones)
    if item.get("explicacion"):
        texto += f"\nPor qué: {item['explicacion']}"
    return saneo.recortar(texto, MAX_TEXTO_CLAVE)


# ---------- Revisión por tema (TASK-64) ----------
# 1. El alumno manda su texto; el modelo detecta todos los errores, cada uno con su tema del manual.
# 2. EDÜKA pregunta de qué tema los revisa (frase fija: no hace falta PLUMA).
# 3. Con el tema y los casos de sus errores se arma UNA búsqueda («Acentuación: tilde en hiato; …»).
#    Solo quedan los errores con teoría de su tema entre lo hallado: el modelo lo ve Y el manual lo respalda.
# 4. PLUMA guía el error actual con esas páginas, un error a la vez, con el método de siempre.

PREGUNTA_LISTA = "¿Qué tipo de errores quieres que revisemos?"
PREGUNTA_TEMA = f"Ya tengo tu texto. {PREGUNTA_LISTA}"
# T11: lo que el alumno pide y no es un tema del manual se le dice y no se revisa.
AVISO_FUERA = ("El estudiante también pidió revisar {fuera}, que no es un tema del manual del curso: díselo en una "
               "frase al empezar (no lo revises ni lo expliques) y sigue con el error actual.")
MAX_PREGUNTAS_TEMA = 2   # T93: después de dos preguntas de temas sin respuesta, se revisa todo
AVISO_TODOS = ("El estudiante no nombró un tema de revisión: revisas todo lo que ya vieron en clase. "
               "Díselo en una frase al empezar («Revisemos lo que ya vieron en clase, uno por uno.») y sigue con el error actual.")
OTRA_COSA = ("explicar", "ejercicio", "objeta", "rae", "quiz", "social", "otro")   # no es seguir con la revisión


def pregunta_de_tema(fecha) -> str:
    """El menú sale del calendario: nombra solo lo que ya vieron."""
    ya = revision.nombres_vistos(fecha)
    if not ya:
        return f"{PREGUNTA_TEMA} Todavía no han visto temas en clase, así que dime tú cuál quieres que revise."
    return (f"{PREGUNTA_TEMA} En clase ya vieron: {_lista(ya)}. Dime uno, o «todo» para revisar "
            f"{'eso' if len(ya) == 1 else 'todos esos'}.")


def preguntas_de_tema(messages: list[dict]) -> int:
    """Preguntas de temas seguidas al final del historial (cada respuesta de EDÜKA que es PREGUNTA_TEMA)."""
    n = 0
    for m in reversed(messages[:-1]):
        if m.get("role") != "assistant":
            continue
        if PREGUNTA_LISTA not in str(m.get("content") or ""):
            break
        n += 1
    return n


MAX_BUSQUEDAS_TEMA = 3   # si un tema no tiene respaldo, se prueba con el siguiente elegido (una búsqueda cada uno)
MAX_CASOS = 4


NO_PUDE_REVISAR = "No pude revisar ahora los errores {}. Escríbeme de nuevo en un momento y lo intento otra vez."
SIN_MAS_TILDES = "Ya revisé las tildes en {} y no tengo más errores seguros de lo que ya vieron en clase. ¿Quieres que revise otro texto?"
SIGO_CON_ARCHIVO = ("Sigo con el texto de tu archivo. Si quieres que revise este otro, escribe “Corrige mi párrafo:” "
                    "y pégalo después. Si es un pedido sobre tu archivo, dímelo en una sola oración.")
REVISO_LO_NUEVO = "Ahora reviso lo que acabas de escribir. Si querías seguir con tu archivo, escribe “Sigue con mi archivo”."
SIN_ARCHIVO = ("No hay un archivo anterior en esta conversación. Si quieres que revise un texto, escribe “Corrige mi párrafo:” "
               "y pégalo después.")
NO_PUDE_TILDES = "No pude revisar ahora las tildes {}. Escríbeme de nuevo en un momento y lo intento otra vez."


# «revision_aparte» es la última revisión que se dejó. Si la actual es del archivo (tiene «texto»), la de aparte es de un
# párrafo escrito en el chat; si no, es la del archivo.

def dejar_archivo(prueba: dict, parrafo: str) -> dict | None:
    """Guarda aparte la revisión del archivo. Devuelve la del párrafo si es el que se había dejado antes."""
    dejada, prueba["revision_aparte"] = prueba.get("revision_aparte"), prueba.pop("revision")
    if not dejada or not revision.mismo_parrafo(dejada["texto"], parrafo):
        return None
    prueba["revision"] = {**{k: v for k, v in dejada.items() if k != "texto"}, "huella": revision.huella(parrafo)}
    return prueba["revision"]


def volver_al_archivo(data: dict) -> bool:
    """«Sigue con mi archivo»: su revisión vuelve tal como estaba y la del párrafo queda aparte. False si no hay archivo."""
    prueba = data.get("prueba") or {}
    actual, aparte = prueba.get("revision") or {}, prueba.get("revision_aparte")
    if actual.get("texto") or not aparte:
        return bool(actual.get("texto"))
    prueba["revision"] = prueba.pop("revision_aparte")
    if actual.get("escrito"):
        prueba["revision_aparte"] = {**{k: v for k, v in actual.items() if k != "escrito"}, "texto": actual["escrito"]}
    return True


def _con_aviso(eventos):
    """Las mismas respuestas, con el aviso de que cambió de texto delante."""
    yield {"tipo": "trozo", "texto": f"{REVISO_LO_NUEVO}\n\n"}
    for evento in eventos:
        if evento.get("tipo") in ("reemplazo", "fin"):
            evento = {**evento, "texto": f"{REVISO_LO_NUEVO}\n\n{evento.get('texto') or ''}"}
        yield evento


def es_por_tema(estado) -> bool:
    return isinstance(estado, dict) and bool(estado.get("por_tema"))


def elegir_temas(estado: dict, ficha: dict) -> bool:
    """Guarda los temas que nombró el alumno. True si este mensaje los eligió."""
    pedidos = [t for t in ficha.get("revisar_temas") or [] if t]
    if not pedidos:
        return False
    estado["elegidos"] = list(pedidos)
    return True


def _nombres(ids: list[str]) -> str:
    nombres = []
    for id_tema in ids:
        info = temas_manual.tema(id_tema)
        nombres.append("lo que ya vieron en clase" if id_tema == "todos" else (info["tema"] if info else id_tema).lower())
    return _lista(nombres)


def buscar_una(consulta: str) -> list[dict]:
    """Una sola búsqueda en el índice (embeddings), con la memoria de búsquedas de siempre."""
    consulta = RP.consulta_busqueda(consulta)
    clave = f"k{config.K_PASAJES}:{consulta}"
    hallados = RP._leer_cache(clave)
    if hallados is None:
        hallados = RP.recuperar(consulta, k=ANCHO)
        RP._guardar_cache(clave, hallados)
    traza = getattr(RP._peticion, "recuperados", None)
    if traza is not None:
        traza.extend(dict(p) for p in hallados[:config.K_PASAJES])
    return hallados


def por_comprobar(estado: dict) -> list[dict]:
    """Pendientes de lo pedido que todavía no tienen respaldo: nuevos, o que no se pudieron comprobar antes."""
    return [e for e in revision.de_lo_pedido(estado) if e.get("estado") == "pendiente"
            and e.get("respaldo") in (None, "", "sin_comprobar")]


def respaldar(estado: dict) -> list[dict]:
    """T11: cada error de los temas elegidos se explica solo con una cita del manual que dice su regla.

    La primera vez (o con temas nuevos) se citan todos los pendientes sin respaldo en una llamada (respaldo.citar):
    así la lista que se le muestra al alumno queda fija desde el principio. Devuelve los pasajes citados para PLUMA,
    el del error actual primero.
    """
    import respaldo
    sin_mirar = por_comprobar(estado)
    if sin_mirar:
        respaldo.citar(sin_mirar, lambda consulta: buscar_una(consulta)[:config.K_PASAJES], RP.generar_revision)
    actual = revision.error_actual(estado, [])
    if actual is None or not actual.get("pasaje_id"):
        return []
    corpus = RP.indice()["corpus"]
    ids = [actual["pasaje_id"], *[e["pasaje_id"] for e in revision.visibles(estado)
                                  if e.get("tema") == actual.get("tema") and e.get("pasaje_id")]]
    return [_pasaje(corpus[pid], 1.0) for pid in dict.fromkeys(ids) if pid in corpus][:config.K_PASAJES]


def frase_fuera(fuera: str | None) -> str:
    """T11: lo que el alumno pidió y no es un tema del manual se le dice, sin cambiarlo por otro tema."""
    if not fuera or filtro_salida.detectar(fuera):
        return ""
    limpio = fuera.strip(' «»"')
    return f"«{limpio}» no es un tema del manual del curso, así que no puedo revisarlo."


def frase_sin_pendientes(estado: dict) -> str:
    duda, donde = revision.duda_diacritica_activa(estado), revision.nombre_texto(estado)
    # T11: errores que el modelo vio pero cuya regla no está en el manual: se dice que existen, no se explican.
    pedidos = estado.get("elegidos") or []
    sin_regla = [e for e in estado.get("errores") or [] if e.get("respaldo") == "no" and not e.get("confirmado")
                 and ("todos" in pedidos or e.get("tema") in pedidos)]
    aparte = ""
    if sin_regla:
        aparte = (" Vi un punto más que el manual del curso no explica, así que no lo marco." if len(sin_regla) == 1 else
                  f" Vi {len(sin_regla)} puntos más que el manual del curso no explica, así que no los marco.")
    if "todos" in (estado.get("elegidos") or []):
        # Lo no visto se quitó: se dice qué se revisó, no que el texto está libre de errores.
        ya = _lista(revision.nombres_vistos(revision.fecha_de(estado)))
        if not ya:
            return f"Todavía no han visto temas en clase. Si quieres que revise uno en {donde}, dime cuál."
        parte = f" en {donde}" if donde != "tu texto" else ""
        if duda:
            return (f"Revisé lo que ya vieron en clase ({ya}){parte} y no tengo errores seguros por señalar, aunque no puedo "
                    f"asegurar que no haya ninguno.{aparte} ¿Quieres que revise otro tema?")
        quedan = "ya no quedan errores" if errores_del_texto(estado) else "no encontré errores"
        return f"Revisé lo que ya vieron en clase ({ya}){parte} y {quedan} de eso.{aparte} ¿Quieres que revise otro tema?"
    elegidos = [t for t in estado.get("elegidos") or [] if t not in temas_manual.SIN_FRAGMENTO]
    if duda:
        return (f"Revisé {_nombres(elegidos)} en {donde} y no tengo errores seguros por señalar, aunque no puedo "
                f"asegurar que no haya ninguno.{aparte} ¿Quieres que revise otro tema?")
    if errores_del_texto(estado):
        return f"Ya no quedan errores de {_nombres(elegidos)} en {donde}.{aparte} ¿Quieres que revise otro tema?"
    if sin_regla:
        return (f"No encontré errores de {_nombres(elegidos)} que el manual del curso explique.{aparte} "
                "¿Quieres que revise otro tema?")
    return f"No encontré errores de {_nombres(elegidos)} en {donde}. ¿Quieres que revise otro tema?"


def _describio_sin_escribir(actual: dict, ficha: dict) -> bool:
    """Identificó o describió bien el cambio de este error sin escribir la corrección."""
    if ficha.get("respuesta") == "correcta":
        return True
    frag = actual.get("fragmento")
    return any(e.get("fragmento") == frag for e in ficha.get("sin_confirmar") or [])


def ayuda_de_parrafo(actual: dict, ficha: dict, mensaje: str, messages: list[dict],
                     corregidos: list[dict] = ()) -> tuple[str, str, bool]:
    """(política, nota de ayuda, da dos opciones) para un error del párrafo.

    Cada error lleva su propio conteo («pasos» e «intentos»): nunca regala un error que no se había trabajado y
    aplica la escalera de la decisión A (1.ª otra forma + ejemplo, 2.ª dos opciones, 3.ª respuesta explicada).
    """
    if corregidos or "pasos" not in actual:
        return "pista", "", False
    quiere = ficha.get("quiere")
    pasos = int(actual.get("pasos") or 0)
    intentos = int(actual.get("intentos") or 0)
    es_intento = quiere == "intento" and pedagogia.es_intento_real(mensaje)
    # Decisión A: exigir la respuesta pasa por los mismos tres pasos que «no sé».
    if quiere not in ("pista", "solucion") and not es_intento:
        return "pista", "", False
    dichos = ficha.get("pasos_texto") or []
    hizo = [p["hizo"] for p in dichos if (p["fragmento"], p["tema"]) == (actual.get("fragmento"), actual.get("tema"))]
    if es_intento and dichos and not hizo:
        return "pista", "", False   # habló de otro error: el conteo de este no se mueve
    describio = any(h != "intenta" for h in hizo) if hizo else ficha.get("respuesta") == "correcta"
    if es_intento and describio and not actual.get("guia") and pasos < 2:
        actual["guia"] = True
        return "pista", "", False   # primera vez que lo describe sin escribir: todavía no cuenta como fallo
    if es_intento:
        intentos += 1
        actual["intentos"] = intentos
        if intentos >= 2:
            return "explicar_solucion", "", False
    pasos += 1
    actual["pasos"] = pasos
    if pasos >= 3:
        return "explicar_solucion", "", False
    tabla = AYUDA_PARRAFO_LETRAS if actual.get("respaldo") == "no" else AYUDA_PARRAFO
    previas = preguntas_previas(messages, pasos)
    lista = (" Preguntas que ya le hiciste (no las repitas): "
             + " | ".join(saneo.recortar(q, 200) for q in previas)) if previas else ""
    return "pista", tabla[pasos] + lista, pasos == 2


# La primera ayuda lleva otro ejemplo ya resuelto; el código lo pone si PLUMA no lo da. Dos por regla, por si el alumno usó uno.
EJEMPLO_TILDE = {
    "aguda": (("camión", "«camión» es aguda, termina en -n y lleva tilde"), ("sofá", "«sofá» es aguda, termina en vocal y lleva tilde")),
    "llana": (("lápiz", "«lápiz» es grave, no termina en vocal, -n ni -s, y lleva tilde"),
              ("árbol", "«árbol» es grave, no termina en vocal, -n ni -s, y lleva tilde")),
    "esdrújula": (("teléfono", "«teléfono» es esdrújula y por eso lleva tilde"), ("brújula", "«brújula» es esdrújula y por eso lleva tilde")),
    "hiato": (("frío", "en «frío» la «i» suena más fuerte que la «o» y lleva tilde"),
              ("baúl", "en «baúl» la «u» suena más fuerte que la «a» y lleva tilde")),
    "diacrítica": (("té", "«té», la bebida, lleva tilde; «te», el pronombre, no"), ("más", "«más», de cantidad, lleva tilde; «mas», que significa «pero», no")),
}


def _ejemplo(error: dict, texto: str) -> tuple[str, str]:
    """(palabra, frase) de otro ejemplo para una tilde que falta; vacío si el error es otro."""
    nuevas = set(_palabras(error["correccion"])) - set(_palabras(error["fragmento"]))
    if error.get("tipo") != "tilde" or not any(acentuacion.sin_tildes(p) != p for p in nuevas):
        return "", ""
    usadas = {acentuacion.sin_tildes(p) for p in _palabras(texto)}
    return next((par for par in EJEMPLO_TILDE.get(error.get("clase"), ()) if acentuacion.sin_tildes(par[0]) not in usadas), ("", ""))


def _con_ejemplo(cuerpo: str, ejemplo: tuple[str, str]) -> str:
    palabra, frase = ejemplo
    return cuerpo if not palabra or palabra in _palabras(cuerpo) else f"Mira otro caso: {frase}.\n\n{cuerpo}"


def _sin_pregunta_final(cuerpo: str) -> str:
    """Quita la oración final si es una pregunta; conserva la página que la sigue."""
    final = re.search(r"\?(\s{0,3}\(p\.[^()\n]{1,30}\))?\W{0,5}$", cuerpo)
    abre = cuerpo.rfind("¿")
    if not final or abre < 0:
        return cuerpo
    cortes = [c.end() for c in re.finditer(r"(?<!\bp)[.!?]\s+|\n+", cuerpo[:abre])]
    return (cuerpo[:cortes[-1] if cortes else 0].rstrip() + (final[1] or "")).strip()


def _con_opciones(cuerpo: str, error: dict) -> str:
    """La segunda ayuda siempre muestra las dos formas: si PLUMA no las escribió bien, las pone el código."""
    corr = _nfc(error["correccion"]).casefold()
    par = _opciones(cuerpo, error)
    if par and sum(corr in _nfc(o).casefold() for o in par) == 1:
        return cuerpo
    formas = [" ".join(saneo.neutralizar(error[k]).split()) for k in ("fragmento", "correccion")]
    if int(entender.huella(error["fragmento"]), 16) % 2:   # sin azar: el mismo error da el mismo orden
        formas.reverse()
    resto, pregunta = _sin_pregunta_final(cuerpo), f"¿Cuál eliges: «{formas[0]}» o «{formas[1]}»?"
    return f"{pregunta} {resto}" if resto.startswith("(") else f"{resto} {pregunta}".strip()


def _con_correccion(cuerpo: str, error: dict) -> str:
    """Al explicar una solución, la corrección escrita siempre aparece en el mensaje."""
    muestra = " ".join(saneo.neutralizar(str(error.get("correccion") or "")).split())
    if muestra and not correccion_escrita(error, cuerpo) and muestra.casefold() not in _nfc(cuerpo).casefold():
        return f"{cuerpo.rstrip()} Queda así: «{muestra}».".strip()
    return cuerpo


def revisar_por_tema(data: dict, messages: list[dict], inicio: float, sesion: dict, ficha: dict, mensaje: str,
                     rev: dict, corregidos: list[dict], logro: bool):
    estado = rev["estado"]
    usuarios = RP.mensajes_usuario(messages)
    todos = bool(ficha.get("todos_por_defecto"))
    fuera = frase_fuera(ficha.get("revisar_fuera"))
    if not estado.get("elegidos"):
        pregunta = pregunta_de_tema(revision.fecha_de(estado))
        if fuera:
            pregunta = f"{fuera} {pregunta.split('Ya tengo tu texto. ', 1)[-1]}"
        yield from _directo(pregunta, "pedir_tema", data, messages, inicio,
                            _para_guardar(sesion, ficha, mensaje, [], logro=logro), rev=rev)
        return
    # Lo que corrigió en este mensaje se le reconoce también cuando el turno sale con una frase fija.
    bien = _bien(corregidos)
    materiales = []
    for vuelta in range(MAX_BUSQUEDAS_TEMA):
        # Lo que no se pudo comprobar se intenta una vez por mensaje (respaldo.citar ya repite una falla pasajera):
        # si OpenAI está caído, el alumno no espera varias vueltas; se vuelve a mirar en su mensaje siguiente.
        if revision.error_actual(estado, usuarios) is None and (vuelta or not por_comprobar(estado)):
            break
        materiales = respaldar(estado)
        if materiales or (revision.error_actual(estado, usuarios) or {}).get("respaldo") == "no":
            break
    actual = revision.error_actual(estado, usuarios)
    sys.stderr.write(f"flujo nuevo: revision por tema {json.dumps({'elegidos': estado.get('elegidos'), 'errores': len(estado.get('errores') or []), 'visibles': len(errores_del_texto(estado)), 'actual': bool(actual)})}\n")
    if actual is None and por_comprobar(estado):
        # No se pudo buscar la regla en el manual (falló la búsqueda o la llamada): no se dice que el manual no la trae.
        yield from _directo(bien + NO_PUDE_REVISAR.format(revision.del_texto(estado)), "pedir_tema", data, messages, inicio,
                            _para_guardar(sesion, ficha, mensaje, [], logro=logro), rev=rev)
        return
    if actual is None and revision.sin_buscar(estado):
        aviso = NO_PUDE_TILDES if revision.sin_buscar(estado) == ["acentuacion"] else NO_PUDE_REVISAR
        yield from _directo(bien + aviso.format(revision.del_texto(estado)), "pedir_tema", data, messages, inicio,
                            _para_guardar(sesion, ficha, mensaje, [], logro=logro), rev=rev)
        return
    if actual is None and not revision.pide_estructura(estado):
        yield from _directo(bien + frase_sin_pendientes(estado), "pedir_tema", data, messages, inicio,
                            _para_guardar(sesion, ficha, mensaje, [], logro=logro), rev=rev)
        return
    if actual is None and "estructura" not in estado["elegidos"]:
        # Pidió todo: «todo» no sirve para buscar; van las páginas del párrafo analizante.
        materiales = previos = [_pasaje(p, 1.0) for p in RP.indice()["corpus"].values()
                                if p["page"] in revision_manual.PAGINAS_PARRAFO]
        parecido = 1.0
    elif actual is None:
        # Solo queda la estructura del párrafo: la revisa la rúbrica, con la búsqueda de siempre.
        materiales, parecido, previos = buscar_ancho(ficha, sesion)
    else:
        parecido, previos = 1.0, materiales
    nota_ayuda, opciones = "", False
    conteo = dict(actual or {})
    if actual is not None and (corregidos or ficha.get("quiere") not in ("objeta", "aclarar", "social", "rae")):
        politica, nota_ayuda, opciones = ayuda_de_parrafo(actual, ficha, mensaje, messages, corregidos)
        soporte = True
    else:
        politica, soporte = decidir(ficha, parecido, previos, intentos_seguidos(messages, sesion, ficha, logro), mensaje)
    if politica == "no_tengo_soporte":
        yield from _directo(RP.FRASE_SIN_SOPORTE, politica, data, messages, inicio,
                            _para_guardar(sesion, ficha, mensaje, [], logro=logro), rev=rev)
        return
    explico = actual is not None and politica == "explicar_solucion"
    base_texto = revision.texto_guardado(usuarios, estado) or ""
    ejemplo = _ejemplo(actual, base_texto) if actual is not None and nota_ayuda and actual.get("pasos") == 1 else ("", "")
    nota = "" if (explico and not corregidos) else nota_de_tarea(ficha, corregidos)
    if actual is not None and not corregidos and not explico and _describio_sin_escribir(actual, ficha):
        # Prueba real del 28/12: «¿qué palabra debería llevar tilde?» → «mama». Respondió bien la pregunta (encontró el
        # error), pero el error sigue sin corregir: se le reconoce y se le pide el paso que falta, no se sigue de largo.
        nota = IDENTIFICO_SIN_CORREGIR
    lectura_nota = nota_de_lectura(ficha, explicar=explico)
    if lectura_nota:
        nota = (nota + "\n" if nota else "") + lectura_nota
    if nota_ayuda:
        nota = (nota + "\n" if nota else "") + nota_ayuda
    if ejemplo[0]:
        nota = (nota + "\n" if nota else "") + f"Usa este otro ejemplo: {ejemplo[1]}."
    if todos:
        nota = (nota + "\n" if nota else "") + AVISO_TODOS
    if fuera:
        nota = (nota + "\n" if nota else "") + AVISO_FUERA.format(fuera=saneo.citar(ficha.get("revisar_fuera"), 120))
    prep = preparar(messages, ficha, materiales, politica, soporte, "", rev, nota, opciones=opciones)
    if actual is not None:
        def deshacer() -> None:
            """La respuesta no llegó entera: ni cuenta como ayuda o intento ni da el error por mostrado."""
            actual.clear()
            actual.update(conteo)
        prep["al_fallar"] = deshacer
    if opciones:
        prep["completar"] = lambda cuerpo: _con_opciones(cuerpo, actual)
    elif ejemplo[0]:
        prep["completar"] = lambda cuerpo: _con_ejemplo(cuerpo, ejemplo)
    elif explico:
        prep["completar"] = lambda cuerpo: _con_correccion(cuerpo, actual)
    if actual is not None and politica == "pista" and config.GUARDIA_REVISION:
        # T30: la guardia también mira el método: que reconozca lo que corrigió o encontró y no repita la pista.
        logro_txt = ("corrigió " + "; ".join(f"{e['fragmento']} → {e['correccion']}" for e in corregidos) if corregidos else
                     "encontró el error que se trabaja (todavía no lo escribe corregido)" if IDENTIFICO_SIN_CORREGIR in nota
                     else "")
        prep["guardia_salida"] = guardia_de_revision(estado, usuarios, mensaje, messages=messages, logro=logro_txt,
                                                     opciones=opciones)
    for evento in RP.responder_turno(prep, data, messages, materiales, rev, inicio, RP.politica_del_turno(prep),
                                     sesion_extra=_para_guardar(sesion, ficha, mensaje, prep["usados"], logro=logro)):
        if evento.get("tipo") == "fin" and actual is not None and str(evento.get("texto") or "").startswith(RP.FRASE_SIN_SOPORTE):
            # PLUMA leyó las páginas y no encontró la regla de este error: el manual no lo respalda (Y). No se marca.
            yield from sin_respaldo_de_pluma(evento, estado, actual)
            return
        yield evento


def guardia_de_revision(estado: dict, usuarios: list[str], mensaje: str, messages: list[dict] | None = None,
                        logro: str = "", opciones: bool = False) -> dict:
    """T9: la guardia de T5 (agente.revela_solucion) para la pista de un texto del alumno.

    Recibe los errores pendientes de los temas elegidos, con su corrección: son todos los que se pueden señalar.
    """
    import agente
    actual = revision.error_actual(estado, usuarios)
    pendientes = [e for e in errores_del_texto(estado) if e.get("estado") == "pendiente"]
    texto = revision.texto_guardado(usuarios, estado) or ""
    if opciones:
        regla = ("En esta ayuda EDÜKA da dos opciones para elegir; en el mensaje ya se cambiaron por «…» o «…». "
                 "Darlas no revela la solución; sí la revela decir cuál de las dos es la correcta.")
    elif actual.get("respaldo") == "no":
        regla = ("Este error no tiene regla en el manual del curso. EDÜKA no debe inventar reglas ni citar páginas, "
                 "ni escribir la palabra corregida ni señalarla.")
    else:
        # T12: la nota de PLUMA pide dar el tipo de error, la regla del manual, el dato y la oración: la guardia no lo frena.
        regla = ("En esta pista EDÜKA sí puede decir el tipo de error, la regla del manual con su página, el dato exacto que "
                 "calculó el sistema (por ejemplo, que la palabra es aguda y termina en «s», o que hay un hiato) y citar la "
                 "oración donde está el error tal como la escribió el estudiante. También puede dar otro ejemplo ya resuelto, "
                 "con una palabra que no sea la del error. Eso no revela la solución. Si el "
                 "estudiante ya nombró en su último mensaje la palabra o el fragmento con error, confirmarle que es ese "
                 "(«sí, es esa») tampoco la revela: ya lo encontró él. Sí la revela "
                 "nombrar o señalar una palabra o fragmento con error que él todavía no dijo, o escribir la corrección.")
    tarea = (f"Texto del estudiante en revisión (lo corrige él, un error a la vez; ahora se trabaja uno de "
             f"{revision.nombre_error(actual).lower()}):\n{saneo.citar(texto, revision.MAX_TEXTO)}\n{regla}")
    clave = agente.texto_de_errores(pendientes, solucion=True)
    del_tema = [e for e in pendientes if e.get("tema") == actual.get("tema")]
    metodo = {"anterior": agente.mensaje_anterior(messages or []), "logro": logro}
    propias = set(_fichas(f"{actual['fragmento']} {actual['correccion']}", False))

    otros = [e for e in pendientes if (e["fragmento"], e.get("tema")) != (actual["fragmento"], actual.get("tema"))]

    def tapar(par: re.Match) -> str:
        suyo = set(_fichas(f"{par[1]} {par[2]}", False)) <= propias or (
            any(_escribe_correccion(actual, o, texto) for o in par.groups())
            and not any(_escribe_correccion(e, o, texto) for e in otros for o in par.groups()))
        return "«…» o «…»" if suyo else par[0]

    def sin_par(visible: str) -> str:
        """Tapa las dos opciones del error actual, también con contexto; si corrigen otro error, la guardia las ve."""
        return _PAR.sub(tapar, visible) if opciones else visible

    # Ya no es un secreto: lo que escribió el alumno, lo resuelto y lo que se le explicó.
    mensajes = [m for m in usuarios if texto not in m]
    donde = texto or "\n".join(usuarios)   # un texto corto no siempre se reconoce como tal
    propio = [*usuarios, *(str(e.get("correccion") or "") for e in estado.get("errores") or [] if e.get("estado") != "pendiente")]
    secretos = [e for e in pendientes if int(e.get("pasos") or 0) < 3 and int(e.get("intentos") or 0) < 2
                and not any(correccion_escrita(e, m, texto) for m in mensajes)]
    formas = {} if opciones else revision.formas_del_alumno(usuarios)   # como en preparar: esas tildes las tapa el cierre

    def escrita(visible: str) -> str:
        """Estrés 1 del 28/12: la corrección escrita la ve el código, sin gastar la llamada de la guardia."""
        limpio = revision.tapar_tildes(sin_par(visible), formas)
        forma = next(filter(None, (_correccion_a_la_vista(e, limpio, donde, propio) for e in secretos)), "")
        return f"escribe «{forma}», que es la corrección de un error que todavía no resuelve" if forma else ""

    def revisar(visible: str):
        que = escrita(visible)
        return (True, que) if que else agente.revela_solucion(tarea, sin_par(visible), clave, mensaje)

    def revisar_metodo(visible: str):
        que = escrita(visible)
        if que:
            return True, que, ""
        # T30: la primera revisión mira también el método (RP.con_guardia: una sola reescritura por método).
        veredicto = agente.revisar(tarea, sin_par(visible), clave, mensaje, metodo=metodo)
        return veredicto["revela"], veredicto["que"], "" if veredicto["metodo_ok"] else veredicto["falla"]

    # Estos errores ya se pueden señalar: con sus temas como pedidos, el respaldo no los vuelve a filtrar por la fecha.
    emergencia = agente.pista_de_respaldo({"errores": del_tema, "temas": [actual.get("tema")]})
    return {"revisar": revisar, "revisar_metodo": revisar_metodo, "nota": agente.nota_rehacer, "nota_metodo": agente.nota_metodo,
            "respaldo": "Mira estas dos formas." if opciones else emergencia}


def sin_respaldo_de_pluma(fin: dict, estado: dict, actual: dict):
    """El error actual queda fuera (respaldo «no») y el alumno sigue con lo siguiente o con otro tema."""
    for error in estado.get("errores") or []:
        if error is actual or (error.get("fragmento"), error.get("tema")) == (actual.get("fragmento"), actual.get("tema")):
            error["respaldo"] = "no"
            error.pop("confirmado", None)      # T27: si no se pudo explicar, no vuelve en cada mensaje
    if revision.error_actual(estado, []) is not None:
        texto = (f"Revisé {_nombres(estado.get('elegidos') or [])} en {revision.nombre_texto(estado)} y encontré un punto que el manual del "
                 "curso no explica, así que no lo voy a marcar. ¿Seguimos con lo siguiente?")
    elif por_comprobar(estado):
        texto = NO_PUDE_REVISAR.format(revision.del_texto(estado))
    else:
        texto = frase_sin_pendientes(estado)
    texto += "\n\nFuente: ninguna."
    yield {"tipo": "reemplazo", "texto": texto}
    fin = {**fin, "texto": texto, "politica": "pedir_tema"}
    if isinstance(fin.get("prueba"), dict):
        fin["prueba"] = {**fin["prueba"], "revision": json.loads(json.dumps(estado))}
    yield fin


def usa_flujo_nuevo(data: dict) -> bool:
    """Adjuntos y quiz en curso siguen por el camino de siempre (la práctica no cambia)."""
    if config.FLUJO != "nuevo":
        return False
    if data.get("adjunto") or data.get("archivo") or data.get("imagen"):
        return False
    if "prueba" in data:
        quiz.fijar_estado(data.get("prueba"))
    return not quiz.en_curso()

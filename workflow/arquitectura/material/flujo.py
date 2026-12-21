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
from pathlib import Path

import comprension
import config
import entender
import filtro_salida
import pedagogia
import quiz
import responder_pluma as RP
import revision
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
# En una pista el alumno tiene que llegar solo a la corrección (antes, en main, solo si una lista de palabras lo detectaba).
AVISO_PISTA = (
    "Es una pista: no escribas la palabra ni la oración ya corregida, ni pongas las tildes o las comas que faltan, "
    "ni des la respuesta del ejercicio. Guía con una sola pregunta. "
    "Termina con esta frase, solo con el marcador y sin escribir el número de página: "
    "«Puedes repasar la regla en el manual [P#].»"
)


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
    }


def _para_guardar(sesion: dict, ficha: dict, mensaje: str, usados: list[dict], logro: bool = False) -> dict:
    intenciones = dict(sesion["intenciones"])
    if not ficha.get("minima"):
        # logro: este mensaje resolvió la tarea o corrigió un error del texto. Corta el conteo de intentos (T59).
        intenciones[entender.huella(mensaje)] = {"quiere": ficha["quiere"], "sigue_tema": ficha["sigue_tema"],
                                                 "logro": bool(logro)}
    while len(intenciones) > 40:
        intenciones.pop(next(iter(intenciones)))
    tema = ficha.get("tema") or (sesion.get("tema") if ficha.get("sigue_tema") else None)
    pasajes = [{"id": p["passage_id"], "score": round(float(p.get("score") or 0), 4)} for p in usados][:config.K_PASAJES]
    if not pasajes and ficha.get("sigue_tema"):
        pasajes = sesion.get("pasajes") or []
    return {"flujo": {"intenciones": intenciones, "tema": tema, "pasajes": pasajes,
                      "cerradas": list(sesion.get("cerradas") or [])[-MAX_CERRADAS:]}}


# ---------- Tarea abierta (T59) ----------
# Lo que se está trabajando, para que ENTENDER juzgue el intento sobre algo concreto. Se arma con lo que ya
# guarda la sesión (la revisión y las intenciones por huella) y con el historial: no se copia texto del alumno
# a la memoria.

TAREA_ABRE = ("ejercicio", "revisar", "quiz")
MAX_TROZO = 2000  # un párrafo largo entra entero
MAX_CERRADAS = 10


def errores_del_texto(previo) -> list[dict]:
    """Los errores verificados del texto en revisión, en el orden en que se numeran para ENTENDER."""
    if not isinstance(previo, dict):
        return []
    return [e for e in previo.get("errores") or [] if isinstance(e, dict) and e.get("tipo") in revision.NOMBRE_TIPO]


def tarea_abierta(messages: list[dict], sesion: dict, previo) -> tuple[str, str | None, str | None]:
    """(texto para ENTENDER, tipo «texto» | «ejercicio» | None, huella del mensaje que abrió el ejercicio)."""
    errores = errores_del_texto(previo)
    usuarios = RP.mensajes_usuario(messages)
    if errores:
        actual = revision.error_actual(previo, usuarios)
        lineas = ["Revisión de un texto del estudiante. Errores verificados por el sistema "
                  "(número. tipo: fragmento → corrección [estado]):"]
        for n, e in enumerate(errores, start=1):
            lineas.append(f"{n}. {revision.NOMBRE_TIPO[e['tipo']]}: {saneo.citar(e['fragmento'], 160)} → "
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


def _nfc(texto: str) -> str:
    return unicodedata.normalize("NFC", str(texto or ""))


def _palabras(texto: str) -> list[str]:
    return re.findall(r"\w+", _nfc(texto).casefold())


def corrige_de_verdad(error: dict, mensaje: str) -> bool:
    """El mensaje trae lo que cambia la corrección (las palabras nuevas, o la corrección entera si es puntuación)."""
    previas = set(_palabras(error.get("fragmento", "")))
    nuevas = [p for p in _palabras(error.get("correccion", "")) if p not in previas]
    if nuevas:
        presentes = set(_palabras(mensaje))
        return all(p in presentes for p in nuevas)
    plano = " ".join(_nfc(mensaje).casefold().split())
    return " ".join(_nfc(error.get("correccion", "")).casefold().split()) in plano


def aplicar_correcciones(previo, ficha: dict, mensaje: str) -> tuple[dict | None, list[dict]]:
    """Marca resueltos los errores del texto que el alumno corrigió en este mensaje, sean o no el actual.

    Cuenta lo que ENTENDER puso en «corrige» y, en un mensaje corto, también lo que el código encuentra solo.
    Siempre lo confirma el código: el mensaje tiene que traer las palabras de la corrección.
    """
    errores = errores_del_texto(previo)
    if not errores or len(mensaje) >= revision.MIN_TEXTO:
        return previo, []
    nuevo = json.loads(json.dumps(previo))
    lista = errores_del_texto(nuevo)
    elegidos = set(ficha.get("corrige") or [])
    corregidos = []
    for n, error in enumerate(lista, start=1):
        if error.get("estado") != "pendiente" or not corrige_de_verdad(error, mensaje):
            continue
        if n in elegidos or ficha.get("quiere") == "intento":
            error["estado"] = "resuelto"
            corregidos.append(error)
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


def _donde_repasar(paginas: list[dict]) -> str:
    """«está en la p. 98» o «están en las págs. 13, 12 y 120»."""
    numeros = [str(p["page"]) for p in paginas]
    if len(numeros) == 1:
        return f"está en la p. {numeros[0]}"
    return f"están en las págs. {_lista(numeros)}"


def _lista(nombres: list[str]) -> str:
    return " y ".join([", ".join(nombres[:-1]), nombres[-1]]) if len(nombres) > 1 else (nombres[0] if nombres else "")


def felicitar_ejercicio(ficha: dict, tema: str | None, mensaje: str = "", intentos_previos: int = 0,
                        paginas: list[dict] | None = None) -> str:
    # «¡Correcto! Es correcto: …» repetía: se quita el «correcto» con que suele empezar el motivo.
    motivo = re.sub(r"^(?:es\s+)?(?:correcto|correcta|bien|exacto)\s*[:.,!]?\s*", "", _motivo(ficha), flags=re.I)
    motivo = motivo[:1].upper() + motivo[1:]
    partes = [_apertura(mensaje, intentos_previos > 0), motivo]
    if intentos_previos > 0:
        partes.append(ESFUERZO)
    if paginas:
        partes.append(f"Si quieres repasar la regla, {_donde_repasar(paginas[:1])} del manual.")
    partes.append(f"¿Quieres otro ejercicio de {tema or 'este tema'}, uno un poco más difícil o prefieres ver otro tema?")
    return " ".join(p for p in partes if p)


def felicitar_texto(corregidos: list[dict], trabajados: list[dict] | None = None, paginas: list[dict] | None = None) -> str:
    # Va al alumno: entre comillas y sin las etiquetas <entrada_estudiante> que usa el modelo (saneo.citar).
    hechas = ", ".join(f"«{saneo.recortar(saneo.neutralizar(e['correccion']).strip(), 80)}»" for e in corregidos[:3])
    # Las reglas que se trabajaron en el texto, sin repetir: la tilde por su clase, lo demás por su tipo.
    nombres = (NOMBRE_REGLA.get(e.get("clase") if e.get("tipo") == "tilde" else e.get("tipo")) for e in (trabajados or corregidos))
    reglas = list(dict.fromkeys(n for n in nombres if n))
    partes = [f"¡Muy bien! Corregiste {hechas}. Ya no quedan errores de los que encontré en tu texto."]
    if reglas:
        partes.append(f"Trabajaste {_lista(reglas)}.")
    varias = len(reglas) > 1
    if paginas:
        partes.append(f"Si quieres {'repasarlas' if varias else 'repasarla'}, {_donde_repasar(paginas)} del manual.")
    practica = (f"practicar {'estas reglas' if varias else 'esta regla'} con un ejercicio" if reglas
                else "practicar con un ejercicio")
    partes.append(f"¿Quieres revisar otro texto, {practica} o ver otro tema?")
    return " ".join(partes)


def nota_de_tarea(ficha: dict, corregidos: list[dict]) -> str:
    """Lo que PLUMA tiene que reconocer antes de seguir guiando."""
    if corregidos:
        hechas = "; ".join(f"{saneo.citar(e['fragmento'], 80)} → {saneo.citar(e['correccion'], 80)}" for e in corregidos)
        return ("El estudiante acaba de corregir bien: " + hechas + ". Empieza confirmándoselo en una frase "
                "(«¡Bien!…») y no vuelvas a preguntarle por eso. Luego sigue con el error actual de la revisión.")
    motivo = _motivo(ficha)
    if ficha.get("respuesta") == "correcta":
        return ("La respuesta del estudiante es correcta" + (f": {motivo}" if motivo else "") + ". Díselo primero "
                "(«¡Correcto!…») y no le vuelvas a preguntar lo mismo. Si falta algo del texto, sigue con eso.")
    if ficha.get("respuesta") == "parcial":
        return ("El estudiante respondió una parte bien" + (f": {motivo}" if motivo else "") + ". Reconoce primero "
                "lo que logró y pregunta solo por lo que falta. No repitas la pregunta completa.")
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
                pagina = preferida or min(pag for pag, v in tipos.items() if v["tema"] == info["tema"] and v["tipo"] == "teoria")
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
        if previa.get("logro"):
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

def preparar(messages: list[dict], ficha: dict, materiales: list[dict], politica: str, soporte: bool,
             rae: str, rev, nota_tarea: str = "") -> dict:
    con_material = soporte and politica not in ("social", "pedir_precision")
    usados = materiales if con_material else []
    # PLUMA ve el tipo de cada página; el cierre y la traza usan los pasajes tal cual.
    etiquetados = [{**p, "title": f"{etiqueta(p)} · {p['title']}" if etiqueta(p) else p["title"]} for p in usados]
    contenidos = RP.contenidos_api(messages, etiquetados, rae)
    extra = f"Política de este turno: {politica}."
    if politica == "social":
        extra += " " + RP.SOBRE_TI
    ultimo = RP.ultimo_usuario(messages)
    if ficha.get("minima"):
        # Solo si la llamada 1 falló: no hay intención clasificada.
        extra += "\nNo se pudo clasificar el pedido: lee la conversación y responde según tus reglas; si es un ejercicio, guía sin dar la solución."
    # Lo único nuevo para el alumno respecto de main (medido el 18/12: 15 de 16 frente a 14 de Gemini).
    if usados:
        extra += "\n" + AVISO_PASAJES
    if politica == "pista" and ficha.get("quiere") != "quiz":
        extra += "\n" + AVISO_PISTA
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
    nota = RP.nota_de_revision(rev, RP.mensajes_usuario(messages), politica)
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
    return {"rae": rae, "politica": politica, "contenidos": contenidos, "instrucciones_turno": instrucciones,
            "usados": usados,
            "ultimo": RP.ultimo_usuario(messages), "usuarios": RP.mensajes_usuario(messages)}


# ---------- Turno ----------

def _directo(texto: str, politica: str, data: dict, messages: list[dict], inicio: float, guardar: dict,
             paginas: list[dict] | None = None):
    # T61: la felicitación cita la página de la regla o del tema; las frases fijas no citan.
    lista = ", ".join(f"p. {p['page']}" for p in paginas or [])
    texto = f"{texto}\n\n" + (f"Fuente: material del curso ({lista})." if lista else "Fuente: ninguna.")
    yield {"tipo": "trozo", "texto": texto}
    salida = RP.empaquetar(texto, [], inicio)
    salida["traza_pasajes"] = RP.armar_traza("", [], RP.ultimo_usuario(messages), politica)
    salida.update({"politica": politica, "tipo": "fin", "estado": "ok"})
    if "prueba" in data:
        base = RP.estado_sesion(None, RP.mensajes_usuario(messages), politica)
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
    previo = data["prueba"].get("revision") if isinstance(data.get("prueba"), dict) else None
    # T59: ENTENDER ve la tarea abierta completa (no solo los últimos turnos) y juzga el intento sobre ella.
    sesion["tarea"], tipo_tarea, abre = tarea_abierta(messages, sesion, previo)

    ficha = entender.entender(messages, lambda body: RP.pedir(body, url=RP.FICHA_URL), sesion)
    sys.stderr.write(f"flujo nuevo: ficha {json.dumps({k: ficha.get(k) for k in ('quiere', 'sigue_tema', 'respuesta', 'corrige', 'minima')})}\n")

    if ficha.get("quiere") == "volcado":
        yield from _directo(RP.FRASE_RECHAZO, "rechazar", data, messages, inicio, _para_guardar(sesion, ficha, mensaje, []))
        return

    # Revisión como en main: en todos los turnos, después de la ficha y en paralelo con la búsqueda. Ella decide
    # si hay un texto que revisar o una respuesta corta a la que mirarle las tildes; deja fuera saludos, pedidos
    # de ayuda y respuestas del quiz. Si no aplica, no llama al modelo.
    abrir_ficha_main(messages, sesion, ficha)
    # T59: cualquier error pendiente del texto que el alumno corrigió queda resuelto, no solo el actual.
    previo, corregidos = aplicar_correcciones(previo, ficha, mensaje)
    acierta = ficha.get("respuesta") == "correcta"
    logro = acierta or bool(corregidos)
    if tipo_tarea == "texto" and corregidos and not [e for e in errores_del_texto(previo) if e.get("estado") == "pendiente"]:
        # Texto terminado: se felicita sin buscar ni llamar a PLUMA.
        trabajados = errores_del_texto(previo)
        paginas = paginas_de_errores(trabajados, None)
        yield from _directo(felicitar_texto(corregidos, trabajados, paginas), "felicitar", data, messages, inicio,
                            _para_guardar(sesion, ficha, mensaje, [], logro=True), paginas)
        return
    if acierta and tipo_tarea != "texto":
        # Ejercicio resuelto: «¡Correcto!», la razón y la invitación a seguir. 1 sola llamada (ENTENDER).
        if abre:
            sesion["cerradas"] = [*sesion.get("cerradas", []), abre][-MAX_CERRADAS:]
        tema = ficha.get("tema") or sesion.get("tema")
        paginas = pagina_de_seccion(ficha)
        previos_intentos = intentos_seguidos(messages, sesion, {"quiere": "intento"}, logro=True)
        yield from _directo(felicitar_ejercicio(ficha, tema, mensaje, previos_intentos, paginas), "felicitar", data,
                            messages, inicio, _para_guardar(sesion, ficha, mensaje, [], logro=True), paginas)
        return
    tarea_revision = RP.iniciar_revision(messages, previo)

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
    rev = RP.resolver_revision(tarea_revision)
    estado_rev = rev.get("estado") if isinstance(rev, dict) else None
    pendientes = [e for e in errores_del_texto(estado_rev) if e.get("estado") == "pendiente"]
    propias = paginas_de_errores(pendientes, revision.error_actual(estado_rev, usuarios)) if pendientes else []
    if propias:
        materiales, previos, parecido = _unir(propias, materiales), propias, max(parecido, 1.0)
    politica, soporte = decidir(ficha, parecido, previos, intentos_seguidos(messages, sesion, ficha, logro), mensaje)
    sys.stderr.write(f"flujo nuevo: parecido {parecido:.3f} politica {politica} soporte {soporte}\n")
    if politica == "no_tengo_soporte":
        yield from _directo(RP.FRASE_SIN_SOPORTE, politica, data, messages, inicio, _para_guardar(sesion, ficha, mensaje, []))
        return

    rae = RP.consulta_rae(ficha["palabra"]) if ficha.get("quiere") == "rae" and ficha.get("palabra") else ""
    prep = preparar(messages, ficha, materiales, politica, soporte, rae, rev, nota_de_tarea(ficha, corregidos))
    yield from RP.responder_turno(prep, data, messages, materiales, rev, inicio, RP.politica_del_turno(prep),
                                  sesion_extra=_para_guardar(sesion, ficha, mensaje, prep["usados"], logro=logro))


def usa_flujo_nuevo(data: dict) -> bool:
    """Adjuntos y quiz en curso siguen por el camino de siempre (la práctica no cambia)."""
    if config.FLUJO != "nuevo":
        return False
    if data.get("adjunto") or data.get("archivo") or data.get("imagen"):
        return False
    if "prueba" in data:
        quiz.fijar_estado(data.get("prueba"))
    return not quiz.en_curso()

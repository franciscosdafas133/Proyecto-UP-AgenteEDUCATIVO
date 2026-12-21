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
from pathlib import Path

import comprension
import config
import entender
import pedagogia
import quiz
import responder_pluma as RP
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
    "ni des la respuesta del ejercicio. Guía con una sola pregunta."
)


# ---------- Sesión ----------

def _sesion(data: dict) -> dict:
    prueba = data.get("prueba") if isinstance(data.get("prueba"), dict) else {}
    guardada = prueba.get("flujo") if isinstance(prueba.get("flujo"), dict) else {}
    return {
        "intenciones": dict(guardada.get("intenciones") or {}),
        "tema": guardada.get("tema"),
        "pasajes": list(guardada.get("pasajes") or []),
        "fichas": {},
    }


def _para_guardar(sesion: dict, ficha: dict, mensaje: str, usados: list[dict]) -> dict:
    intenciones = dict(sesion["intenciones"])
    if not ficha.get("minima"):
        intenciones[entender.huella(mensaje)] = {"quiere": ficha["quiere"], "sigue_tema": ficha["sigue_tema"]}
    while len(intenciones) > 40:
        intenciones.pop(next(iter(intenciones)))
    tema = ficha.get("tema") or (sesion.get("tema") if ficha.get("sigue_tema") else None)
    pasajes = [{"id": p["passage_id"], "score": round(float(p.get("score") or 0), 4)} for p in usados][:config.K_PASAJES]
    if not pasajes and ficha.get("sigue_tema"):
        pasajes = sesion.get("pasajes") or []
    return {"flujo": {"intenciones": intenciones, "tema": tema, "pasajes": pasajes}}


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
    previos = []
    if ficha.get("sigue_tema") and sesion.get("pasajes"):
        corpus = RP.indice()["corpus"]
        for guardado in sesion["pasajes"][:MAX_PREVIOS]:
            src = corpus.get(guardado.get("id"))
            if src:
                previos.append({"passage_id": guardado["id"], "page": src["page"], "title": src["title"],
                                "text": src["text"], "score": float(guardado.get("score") or 0)})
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

def intentos_seguidos(messages: list[dict], sesion: dict, ficha: dict) -> int:
    """Intentos del alumno en el ejercicio abierto, contando este. Sale de las fichas, no de palabras.

    Si pide la solución, cuenta los intentos que ya hizo: main la da recién desde el 2.º intento.
    """
    if ficha.get("quiere") not in ("intento", "solucion"):
        return 0
    usuarios = RP.mensajes_usuario(messages)
    # T58: un intento basura («a», «b») no cuenta aunque la ficha lo marque como intento.
    cuenta = int(ficha.get("quiere") == "intento" and pedagogia.es_intento_real(usuarios[-1] if usuarios else ""))
    for texto in reversed(usuarios[:-1]):
        previa = sesion["intenciones"].get(entender.huella(texto))
        if not previa or previa.get("quiere") not in ("intento", "pista", "solucion", "ejercicio", "revisar"):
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
             rae: str, rev) -> dict:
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

def _directo(texto: str, politica: str, data: dict, messages: list[dict], inicio: float, guardar: dict):
    texto = f"{texto}\n\nFuente: ninguna."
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

    ficha = entender.entender(messages, lambda body: RP.pedir(body, url=RP.FICHA_URL), sesion)
    sys.stderr.write(f"flujo nuevo: ficha {json.dumps({k: ficha.get(k) for k in ('quiere', 'sigue_tema', 'minima')})}\n")

    if ficha.get("quiere") == "volcado":
        yield from _directo(RP.FRASE_RECHAZO, "rechazar", data, messages, inicio, _para_guardar(sesion, ficha, mensaje, []))
        return

    # Revisión como en main: en todos los turnos, después de la ficha y en paralelo con la búsqueda. Ella decide
    # si hay un texto que revisar o una respuesta corta a la que mirarle las tildes; deja fuera saludos, pedidos
    # de ayuda y respuestas del quiz. Si no aplica, no llama al modelo.
    abrir_ficha_main(messages, sesion, ficha)
    previo = data["prueba"].get("revision") if isinstance(data.get("prueba"), dict) else None
    tarea_revision = RP.iniciar_revision(messages, previo)

    materiales, parecido, previos = ([], 0.0, []) if ficha.get("quiere") in ("social", "aclarar") else buscar_ancho(ficha, sesion)
    politica, soporte = decidir(ficha, parecido, previos, intentos_seguidos(messages, sesion, ficha), mensaje)
    sys.stderr.write(f"flujo nuevo: parecido {parecido:.3f} politica {politica} soporte {soporte}\n")
    if politica == "no_tengo_soporte":
        yield from _directo(RP.FRASE_SIN_SOPORTE, politica, data, messages, inicio, _para_guardar(sesion, ficha, mensaje, []))
        return

    rae = RP.consulta_rae(ficha["palabra"]) if ficha.get("quiere") == "rae" and ficha.get("palabra") else ""
    rev = RP.resolver_revision(tarea_revision)
    prep = preparar(messages, ficha, materiales, politica, soporte, rae, rev)
    yield from RP.responder_turno(prep, data, messages, materiales, rev, inicio, RP.politica_del_turno(prep),
                                  sesion_extra=_para_guardar(sesion, ficha, mensaje, prep["usados"]))


def usa_flujo_nuevo(data: dict) -> bool:
    """Adjuntos y quiz en curso siguen por el camino de siempre (la práctica no cambia)."""
    if config.FLUJO != "nuevo":
        return False
    if data.get("adjunto") or data.get("archivo") or data.get("imagen"):
        return False
    if "prueba" in data:
        quiz.fijar_estado(data.get("prueba"))
    return not quiz.en_curso()

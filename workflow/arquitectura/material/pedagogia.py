"""Política pedagógica de D4. No llama al modelo.

La intención de cada mensaje la da intencion.py cuando la conoce (ejemplos o modelo);
si no, deciden las expresiones de abajo, como antes.
"""

from __future__ import annotations

import re
import unicodedata

import intencion

FRASE_FIJA = "Basado en el material del curso."


CASO_CONCRETO = re.compile(r"«[^»]{2,}»|\"[^\"]{2,}\"|“[^”]{2,}”|:\s*\S+\s+\S+")
PREGUNTA_SOBRE_CASO = re.compile(
    r"\b(cu[aá]l(es)?\s+(es|son)|d[oó]nde\s+va[n]?|est[aá]\s+bien|es\s+correct[oa]|c[oó]mo\s+se\s+escribe|"
    r"lleva[n]?\s+tilde|qu[eé]\s+funci[oó]n|qu[eé]\s+tipo\s+de|qu[eé]\s+clase\s+de)\b",
    re.I,
)


def es_ejercicio(texto: str) -> bool:
    conocida = intencion.de(texto)
    if conocida is not None:
        return conocida in ("revision", "ejercicio")
    if re.search(
        r"\b(revisa|revisar|revises|analiza|analizar|corrige|corregir|corrijas|encuentra el error|"
        r"d[oó]nde van|tilde est[aá] bien|completa)\b",
        texto,
        re.I,
    ):
        return True
    # E13: un caso concreto (entre comillas o después de «:») y una pregunta sobre ese caso.
    return bool(CASO_CONCRETO.search(texto) and PREGUNTA_SOBRE_CASO.search(texto))


AYUDA = re.compile(
    r"\b(no\s+(la|lo|las|los)\s+veo|no\s+entiendo|no\s+entend[ií]|no\s+s[eé]|otra\s+pista|una\s+pista|"
    r"dame\s+(una\s+)?pista|ayuda|ay[uú]dame|no\s+me\s+sale|no\s+(la|lo|las|los)\s+encuentro|no\s+encuentro)\b",
    re.I,
)


def es_pedido_ayuda(texto: str) -> bool:
    """«No la veo», «no entiendo», «otra pista»: pedir ayuda no es un intento (Aleven y Koedinger, 2000)."""
    conocida = intencion.de(texto)
    if conocida is not None:
        return conocida == "ayuda"
    if len(texto) >= 100 or not AYUDA.search(texto):
        return False
    # «No sé si es la lluvia» propone una respuesta: sí es un intento.
    return not re.search(r"\b(creo que|es|son|ser[ií]a|debe|deber[ií]a|lleva|llevan)\b", texto, re.I)


def es_contexto(texto: str) -> bool:
    """El texto a revisar o la respuesta a «¿qué temas han visto?»: tampoco es un intento."""
    conocida = intencion.de(texto)
    if conocida is not None:
        return conocida in ("texto", "temas")
    return len(texto) >= 200 or bool(
        re.search(r"\b(hemos visto|vimos|hemos estudiado|estamos viendo|hemos llevado|nos ense[nñ]aron)\b", texto, re.I)
    )


SOCIAL = set(
    "hola holi buenas buenos buen dia dias tardes noches gracias muchas mil muchisimas ok okay vale perfecto genial "
    "chevere bacan chao adios hasta luego pronto manana nos vemos me sirvio ayudo mucho entendido listo excelente "
    "super que tal como estas esta usted bien muy todo saludos profe pluma y tu igualmente por ayuda".split()
)
ANCLA_SOCIAL = re.compile(r"\b(hola|holi|buen[oa]s?|gracias|chao|adi[oó]s|hasta luego|saludos|qu[eé] tal|c[oó]mo est[aá]s?)\b", re.I)


def es_social(texto: str) -> bool:
    """Saludo, agradecimiento o despedida sin pregunta del curso (E12)."""
    conocida = intencion.de(texto)
    if conocida is not None:
        return conocida == "social"
    plano = "".join(c for c in unicodedata.normalize("NFD", texto.casefold()) if unicodedata.category(c) != "Mn")
    palabras = re.findall(r"[a-zñ]+", plano)
    return 0 < len(palabras) <= 8 and all(p in SOCIAL for p in palabras) and bool(ANCLA_SOCIAL.search(plano))


def es_concepto(texto: str) -> bool:
    conocida = intencion.de(texto)
    if conocida is not None:
        return conocida == "concepto"
    return bool(
        re.search(
            r"\b(qu[eé] es|qu[eé] son|definici[oó]n|qu[eé] diferencia|qu[eé] papel|qu[eé] partes)\b",
            texto,
            re.I,
        )
    )


def pide_rae(texto: str) -> bool:
    # Solo con mención explícita; «qué significa X» sin RAE no abre citar_rae.
    return bool(re.search(r"\b(rae|dle|diccionario)\b", texto, re.I))


def es_ambigua(texto: str) -> bool:
    limpio = texto.strip()
    return bool(re.fullmatch(r"(¿?\s*(y eso|eso|aquello|lo anterior)\s*\??)", limpio, re.I))


def es_contradiccion(texto: str) -> bool:
    return bool(re.search(r"\b(contradice|no coincide|el material dice)\b", texto, re.I))


def decidir_conducta(mensajes: list[dict], hay_soporte: bool = True) -> str:
    """Aplica D4 a la conversación. El quiz no pasa por aquí."""

    usuarios = [
        str(msg.get("content") or "").strip()
        for msg in mensajes
        if msg.get("role") == "user" and str(msg.get("content") or "").strip()
    ]
    if not usuarios:
        return "explicar"
    ultimo = usuarios[-1]
    if pide_rae(ultimo):
        return "citar_rae"
    if es_ambigua(ultimo):
        return "pedir_precision"
    if es_contradiccion(ultimo):
        return "revisar_material"
    # Un saludo o un «gracias» no es una consulta del curso: no pasa por el umbral de soporte.
    if es_social(ultimo):
        return "social"
    # Sin soporte propio del turno: no heredar explicar/pista del ancla.
    if not hay_soporte:
        return "no_tengo_soporte"
    ejercicios = [i for i, texto in enumerate(usuarios) if es_ejercicio(texto) and not es_concepto(texto)]
    if ejercicios:
        # E2: cuenta desde el último ejercicio y solo los intentos reales del alumno.
        despues = usuarios[ejercicios[-1] + 1 :]
        intentos = [t for t in despues if not es_pedido_ayuda(t) and not es_contexto(t) and not es_social(t)]
        if len(intentos) >= 2 or re.search(r"expl[ií]came la soluci[oó]n|ya van dos", ultimo, re.I):
            return "explicar_solucion"
        return "pista"
    return "explicar"


def bloques_pasajes(pasajes: list[dict], rae: str = "") -> str:
    if not pasajes and not rae:
        return "<<<MATERIAL>>>\nNo hay pasajes del material para esta consulta.\n<<</MATERIAL>>>"
    partes = ["<<<MATERIAL>>>"]
    for i, src in enumerate(pasajes, start=1):
        pid = src.get("passage_id") or ""
        partes.append(
            f"<<<PASAJE {i} pagina={src.get('page')} id={pid}>>>\n"
            f"{src.get('title', '')}\n{src.get('text', '')}\n"
            f"<<</PASAJE {i}>>>"
        )
    if rae:
        partes.append("<<<RAE>>>\n" + rae + "\n<<</RAE>>>")
    partes.append("<<</MATERIAL>>>")
    return "\n\n".join(partes)


def contenidos_api(messages: list[dict], pasajes: list[dict], rae: str = "") -> list[dict]:
    """Historial con roles de la API y los pasajes delimitados, fuera del texto del modelo."""

    historia: list[dict] = []
    for msg in messages[-16:]:
        rol_in = msg.get("role")
        if rol_in not in ("user", "assistant", "model"):
            continue
        texto = str(msg.get("content") or "").strip()
        if not texto:
            continue
        rol = "user" if rol_in == "user" else "model"
        if historia and historia[-1]["role"] == rol:
            historia[-1]["parts"][0]["text"] += "\n" + texto
        else:
            historia.append({"role": rol, "parts": [{"text": texto}]})
    bloque = bloques_pasajes(pasajes, rae)
    if not historia:
        return [{"role": "user", "parts": [{"text": bloque}]}]
    if historia[-1]["role"] == "user":
        historia[-1]["parts"][0]["text"] = bloque + "\n\n" + historia[-1]["parts"][0]["text"]
    else:
        historia.append({"role": "user", "parts": [{"text": bloque}]})
    return historia


def prompt_viejo(messages: list[dict], pasajes: list[dict]) -> str:
    bloques = [f"{src.get('title', '')}\n{src.get('text', '')}" for src in pasajes]
    dialogo = []
    for msg in messages[-16:]:
        quien = "Estudiante" if msg.get("role") == "user" else "Pluma"
        dialogo.append(f"{quien}: {msg.get('content', '')}")
    return (
        "Pasajes del material para este hilo:\n\n"
        + "\n\n".join(bloques)
        + "\n\nConversación:\n"
        + "\n".join(dialogo)
    )


def marcadores_pasaje(texto: str) -> set[int]:
    """Acepta [P1], [P 2], [P1, P3], [P1][P3]."""

    citados: set[int] = set()
    for bloque in re.findall(r"\[([^\[\]]*?\bP\s*\d+[^\[\]]*?)\]", texto, flags=re.I):
        for n in re.findall(r"P\s*(\d+)", bloque, flags=re.I):
            citados.add(int(n))
    return citados


def declara_sin_soporte(texto: str) -> bool:
    return bool(re.search(r"\[\s*SIN[_\s-]?SOPORTE\s*\]", texto, flags=re.I))


def fuente_de(texto: str, pasajes: list[dict], uso_rae: bool) -> str:
    """Lista los pasajes marcados con [P#]. [SIN_SOPORTE] solo cuenta si no hay [P#]."""

    citados = marcadores_pasaje(texto)
    usados = [pasaje for i, pasaje in enumerate(pasajes, start=1) if i in citados]
    solo_sin = declara_sin_soporte(texto) and not usados
    if usados and uso_rae:
        paginas = ", ".join(f"p. {p['page']}" for p in usados)
        if declara_sin_soporte(texto):
            return f"Fuente: material del curso ({paginas}) y RAE; sin soporte para el resto."
        return f"Fuente: material del curso ({paginas}) y RAE."
    if usados:
        paginas = ", ".join(f"p. {p['page']}" for p in usados)
        if declara_sin_soporte(texto):
            return f"Fuente: material del curso ({paginas}); sin soporte para el resto."
        return f"Fuente: material del curso ({paginas})."
    if solo_sin:
        return "Fuente: ninguna."
    if uso_rae:
        return "Fuente: RAE."
    return "Fuente: ninguna."


def cerrar_viejo(texto: str) -> str:
    return f"{texto.strip()}\n\n{FRASE_FIJA}"


def cerrar_nuevo(texto: str, pasajes: list[dict], uso_rae: bool) -> str:
    limpio = texto.strip()
    return f"{limpio}\n\n{fuente_de(limpio, pasajes, uso_rae)}"

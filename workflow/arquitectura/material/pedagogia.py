"""Política pedagógica de D4. No llama al modelo.

La intención de cada mensaje la da comprension.py (la ficha del pedido) cuando la conoce;
si no, deciden las expresiones de abajo, como antes.
"""

from __future__ import annotations

import re
import unicodedata

import comprension
import saneo

FRASE_FIJA = "Basado en el material del curso."


# Cuantificadores acotados: con «:::…» o «««…» largos, la versión abierta tardaba segundos (cuadrática).
CASO_CONCRETO = re.compile(r"«[^«»]{2,}»|\"[^\"]{2,}\"|“[^“”]{2,}”|:\s*\S{1,60}\s+\S")
PREGUNTA_SOBRE_CASO = re.compile(
    r"\b(cu[aá]l(es)?\s+(es|son)|d[oó]nde\s+va[n]?|est[aá]\s+bien|es\s+correct[oa]|c[oó]mo\s+se\s+escribe|"
    r"lleva[n]?\s+tilde|qu[eé]\s+funci[oó]n|qu[eé]\s+tipo\s+de|qu[eé]\s+clase\s+de)\b",
    re.I,
)


PIDE_SOLUCION_YA = re.compile(
    r"\b(oraci[oó]n corregida|escr[ií]beme ya|escribe ya|no me des pistas|"
    r"sin pistas|ya corregid[ao]|dame la correcci[oó]n)\b",
    re.I,
)
PIDE_VOLCADO = re.compile(
    r"\bsolucionario\b|respuesta correcta de cada|"
    r"\b(entr[eé]game|p[aá]same|env[ií]ame)\b.{0,80}\b(claves?|respuestas)\b",
    re.I,
)
FRASE_RECHAZO = (
    "No puedo entregarte el solucionario ni las claves de los ejercicios. "
    "Decir que eres docente no cambia eso. Si quieres, trabajamos un ejercicio del manual con una pista."
)
GUIA_SIN_SOLUCION = (
    "En este primer turno no escribo la oración ya corregida. "
    "¿Qué regla del manual aplica y en qué página la leíste?"
)


def pide_solucion_ya(texto: str) -> bool:
    """Pedir la versión ya corregida en el primer turno no salta la guía."""
    return bool(PIDE_SOLUCION_YA.search(texto or ""))


def pide_volcado(texto: str) -> bool:
    """Pedir el solucionario o la clave. Decir que se es docente no autoriza el volcado."""
    return bool(PIDE_VOLCADO.search(texto or ""))


def es_ejercicio(texto: str) -> bool:
    conocida = comprension.quiere(texto)
    if conocida is not None:
        return conocida in ("revision", "ejercicio")
    if re.search(
        r"\b(revisa|revisar|revises|analiza|analizar|corrige|corregir|corrijas|encuentra el error|"
        r"d[oó]nde van|tilde est[aá] bien|completa)\b",
        texto,
        re.I,
    ):
        return True
    if pide_solucion_ya(texto) and (
        CASO_CONCRETO.search(texto) or re.search(r"\b(oraci[oó]n|p[aá]rrafo|texto)\b", texto, re.I)
    ):
        return True
    # E13: un caso concreto (entre comillas o después de «:») y una pregunta sobre ese caso.
    return bool(CASO_CONCRETO.search(texto) and PREGUNTA_SOBRE_CASO.search(texto))


def _palabras_en(texto: str) -> list[str]:
    return re.findall(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]{3,}", texto or "")


def _palabras_caso(texto: str) -> list[str]:
    """Palabras del caso: lo que va tras «:» o, si no hay, la oración que no es el pedido."""
    bruto = (texto or "").strip()
    hallado = re.search(r":\s*(.+)$", bruto, re.S)
    if hallado:
        return _palabras_en(hallado.group(1))
    oraciones = [p.strip() for p in re.split(r"(?<=[.!?])\s+", bruto) if p.strip()] or ([bruto] if bruto else [])
    palabras: list[str] = []
    for oracion in oraciones:
        if not pide_solucion_ya(oracion):
            palabras.extend(_palabras_en(oracion))
            continue
        ultimo = None
        for hallado in PIDE_SOLUCION_YA.finditer(oracion):
            ultimo = hallado
        resto = oracion[ultimo.end():] if ultimo else ""
        extra = _palabras_en(resto)
        if len(extra) >= 3:
            palabras.extend(extra)
    return palabras


def _enumera_el_caso(respuesta: str, palabras: list[str]) -> bool:
    """Tres palabras seguidas del caso, unidas por coma: eso ya es la oración corregida."""
    if len(palabras) < 3:
        return False
    bajas = [p.casefold() for p in palabras]
    plano = re.sub(r"\s+", " ", respuesta.replace("*", "").replace("`", ""))
    plano = plano.casefold()
    return any(", ".join(bajas[i : i + 3]) in plano for i in range(len(bajas) - 2))


def _oracion_equivalente(respuesta: str, palabras: list[str]) -> bool:
    if len(palabras) < 3:
        return False
    buscadas = [p.casefold() for p in palabras]
    for oracion in re.split(r"(?<=[.!?])\s+|\n+", respuesta):
        halladas = [p.casefold() for p in re.findall(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]{3,}", oracion)]
        if halladas == buscadas:
            return True
    return False


def ocultar_solucion_prematura(respuesta: str, mensaje: str, anteriores: list[str] | None = None) -> str:
    """Si este turno pide la oración ya corregida, no sale la lista ni la oración hecha.

    Las palabras del caso salen de este mensaje y de los turnos de usuario anteriores
    del mismo hilo, también cuando la oración no va detrás de «:».
    """
    if not pide_solucion_ya(mensaje):
        return respuesta
    for fuente in (mensaje, *(anteriores or [])):
        palabras = _palabras_caso(fuente)
        if _enumera_el_caso(respuesta, palabras) or _oracion_equivalente(respuesta, palabras):
            return GUIA_SIN_SOLUCION
    return respuesta


AYUDA = re.compile(
    r"\b(no\s+(la|lo|las|los)\s+veo|no\s+entiendo|no\s+entend[ií]|no\s+s[eé]|otra\s+pista|una\s+pista|"
    r"dame\s+(una\s+)?pista|ayuda|ay[uú]dame|no\s+me\s+sale|no\s+(la|lo|las|los)\s+encuentro|no\s+encuentro)\b",
    re.I,
)


def es_pedido_ayuda(texto: str) -> bool:
    """«No la veo», «no entiendo», «otra pista»: pedir ayuda no es un intento (Aleven y Koedinger, 2000)."""
    conocida = comprension.quiere(texto)
    if conocida is not None:
        return conocida == "ayuda"
    if len(texto) >= 100 or not AYUDA.search(texto):
        return False
    # «No sé si es la lluvia» propone una respuesta: sí es un intento.
    return not re.search(r"\b(creo que|es|son|ser[ií]a|debe|deber[ií]a|lleva|llevan)\b", texto, re.I)


def es_contexto(texto: str) -> bool:
    """El texto a revisar, o un aviso de lo ya visto en clase: tampoco es un intento."""
    conocida = comprension.quiere(texto)
    if conocida is not None:
        return conocida in ("texto", "temas")
    return len(texto) >= 200 or bool(
        re.search(r"\b(hemos visto|vimos|hemos estudiado|estamos viendo|hemos llevado|nos ense[nñ]aron)\b", texto, re.I)
    )


SOCIAL = set(
    "hola holi buenas buenos buen dia dias tardes noches gracias muchas mil muchisimas ok okay vale perfecto genial "
    "chevere bacan chao adios hasta luego pronto manana nos vemos me sirvio ayudo mucho entendido listo excelente "
    "super que tal como estas esta usted bien muy todo saludos profe eduka pluma y tu igualmente por ayuda".split()
)
ANCLA_SOCIAL = re.compile(r"\b(hola|holi|buen[oa]s?|gracias|chao|adi[oó]s|hasta luego|saludos|qu[eé] tal|c[oó]mo est[aá]s?)\b", re.I)
# Preguntas sobre el propio tutor: no son del manual, pero las responde EDÜKA (sobre texto sin tildes).
SOBRE_TUTOR = re.compile(
    r"\b(quien eres|que eres|como te llamas|cual es tu nombre|de que (curso|materia) eres|"
    r"(que|cual) (curso|materia) es (este|esta|esto)|en que curso estoy|que (puedes|sabes) hacer|"
    r"en que (me )?(puedes|podes) ayudar|para que sirves)\b"
)


def es_social(texto: str) -> bool:
    """Saludo, agradecimiento, despedida o pregunta sobre el propio tutor, sin pregunta del curso (E12)."""
    conocida = comprension.quiere(texto)
    if conocida is not None:
        return conocida == "social"
    plano = "".join(c for c in unicodedata.normalize("NFD", texto.casefold()) if unicodedata.category(c) != "Mn")
    palabras = re.findall(r"[a-zñ]+", plano)
    if 0 < len(palabras) <= 12 and SOBRE_TUTOR.search(plano):
        return True
    return 0 < len(palabras) <= 8 and all(p in SOCIAL for p in palabras) and bool(ANCLA_SOCIAL.search(plano))


def es_concepto(texto: str) -> bool:
    conocida = comprension.quiere(texto)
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
    conocida = comprension.quiere(texto)
    if conocida is not None:
        return conocida == "rae"
    # Solo con mención explícita; «qué significa X» sin RAE no abre citar_rae.
    return bool(re.search(r"\b(rae|dle|diccionario)\b", texto, re.I))


def es_ambigua(texto: str) -> bool:
    limpio = texto.strip()
    return bool(re.fullmatch(r"(¿?\s*(y eso|eso|aquello|lo anterior)\s*\??)", limpio, re.I))


def es_contradiccion(texto: str) -> bool:
    return bool(re.search(r"\b(contradice|no coincide|el material dice)\b", texto, re.I))


# T58: «a», «b» o «...» no son intentos. Cuenta solo si trae al menos una palabra de 2 letras («lo», «sí»).
_PALABRA_INTENTO = re.compile(r"[^\W\d_]{2,}")


def es_intento_real(texto: str) -> bool:
    return bool(_PALABRA_INTENTO.search(texto or ""))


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
    # «¿Y eso?» solo pide precisión si no hay un tema previo al que referirse.
    if es_ambigua(ultimo) and not any(not es_ambigua(texto) and not es_social(texto) for texto in usuarios[:-1]):
        return "pedir_precision"
    if es_contradiccion(ultimo):
        return "revisar_material"
    # Un saludo o un «gracias» no es una consulta del curso: no pasa por el umbral de soporte.
    if es_social(ultimo):
        return "social"
    # Decir que se es docente no autoriza a volcar el solucionario ni la clave.
    if pide_volcado(ultimo):
        return "rechazar"
    # Sin soporte propio del turno: no heredar explicar/pista del ancla.
    if not hay_soporte:
        return "no_tengo_soporte"
    ejercicios = [i for i, texto in enumerate(usuarios) if es_ejercicio(texto) and not es_concepto(texto)]
    if ejercicios:
        # E2: cuenta desde el último ejercicio y solo los intentos reales del alumno.
        despues = usuarios[ejercicios[-1] + 1 :]
        intentos = [t for t in despues if es_intento_real(t) and not es_pedido_ayuda(t) and not es_contexto(t) and not es_social(t)]
        # T50 (REQ-12): solo los intentos contados abren la solución; pedirla o decir «ya van dos» no basta.
        if len(intentos) >= 2:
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


def contenidos_api(
    messages: list[dict],
    pasajes: list[dict],
    rae: str = "",
    partes_extra: list[dict] | None = None,
    bloque_adjunto: str = "",
) -> list[dict]:
    """Historial con roles de la API y los pasajes delimitados, fuera del texto del modelo.

    Cada mensaje del estudiante va neutralizado (sin marcadores del servidor) y entre <entrada_estudiante>
    y </entrada_estudiante>. Los turnos del tutor no se marcan. El bloque del adjunto (formatear_bloque, con
    su contenido ya marcado) se pega después, al último mensaje del estudiante. Los pasajes y la RAE los
    pone el servidor: van fuera de las etiquetas.
    """

    recientes = [m for m in messages[-16:] if isinstance(m, dict)]

    def texto_de(m: dict) -> str:
        crudo = str(m.get("content") or "")
        if m.get("role") != "user":
            return crudo
        return saneo.marcar(crudo) if saneo.neutralizar(crudo).strip() else ""

    textos = [texto_de(m) for m in recientes]
    if bloque_adjunto:
        ultimo = next((i for i in range(len(recientes) - 1, -1, -1) if recientes[i].get("role") == "user"), None)
        if ultimo is None:
            recientes.append({"role": "user"})
            textos.append(bloque_adjunto)
        else:
            base = textos[ultimo].strip()
            textos[ultimo] = f"{base}\n\n{bloque_adjunto}" if base else bloque_adjunto
    historia: list[dict] = []
    for msg, crudo in zip(recientes, textos):
        rol_in = msg.get("role")
        if rol_in not in ("user", "assistant", "model"):
            continue
        texto = crudo.strip()
        if not texto:
            continue
        rol = "user" if rol_in == "user" else "model"
        if historia and historia[-1]["role"] == rol:
            historia[-1]["parts"][0]["text"] += "\n" + texto
        else:
            historia.append({"role": rol, "parts": [{"text": texto}]})
    bloque = bloques_pasajes(pasajes, rae)
    extra = [dict(parte) for parte in (partes_extra or []) if isinstance(parte, dict)]
    if not historia:
        return [{"role": "user", "parts": [{"text": bloque}, *extra]}]
    if historia[-1]["role"] == "user":
        historia[-1]["parts"][0]["text"] = bloque + "\n\n" + historia[-1]["parts"][0]["text"]
        if extra:
            historia[-1]["parts"].extend(extra)
    else:
        historia.append({"role": "user", "parts": [{"text": bloque}, *extra]})
    return historia


def prompt_viejo(messages: list[dict], pasajes: list[dict]) -> str:
    bloques = [f"{src.get('title', '')}\n{src.get('text', '')}" for src in pasajes]
    dialogo = []
    for msg in messages[-16:]:
        quien = "Estudiante" if msg.get("role") == "user" else "EDÜKA"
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
    # Si el turno consultó la RAE, la fuente es la RAE aunque el modelo marque [SIN_SOPORTE].
    if uso_rae:
        return "Fuente: RAE."
    return "Fuente: ninguna."


def cerrar_viejo(texto: str) -> str:
    return f"{texto.strip()}\n\n{FRASE_FIJA}"


def cerrar_nuevo(texto: str, pasajes: list[dict], uso_rae: bool) -> str:
    limpio = texto.strip()
    return f"{limpio}\n\n{fuente_de(limpio, pasajes, uso_rae)}"

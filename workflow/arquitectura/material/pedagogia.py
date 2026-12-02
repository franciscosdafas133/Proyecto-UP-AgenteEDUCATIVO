"""Política pedagógica de D4. No llama al modelo."""

from __future__ import annotations

import re

FRASE_FIJA = "Basado en el material del curso."


def es_ejercicio(texto: str) -> bool:
    return bool(
        re.search(
            r"\b(revisa|analiza|corrige|encuentra el error|d[oó]nde van|tilde est[aá] bien|completa)\b",
            texto,
            re.I,
        )
    )


def es_concepto(texto: str) -> bool:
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
    # Sin soporte propio del turno: no heredar explicar/pista del ancla.
    if not hay_soporte:
        return "no_tengo_soporte"
    ejercicio = next((i for i, texto in enumerate(usuarios) if es_ejercicio(texto) and not es_concepto(texto)), None)
    if ejercicio is not None:
        seguimientos = len(usuarios) - ejercicio - 1
        if seguimientos >= 2 or re.search(r"expl[ií]came la soluci[oó]n|ya van dos", ultimo, re.I):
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

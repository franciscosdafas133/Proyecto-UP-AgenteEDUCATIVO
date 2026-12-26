"""Conversión entre página impresa del manual 2027-0 y página del PDF.

El índice, `page`, los pasajes y las respuestas guardadas usan la página del PDF (5–156).
Cuando el alumno pregunta por una página del manual impreso (1–152), este módulo la traduce
una sola vez a la del PDF (impresa + 4) sin tocar adjuntos, párrafos del alumno ni citas ajenas.
"""

from __future__ import annotations

import re

DESFASE = 4
MIN_PDF = 5
MAX_PDF = 156
MIN_IMPRESA = 1
MAX_IMPRESA = MAX_PDF - DESFASE
MAX_RANGO_EXPANSION = 5
MAX_PREGUNTA_LARGO = 200

_MARCA_ADJUNTO = "<<<ARCHIVO ADJUNTO"
_PIDE_REVISION_PREFIJO = re.compile(
    r"^\s*(?:por\s+favor[,\s]+)?(?:hola[,\s]+)?(?:ed[uü]ka[,\s]+)?"
    r"(?:revisa\w*|corrig\w*|corrij\w*|analiz\w*|mejor\w*|eval[uú]\w*|f[ií]jate\s+en|"
    r"aqu[ií]\s+(?:est[aá]|va)\s+mi\s+(?:p[aá]rrafo|texto|ensayo|redacci[oó]n|oraci[oó]n))"
    r"[^:\n]{0,120}:",
    re.I,
)
_FIN_ORACION = re.compile(r"(?<=[.!?])\s+")

_PROTEGIDO = re.compile(
    r"```[\s\S]*?(?:```|$)|`[^`\n]+`|«[^«»\n]+»|“[^“”\n]+”|\"[^\"\n]+\"|‘[^‘’\n]+’"
)
_INICIO_CITA = re.compile(
    r"(?<![A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9_.])((?:pp?|p[aá]gs?)\.[ \t\u00a0]*|p[aá]ginas?[ \t\u00a0]+)(\d+)",
    re.I,
)
_MARCADOR_PLURAL = re.compile(r"^(?:pp\.|p[aá]gs\.|p[aá]ginas)", re.I)
_RANGO = re.compile(r"^(?:([ \t\u00a0]*[–—-][ \t\u00a0]*)|([ \t\u00a0]+a(?:l|[ \t\u00a0]+la)?[ \t\u00a0]+))(\d+)", re.I)
_LISTA_CON_MARCADOR = re.compile(
    r"^((?:,[ \t\u00a0]*|[ \t\u00a0]+(?:y|e)[ \t\u00a0]+)(?:(?:pp?|p[aá]gs?)\.[ \t\u00a0]*|p[aá]ginas?[ \t\u00a0]+))(\d+)",
    re.I,
)
_LISTA_COMA = re.compile(r"^(,[ \t\u00a0]+)(\d+)")
_LISTA_Y = re.compile(r"^([ \t\u00a0]+(?:y|e)[ \t\u00a0]+(?:la[ \t\u00a0]+)?)(\d+)", re.I)

_PREFIJO_MANUAL_EN_PAREN = re.compile(
    r"^(?:(?:en\s+)?(?:el\s+)?manual(?:\s+\d{4}(?:-\d)?)?|(?:el\s+)?material(?:\s+del\s+curso)?|"
    r"proped[eé]utico(?:\s+en\s+lenguaje)?|teor[ií]a|ejercicios?|anexo|lecturas?|por\s+ejemplo|"
    r"p\.\s*ej\.|ej\.|v[eé]ase|ver|cf\.?|cfr\.?|es\s+decir|o\s+sea|as[ií]|aqu[ií]|tambi[eé]n|"
    r"adem[aá]s|luego|despu[eé]s|antes)\s*,$",
    re.I,
)
_ANIO_EN_PAREN = re.compile(r"(?:^|[^\d])(?:1[5-9]\d{2}|20\d{2})[a-z]?(?:[^\d]|$)")
_PREFIJO_BIBLIO_CERCANO = re.compile(
    r"(?:(?:^|[^\d])(?:1[5-9]\d{2}|20\d{2})[a-z]?\s*\)?|\bs\.\s*f\.|"
    r"\b(?:ib[ií]d|op\.\s*cit|loc\.\s*cit)\.?|\b(?:vol|tomo|cap|ed)\.\s*\d+|"
    r"\b(?:la\s+RAE|Real\s+Academia(?:\s+Espa[nñ]ola)?|el\s+diccionario|el\s+DLE|el\s+DPD|"
    r"la\s+NGLE|la\s+OLE|(?:mi|tu|su|ese|esa|otro|otra|nuestr[oa])\s+"
    r"(?:texto|ensayo|archivo|documento|pdf|trabajo|cuaderno|libro|novela|obra|art[ií]culo|informe|tesis)|"
    r"la\s+novela|el\s+libro|el\s+art[ií]culo|la\s+revista)(?:\s*\(\s*\d{4}[a-z]?\s*\))?)"
    r"[ \t\u00a0]*,?[ \t\u00a0]*$",
    re.I,
)
_DESPUES_AJENO = re.compile(
    r"^[ \t\u00a0]+(?:de(?:l|[ \t\u00a0]+la)?[ \t\u00a0]+(?:libro|diccionario|novela|obra|ensayo|"
    r"art[ií]culo|revista|tesis|informe|archivo|documento|pdf|trabajo|cuaderno|rae|real\s+academia|"
    r"dle|dpd|ngle|ole)|de[ \t\u00a0]+(?:mi|tu|su|ese|esa|este|esta|otro|otra|nuestr[oa])[ \t\u00a0]+"
    r"(?:libro|texto|ensayo|archivo|documento|pdf|trabajo|cuaderno|novela|obra|informe|tesis|art[ií]culo))\b",
    re.I,
)


def a_impresa(pagina_pdf: int) -> int | None:
    if isinstance(pagina_pdf, int) and not isinstance(pagina_pdf, bool) and MIN_PDF <= pagina_pdf <= MAX_PDF:
        return pagina_pdf - DESFASE
    return None


def a_pdf(pagina_impresa: int) -> int | None:
    if isinstance(pagina_impresa, int) and not isinstance(pagina_impresa, bool) and MIN_IMPRESA <= pagina_impresa <= MAX_IMPRESA:
        return pagina_impresa + DESFASE
    return None


def _parentesis_abierto(texto: str, pos: int) -> int:
    linea = texto.rfind("\n", 0, pos)
    for i in range(pos - 1, linea, -1):
        ch = texto[i]
        if ch == ")":
            return -1
        if ch == "(":
            return i
    return -1


def _es_referencia_ajena(texto: str, inicio: int, fin: int, abierto: int) -> bool:
    if abierto != -1:
        dentro_antes = texto[abierto + 1 : inicio].strip()
        if dentro_antes:
            if dentro_antes.endswith(","):
                if not _PREFIJO_MANUAL_EN_PAREN.match(dentro_antes):
                    return True
            elif _ANIO_EN_PAREN.search(dentro_antes):
                return True
    linea_inicio = max(0, texto.rfind("\n", 0, inicio) + 1, inicio - 120)
    antes = texto[linea_inicio:inicio]
    if _PREFIJO_BIBLIO_CERCANO.search(antes):
        return True
    if _DESPUES_AJENO.match(texto[fin : fin + 60]):
        return True
    return False


def _numero_valido_despues(texto: str, fin: int) -> bool:
    siguiente = texto[fin : fin + 3]
    if re.match(r"^\.\d", siguiente):
        return False
    if re.match(r"^[%°ºª]", siguiente):
        return False
    return True


def _es_parrafo_alumno(texto: str) -> bool:
    limpio = texto.strip()
    if len(limpio) >= MAX_PREGUNTA_LARGO:
        return True
    oraciones = [p.strip() for p in _FIN_ORACION.split(limpio) if p.strip()]
    return len(oraciones) >= 3


def _rango_analizable(texto: str) -> tuple[str, str]:
    """Separa la pregunta del texto adjunto o del párrafo pegado por el alumno."""
    if not texto:
        return "", ""
    corte = len(texto)
    idx_adj = texto.find(_MARCA_ADJUNTO)
    if idx_adj != -1:
        corte = min(corte, idx_adj)
    cabeza = texto[:corte]
    m_rev = _PIDE_REVISION_PREFIJO.match(cabeza)
    if m_rev and cabeza[m_rev.end() :].strip():
        corte = m_rev.end()
    return texto[:corte], texto[corte:]


def _procesar(texto: str, convertir: bool) -> tuple[str, list[int]]:
    if not isinstance(texto, str) or not texto:
        return str(texto or ""), []
    cabeza, cola = _rango_analizable(texto)
    if not cabeza or _es_parrafo_alumno(cabeza):
        return texto, []

    paginas: list[int] = []

    def agregar_pagina(n: int) -> None:
        if n not in paginas:
            paginas.append(n)

    def procesar_segmento(segmento: str, offset: int) -> str:
        salida: list[str] = []
        cursor = 0
        pos_busqueda = 0
        while True:
            match = _INICIO_CITA.search(segmento, pos_busqueda)
            if not match:
                break
            inicio_local = match.start()
            inicio_global = offset + inicio_local
            marcador = match.group(1)
            plural = bool(_MARCADOR_PLURAL.match(marcador))
            abierto = _parentesis_abierto(cabeza, inicio_global)
            en_parentesis = abierto != -1

            items = [{
                "sep": marcador,
                "raw": match.group(2),
                "end": inicio_local + len(match.group(0)),
                "es_fin_rango": False,
            }]
            pos = match.end()
            while pos < len(segmento):
                resto = segmento[pos:]
                if not items[-1]["es_fin_rango"]:
                    mr = _RANGO.match(resto)
                    if mr:
                        sep = mr.group(1) or mr.group(2)
                        items.append({
                            "sep": sep,
                            "raw": mr.group(3),
                            "end": pos + len(mr.group(0)),
                            "es_fin_rango": True,
                        })
                        pos += len(mr.group(0))
                        continue
                mlm = _LISTA_CON_MARCADOR.match(resto)
                if mlm:
                    items.append({
                        "sep": mlm.group(1),
                        "raw": mlm.group(2),
                        "end": pos + len(mlm.group(0)),
                        "es_fin_rango": False,
                    })
                    pos += len(mlm.group(0))
                    continue
                mlc = _LISTA_COMA.match(resto)
                if mlc and (en_parentesis or plural):
                    items.append({
                        "sep": mlc.group(1),
                        "raw": mlc.group(2),
                        "end": pos + len(mlc.group(0)),
                        "es_fin_rango": False,
                    })
                    pos += len(mlc.group(0))
                    continue
                mly = _LISTA_Y.match(resto)
                if mly and (en_parentesis or plural or re.search(r"\bla\b", mly.group(1), re.I)):
                    items.append({
                        "sep": mly.group(1),
                        "raw": mly.group(2),
                        "end": pos + len(mly.group(0)),
                        "es_fin_rango": False,
                    })
                    pos += len(mly.group(0))
                    continue
                break

            fin_local = pos
            fin_global = offset + fin_local
            pos_busqueda = fin_local
            salida.append(segmento[cursor:inicio_local])
            cursor = fin_local

            if _es_referencia_ajena(cabeza, inicio_global, fin_global, abierto):
                salida.append(segmento[inicio_local:fin_local])
                continue

            valores: list[int] = []
            validos = True
            for i, item in enumerate(items):
                if item["raw"].startswith("0") or not _numero_valido_despues(cabeza, offset + item["end"]):
                    validos = False
                    break
                n = int(item["raw"])
                pdf = a_pdf(n) if convertir else (n if MIN_PDF <= n <= MAX_PDF else None)
                if pdf is None:
                    validos = False
                    break
                if item["es_fin_rango"] and pdf < valores[i - 1]:
                    validos = False
                    break
                valores.append(pdf)

            if not validos:
                salida.append(segmento[inicio_local:fin_local])
                continue

            for i, item in enumerate(items):
                if item["es_fin_rango"]:
                    inicio_rango = valores[i - 1]
                    for p in range(inicio_rango, min(valores[i] + 1, inicio_rango + MAX_RANGO_EXPANSION)):
                        agregar_pagina(p)
                else:
                    agregar_pagina(valores[i])
                salida.append(item["sep"] + str(valores[i]))

        salida.append(segmento[cursor:])
        return "".join(salida)

    partes: list[str] = []
    cursor = 0
    for m in _PROTEGIDO.finditer(cabeza):
        if m.start() > cursor:
            partes.append(procesar_segmento(cabeza[cursor : m.start()], cursor))
        partes.append(m.group(0))
        cursor = m.end()
    if cursor < len(cabeza):
        partes.append(procesar_segmento(cabeza[cursor:], cursor))
    return "".join(partes) + cola, paginas


def convertir_y_paginas(texto: str) -> tuple[str, list[int]]:
    """Convierte páginas impresas a PDF en la pregunta del alumno y devuelve las páginas PDF pedidas."""
    return _procesar(texto, convertir=True)


def pregunta_a_pdf(texto: str) -> str:
    """Convierte las páginas impresas de una pregunta del alumno a páginas del PDF."""
    convertido, _ = _procesar(texto, convertir=True)
    return convertido


def paginas_pedidas(texto: str) -> list[int]:
    """Páginas del PDF correspondientes a las páginas impresas pedidas por el alumno."""
    _, paginas = _procesar(texto, convertir=True)
    return paginas


def paginas_pdf_en_consulta(texto: str) -> list[int]:
    """Extrae páginas del PDF ya mencionadas en una consulta interna (sin volver a sumar el desfase)."""
    _, paginas = _procesar(texto, convertir=False)
    return paginas


def mensajes_a_pdf(messages: list[dict]) -> list[dict]:
    """Copia del historial con las preguntas del alumno convertidas a páginas del PDF."""
    salida: list[dict] = []
    for msg in messages:
        if isinstance(msg, dict) and msg.get("role") == "user" and isinstance(msg.get("content"), str):
            salida.append({**msg, "content": pregunta_a_pdf(msg["content"])})
        else:
            salida.append(msg)
    return salida


def pasajes_por_pagina(paginas: list[int], corpus: dict, score: float = 1.0) -> list[dict]:
    """Devuelve los pasajes del corpus correspondientes a las páginas PDF dadas, en orden y sin repetir."""
    if not paginas or not corpus:
        return []
    por_pagina = {int(src["page"]): src for src in corpus.values() if isinstance(src, dict) and "page" in src}
    salida: list[dict] = []
    vistas: set[int] = set()
    for pagina in paginas:
        if pagina in vistas or pagina not in por_pagina:
            continue
        vistas.add(pagina)
        src = por_pagina[pagina]
        salida.append({
            "passage_id": src["id"],
            "page": src["page"],
            "title": src["title"],
            "text": src["text"],
            "score": score,
        })
    return salida

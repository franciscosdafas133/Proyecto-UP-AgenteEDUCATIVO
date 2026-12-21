"""Procesamiento seguro de archivos adjuntos del chat (texto, PDF, DOCX e imágenes)."""

from __future__ import annotations

import base64
import binascii
import io
import re
import xml.etree.ElementTree as ET
import zipfile
from concurrent.futures import ThreadPoolExecutor

import saneo

MAX_TEXTO = 12_000
MAX_IMAGENES = 3
MAX_BYTES_IMAGEN = 650_000
MAX_BYTES_DOCX = 2_600_000
MAX_XML_DESCOMPRIMIDO = 4_000_000
MAX_MIEMBROS_DOCX = 200

MIME_DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
MIMES_IMAGEN = ("image/jpeg", "image/png", "image/webp")

_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u200b-\u200d\ufeff]")
_DTD_O_ENTIDAD = re.compile(r"<!(?:DOCTYPE|ENTITY)\b", re.I)
_DELIMITADORES = re.compile(r"<<<|>>>")
_COMILLAS = re.compile(r"[«»\"“”'`‘’]")
MAX_NOMBRE = 60
_MARCA_ADJUNTO = "<<<ARCHIVO ADJUNTO:"
_W_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_MAX_NODOS_XML = 100_000


def limpiar_nombre(nombre: str) -> str:
    # El nombre va entre «» en la nota del servidor: sin comillas ni frases de control no puede cerrarla.
    limpio = _CONTROL.sub("", str(nombre or "")).replace("\r", " ").replace("\n", " ")
    limpio = _DELIMITADORES.sub("", limpio)
    limpio = _COMILLAS.sub("", limpio)
    limpio = saneo.neutralizar(limpio).replace(saneo.OMITIDO, "")
    limpio = " ".join(limpio.split())
    return limpio[:MAX_NOMBRE].strip() or "archivo"


def limpiar_texto(texto: str, limite: int = MAX_TEXTO) -> str:
    limpio = str(texto or "").replace("\r\n", "\n").replace("\r", "\n")
    limpio = _CONTROL.sub("", limpio)
    limpio = limpio.replace("<<<", "«««").replace(">>>", "»»»")
    limpio = re.sub(r"\n{3,}", "\n\n", limpio).strip()
    return limpio[:limite].rstrip() if len(limpio) > limite else limpio


def _texto_parrafo(nodo: ET.Element) -> str:
    partes: list[str] = []
    for elem in nodo.iter():
        tag = elem.tag
        if tag == f"{_W_NS}t" and elem.text:
            partes.append(elem.text)
        elif tag == f"{_W_NS}tab":
            partes.append("\t")
        elif tag in (f"{_W_NS}br", f"{_W_NS}cr"):
            partes.append("\n")
    return "".join(partes).strip()


def _extraer_bloques(contenedor: ET.Element, salida: list[str]) -> None:
    """Recorrido iterativo en orden de documento (preorden) para evitar RecursionError."""
    pila: list[ET.Element] = list(reversed(list(contenedor)))
    visitados = 0
    while pila:
        nodo = pila.pop()
        visitados += 1
        if visitados > _MAX_NODOS_XML:
            raise ValueError("Documento XML demasiado complejo")
        tag = nodo.tag
        if tag == f"{_W_NS}p":
            linea = _texto_parrafo(nodo)
            if linea:
                salida.append(linea)
        elif tag == f"{_W_NS}tbl":
            filas: list[str] = []
            for fila in nodo.findall(f"{_W_NS}tr"):
                celdas: list[str] = []
                for celda in fila.findall(f"{_W_NS}tc"):
                    parrafos_celda: list[str] = []
                    subpila: list[ET.Element] = list(reversed(list(celda)))
                    while subpila:
                        sub = subpila.pop()
                        visitados += 1
                        if visitados > _MAX_NODOS_XML:
                            raise ValueError("Documento XML demasiado complejo")
                        if sub.tag == f"{_W_NS}p":
                            linea_c = _texto_parrafo(sub)
                            if linea_c:
                                parrafos_celda.append(linea_c)
                        else:
                            subpila.extend(reversed(list(sub)))
                    texto_celda = " ".join(parrafos_celda).strip()
                    if texto_celda:
                        celdas.append(texto_celda)
                if celdas:
                    filas.append(" | ".join(celdas))
            if filas:
                salida.append("\n".join(filas))
        else:
            # Contenedores estructurados (p. ej. w:sdt / w:sdtContent).
            pila.extend(reversed(list(nodo)))


def _contiene_dtd_o_entidad(xml_bytes: bytes) -> bool:
    """Detecta DOCTYPE/ENTITY incluso en XML codificado en UTF-16."""
    if xml_bytes.startswith((b"\xff\xfe", b"\xfe\xff")) or b"\x00" in xml_bytes[:200]:
        for enc in ("utf-16", "utf-16-le", "utf-16-be"):
            try:
                texto_xml = xml_bytes.decode(enc)
                return bool(_DTD_O_ENTIDAD.search(texto_xml))
            except UnicodeDecodeError:
                continue
        return True
    texto_xml = xml_bytes.decode("utf-8", errors="ignore")
    return bool(_DTD_O_ENTIDAD.search(texto_xml))


def extraer_docx(datos_base64: str) -> str:
    """Extrae texto plano de un archivo .docx con protección contra zip bombs y DTD/XXE."""
    if not isinstance(datos_base64, str) or not datos_base64:
        raise ValueError("DOCX vacío")
    try:
        crudo = base64.b64decode(datos_base64, validate=True)
    except (ValueError, binascii.Error) as exc:
        raise ValueError("DOCX base64 inválido") from exc
    if not 16 <= len(crudo) <= MAX_BYTES_DOCX:
        raise ValueError("DOCX fuera del tamaño permitido")

    with zipfile.ZipFile(io.BytesIO(crudo)) as archivo:
        miembros = archivo.infolist()
        if len(miembros) > MAX_MIEMBROS_DOCX:
            raise ValueError("DOCX con demasiados archivos internos")
        try:
            info = archivo.getinfo("word/document.xml")
        except KeyError as exc:
            raise ValueError("El archivo .docx no contiene word/document.xml") from exc
        if info.file_size > MAX_XML_DESCOMPRIMIDO:
            raise ValueError("Contenido XML del DOCX demasiado grande")
        with archivo.open(info) as flujo:
            xml_bytes = flujo.read(MAX_XML_DESCOMPRIMIDO + 1)
        if len(xml_bytes) > MAX_XML_DESCOMPRIMIDO:
            raise ValueError("Contenido XML del DOCX excede el límite al descomprimir")

    if _contiene_dtd_o_entidad(xml_bytes):
        raise ValueError("DOCX contiene declaraciones XML no permitidas")

    raiz = ET.fromstring(xml_bytes)
    cuerpo = raiz.find(f"{_W_NS}body")
    bloques: list[str] = []
    _extraer_bloques(cuerpo if cuerpo is not None else raiz, bloques)
    return limpiar_texto("\n\n".join(bloques))


def validar_imagen(item: dict) -> dict | None:
    if not isinstance(item, dict):
        return None
    mime = item.get("mimeType")
    datos_b64 = item.get("datosBase64")
    if mime not in MIMES_IMAGEN or not isinstance(datos_b64, str) or not datos_b64:
        return None
    try:
        crudo = base64.b64decode(datos_b64, validate=True)
    except (ValueError, binascii.Error):
        return None
    if not 4 <= len(crudo) <= MAX_BYTES_IMAGEN:
        return None
    if mime == "image/jpeg" and not crudo.startswith(b"\xff\xd8\xff"):
        return None
    if mime == "image/png" and not crudo.startswith(b"\x89PNG\r\n\x1a\n"):
        return None
    if mime == "image/webp" and not (len(crudo) >= 12 and crudo[:4] == b"RIFF" and crudo[8:12] == b"WEBP"):
        return None
    return {"inlineData": {"mimeType": mime, "data": datos_b64}}


def _transcribir_imagenes(partes_imagen: list[dict], transcribir_fn) -> str:
    jpegs = [
        p["inlineData"]["data"]
        for p in partes_imagen
        if p.get("inlineData", {}).get("mimeType") == "image/jpeg"
    ]
    if not jpegs or transcribir_fn is None:
        return ""

    def leer_una(b64: str) -> str:
        try:
            res = transcribir_fn(b64)
        except (Exception, SystemExit):  # noqa: BLE001 — fallback visual con inlineData
            return ""
        if isinstance(res, dict) and res.get("ok") and res.get("legible"):
            return str(res.get("texto") or "").strip()
        return ""

    if len(jpegs) == 1:
        return limpiar_texto(leer_una(jpegs[0]))

    with ThreadPoolExecutor(max_workers=min(len(jpegs), MAX_IMAGENES)) as pool:
        resultados = list(pool.map(leer_una, jpegs))
    paginas = [
        f"--- Página {i} ---\n{txt}"
        for i, txt in enumerate(resultados, start=1)
        if txt
    ]
    return limpiar_texto("\n\n".join(paginas))


def preparar_adjunto(adjunto: dict | None, transcribir_fn=None) -> dict | None:
    """Valida y normaliza un adjunto recibido desde /api/chat."""
    if not isinstance(adjunto, dict):
        return None
    tipo = str(adjunto.get("tipo") or "").strip()
    if tipo not in ("texto", "imagen", "pdf", "documento"):
        return None
    nombre = limpiar_nombre(adjunto.get("nombre") or "archivo")
    paginas = adjunto.get("paginas") if isinstance(adjunto.get("paginas"), int) and not isinstance(adjunto.get("paginas"), bool) else None
    texto = ""
    partes_imagen: list[dict] = []
    aviso = ""

    if tipo == "texto":
        texto = limpiar_texto(adjunto.get("texto") or "")
        if not texto:
            aviso = "El archivo de texto adjunto estaba vacío."
    elif tipo == "documento":
        if adjunto.get("mimeType") != MIME_DOCX:
            aviso = "Formato de documento no compatible."
        else:
            try:
                texto = extraer_docx(str(adjunto.get("datosBase64") or ""))
                if not texto:
                    aviso = "El documento Word (.docx) no contenía texto legible."
            except (ValueError, zipfile.BadZipFile, ET.ParseError, OSError, RecursionError):
                aviso = "No se pudo leer el contenido del documento Word (.docx)."
    elif tipo in ("imagen", "pdf"):
        if tipo == "pdf" and adjunto.get("texto"):
            texto = limpiar_texto(adjunto.get("texto") or "")
        crudas = adjunto.get("imagenes")
        if isinstance(crudas, list):
            for item in crudas[:MAX_IMAGENES]:
                parte = validar_imagen(item)
                if parte:
                    partes_imagen.append(parte)
        if not texto and partes_imagen and transcribir_fn is not None:
            texto = _transcribir_imagenes(partes_imagen, transcribir_fn)
        if not texto and not partes_imagen:
            aviso = "No se pudo procesar el contenido del archivo adjunto."

    return {
        "nombre": nombre,
        "tipo": tipo,
        "texto": texto,
        "partes_imagen": partes_imagen,
        "paginas": paginas,
        "aviso": aviso,
    }


def formatear_bloque(info: dict) -> str:
    """Bloque del adjunto para el modelo. El texto va neutralizado y entre <entrada_estudiante> y
    </entrada_estudiante>; los marcadores <<<ARCHIVO ADJUNTO>>> son del servidor. info["texto"] queda igual."""
    nombre = limpiar_nombre(info.get("nombre") or "archivo")
    paginas = info.get("paginas")
    encabezado = f"{nombre} ({paginas} páginas)" if paginas and paginas > 1 else nombre
    texto = saneo.neutralizar(str(info.get("texto") or "")).strip()
    tiene_imagenes = bool(info.get("partes_imagen"))
    aviso = str(info.get("aviso") or "").strip()
    if texto:
        nota = "\n[Además se adjunta la imagen original para referencia visual.]" if tiene_imagenes else ""
        return f"<<<ARCHIVO ADJUNTO: {encabezado}>>>\n{saneo.marcar(texto)}{nota}\n<<<FIN ARCHIVO ADJUNTO>>>"
    if tiene_imagenes:
        return (
            f"<<<ARCHIVO ADJUNTO: {encabezado}>>>\n"
            "[Imagen adjunta enviada directamente para análisis visual.]\n"
            "<<<FIN ARCHIVO ADJUNTO>>>"
        )
    return f"<<<ARCHIVO ADJUNTO: {encabezado}>>>\n[{aviso or 'Archivo sin contenido extraíble.'}]\n<<<FIN ARCHIVO ADJUNTO>>>"


def consulta_para_busqueda(texto: str, limite_adjunto: int = 1200) -> str:
    """Recorta bloques de archivos adjuntos muy largos antes de embeber para RAG."""
    pos = texto.find(_MARCA_ADJUNTO)
    if pos < 0:
        return texto
    prefijo = texto[:pos].strip()
    resto = texto[pos : pos + limite_adjunto].strip()
    return f"{prefijo}\n{resto}".strip() if prefijo else resto

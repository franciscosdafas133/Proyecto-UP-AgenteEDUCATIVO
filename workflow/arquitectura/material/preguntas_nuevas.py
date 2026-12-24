#!/usr/bin/env python3
"""Convierte las preguntas propias (Solucionarios/_quiz/_nuevas/<tema>.txt) en ejercicios del quiz.

Las preguntas no las redacta el modelo del tutor: están escritas a mano con la teoría del manual y el
formato de los solucionarios (ver workflow/formato-preguntas-nuevas.md). El archivo queda fuera de git,
como los solucionarios. Aquí solo se leen, se comprueban y se entregan a importar_solucionarios.py.

    python preguntas_nuevas.py            # comprueba todos los temas y muestra los problemas
    python preguntas_nuevas.py coma nexos # solo esos temas

Formato de cada archivo: grupos que empiezan con «@» y una pregunta por línea.

    @ marcar | 20 | Marque los sustantivos comunes de la oración.
    > Explicación común del grupo (opcional).
    El *perro* ladra a la *luna*. :: Explicación propia (opcional).

    @ texto | 26 | Indique la clase del numeral. | Clase{cardinal|ordinal}
    @ texto:exacta | …            corrige solo por clave; también «contiene» y «abierta» (por defecto)
    @ texto | 27 | Indique el grado de cada adjetivo. | *{positivo|comparativo}    etiqueta propia por pregunta:
    Es alto y listo. => «alto»: positivo ; «listo»: positivo
    @ normativa | 38 | Corrija…          oración => error > corrección ; error 2 > corrección 2   (o => CORRECTA)
    @ eleccion | 128 | Elija…            texto => opción | *correcta | opción   («eleccion:fijo» no las baraja)
    @ conjunciones | 70 | Complete…      texto con ___ => respuesta ; respuesta 2
    @ puntuacion | 80 | Coloque…         Ayer [,] mi tía [,?] llegó.
    @ proposiciones | 91 | Encierre…     (Vino) y (se fue).
    @ sintaxis | 98 | Analice…           {La}MD {casa}N |S/P| {es}N {grande}PS.     o  ST/P …   o  OU – P …
    @ adjetivos | 25 | Una…              La casa grande[→casa]
    @ redaccion | 7 |                    consigna || texto de lectura :: respuesta modelo

«/» entre espacios separa respuestas alternativas; «|» las opciones. «\\n» es un salto de línea.
"""

from __future__ import annotations

import hashlib
import re
import sys
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from pathlib import Path

import auditar_banco_quiz as auditor
import ejercicios as e

ORIGEN = "nuevo"
PARECIDO_MAXIMO = 0.8  # por encima, la oración repite una del solucionario o de otra pregunta nueva
TRAMO = re.compile(r"\{([^}]*)\}(MD \(Ap\.\)|MI \(c\.c\.\)|M\.Imp\.|OD|OI|PS|PO|MP|MD|MI|NS|NP|N|C|A)(?=[\s.,;:?!»)]|$)")


class ErrorPregunta(Exception):
    pass


def _alternativas(valor: str) -> list[str]:
    return [v.strip() for v in re.split(r"\s+/\s+", valor.strip()) if v.strip()]


def _campo(declarado: str) -> dict:
    m = re.fullmatch(r"(.*?)(?:\{(.*)\})?", declarado.strip(), re.S)
    campo = {"etiqueta": m[1].strip()}
    if m[2]:
        campo["opciones"] = [o.strip() for o in m[2].split("|")]
    return campo


def _productos(listas: list[list[str]], pares: bool) -> list[dict]:
    from importar_solucionarios import Problema, combinaciones
    try:
        return combinaciones(listas, pares)
    except Problema as exc:
        raise ErrorPregunta(str(exc)) from exc


def _barajar(opciones: list[str], semilla: str) -> list[str]:
    return sorted(opciones, key=lambda o: hashlib.sha256(f"{semilla}|{o}".encode()).hexdigest())


def _sintaxis(linea: str) -> dict:
    """«{La}MD {casa}N |S/P| …» → texto, clave y tramos. La sigla queda en la palabra central del tramo."""
    limite = None
    for prefijo, valor in (("ST/P ", "ST/P"), ("OU – P ", "OU – P")):
        if linea.startswith(prefijo):
            limite, linea = valor, linea[len(prefijo):]
    palabras, clave, tramos, limites = [], {}, [], []
    resto = linea
    while resto:
        resto = resto.lstrip()
        if not resto:
            break
        corte = re.match(r"\|(S/P|P/S)\|", resto)
        if corte:
            limites.append(f"{len(palabras)} {corte[1]}")
            resto = resto[corte.end():]
            continue
        # Un signo de apertura puede ir pegado a la llave: «¿{Quién}N».
        m = re.match(r"([¿¡«(]?)" + TRAMO.pattern, resto)
        if m:
            dentro = m[2].split()
            cola = re.match(r"\S*", resto[m.end():])[0]
            inicio = len(palabras)
            palabras += dentro
            palabras[inicio] = m[1] + palabras[inicio]
            palabras[-1] += cola
            fin = len(palabras) - 1
            centro = (inicio + fin + 1) // 2
            clave[str(centro)] = m[3]
            tramos.append({"sigla": m[3], "inicio": inicio, "fin": fin})
            resto = resto[m.end() + len(cola):]
            continue
        suelta = re.match(r"\S+", resto)[0]
        if "{" in suelta or "}" in suelta:
            raise ErrorPregunta(f"tramo mal escrito en «{suelta}»")
        palabras.append(suelta)
        resto = resto[len(suelta):]
    if limite and limites or not limite and not 1 <= len(limites) <= 2:
        raise ErrorPregunta("falta o sobra el límite sujeto-predicado")
    clave["limite"] = limite or limites[0]
    if len(limites) == 2:
        clave["limite2"] = limites[1]
    # Cada lado tiene su núcleo: sujeto expreso y predicado, o solo predicado.
    cortes = e.cortes_sintaxis(clave, len(palabras))
    lados = defaultdict(int)
    for t in tramos:
        if t["sigla"] == "N":
            lados[max(i for i, c in enumerate(cortes[:-1]) if c <= t["inicio"])] += 1
    if limite and not lados[0]:
        raise ErrorPregunta("el predicado no tiene núcleo")
    if not limite:
        sujeto = 0 if clave["limite"].endswith("S/P") else 1
        if not lados[sujeto] or not sum(v for k, v in lados.items() if k != sujeto):
            raise ErrorPregunta("falta el núcleo del sujeto o del predicado")
    return {"texto": " ".join(palabras), "soluciones": [clave], "tramos": tramos}


def _marcar(linea: str) -> dict:
    salida, clave, dentro = [], {}, False
    for i, palabra in enumerate(linea.split()):
        abre = "*" in palabra and not dentro
        if abre:
            dentro = True
            palabra = palabra.replace("*", "", 1)
        if dentro:
            clave[str(i)] = e.MARCA
        if "*" in palabra:
            palabra = palabra.replace("*", "", 1)
            dentro = False
        salida.append(palabra)
    if dentro or not clave:
        raise ErrorPregunta("asteriscos sin cerrar o sin palabras marcadas")
    return {"texto": " ".join(salida), "soluciones": [clave]}


def convertir(formato: str, modo: str, enunciado: str, declarados: list[dict], linea: str,
              tema: str) -> dict:
    from importar_solucionarios import Problema, proposiciones, puntuacion, relaciones, soluciones_normativa
    base = {"formato": formato, "enunciado": enunciado}
    linea = linea.replace("\\n", "\n")
    try:
        if formato == "marcar":
            return {**base, **_marcar(linea)}
        if formato == "sintaxis":
            return {**base, **_sintaxis(linea)}
        if formato == "puntuacion":
            texto, claves = puntuacion(linea)
            return {**base, "texto": texto, "soluciones": claves}
        if formato == "proposiciones":
            texto, clave = proposiciones(linea)
            return {**base, "texto": texto, "soluciones": [clave]}
        if formato in ("adjetivos", "adverbios"):
            texto, clave = relaciones(linea)
            return {**base, "texto": texto, "soluciones": [clave]}
    except Problema as exc:
        raise ErrorPregunta(str(exc)) from exc
    if formato == "redaccion":
        consigna, _, pasaje = linea.partition("||")
        return {**base, "enunciado": consigna.strip(), "texto": pasaje.strip()}
    if " => " not in linea:
        raise ErrorPregunta("falta «=>»")
    texto, respuesta = (p.strip() for p in linea.split(" => ", 1))
    texto = "" if texto == "-" else texto
    if formato == "eleccion":
        opciones = [o.strip() for o in respuesta.split("|")]
        correctas = [o[1:].strip() for o in opciones if o.startswith("*")]
        opciones = [o.lstrip("*").strip() for o in opciones]
        if len(correctas) != 1 or len(set(opciones)) != len(opciones):
            raise ErrorPregunta("la elección necesita una sola correcta (*) y opciones distintas")
        if modo != "fijo":
            opciones = _barajar(opciones, texto + enunciado)
        etiqueta = declarados[0]["etiqueta"] if declarados else "Elige la opción correcta"
        # Los temas sin «eleccion» usan el mismo selector dentro de «texto»; se corrige por clave igual.
        if "eleccion" not in e.FORMATOS.get(tema, ()):
            base["formato"] = "texto"
        return {**base, "texto": texto, "campos": [{"etiqueta": etiqueta, "opciones": opciones}],
                "soluciones": [{"0": correctas[0]}]}
    if formato == "normativa":
        if respuesta == "CORRECTA":
            pares = [("CORRECTA", "CORRECTA")]
        else:
            pares = []
            for par in re.split(r"\s+;\s+", respuesta):
                error, _, correccion = par.partition(" > ")
                if not correccion or e.normalizar(error) not in e.normalizar(texto):
                    raise ErrorPregunta(f"el error «{error}» no está en la oración o falta la corrección")
                pares.append((error.strip(), "/".join(_alternativas(correccion))))
        campos = []
        for k in range(1, len(pares) + 1):
            n = f" {k}" if len(pares) > 1 else ""
            campos += [{"etiqueta": f"Error{n}"}, {"etiqueta": f"Corrección{n}"}]
        return {**base, "texto": texto, "campos": campos, "soluciones": soluciones_normativa({"o": (texto, pares)}),
                "revision": modo or "abierta"}
    # texto y conjunciones
    partes = re.split(r"\s+;\s+", respuesta)
    propia = declarados[0] if declarados and declarados[0]["etiqueta"] == "*" else None
    campos, listas = [], []
    blancos = texto.count("___") if formato == "conjunciones" else 0
    for i, parte in enumerate(partes):
        if propia:
            etiqueta, _, parte = parte.partition(": ")
            campos.append({**propia, "etiqueta": etiqueta.strip()})
        elif i < blancos:
            campos.append({"etiqueta": f"Espacio {i + 1}"})
        else:
            campos.append(dict(declarados[i - blancos]) if i - blancos < len(declarados) else {"etiqueta": ""})
        listas.append(_alternativas(parte))
    if not all(c["etiqueta"] for c in campos) or (not propia and len(partes) != blancos + len(declarados)):
        raise ErrorPregunta("las respuestas no corresponden a los campos declarados")
    if formato == "conjunciones" and not blancos:
        raise ErrorPregunta("no hay espacios ___")
    return {**base, "texto": texto, "campos": campos, "soluciones": _productos(listas, modo == "pares"),
            "revision": modo if modo in e.REVISIONES else "abierta"}


def comprobar(item: dict) -> list[str]:
    """Controles de cada pregunta: la clave se califica con nota completa y ninguna respuesta queda a la vista."""
    faltas = [f"{h['regla']}: {h['detalle']}" for h in auditor.auditar_item(item, item["tema"])]
    if item["formato"] == "redaccion":
        return faltas
    for clave in item["soluciones"]:
        r = e.comparar(item, dict(clave))
        if r["fraccion"] != 1 or r["mal"]:
            faltas.append(f"la propia clave no obtiene nota completa: {clave}")
            break
    if e.comparar(item, {})["fraccion"] != 0:
        faltas.append("una respuesta vacía obtiene puntaje")
    if item["formato"] in ("normativa",) and item["revision"] != "contiene":
        for clave in item["soluciones"]:
            if any(clave[str(i)] == clave[str(i + 1)] != "CORRECTA" for i in range(0, len(clave), 2)):
                faltas.append("el error y la corrección son iguales")
                break
    return faltas


def leer(ruta: Path) -> tuple[list[dict], list[str]]:
    """Ejercicios listos de un tema y problemas encontrados («archivo:línea motivo»)."""
    tema = ruta.stem
    items, problemas, grupo = [], [], None
    if tema not in e.TEMAS:
        return [], [f"{ruta.name}: tema desconocido"]
    for n, cruda in enumerate(ruta.read_text(encoding="utf-8").splitlines(), 1):
        linea = cruda.strip()
        if not linea or linea.startswith("#"):
            continue
        if linea.startswith("@"):
            partes = [p.strip() for p in re.split(r"\s\|\s", linea[1:].strip() + " ", maxsplit=3)]
            formato, _, modo = partes[0].partition(":")
            grupo = {"formato": formato, "modo": modo, "pagina": partes[1], "comun": "",
                     "enunciado": partes[2].replace("\\n", "\n") if len(partes) > 2 else "",
                     "campos": [_campo(c) for c in partes[3].split(";")] if len(partes) > 3 and partes[3] else []}
            continue
        if linea.startswith(">"):
            grupo["comun"] = linea[1:].strip()
            continue
        cuerpo, _, propia = linea.partition(" :: ")
        try:
            crudo = convertir(grupo["formato"], grupo["modo"], grupo["enunciado"], grupo["campos"], cuerpo.strip(),
                               tema)
        except ErrorPregunta as exc:
            problemas.append(f"{ruta.name}:{n} {exc} · {linea[:90]}")
            continue
        regla = " ".join(p for p in (propia.strip(), grupo["comun"]) if p)
        crudo["explicacion"] = f"{regla} (manual, p. {grupo['pagina']})".strip() if regla else f"Manual, p. {grupo['pagina']}."
        item = e.preparar(crudo, tema)
        if not item:
            problemas.append(f"{ruta.name}:{n} no pasa la validación del quiz · {linea[:90]}")
            continue
        for falta in comprobar(item):
            problemas.append(f"{ruta.name}:{n} {falta} · {linea[:90]}")
        item["origen"] = ORIGEN
        item["_linea"], item["_pagina"] = f"{ruta.name}:{n}", grupo["pagina"]
        items.append(item)
    for i, item in enumerate(items, 1):
        item["fuente"] = f"Pregunta nueva, {tema} {i} (manual, p. {item.pop('_pagina')})"
    return items, problemas


def _huella(texto: str) -> str:
    from importar_solucionarios import palabras
    return palabras(texto)


def repetidas(nuevas: list[dict], textos_curso: list[str]) -> list[str]:
    """Preguntas nuevas demasiado parecidas a una del curso, o a otra nueva con la misma consigna."""
    problemas = []
    curso = [(h, set(h.split())) for h in {_huella(t) for t in textos_curso} if len(h.split()) >= 4]
    vistas: list[tuple[str, set, dict]] = []
    ids = Counter(i["id"] for i in nuevas)
    for item in nuevas:
        if ids[item["id"]] > 1:
            problemas.append(f"{item['_linea']} repetida dentro de las nuevas · {item['texto'][:80]}")
        huella = _huella(item["texto"])
        bolsa = set(huella.split())
        if len(huella.split()) < 4:
            continue
        for otra, otra_bolsa in curso:
            if len(bolsa & otra_bolsa) >= 0.7 * min(len(bolsa), len(otra_bolsa)) and (
                    SequenceMatcher(None, huella.split(), otra.split()).ratio() >= PARECIDO_MAXIMO):
                problemas.append(f"{item['_linea']} copia una del solucionario · {item['texto'][:80]}")
                break
        for otra, otra_bolsa, previo in vistas:
            # Dos oraciones parecidas con respuesta distinta son un contraste a propósito («el joven conductor / el joven»).
            if (previo["enunciado"] == item["enunciado"] and previo.get("soluciones") == item.get("soluciones") and len(bolsa & otra_bolsa) >= 0.7 * len(bolsa)
                    and SequenceMatcher(None, huella.split(), otra.split()).ratio() >= PARECIDO_MAXIMO):
                problemas.append(f"{item['_linea']} casi igual a {previo['_linea']} · {item['texto'][:80]}")
                break
        vistas.append((huella, bolsa, item))
    return problemas


def cargar(carpeta: Path, textos_curso: list[str] = (), temas: list[str] | None = None) -> tuple[dict[str, list[dict]], list[str]]:
    """Todas las preguntas nuevas por tema. Con problemas, quien llama decide si publica."""
    por_tema, problemas = {}, []
    for ruta in sorted(carpeta.glob("*.txt")):
        if temas and ruta.stem not in temas:
            continue
        items, faltas = leer(ruta)
        problemas += faltas
        por_tema[ruta.stem] = items
    problemas += repetidas([i for items in por_tema.values() for i in items], list(textos_curso))
    for items in por_tema.values():
        for item in items:
            item.pop("_linea", None)
    return por_tema, problemas


def main() -> int:
    from importar_solucionarios import importar
    sys.stdout.reconfigure(encoding="utf-8")
    local = e.ROOT.parents[2] / "Solucionarios"
    bancos, _, _ = importar(local, nuevas=False)
    textos = [i["texto"] for b in bancos.values() for i in b["ejercicios"]]
    por_tema, problemas = cargar(local / "_quiz" / "_nuevas", textos, sys.argv[1:] or None)
    for tema, items in por_tema.items():
        print(f"{tema:<16} {len(items):>4}  " + ", ".join(f"{f} {n}" for f, n in Counter(i["formato"] for i in items).most_common()))
    print(f"total {sum(len(i) for i in por_tema.values())} preguntas nuevas · {len(problemas)} problemas")
    print("\n".join(problemas))
    return 1 if problemas else 0


if __name__ == "__main__":
    raise SystemExit(main())

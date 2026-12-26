#!/usr/bin/env python3
"""Los 120 ejercicios de práctica no remiten a algo que el alumno no ve ni regalan la respuesta. Sin red.

La pantalla muestra la pregunta y las ayudas, no el manual: «la nota al pie» o «el ejercicio 4» no se entienden.
«lecturas» queda fuera: sus preguntas sí tratan de un texto.
"""

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import auditar_bancos
import socratico as s

NO_SE_VE = re.compile(
    r"\bd?el (texto|material)\b(?! (de|sobre)\b)|\b(según|en|a) los textos\b|\bpasajes?\b|\bsecci[oó]n\b|\bincisos?\b|\bviñetas?\b"
    r"|\bnota al pie\b|\bla nota\b|\bla tabla\b|\bconsideraciones\b|\bnormativa\b|\bcorchetes\b|\bpáginas?\b"
    r"|\blista de (palabras|elementos|excepciones|errores|ejercicios|partes)\b|\bdestacad[ao]s?\b"
    r"|\bejercicio \d|\b(ejercicio|caso|pregunta|oración) anterior\b|\b(aplica|aplicando) las? mismas? reglas?\b",
    re.I,
)
# Expresiones con las mismas palabras que no remiten a nada.
SE_ENTIENDE = ("resto del texto que vas a leer", "el cuerpo del texto")


def visibles(item):
    """Todo lo que puede leer el alumno, antes o después de acertar."""
    yield from (item["pregunta"], item["reformulacion"], item["hueco"], item["pista"], item["idea"], *(item.get("mini") or []))
    for parte in item["partes"]:
        yield from (parte["texto"], parte["pregunta"])
    for error in item["errores"]:
        yield error["repregunta"]


def remite(texto):
    for frase in SE_ENTIENDE:
        texto = texto.replace(frase, "")
    return NO_SE_VE.search(texto)


def citas(texto):
    return {c.strip("«»\"“”'").strip(" .-").casefold() for c in s.FORMA_CITADA.findall(texto)}


def regala(item):
    """Formas correctas que «Ya tienes: …» mostraría a quien solo dio el porqué."""
    formas = set().union(*(citas(p["texto"]) for p in item["partes"] if p["tipo"] == "respuesta"))
    formas -= citas(f"{item['pregunta']} {item['reformulacion']}")
    porques = " ".join(p["texto"] for p in item["partes"] if p["tipo"] == "porque").casefold()
    return [f for f in formas if f and re.search(rf"(?<!\w){re.escape(f)}(?!\w)", porques)]


def main():
    for malo in ("¿Qué dice la nota al pie?", "En el ejercicio 4 se lee", "la expresión destacada", "según el texto",
                 "Revisa la sección II", "En la lista de palabras, ¿cómo…?", "las reglas del texto"):
        assert remite(malo), malo
    for bueno in ("En la oración del ejercicio", "la lista de los sujetos", "describe el material de la caja"):
        assert not remite(bueno), bueno
    porque = {"pregunta": "¿Cómo se corrige «que sus»?", "reformulacion": "", "partes": [
        {"tipo": "respuesta", "texto": "Debe escribirse «cuyos»."}, {"tipo": "porque", "texto": "Los relativos cuyo y cuyos son posesivos."}]}
    assert regala(porque) == ["cuyos"]

    fallas, ejercicios = [], 0
    for ruta in sorted((s.BANCOS / "nivelacion-lenguaje").glob("*.json")):
        if ruta.stem == "lecturas":
            continue
        for donde, item in auditar_bancos.items(json.loads(ruta.read_text(encoding="utf-8"))):
            ejercicios += donde != "cierre"
            fallas += [f"{ruta.stem} {donde}: remite a algo que no se ve: {t}" for t in visibles(item) if remite(t)]
            fallas += [f"{ruta.stem} {donde}: el porqué regala «{f}»" for f in regala(item)]
            fallas += [f"{ruta.stem} {donde}: claves de otro texto: {x['texto']}" for x in item["partes"] + item["errores"]
                       if x["claves"] != s.claves_de(x["texto"])]
            fallas += [f"{ruta.stem} {donde}: {p}" for p in s.problemas_item(item, con_pistas=donde != "cierre")]
    assert ejercicios == 120, ejercicios
    assert not fallas, "\n".join(fallas)
    print("comprobar_practicas_corregidas: ok")


if __name__ == "__main__":
    main()

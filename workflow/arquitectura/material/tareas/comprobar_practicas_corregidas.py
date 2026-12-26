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
    r"\bd?el (texto|material)\b(?! de\b)|\b(según|en|a) los textos\b|\bpasajes?\b|\bsecci(ón|on|ones)\b|\bincisos?\b|\bviñetas?\b"
    r"|\bnota al pie\b|\bla nota\b|\bla tabla\b|\bconsideraciones\b|\bnormativa\b|\bcorchetes\b|\bpáginas?\b"
    r"|\blista de (palabras|elementos|excepciones|errores|ejercicios|partes)\b|\bdestacad[ao]s?\b"
    r"|\bejercicio \d|\b(ejercicio|caso|pregunta|oración) anterior\b|\b(aplica|aplicando) las? mismas? reglas?\b",
    re.I,
)
# Expresiones con las mismas palabras que no remiten a nada.
SE_ENTIENDE = ("resto del texto que vas a leer", "el cuerpo del texto")

# El porqué no dice el signo ni la letra que se pide: «Ya tienes: …» lo mostraría.
DA_EL_SIGNO = re.compile(
    r"\b(coloca[rn]?|usan?|emplean?|llega|llevan?|requiere|exigen?|ir|mediante|con) (la |el |los |una )?(comas?|punto|dos puntos)\b"
    r"|\b(con|llevan?) (?!o sin\b)[a-zñ]\b", re.I)
TEMAS_DE_SIGNO = {"coma", "correo", "estructura", "letras", "punto-y-coma"}

# Reglas falsas ya corregidas y respuestas válidas que se castigaban: (tema, caso, campo, lo que no vuelve).
NO_VUELVE = (
    ("sustantivo", "caso 3 comprobacion", "mini", "«tórax» y otra"),
    ("predicativos", "caso 2 comprobacion", "errores", "culpables"),
    ("verbo", "caso 2 comprobacion", "errores", "participio"),
    ("predicativos", "caso 3 comprobacion", "mini", "mismo bloque"),
    ("predicativos", "caso 3 principal", "mini", "estado provocado por la alerta"),
    ("sustantivo", "caso 3 principal", "hueco", "no varían"),
    ("sustantivo", "caso 3 comprobacion", "hueco", "invariables"),
    ("verbo", "caso 2 principal", "hueco", "auxiliar"),
    ("verbo", "caso 2 comprobacion", "hueco", "auxiliar"),
    ("verbo", "caso 2 comprobacion", "mini", "auxiliar"),
    ("objetos", "caso 3 principal", "partes", "para quién"),
    ("objetos", "caso 3 principal", "partes", "por qué pronombre"),
    ("objetos", "caso 2 principal", "mini", "acompañar al pronombre"),
    ("predicativos", "caso 1 principal", "mini", "La nueva practicante"),
    ("nexos", "caso 2 comprobacion", "errores", "cuenta de algo"),
    ("circunstancial", "caso 3 comprobacion", "partes", "utensilio"),
    ("sujeto", "caso 2 comprobacion", "reformulacion", "comparativa"),
    ("acentuacion", "caso 1 principal", "errores", "distintas a"),
    ("adverbio", "caso 1 principal", "errores", "funciona como adverbio"),
    ("adverbio", "caso 1 comprobacion", "errores", "número plural"),
    ("articulo", "caso 2 principal", "errores", "inmediatamente"),
    ("articulo", "caso 2 comprobacion", "errores", "se interpone"),
    ("coma", "caso 1 comprobacion", "hueco", "con una coma"),
    ("verbo", "caso 3 comprobacion", "hueco", "persona del pretérito"),
    ("adjetivo", "caso 1 principal", "hueco", "masculino plural"),
    ("adjetivo", "caso 2 principal", "mini", "no la necesitar"),
    ("estructura", "caso 2 principal", "mini", "suspendida"),
    ("estructura", "caso 2 principal", "errores", "qué necesita para formar"),
    ("punto-y-coma", "caso 2 comprobacion", "errores", "prohíbe"),
    ("sujeto", "caso 2 principal", "mini", "Negocios sin licencia"),
    ("sujeto", "caso 2 comprobacion", "mini", "respecto a"),
    ("sujeto", "caso 3 comprobacion", "reformulacion", "proposición"),
    ("sustantivo", "caso 2 principal", "hueco", "añade -s"),
    ("sustantivo", "caso 2 comprobacion", "hueco", "añadir una -s"),
    ("sustantivo", "caso 3 comprobacion", "mini", "artículo en plural"),
    ("sustantivo", "caso 1 principal", "mini", "nombre individual"),
    ("verbo", "caso 3 principal", "mini", "obtenimos.*rehaceremos"),
    ("verbo", "caso 3 comprobacion", "mini", "anomalías"),
    ("articulo", "caso 3 principal", "errores", "sería artículo"),
    ("coma", "caso 1 comprobacion", "hueco", "justo antes de"),
    ("coma", "caso 3 comprobacion", "hueco", "coma obligatoria"),
    ("coma", "caso 3 comprobacion", "errores", "debe cerrar"),
    ("predicativos", "caso 2 principal", "errores", "es la población"),
    ("letras", "caso 2 principal", "hueco", "querer siempre"),
    ("letras", "caso 2 comprobacion", "idea", r"-ter\b"),
    ("letras", "caso 3 principal", "hueco", "-er o -ir"),
    ("letras", "caso 3 comprobacion", "hueco", "formas del verbo elegir|-gi-"),
    ("sustantivo", "caso 2 principal", "hueco", "agudas terminadas en vocal"),
    ("sustantivo", "caso 2 comprobacion", "hueco", "hacia atrás"),
    ("circunstancial", "caso 2 comprobacion", "errores", "resuelve la guía"),
    ("letras", "caso 3 principal", "mini", "tej|cruj"),
    ("letras", "caso 3 principal", "pista", "tej|cruj"),
    ("letras", "caso 3 principal", "errores", "tej|cruj"),
    ("punto-y-coma", "caso 1 comprobacion", "errores", "dos puntos"),
    ("punto-y-coma", "caso 1 comprobacion", "hueco", "con un ___"),
    ("correo", "caso 2 comprobacion", "hueco", "línea vacía|renglón"),
    ("punto-y-coma", "caso 2 principal", "errores", "punto y coma"),
    ("pronombres", "caso 1 comprobacion", "errores", "encima de él"),
    # Ayudas y repreguntas que decían la solución o nombraban lo que hay que encontrar.
    ("acentuacion", "caso 1 principal", "hueco", "llevar tilde"),
    ("acentuacion", "caso 3 comprobacion", "hueco", "nunca la lleva"),
    ("adverbio", "caso 1 principal", "mini", "no debería"),
    ("adverbio", "caso 1 comprobacion", "mini", r"\bmedio\b"),
    ("adverbio", "caso 2 principal", "errores", "directamente antes del verbo"),
    ("circunstancial", "caso 1 principal", "mini", "temprano"),
    ("circunstancial", "caso 1 principal", "hueco", "momento"),
    ("circunstancial", "caso 1 comprobacion", "mini", "lejos"),
    ("circunstancial", "caso 1 comprobacion", "hueco", "espacio"),
    ("circunstancial", "caso 1 comprobacion", "errores", "de espacio"),
    ("circunstancial", "caso 3 principal", "mini", "correo electrónico"),
    ("circunstancial", "caso 3 comprobacion", "mini", "sartén"),
    ("letras", "caso 1 principal", "pista", r"rebel|\bvate\b"),
    ("letras", "caso 2 principal", "mini", "-izar"),
    ("letras", "caso 2 principal", "pista", "-izar"),
    ("letras", "caso 2 principal", "errores", "analizar"),
    ("letras", "caso 2 comprobacion", "mini", "rechazar"),
    ("letras", "caso 2 comprobacion", "pista", "rechazar"),
    ("letras", "caso 3 principal", "reformulacion", "tejid"),
    ("letras", "caso 3 comprobacion", "pista", "-aje|por j"),
    ("letras", "caso 3 comprobacion", "errores", "-aje"),
    ("nexos", "caso 1 comprobacion", "hueco", "si nosotros no"),
    ("nexos", "caso 2 principal", "reformulacion", "sobra"),
    ("nexos", "caso 2 principal", "hueco", "sin preposición"),
    ("nexos", "caso 2 comprobacion", "reformulacion", "falta"),
    ("nexos", "caso 2 comprobacion", "mini", "conector falta"),
    ("nexos", "caso 2 comprobacion", "hueco", "[Dd]e qué"),
    ("objetos", "caso 1 principal", "errores", "sobre las"),
    ("objetos", "caso 1 comprobacion", "mini", "montaña"),
    ("objetos", "caso 2 comprobacion", "mini", "María"),
    ("objetos", "caso 3 principal", "partes", "recae directamente"),
    ("oracion", "caso 2 principal", "errores", "ají de gallina"),
    ("oracion", "caso 2 comprobacion", "mini", "[Dd]e vez en cuando"),
    ("oracion", "caso 2 comprobacion", "hueco", "adverbio"),
    ("pronombres", "caso 1 comprobacion", "mini", "encima de|preposición"),
    ("pronombres", "caso 2 comprobacion", "hueco", r"\bsí\b"),
    ("pronombres", "caso 2 comprobacion", "errores", "volver en sí"),
    ("pronombres", "caso 3 comprobacion", "hueco", "no necesita"),
    ("pronombres", "caso 3 comprobacion", "errores", "es incorrecto"),
    ("repaso", "caso 1 principal", "mini", r"\bmedio\b"),
    ("repaso", "caso 1 principal", "pista", r"\bmedio\b"),
    ("repaso", "caso 1 principal", "errores", r"\bmedio\b"),
    ("repaso", "caso 1 comprobacion", "errores", r"\bmedio\b"),
    ("verboides", "caso 3 principal", "hueco", "valida"),
)

# Respuestas válidas que deben seguir en las partes: (tema, caso, lo que se admite).
SE_ADMITE = (
    ("punto-y-coma", "caso 1 comprobacion", "dos puntos"),
    ("pronombres", "caso 1 comprobacion", "encima de él"),
    ("adjetivo", "caso 3 principal", "decimosegundo"),
    ("repaso", "caso 1 principal", "decimoprimero"),
    ("circunstancial", "caso 2 principal", "Ana con un amigo estudia'"),
)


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
                 "Revisa la sección II", "En la lista de palabras, ¿cómo…?", "las reglas del texto",
                 "¿Qué dice el texto sobre la coma?", "al inicio de las secciones"):
        assert remite(malo), malo
    for bueno in ("En la oración del ejercicio", "la lista de los sujetos", "describe el material de la caja"):
        assert not remite(bueno), bueno
    for malo in ("Se coloca coma porque es un vocativo.", "La fórmula de saludo requiere dos puntos de vocativo.",
                 "Se separan mediante punto y seguido.", "Se usa el punto y coma para coordinar.", "«Rechazó» lleva z.",
                 "Ahí debe ir una coma.", "El saludo exige dos puntos."):
        assert DA_EL_SIGNO.search(malo), malo
    assert not DA_EL_SIGNO.search("Se duda si se escribe con o sin h.")
    porque = {"pregunta": "¿Cómo se corrige «que sus»?", "reformulacion": "", "partes": [
        {"tipo": "respuesta", "texto": "Debe escribirse «cuyos»."}, {"tipo": "porque", "texto": "Los relativos cuyo y cuyos son posesivos."}]}
    assert regala(porque) == ["cuyos"]

    fallas, ejercicios, fijados = [], 0, 0
    for ruta in sorted((s.BANCOS / "nivelacion-lenguaje").glob("*.json")):
        if ruta.stem == "lecturas":
            continue
        for donde, item in auditar_bancos.items(json.loads(ruta.read_text(encoding="utf-8"))):
            ejercicios += donde != "cierre"
            fallas += [f"{ruta.stem} {donde}: remite a algo que no se ve: {t}" for t in visibles(item) if remite(t)]
            fallas += [f"{ruta.stem} {donde}: el porqué regala «{f}»" for f in regala(item)]
            fallas += [f"{ruta.stem} {donde}: el porqué da el signo: {p['texto']}" for p in item["partes"]
                       if ruta.stem in TEMAS_DE_SIGNO and donde != "cierre" and p["tipo"] == "porque" and DA_EL_SIGNO.search(p["texto"])]
            for tema, caso, campo, malo in NO_VUELVE:
                if (tema, caso) == (ruta.stem, donde):
                    fijados += 1
                    if re.search(malo, json.dumps(item[campo], ensure_ascii=False)):
                        fallas.append(f"{tema} {caso}: vuelve a «{campo}» lo ya corregido: {malo}")
            for tema, caso, valida in SE_ADMITE:
                if (tema, caso) == (ruta.stem, donde):
                    fijados += 1
                    if not any(valida in p["texto"] for p in item["partes"]):
                        fallas.append(f"{tema} {caso}: ya no admite «{valida}»")
            fallas += [f"{ruta.stem} {donde}: claves de otro texto: {x['texto']}" for x in item["partes"] + item["errores"]
                       if x["claves"] != s.claves_de(x["texto"])]
            fallas += [f"{ruta.stem} {donde}: {p}" for p in s.problemas_item(item, con_pistas=donde != "cierre")]
    assert ejercicios == 120, ejercicios
    assert fijados == len(NO_VUELVE) + len(SE_ADMITE), fijados
    assert not fallas, "\n".join(fallas)
    print("comprobar_practicas_corregidas: ok")


if __name__ == "__main__":
    main()

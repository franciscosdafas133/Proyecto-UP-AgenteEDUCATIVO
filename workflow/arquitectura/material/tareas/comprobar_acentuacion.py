#!/usr/bin/env python3
"""Reglas generales de acentuación (manual, pp. 12-16) sin modelo. Tabla de palabras del manual y del párrafo real."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import json

import acentuacion as a

CORPUS = Path(__file__).resolve().parent.parent / "extraido" / "corpus-grafo.jsonl"

# Palabra bien escrita → su clase. Ejemplos del manual (pp. 12-13) y del párrafo real del 4/12.
BIEN = {
    "colibrí": "aguda", "reloj": "aguda", "balón": "aguda", "además": "aguda", "feliz": "aguda", "tictacs": "aguda",
    "césped": "llana", "canon": "llana", "González": "llana", "Gonzales": "llana", "bíceps": "llana", "vóley": "llana",
    "esdrújula": "esdrújula", "hábitat": "esdrújula", "díselo": "esdrújula", "cómetelas": "esdrújula", "devuélvemelo": "esdrújula",
    "fe": "monosílaba", "vi": "monosílaba",
    "bonsái": "aguda", "suave": "llana", "farmacéutico": "esdrújula", "canción": "aguda", "superfluo": "llana",
    "ciudad": "aguda", "huida": "llana", "jesuítico": "esdrújula", "interviú": "aguda", "destruí": "aguda", "destruido": "llana",
    "poseer": "aguda", "chiita": "llana", "zoólogo": "esdrújula", "teatro": "llana", "océano": "esdrújula",
    "coágulo": "esdrújula", "cutáneo": "esdrújula", "león": "aguda",
    "armonía": "hiato", "grúa": "hiato", "raíz": "hiato", "egoísmo": "hiato", "transeúnte": "hiato", "dúo": "hiato",
    "huaico": "llana", "decíais": "hiato",
    # Párrafo real (experimentación en animales): todas bien escritas.
    "experimentación": "aguda", "número": "esdrújula", "están": "aguda", "crías": "hiato", "semiautomático": "esdrújula",
    "más": "monosílaba", "rápido": "esdrújula", "fácil": "llana", "método": "esdrújula", "también": "aguda",
    "tecnología": "hiato", "conclusión": "aguda", "examen": "llana", "árbol": "llana",
}

# (lo que escribió el alumno, corrección propuesta, ¿es válida?)
CORRECCIONES = [
    # Faltas reales: tildes que faltan (manual, p. 16, ejercicio II).
    ("fenomeno", "fenómeno", True), ("caracter", "carácter", True), ("iconico", "icónico", True),
    ("simbolo", "símbolo", True), ("gramatica", "gramática", True), ("Gomez", "Gómez", True),
    ("multiples", "múltiples", True), ("proxima", "próxima", True), ("seran", "serán", True),
    ("Jose", "José", True), ("Anibal", "Aníbal", True), ("maraton", "maratón", True), ("ultimo", "último", True),
    ("futbol", "fútbol", True), ("fronton", "frontón", True), ("abordabamos", "abordábamos", True),
    ("traves", "través", True), ("carcel", "cárcel", True), ("dificil", "difícil", True), ("arbol", "árbol", True),
    ("ningun", "ningún", True), ("chimpances", "chimpancés", True), ("epoca", "época", True),
    ("busquedas", "búsquedas", True), ("tecnologia", "tecnología", True), ("numero", "número", True),
    ("tambien", "también", True), ("raiz", "raíz", True), ("grua", "grúa", True), ("Ademas", "Además", True),
    # Tilde que sobra.
    ("exámen", "examen", True), ("dió", "dio", True), ("fué", "fue", True),
    # Quitar una tilde que mueve la sílaba tónica no se acepta, ni siquiera canón → canon (costo asumido).
    ("canón", "canon", False), ("experimentación", "experimentacion", False), ("están", "estan", False),
    ("número", "numero", False), ("método", "metodo", False),
    # Correcciones que no cumplen la regla o no son de tilde.
    ("examen", "exámen", False), ("tecnología", "tecnología", False), ("sufra", "sufran", False),
    ("pero", "pero", False), ("feliz", "felíz", False), ("reloj", "relój", False),
    ("fe", "fé", False), ("ti", "tí", False), ("vio", "vió", False), ("benefician", "beneficiando", False),
]

# Bien escritas para otra sílaba tónica: la regla sola las acepta; el léxico del manual las descarta.
CAMBIAN_LA_TONICA = [("canon", "canón"), ("pero", "peró"), ("trae", "traé"), ("esta", "está")]
# Límite conocido: «considera» aparece una sola vez en el manual (menos que MINIMO_LEXICO).
LIMITES = [("considera", "considerá")]

DIACRITICAS = [("tu", "tú"), ("mas", "más"), ("el", "él"), ("si", "sí"), ("que", "qué"), ("como", "cómo")]


def main() -> None:
    fallos = []
    for palabra, esperada in BIEN.items():
        if a.es_diacritica(palabra):
            continue
        tonica = a.tonica_de(palabra)
        if a.forma_correcta(palabra, tonica) != palabra.casefold():
            fallos.append(f"forma {palabra} → {a.forma_correcta(palabra, tonica)}")
        if a.clase(palabra) != esperada:
            fallos.append(f"clase {palabra}: {a.clase(palabra)} ≠ {esperada}")
    for original, correccion, valida in CORRECCIONES:
        ok, motivo = a.verificar_palabra(original, correccion)
        if ok != valida:
            fallos.append(f"verificar {original} → {correccion}: {ok} ({motivo})")
    lexico = a.lexico_de(json.loads(ln)["text"] for ln in CORPUS.read_text(encoding="utf-8").splitlines() if ln.strip())
    for original, correccion in CAMBIAN_LA_TONICA:
        if not a.verificar_palabra(original, correccion)[0]:
            fallos.append(f"sin léxico {original} → {correccion} debería pasar la regla")
        ok, motivo = a.verificar_palabra(original, correccion, lexico)
        if ok and not a.es_diacritica(correccion):
            fallos.append(f"con léxico {original} → {correccion}: aceptada")
    for original, correccion in LIMITES:
        assert a.verificar_palabra(original, correccion, lexico)[0], "si este límite se cerró, muévelo a CAMBIAN_LA_TONICA"
    for original, correccion, valida in CORRECCIONES:
        if valida and not a.verificar_palabra(original, correccion, lexico)[0]:
            fallos.append(f"con léxico {original} → {correccion}: {a.verificar_palabra(original, correccion, lexico)[1]}")
    for original, correccion in DIACRITICAS:
        ok, motivo = a.verificar_palabra(original, correccion)
        if not ok or motivo != "diacrítica":
            fallos.append(f"diacrítica {original} → {correccion}: {ok} {motivo}")
    assert a.palabras("¿Qué es «tecnología»? Árbol, raíz.") == ["Qué", "es", "tecnología", "Árbol", "raíz"]
    assert not fallos, "\n".join(fallos)
    print(f"acentuacion: {len(BIEN)} palabras · {len(CORRECCIONES)} correcciones · {len(CAMBIAN_LA_TONICA)} cambios de tónica · {len(DIACRITICAS)} diacríticas")


if __name__ == "__main__":
    main()

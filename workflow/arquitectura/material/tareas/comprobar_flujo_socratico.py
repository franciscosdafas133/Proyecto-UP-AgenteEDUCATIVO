#!/usr/bin/env python3
"""TASK-67: el flujo acordado con el usuario, recorrido como lo vive el alumno.

    python3 tareas/comprobar_flujo_socratico.py            # sin modelo: el juez es un guion
    python3 tareas/comprobar_flujo_socratico.py --real     # modelo real (el de la app)
    python3 tareas/comprobar_flujo_socratico.py --real --pesado   # el modelo de antes de TASK-67

Flujo: pregunta → pista 1 (pregunta indirecta) → pista 2 (más directa) → pista 3 (completar) → pista 4
(la respuesta y un ejemplo propio; basta con que se acerque). Si acierta en cualquier pista: felicitación,
«Siguiente ejercicio», «Probar otro parecido» (opcional) y «Volver al chat» (siempre en la pantalla).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import socratico as s

BANCO = s.BANCOS / "nivelacion-lenguaje" / "adjetivo.json"
BIEN = "Debe escribirse viejos, porque el adjetivo va después de los dos sustantivos y concuerda con ellos en género y número."
MAL = "vieja, porque va con revista"
FELICITA = ["siguiente", "parecido"]
SIGUE = ["responder", "ayuda", "no_se", "saltar"]


def guion(sistema: str, usuario: str) -> str:
    """Juez sin modelo: decide por el texto del alumno, como lo haría el modelo en estos casos claros."""
    texto = usuario.split("<<<", 1)[1].lower()
    if sistema is s.SISTEMA_ANALOGIA:
        if "mesa y la silla" in texto:
            return json.dumps({"veredicto": "cerca", "detalle": "si mezclas femenino y masculino, gana el masculino."})
        if "cansados" in texto:
            return json.dumps({"veredicto": "entendio", "detalle": ""})
        return json.dumps({"veredicto": "no", "detalle": "¿Qué pasa con el adjetivo cuando califica a dos cosas?"})
    bien = "viejos" in texto and ("concuerda" in texto or "los dos" in texto)
    mal = "vieja," in texto
    return json.dumps({"partes": ["viejos" in texto, bien], "error": "e1" if mal else None,
                       "veredicto": "incorrecta" if mal else "correcta" if "viejos" in texto else "incompleta"})


class Alumno:
    def __init__(self, banco: dict, juez, mostrar: bool):
        self.banco, self.juez, self.mostrar = banco, juez, mostrar
        self.estado = s.nuevo_estado()
        self.vista = s.armar_vista(banco, self.estado, [], None)
        self.fallas: list[str] = []

    def hace(self, accion: str, texto: str = "") -> dict:
        self.estado, self.vista, evento = s.paso(self.banco, self.estado, accion, texto, generar_json=self.juez)
        if self.mostrar:
            print(f"  alumno [{accion}] {texto}".rstrip())
            for m in self.vista["mensajes"]:
                print(f"    EDÜKA: {m['texto']}")
            quien = f" · decidió: {evento['clasificador']}" if evento.get("clasificador") else ""
            print(f"    pista abierta: {self.vista.get('nivel')} · botones: {self.vista['acciones']}{quien}")
        if evento.get("revelo"):
            self.fallas.append("la vista reveló la respuesta antes de la pista 3")
        return evento

    def espera(self, cond: bool, que: str) -> None:
        if not cond:
            self.fallas.append(que)
            if self.mostrar:
                print(f"    ✗ {que}")


def felicita(a: Alumno, con_parecido: bool = True) -> None:
    texto = a.vista["mensajes"][0]["texto"] if a.vista["mensajes"] else ""
    a.espera(s.FELICIDADES in texto, "sale la felicitación")
    a.espera(a.vista["acciones"] == (FELICITA if con_parecido else ["siguiente"]), "botones de la felicitación")


def ayuda(a: Alumno) -> dict:
    return a.vista.get("ayuda") or {"texto": "", "tipo": None}


def es_pregunta(texto: str) -> bool:
    return "?" in texto


ESCENARIOS = {}


def escenario(fn):
    ESCENARIOS[fn.__name__] = fn
    return fn


@escenario
def acierta_a_la_primera(a: Alumno):
    a.hace("responder", BIEN)
    felicita(a)
    a.hace("siguiente")
    a.espera(a.vista["caso"] == 2 and a.vista["fase"] == "principal", "«Siguiente ejercicio» pasa al caso 2")


@escenario
def acierta_con_palabras_de_alumno(a: Alumno):
    """Una respuesta correcta dicha como la diría un alumno, sin «escribirse» ni «concuerda»."""
    a.hace("responder", "viejos, porque el adjetivo va con los dos y tiene que ir en masculino y plural")
    felicita(a)


@escenario
def acierta_sin_el_porque(a: Alumno):
    a.hace("responder", "viejos")
    felicita(a)
    a.espera(a.vista["mensajes"][0]["texto"].startswith("Correcto"), "le dice que es correcto")
    a.espera(any(s.item_actual(a.banco, a.estado)["idea"] in m["texto"] for m in a.vista["mensajes"]), "le explica el porqué")


@escenario
def acierta_con_la_pista_1(a: Alumno):
    a.hace("responder", MAL)
    a.espera(a.vista["nivel"] == 0 and es_pregunta(a.vista["mensajes"][0]["texto"]), "ante el error, primero una pregunta")
    a.espera(a.vista["mensajes"][0]["texto"].startswith("Todavía no"), "le dice que todavía no")
    a.hace("ayuda")
    a.espera(a.vista["nivel"] == 1, "abre la pista 1")
    a.espera(es_pregunta(ayuda(a)["texto"]), "la pista 1 es una pregunta")
    a.hace("responder", BIEN)
    felicita(a)


@escenario
def acierta_con_la_pista_2(a: Alumno):
    a.hace("responder", MAL)
    a.hace("responder", MAL)
    a.espera(a.vista["nivel"] == 1, "el mismo error dos veces abre la pista 1, no repite la pregunta")
    a.espera(len({m["texto"] for m in a.vista["mensajes"]}) == len(a.vista["mensajes"]), "no repite mensajes")
    a.hace("ayuda")
    a.espera(a.vista["nivel"] == 2 and es_pregunta(ayuda(a)["texto"]), "la pista 2 es una pregunta")
    a.hace("responder", BIEN)
    felicita(a)


@escenario
def acierta_con_la_pista_3(a: Alumno):
    a.hace("ayuda")
    a.hace("ayuda")
    a.espera(a.vista["nivel"] == 2, "dos ayudas: la pista 2")
    # «Pedir ayuda» siempre abre el escalón siguiente, también el 3 (decisión del responsable, 14/12; socratico._subir).
    a.hace("ayuda")
    a.espera(a.vista["nivel"] == 3 and ayuda(a)["tipo"] == "hueco", "pista 3: completar la frase")
    a.espera("viejos" not in ayuda(a)["texto"] and "___" in ayuda(a)["texto"], "la pista 3 no trae «viejos»")
    a.hace("responder", BIEN)
    felicita(a)


@escenario
def pista_4_ejemplo_que_se_acerca(a: Alumno):
    a.hace("responder", "no estoy seguro, algo del sustantivo")
    for _ in range(4):
        a.hace("ayuda")
    a.espera(a.vista["nivel"] == 4 and ayuda(a)["tipo"] == "respuesta", "pista 4: la respuesta")
    a.espera(a.vista["acciones"] == ["responder", "saltar"], "en la pista 4 pide el ejemplo o saltar")
    evento = a.hace("responder", "Es como la mesa y la silla viejas")
    felicita(a)
    if evento["rama"] == "analogia_cerca":  # si el juez lo ve completo, no hay detalle que sumar
        a.espera("Un detalle más" in a.vista["mensajes"][0]["texto"], "si se acerca, suma el detalle que faltó")


@escenario
def pista_4_ejemplo_flojo(a: Alumno):
    a.hace("responder", "no estoy seguro, algo del sustantivo")
    for _ in range(4):
        a.hace("ayuda")
    a.hace("responder", "me gusta la pizza")
    texto = a.vista["mensajes"][0]["texto"]
    a.espera(not a.estado["listo"] and "salta" not in texto, "primer ejemplo flojo: pide otro, sin empujar a saltar")
    a.espera(".." not in texto, "sin punto doble")
    a.hace("responder", "el cielo es azul")
    a.espera("salta" in a.vista["mensajes"][0]["texto"], "segundo ejemplo flojo: ofrece saltar")
    a.hace("responder", "Es como mi papá y mi mamá, están cansados los dos")
    felicita(a)


@escenario
def probar_otro_parecido(a: Alumno):
    pregunta = a.vista["pregunta"]
    a.hace("responder", BIEN)
    a.hace("parecido")
    a.espera(a.vista["fase"] == "comprobacion" and a.vista["pregunta"] != pregunta, "«Probar otro parecido» trae otra pregunta")
    a.espera(a.vista["caso"] == 1, "sigue en el mismo ejercicio")


@escenario
def saltar(a: Alumno):
    a.hace("responder", MAL)
    a.hace("saltar")
    a.espera(a.vista["caso"] == 2 and a.estado["ideas"][-1]["estado"] == "para_repasar", "saltar deja para repasar y sigue")


def pistas_de_todos_los_temas() -> list[str]:
    """Pistas de los 22 bancos: la 1 y la 2 preguntan; ninguna de las tres trae la respuesta."""
    fallas = []
    for ruta in sorted((s.BANCOS / "nivelacion-lenguaje").glob("*.json")):
        banco = json.loads(ruta.read_text(encoding="utf-8"))
        for i, caso in enumerate(banco["casos"]):
            for fase in ("principal", "comprobacion"):
                item = caso[fase]
                for n, pista in enumerate(item.get("mini") or [], 1):
                    if not es_pregunta(pista):
                        fallas.append(f"{ruta.stem} c{i} {fase}: la pista {n} no pregunta")
                    if s.filtra(pista, item):
                        fallas.append(f"{ruta.stem} c{i} {fase}: la pista {n} trae la respuesta")
                if s.hueco_delata(item) or "___" not in (item.get("hueco") or ""):
                    fallas.append(f"{ruta.stem} c{i} {fase}: la pista 3 trae la respuesta o no tiene espacio")
    return fallas


def main() -> None:
    args = argparse.ArgumentParser()
    args.add_argument("--real", action="store_true")
    args.add_argument("--pesado", action="store_true")
    opciones = args.parse_args()
    juez = guion
    if opciones.real:
        import responder_pluma as rp

        def juez(sistema: str, usuario: str) -> str:
            if opciones.pesado:
                return rp.generar(None, sistema, usuario, json_mode=True, max_tokens=512, pensamiento="minimal")
            return s.generar_corto(sistema, usuario)

    banco = json.loads(BANCO.read_text(encoding="utf-8"))
    total = 0
    for nombre, fn in ESCENARIOS.items():
        if opciones.real:
            print(f"\n== {nombre}")
        alumno = Alumno(banco, juez, mostrar=opciones.real)
        fn(alumno)
        total += len(alumno.fallas)
        print(f"{'✓' if not alumno.fallas else '✗'} {nombre}" + (f": {'; '.join(alumno.fallas)}" if alumno.fallas else ""))
    malas = pistas_de_todos_los_temas()
    print(f"{'✓' if not malas else '✗'} pistas 1, 2 y 3 de los 22 temas: no traen la respuesta (y la 1 y la 2 preguntan)")
    for m in malas:
        print(f"   {m}")
    if total or malas:
        if opciones.real:
            print(f"\n{total + len(malas)} fallas")
            return
        raise SystemExit(1)
    print("comprobar_flujo_socratico: ok")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Tarea 19, revisión R1: los arreglos pedidos, sin red y con ejercicios INVENTADOS.

Si Luna no copia el ejercicio, lo que agrega el código trae la consigna y las opciones con letras en orden fijo; si ya
lo mostró (aunque cambie mayúsculas, espacios o quite las líneas de formato), no se duplica. Las letras quedan en la
mesa y «es la a» se traduce a la opción antes de comparar con la clave. Sin tema nombrado se elige al azar entre los
temas vistos que tienen ejercicios sin usar. La clave no se anota en la traza, ni en la solución.
"""
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("PLUMA_SIN_RED", "1")
MATERIAL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(MATERIAL))
sys.path.insert(0, str(MATERIAL / "tareas"))

import comprobar_tutor_retos as T  # noqa: E402
import ejercicios  # noqa: E402
from tutor import traza  # noqa: E402

CONSIGNA = "¿Qué oración lleva bien la coma?"


def _coma():
    return T.Banco(crudos={"coma": T.CRUDOS["coma"]})


def prueba_lo_agregado_trae_consigna_y_opciones_con_letras() -> None:
    T.con(T.Luna(T.pide("dar_ejercicio", {"tema": "coma"}), T.escribe("Aquí tienes un ejercicio de comas.")), _coma())
    texto = T.turno_de(T.charla("quiero practicar comas"))["texto"]
    a, b, c = texto.find(CONSIGNA), texto.find("a) Ana, ven acá."), texto.find("b) Ana ven, acá.")
    assert -1 < a < b < c, texto
    assert texto.startswith("Aquí tienes un ejercicio de comas.")


def prueba_lo_ya_mostrado_no_se_duplica() -> None:
    for propia in ("¿qué oración  lleva bien la coma?\n\n- ana, ven acá.\n- Ana ven,  acá.",
                   f"{CONSIGNA}\nA) Ana, ven acá.\nB) Ana ven, acá.\n¿Cuál eliges?"):
        T.con(T.Luna(T.pide("dar_ejercicio", {"tema": "coma"}), T.escribe(propia)), _coma())
        texto = T.turno_de(T.charla("quiero practicar comas"))["texto"]
        assert texto.count("acá") == 2 and texto.lower().count("lleva bien") == 1, texto


def _reto_coma():
    T.con(T.Luna(T.pide("dar_ejercicio", {"tema": "coma"}), T.escribe("Va.")), _coma())
    return T.turno_de(T.charla("quiero practicar comas"))["prueba"]


def prueba_las_letras_quedan_en_la_mesa_y_se_traducen() -> None:
    prueba = _reto_coma()
    texto = prueba["tutor"]["abierto"]["texto"]
    assert "a) Ana, ven acá." in texto and "b) Ana ven, acá." in texto, texto
    for respuesta, esperado in (("es la a", "corrige"), ("la b", "no"), ("A)", "corrige"), ("opción b", "no")):
        objeto = T.Objeto("no_responde")
        luna = T.con(T.Luna(T.pide("comprobar_respuesta", {"respuesta": respuesta}), T.escribe("Veamos.")),
                     _coma(), objeto)
        T.turno_de(T.charla("comas", "…", respuesta), prueba)
        dado = T.salidas(luna.pedidos[1])[0]
        assert dado["resultado"] == esperado and objeto.leidos == [], (respuesta, dado, objeto.leidos)


def prueba_sin_tema_al_azar_entre_los_vistos_con_ejercicios() -> None:
    banco = T.Banco(crudos={"coma": T.CRUDOS["coma"], "acentuacion": T.CRUDOS["acentuacion"][:1]})
    temas = set()
    for _ in range(30):
        _, salida = T.dar("", banco=banco)
        temas.add(salida["prueba"]["tutor"]["abierto"]["tema"])
    assert temas == {"coma", "acentuacion"}, temas
    usado = ejercicios.preparar(T.CRUDOS["coma"][0], "coma")["id"]
    for _ in range(10):
        _, salida = T.dar("", {"tutor": {"version": 1, "retos_vistos": [usado]}}, banco)
        assert salida["prueba"]["tutor"]["abierto"]["tema"] == "acentuacion"


def prueba_la_clave_no_va_en_la_traza() -> None:
    prueba, banco = T._con_reto(), T.Banco(crudos={"acentuacion": T.CRUDOS["acentuacion"][:1]})
    anotados, antes = [], traza.Turno.paso
    traza.Turno.paso = lambda self, h, p, d: anotados.append((h, p, d)) or antes(self, h, p, d)
    try:
        for respuesta in ("camion", "camíon", "camión"):
            T.con(T.Luna(T.pide("comprobar_respuesta", {"respuesta": respuesta}), T.escribe("Veamos.")), banco,
                  T.Objeto("no"))
            prueba = T.turno_de(T.charla("tildes", "…", respuesta), prueba)["prueba"]
    finally:
        traza.Turno.paso = antes
    assert len(anotados) == 3 and any("solucion" in json.dumps(a, ensure_ascii=False) for a in anotados)
    for anotado in anotados:
        texto = json.dumps(anotado, ensure_ascii=False)
        assert "camión" not in texto and "Aguda terminada" not in texto, texto


if __name__ == "__main__":
    pruebas = [v for k, v in sorted(globals().items()) if k.startswith("prueba_")]
    fallas = 0
    for prueba in pruebas:
        try:
            prueba()
            print("ok", prueba.__name__)
        except Exception as exc:  # noqa: BLE001
            fallas += 1
            print("FALLA", prueba.__name__, type(exc).__name__, exc)
    print(f"{len(pruebas) - fallas}/{len(pruebas)} pruebas de la tarea 19 (revisión)")
    sys.exit(1 if fallas else 0)

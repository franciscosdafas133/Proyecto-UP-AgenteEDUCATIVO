#!/usr/bin/env python3
"""Tarea 09 de la versión nueva (tutor): de lo que leyeron las dos lecturas quedan solo los errores seguros, sin red.

Comprueba que se descarta lo que no está tal cual o no cambia nada; que una tilde la decide el código con la regla del
manual; que lo demás vale solo si las dos lecturas lo ven en el mismo lugar con el mismo cambio (lo otro es dudoso y no
se muestra); que la cita está en su página; que cada cambio es un punto, en el orden del texto; y que `revisar` hace
las dos lecturas a la vez y entrega las formas del contrato de `revisar_texto`.
"""
import os
import sys
import threading
import time
from collections import Counter
from datetime import date
from pathlib import Path

os.environ.setdefault("PLUMA_SIN_RED", "1")
MATERIAL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(MATERIAL))

from tutor import leer, manual, modelo, revisar, seguros  # noqa: E402

FEBRERO_13 = date(2027, 2, 13)
CITA_AGUDA = "Las palabras agudas llevan tilde cuando terminan en vocal, n o s."
CITA_COMA = "La coma separa los elementos de una enumeración."
CITA_DIACRITICA = "Tú, pronombre personal, lleva tilde."
CITA_CONCORDANCIA = "El verbo concuerda con el sujeto en número y persona."


def _pagina(numero: int, titulo: str, texto: str) -> dict:
    return {"id": f"m:p{numero}", "pagina": numero, "titulo": titulo, "texto": texto, "tipo": "teoria"}


PAGINAS = {
    "acentuacion": [_pagina(12, "Reglas generales", CITA_AGUDA), _pagina(13, "El hiato", "Hay hiato cuando…"),
                    _pagina(14, "Tilde diacrítica", CITA_DIACRITICA)],
    "coma": [_pagina(80, "La coma", CITA_COMA), _pagina(81, "Más comas", "La coma del vocativo separa al oyente.")],
    "verbo": [_pagina(40, "El verbo", CITA_CONCORDANCIA)],
}
CAMPOS_PUNTO = {"n", "tipo", "tema", "inicio", "fin", "fragmento", "correccion", "cita", "pagina", "por_que",
                "estado", "ayudas", "fallos"}


def preparar(lexico: Counter | None = None) -> None:
    """Dobles del manual: sus páginas de teoría y su léxico."""
    manual.teoria_de = lambda temas: [p for t in temas for p in PAGINAS.get(t, [])]
    seguros.lexico_del_manual = lambda: lexico if lexico is not None else Counter()


def propuesto(texto: str, fragmento: str, correccion: str, tipo: str = "tilde", tema: str = "acentuacion",
              pagina: int | None = 12, cita: str = CITA_AGUDA, desde: int = 0) -> dict:
    """Un error como lo entrega leer.leer, con su lugar en el texto (None si no está tal cual)."""
    inicio = texto.find(fragmento, desde) if fragmento else -1
    return {"oracion": 1, "fragmento": fragmento, "correccion": correccion, "tipo": tipo, "tema": tema,
            "pagina": pagina, "cita": cita, "por_que": "Es la regla.",
            "inicio": inicio if inicio >= 0 else None, "fin": inicio + len(fragmento) if inicio >= 0 else None,
            "veces": texto.count(fragmento) if fragmento else 0}


def lectura(*errores, dudosos: int = 0) -> dict:
    return {"errores": list(errores), "dudosos": dudosos, "temas": ["acentuacion", "coma", "verbo"]}


def coma(texto: str, fragmento: str, correccion: str, **campos) -> dict:
    return propuesto(texto, fragmento, correccion, tipo="signo", tema="coma", pagina=80, cita=CITA_COMA, **campos)


FALLA = {"no_se_pudo": True, "motivo": "Caida: red"}


class Lecturas:
    """Doble de leer.leer: entrega una respuesta por llamada, en orden, y anota cuántas se pidieron."""

    def __init__(self, *respuestas, espera: float = 0.0):
        self.respuestas, self.espera, self.llamadas = list(respuestas), espera, 0
        self.candado = threading.Lock()

    def __call__(self, texto, fecha):
        with self.candado:
            respuesta = self.respuestas[self.llamadas % len(self.respuestas)]
            self.llamadas += 1
        time.sleep(self.espera)
        return respuesta


def con_lecturas(*respuestas, espera: float = 0.0) -> Lecturas:
    doble = Lecturas(*respuestas, espera=espera)
    leer.leer = doble
    return doble


# --- Ejemplos de la tarea ---

def prueba_las_dos_ven_la_misma_coma_un_punto() -> None:
    preparar()
    texto = "Querido Juan ven pronto."
    una = lectura(coma(texto, "Juan ven", "Juan, ven"))
    otra = lectura(coma(texto, "Querido Juan ven", "Querido Juan, ven"))
    salida = revisar.comprobar(texto, [una, otra])
    [punto] = salida["puntos"]
    assert salida["dudosos"] == 0, salida
    assert set(punto) == CAMPOS_PUNTO, punto
    assert texto[punto["inicio"]:punto["fin"]] == punto["fragmento"] == "Juan", punto
    assert punto["correccion"] == "Juan,", punto
    assert (punto["n"], punto["tipo"], punto["tema"], punto["pagina"], punto["cita"]) == (1, "signo", "coma", 80,
                                                                                          CITA_COMA), punto
    assert (punto["estado"], punto["ayudas"], punto["fallos"]) == ("pendiente", 0, 0), punto


def prueba_solo_una_ve_la_coma_es_dudosa() -> None:
    preparar()
    texto = "Querido Juan ven pronto."
    salida = revisar.comprobar(texto, [lectura(coma(texto, "Juan ven", "Juan, ven")), lectura()])
    assert salida["puntos"] == [] and salida["dudosos"] == 1, salida
    con_lecturas(lectura(coma(texto, "Juan ven", "Juan, ven")), lectura())
    assert revisar.revisar(texto, FEBRERO_13) == {"sin_errores_seguros": True, "motivo": "duda", "dudosos": 1}


def prueba_tilde_que_no_cumple_la_regla_se_descarta() -> None:
    preparar()
    texto = "El examen fue fácil."
    exámen = propuesto(texto, "examen", "exámen")
    salida = revisar.comprobar(texto, [lectura(exámen), lectura(exámen)])
    assert salida["puntos"] == [] and salida["dudosos"] == 0, "lo descarta el código: no es dudoso"
    con_lecturas(lectura(exámen))
    assert revisar.revisar(texto, FEBRERO_13)["bien_escrito"] is True


def prueba_tilde_que_cumple_basta_con_una_lectura() -> None:
    preparar()
    texto = "Ayer llego mi tío."
    salida = revisar.comprobar(texto, [lectura(propuesto(texto, "llego", "llegó")), lectura()])
    [punto] = salida["puntos"]
    assert (punto["fragmento"], punto["correccion"], punto["tipo"]) == ("llego", "llegó", "tilde"), punto
    assert salida["dudosos"] == 0, salida


def prueba_tilde_dentro_de_un_fragmento_largo_la_comprueba_el_codigo() -> None:
    preparar()
    texto = "Ayer llego mi tío."
    salida = revisar.comprobar(texto, [lectura(propuesto(texto, "llego mi tío", "llegó mi tío")), lectura()])
    [punto] = salida["puntos"]
    assert (punto["fragmento"], punto["correccion"]) == ("llego", "llegó"), punto
    assert texto[punto["inicio"]:punto["fin"]] == "llego", punto


def prueba_lexico_del_manual_descarta_mover_la_tonica() -> None:
    preparar(Counter({"pero": 5}))
    texto = "Vino, pero tarde."
    salida = revisar.comprobar(texto, [lectura(propuesto(texto, "pero", "peró")), lectura()])
    assert salida["puntos"] == [] and salida["dudosos"] == 0, salida


def prueba_enumeracion_sin_dos_comas_un_punto_por_coma() -> None:
    preparar()
    texto = "Compré peras manzanas uvas y fresas."
    entera = coma(texto, "peras manzanas uvas", "peras, manzanas, uvas")
    por_partes = [coma(texto, "manzanas uvas", "manzanas, uvas"), coma(texto, "peras manzanas", "peras, manzanas")]
    salida = revisar.comprobar(texto, [lectura(entera, entera), lectura(*por_partes)])
    assert [(p["n"], p["fragmento"], p["correccion"]) for p in salida["puntos"]] == [
        (1, "peras", "peras,"), (2, "manzanas", "manzanas,")], salida
    assert salida["dudosos"] == 0, salida
    for p in salida["puntos"]:
        assert texto[p["inicio"]:p["fin"]] == p["fragmento"], p


def prueba_cita_que_no_esta_en_la_pagina_queda_sin_pagina() -> None:
    preparar()
    texto = "Ayer llego mi tío."
    falsa = propuesto(texto, "llego", "llegó", cita="Toda palabra aguda lleva tilde siempre.")
    [punto] = revisar.comprobar(texto, [lectura(falsa), lectura(falsa)])["puntos"]
    assert punto["pagina"] is None and punto["cita"] == "", punto


def prueba_cita_en_otra_pagina_del_tema_toma_esa_pagina() -> None:
    preparar()
    texto = "Ayer llego mi tío."
    otra = propuesto(texto, "llego", "llegó", pagina=13)
    [punto] = revisar.comprobar(texto, [lectura(otra), lectura()])["puntos"]
    assert punto["pagina"] == 12 and punto["cita"] == CITA_AGUDA, punto


def prueba_falla_una_lectura_vale_lo_que_comprueba_el_codigo() -> None:
    preparar()
    texto = "Ayer llego Juan Pedro y Ana."
    otra = lectura(propuesto(texto, "llego", "llegó"), coma(texto, "Juan Pedro", "Juan, Pedro"))
    salida = revisar.comprobar(texto, [FALLA, otra])
    assert [p["correccion"] for p in salida["puntos"]] == ["llegó"], salida
    assert salida["dudosos"] == 1, salida
    con_lecturas(FALLA, otra)
    hecho = revisar.revisar(texto, FEBRERO_13)
    assert hecho["hay_que_trabajar"] is True and hecho["dudosos"] == 1, hecho
    assert [p["correccion"] for p in hecho["puntos"]] == ["llegó"], hecho


# --- Más casos ---

def prueba_lo_que_no_esta_tal_cual_o_no_cambia_nada_se_descarta() -> None:
    preparar()
    texto = "Ayer llegó mi tío."
    no_esta = propuesto(texto, "vino", "vinó")
    igual = propuesto(texto, "llegó", "llegó")
    solo_espacios = coma(texto, "mi tío", "mi  tío")
    salida = revisar.comprobar(texto, [lectura(no_esta, igual, solo_espacios), lectura(igual)])
    assert salida["puntos"] == [], salida
    assert salida["dudosos"] == 1, "lo que no está tal cual no se puede comprobar: no deja decir «bien escrito»"


def prueba_tilde_diacritica_necesita_las_dos_lecturas() -> None:
    preparar()
    texto = "Creo que tu tienes razón."
    tu = propuesto(texto, "tu", "tú", pagina=14, cita=CITA_DIACRITICA)
    sola = revisar.comprobar(texto, [lectura(tu), lectura()])
    assert sola["puntos"] == [] and sola["dudosos"] == 1, sola
    juntas = revisar.comprobar(texto, [lectura(tu), lectura(tu)])
    assert [p["correccion"] for p in juntas["puntos"]] == ["tú"] and juntas["dudosos"] == 0, juntas


def prueba_concordancia_coincide_en_lugar_y_cambio() -> None:
    preparar()
    texto = "Los niños juega en el patio."
    juegan = propuesto(texto, "niños juega", "niños juegan", tipo="concordancia", tema="verbo", pagina=40,
                       cita=CITA_CONCORDANCIA)
    otra = propuesto(texto, "juega", "juegan", tipo="concordancia", tema="verbo", pagina=40, cita=CITA_CONCORDANCIA)
    salida = revisar.comprobar(texto, [lectura(juegan), lectura(otra)])
    [punto] = salida["puntos"]
    assert (punto["fragmento"], punto["correccion"], punto["tipo"]) == ("juega", "juegan", "concordancia"), punto
    distinto = propuesto(texto, "Los niños", "El niño", tipo="concordancia", tema="verbo", pagina=40,
                         cita=CITA_CONCORDANCIA)
    salida = revisar.comprobar(texto, [lectura(juegan), lectura(distinto)])
    assert salida["puntos"] == [] and salida["dudosos"] == 2, "mismo error, otro cambio: ninguno es seguro"


def prueba_orden_del_texto_y_lugar_en_el_original() -> None:
    preparar()
    texto = "Mi tío llego  tarde.\nCompré peras\nmanzanas y uvas."
    errores = [coma(texto, "peras\nmanzanas", "peras, manzanas"), propuesto(texto, "llego", "llegó")]
    salida = revisar.comprobar(texto, [lectura(*errores), lectura(*errores)])
    assert [(p["n"], p["fragmento"]) for p in salida["puntos"]] == [(1, "llego"), (2, "peras")], salida
    for p in salida["puntos"]:
        assert texto[p["inicio"]:p["fin"]] == p["fragmento"], p


def prueba_dudosos_que_leer_no_acepto_cuentan() -> None:
    preparar()
    salida = revisar.comprobar("Hola.", [lectura(dudosos=2), lectura(dudosos=1)])
    assert salida["puntos"] == [] and salida["dudosos"] == 2, salida


def prueba_formas_de_revisar() -> None:
    preparar()
    texto = "Ayer llegó mi tío."
    con_lecturas(FALLA)
    assert revisar.revisar(texto, FEBRERO_13)["no_se_pudo"] is True
    con_lecturas({"sin_temas_vistos": True})
    assert revisar.revisar(texto, FEBRERO_13) == {"sin_errores_seguros": True, "motivo": "tema_no_visto"}
    con_lecturas(lectura())
    assert revisar.revisar(texto, FEBRERO_13) == {"bien_escrito": True, "temas": ["acentuacion", "coma", "verbo"]}
    con_lecturas(lectura(), FALLA)
    assert revisar.revisar(texto, FEBRERO_13) == {"sin_errores_seguros": True, "motivo": "duda", "dudosos": 0}, \
        "con una sola lectura no se puede afirmar que está bien"


def prueba_las_dos_lecturas_van_a_la_vez() -> None:
    preparar()
    doble = con_lecturas(lectura(), espera=0.4)
    antes = time.perf_counter()
    revisar.revisar("Ayer llegó mi tío.", FEBRERO_13)
    segundos = time.perf_counter() - antes
    assert doble.llamadas == 2, doble.llamadas
    assert segundos < 0.7, f"dos lecturas de 0,4 s tardaron {segundos:.2f} s: no fueron a la vez"


def prueba_revisar_con_leer_real_hace_dos_llamadas() -> None:
    preparar()
    leer.leer = LEER_REAL
    texto = "Ayer llego mi tío."
    pedidos = []
    candado = threading.Lock()

    def objeto(instrucciones, entrada, nombre, esquema, **opciones):
        with candado:
            pedidos.append(nombre)
        return {"errores": [{k: v for k, v in propuesto(texto, "llego", "llegó").items()
                             if k not in ("inicio", "fin", "veces")}]}

    modelo_antes = leer.modelo.objeto
    leer.modelo.objeto = objeto
    try:
        hecho = revisar.revisar(texto, FEBRERO_13)
    finally:
        leer.modelo.objeto = modelo_antes
    assert len(pedidos) == 2, pedidos
    assert hecho["hay_que_trabajar"] is True, hecho
    [punto] = hecho["puntos"]
    assert (punto["fragmento"], punto["correccion"], punto["pagina"]) == ("llego", "llegó", 12), punto


LEER_REAL = leer.leer
assert modelo  # el doble de la última prueba usa la misma puerta


if __name__ == "__main__":
    pruebas = [v for k, v in sorted(globals().items()) if k.startswith("prueba_")]
    for prueba in pruebas:
        prueba()
        print("ok", prueba.__name__)
    print(f"{len(pruebas)} pruebas de la tarea 09")

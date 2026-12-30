#!/usr/bin/env python3
"""Tarea 09 de la versión nueva (tutor): de lo que leyeron las dos lecturas quedan solo los errores seguros, sin red.

Comprueba que se descarta lo que no está tal cual o no cambia nada; que solo quitar una tilde sin mover la sílaba fuerte
lo decide el código con una lectura, y que poner o mover una tilde pide las dos lecturas y la regla; que lo demás vale
solo si las dos lecturas ven el mismo cambio en el mismo lugar de la oración, aunque lo copien con otro contexto (lo
otro es dudoso y no se muestra); que la cita está en una página enviada de su tema; que cada signo es un punto y cada
concordancia uno solo, en el orden del texto; y que `revisar` hace las dos lecturas a la vez y entrega las formas del
contrato de `revisar_texto`.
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

from tutor import leer, manual, revisar, seguros  # noqa: E402

FEBRERO_13 = date(2027, 2, 13)
CITA_AGUDA = "Las palabras agudas llevan tilde cuando terminan en vocal, n o s."
CITA_COMA = "La coma separa los elementos de una enumeración."
CITA_VOCATIVO = "La coma del vocativo separa al oyente."
CITA_DIACRITICA = "Tú, pronombre personal, lleva tilde."
CITA_CONCORDANCIA = "El verbo concuerda con el sujeto en número y persona."


def _pagina(numero: int, titulo: str, texto: str) -> dict:
    return {"id": f"m:p{numero}", "pagina": numero, "titulo": titulo, "texto": texto, "tipo": "teoria"}


PAGINAS = {
    "acentuacion": [_pagina(12, "Reglas generales", CITA_AGUDA), _pagina(13, "El hiato", "Hay hiato cuando…"),
                    _pagina(14, "Tilde diacrítica", CITA_DIACRITICA)],
    "coma": [_pagina(80, "La coma", CITA_COMA), _pagina(81, "Más comas", CITA_VOCATIVO)],
    "verbo": [_pagina(40, "El verbo", CITA_CONCORDANCIA)],
}
# Las páginas que la lectura envió ese día: la 81 enseña un subtema que aún no se ve.
ENVIADAS = {p["pagina"]: {"tema": t, "texto": p["texto"]} for t, ps in PAGINAS.items() for p in ps if p["pagina"] != 81}
CAMPOS_PUNTO = {"n", "tipo", "tema", "inicio", "fin", "fragmento", "correccion", "cita", "pagina", "por_que",
                "estado", "ayudas", "fallos"}


def preparar(lexico: Counter | None = None) -> None:
    """Dobles del manual: sus páginas de teoría y su léxico."""
    manual.teoria_de = lambda temas: [p for t in temas for p in PAGINAS.get(t, [])]
    seguros.lexico_del_manual = lambda: lexico if lexico is not None else Counter()


def propuesto(texto: str, fragmento: str, correccion: str, tipo: str = "tilde", tema: str = "acentuacion",
              pagina: int | None = 12, cita: str = CITA_AGUDA, desde: int = 0) -> dict:
    """Un error como lo entrega leer.leer: su oración y su primera aparición en ella (None si no está tal cual)."""
    lugar = texto.find(fragmento, desde) if fragmento else -1
    oracion = next((o for o in revisar.oraciones(texto) if o["inicio"] <= max(lugar, 0) < o["fin"]), None)
    if lugar >= 0 and oracion:
        lugar = oracion["texto"].find(fragmento) + oracion["inicio"]
    return {"oracion": oracion["n"] if oracion else 1, "fragmento": fragmento, "correccion": correccion,
            "tipo": tipo, "tema": tema, "pagina": pagina, "cita": cita, "por_que": "Es la regla.",
            "inicio": lugar if lugar >= 0 else None, "fin": lugar + len(fragmento) if lugar >= 0 else None,
            "veces": oracion["texto"].count(fragmento) if lugar >= 0 and oracion else 0}


def lectura(*errores, dudosos: int = 0) -> dict:
    return {"errores": list(errores), "dudosos": dudosos, "temas": ["acentuacion", "coma", "verbo"]}


def coma(texto: str, fragmento: str, correccion: str, **campos) -> dict:
    return propuesto(texto, fragmento, correccion, tipo="signo", tema="coma", pagina=80, cita=CITA_COMA, **campos)


def conc(texto: str, fragmento: str, correccion: str) -> dict:
    return propuesto(texto, fragmento, correccion, tipo="concordancia", tema="verbo", pagina=40, cita=CITA_CONCORDANCIA)


def comprobar(texto: str, *lecturas) -> dict:
    return revisar.comprobar(texto, list(lecturas), ENVIADAS)


def vistos(salida: dict) -> list[tuple[str, str]]:
    return [(p["fragmento"], p["correccion"]) for p in salida["puntos"]]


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
        if isinstance(respuesta, Exception):
            raise respuesta
        return respuesta


def con_lecturas(*respuestas, espera: float = 0.0) -> Lecturas:
    doble = Lecturas(*respuestas, espera=espera)
    leer.leer = doble
    return doble


# --- Ejemplos de la tarea ---

def prueba_las_dos_ven_la_misma_coma_un_punto() -> None:
    preparar()
    texto = "Querido Juan ven pronto."
    salida = comprobar(texto, lectura(coma(texto, "Juan ven", "Juan, ven")),
                       lectura(coma(texto, "Querido Juan ven", "Querido Juan, ven")))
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
    salida = comprobar(texto, lectura(coma(texto, "Juan ven", "Juan, ven")), lectura())
    assert salida["puntos"] == [] and salida["dudosos"] == 1, salida
    con_lecturas(lectura(coma(texto, "Juan ven", "Juan, ven")), lectura())
    # 29/12 (352575a): en `revisar`, la coma que ve una lectura y pasa los controles del código se muestra.
    hecho = revisar.revisar(texto, FEBRERO_13)
    assert hecho["hay_que_trabajar"] is True and vistos(hecho) == [("Juan ven", "Juan, ven")], hecho


def prueba_tilde_que_no_cumple_la_regla_se_descarta() -> None:
    preparar()
    texto = "El examen fue fácil."
    exámen = propuesto(texto, "examen", "exámen")
    salida = comprobar(texto, lectura(exámen), lectura(exámen))
    assert salida["puntos"] == [] and salida["dudosos"] == 0, "lo descarta el código: no es dudoso"
    con_lecturas(lectura(exámen))
    assert revisar.revisar(texto, FEBRERO_13)["bien_escrito"] is True


def prueba_enumeracion_sin_dos_comas_un_punto_por_coma() -> None:
    preparar()
    texto = "Compré peras manzanas uvas y fresas."
    entera = coma(texto, "peras manzanas uvas", "peras, manzanas, uvas")
    por_partes = [coma(texto, "manzanas uvas", "manzanas, uvas"), coma(texto, "peras manzanas", "peras, manzanas")]
    salida = comprobar(texto, lectura(entera, entera), lectura(*por_partes))
    assert [(p["n"], p["fragmento"], p["correccion"]) for p in salida["puntos"]] == [
        (1, "peras", "peras,"), (2, "manzanas", "manzanas,")], salida
    assert salida["dudosos"] == 0, salida
    for p in salida["puntos"]:
        assert texto[p["inicio"]:p["fin"]] == p["fragmento"], p


def prueba_cita_que_no_esta_en_la_pagina_queda_sin_pagina() -> None:
    preparar()
    texto = "Ayer llego mi tío."
    falsa = propuesto(texto, "llego", "llegó", cita="Toda palabra aguda lleva tilde siempre.")
    [punto] = comprobar(texto, lectura(falsa), lectura(falsa))["puntos"]
    assert punto["pagina"] is None and punto["cita"] == "", punto


def prueba_cita_en_otra_pagina_del_tema_toma_esa_pagina() -> None:
    preparar()
    texto = "Ayer llego mi tío."
    otra = propuesto(texto, "llego", "llegó", pagina=13)
    [punto] = comprobar(texto, lectura(otra), lectura(otra))["puntos"]
    assert punto["pagina"] == 12 and punto["cita"] == CITA_AGUDA, punto


def prueba_cita_de_un_subtema_no_visto_queda_sin_pagina() -> None:
    preparar()
    texto = "Querido Juan ven pronto."
    vocativo = coma(texto, "Juan ven", "Juan, ven")
    vocativo.update(pagina=81, cita=CITA_VOCATIVO)
    [punto] = comprobar(texto, lectura(vocativo), lectura(vocativo))["puntos"]
    assert punto["pagina"] is None and punto["cita"] == "", "la página 81 no se envió: no se cita"


def prueba_falla_una_lectura_vale_lo_que_comprueba_el_codigo() -> None:
    preparar()
    texto = "Le dió un libro a Juan Pedro y Ana."
    otra = lectura(propuesto(texto, "dió", "dio"), coma(texto, "Juan Pedro", "Juan, Pedro"))
    salida = comprobar(texto, FALLA, otra)
    assert vistos(salida) == [("dió", "dio")] and salida["dudosos"] == 1, salida
    con_lecturas(FALLA, otra)
    hecho = revisar.revisar(texto, FEBRERO_13)
    # 29/12 (352575a): lo que ve UNA lectura cuenta si pasa los controles del código; la coma citada también va.
    assert hecho["hay_que_trabajar"] is True and hecho["dudosos"] == 0, hecho
    assert vistos(hecho) == [("dió", "dio"), ("Juan Pedro", "Juan, Pedro")], hecho


# --- Tildes: el código sabe si una forma es válida, no si va en ese contexto ---

def prueba_quitar_una_tilde_basta_con_una_lectura() -> None:
    preparar()
    texto = "El exámen fue fácil."
    salida = comprobar(texto, lectura(propuesto(texto, "exámen", "examen")), lectura())
    assert vistos(salida) == [("exámen", "examen")] and salida["dudosos"] == 0, salida


def prueba_poner_una_tilde_pide_las_dos_lecturas() -> None:
    preparar()
    texto = "Yo compro pan todos los días."
    sola = comprobar(texto, lectura(propuesto(texto, "compro", "compró")), lectura())
    assert sola["puntos"] == [] and sola["dudosos"] == 1, "una forma válida puede no ir en ese contexto"
    texto = "Ayer llego mi tío."
    juntas = comprobar(texto, lectura(propuesto(texto, "llego", "llegó")),
                       lectura(propuesto(texto, "llego mi tío", "llegó mi tío")))
    [punto] = juntas["puntos"]
    assert (punto["fragmento"], punto["correccion"], punto["tipo"]) == ("llego", "llegó", "tilde"), punto
    assert texto[punto["inicio"]:punto["fin"]] == "llego" and juntas["dudosos"] == 0, juntas


def prueba_dos_tildes_distintas_en_la_misma_palabra_son_dudosas() -> None:
    preparar()
    texto = "Mañana termino la tarea."
    salida = comprobar(texto, lectura(propuesto(texto, "termino", "terminó")),
                       lectura(propuesto(texto, "termino", "término")))
    assert salida["puntos"] == [] and salida["dudosos"] == 2, salida


def prueba_lo_que_descarta_el_lexico_es_dudoso() -> None:
    preparar(Counter({"continuo": 5}))
    texto = "Ayer continuo la lluvia."
    continuó = propuesto(texto, "continuo", "continuó")
    salida = comprobar(texto, lectura(continuó), lectura(continuó))
    assert salida["puntos"] == [] and salida["dudosos"] == 1, salida
    con_lecturas(lectura(continuó))
    assert revisar.revisar(texto, FEBRERO_13)["motivo"] == "duda", "nunca «bien escrito» si algo quedó en duda"


def prueba_tilde_de_una_reescritura_no_se_separa() -> None:
    preparar()
    texto = "Yo siempre publico mis fotos."
    reescrita = propuesto(texto, "Yo siempre publico", "Él siempre publicó", tipo="otro", tema="verbo", pagina=40,
                          cita=CITA_CONCORDANCIA)
    salida = comprobar(texto, lectura(reescrita), lectura())
    assert salida["puntos"] == [] and salida["dudosos"] == 1, salida


def prueba_tilde_diacritica_necesita_las_dos_lecturas() -> None:
    preparar()
    texto = "Creo que tu tienes razón."
    tu = propuesto(texto, "tu", "tú", pagina=14, cita=CITA_DIACRITICA)
    sola = comprobar(texto, lectura(tu), lectura())
    assert sola["puntos"] == [] and sola["dudosos"] == 1, sola
    juntas = comprobar(texto, lectura(tu), lectura(tu))
    assert vistos(juntas) == [("tu", "tú")] and juntas["dudosos"] == 0, juntas


# --- Coincidir: el mismo cambio en el mismo lugar, copiado como sea ---

def prueba_coma_anclada_a_un_lado_o_al_otro_coincide() -> None:
    preparar()
    texto = "Querido Juan ven pronto."
    salida = comprobar(texto, lectura(coma(texto, "Juan", "Juan,")), lectura(coma(texto, "ven", ", ven")))
    assert vistos(salida) == [("Juan", "Juan,")] and salida["dudosos"] == 0, salida


def prueba_quitar_una_coma_coincide_con_o_sin_contexto() -> None:
    preparar()
    texto = "El perro, ladra fuerte."
    sola = coma(texto, ",", "")
    salida = comprobar(texto, lectura(sola), lectura(sola))
    assert vistos(salida) == [("perro,", "perro")], salida
    salida = comprobar(texto, lectura(coma(texto, "perro, ladra", "perro ladra")), lectura(coma(texto, ", ladra",
                                                                                                    " ladra")))
    assert vistos(salida) == [("perro,", "perro")] and salida["dudosos"] == 0, salida


def prueba_espacio_antes_de_la_coma_no_cambia_el_cambio() -> None:
    preparar()
    texto = "Compré peras manzanas y uvas."
    salida = comprobar(texto, lectura(coma(texto, "peras manzanas", "peras , manzanas")),
                       lectura(coma(texto, "peras", "peras,")))
    assert vistos(salida) == [("peras", "peras,")] and salida["dudosos"] == 0, salida


def prueba_concordancia_en_bloque_o_por_partes_es_un_punto() -> None:
    preparar()
    texto = "Los alumno llegó tarde."
    salida = comprobar(texto, lectura(conc(texto, "alumno llegó", "alumnos llegaron")),
                       lectura(conc(texto, "alumno", "alumnos"), conc(texto, "llegó", "llegaron")))
    assert vistos(salida) == [("alumno llegó", "alumnos llegaron")] and salida["dudosos"] == 0, salida


def prueba_concordancia_a_distancia_es_un_punto() -> None:
    preparar()
    texto = "Los alumno del curso llegó tarde."
    junta = conc(texto, "Los alumno del curso llegó", "Los alumnos del curso llegaron")
    salida = comprobar(texto, lectura(junta), lectura(junta))
    assert vistos(salida) == [("alumno del curso llegó", "alumnos del curso llegaron")], salida
    [punto] = salida["puntos"]
    assert texto[punto["inicio"]:punto["fin"]] == punto["fragmento"] and punto["tipo"] == "concordancia", punto


def prueba_concordancia_coincide_en_lugar_y_cambio() -> None:
    preparar()
    texto = "Los niños juega en el patio."
    salida = comprobar(texto, lectura(conc(texto, "niños juega", "niños juegan")), lectura(conc(texto, "juega",
                                                                                                 "juegan")))
    [punto] = salida["puntos"]
    assert (punto["fragmento"], punto["correccion"], punto["tipo"]) == ("juega", "juegan", "concordancia"), punto
    salida = comprobar(texto, lectura(conc(texto, "niños juega", "niños juegan")),
                       lectura(conc(texto, "Los niños", "El niño")))
    assert salida["puntos"] == [] and salida["dudosos"] == 2, "mismo error, otro cambio: ninguno es seguro"


def prueba_mismo_lugar_con_correcciones_distintas_es_dudoso() -> None:
    preparar()
    texto = "Los niños juega en el patio."
    juegan = conc(texto, "juega", "juegan")
    salida = comprobar(texto, lectura(juegan, conc(texto, "juega", "jugaron")), lectura(juegan))
    assert salida["puntos"] == [] and salida["dudosos"] == 2, "nunca dos puntos que se contradicen"


def prueba_fragmento_repetido_en_su_oracion_es_dudoso() -> None:
    preparar()
    texto = "Hoy compro pan y ayer compro leche."
    compró = propuesto(texto, "compro", "compró")
    assert compró["veces"] == 2
    salida = comprobar(texto, lectura(compró), lectura(compró))
    assert salida["puntos"] == [] and salida["dudosos"] == 1, "no se sabe a cuál de los dos se refiere"


# --- Más casos ---

def prueba_lo_que_no_esta_tal_cual_o_no_cambia_nada_se_descarta() -> None:
    preparar()
    texto = "Ayer llegó mi tío."
    no_esta = propuesto(texto, "vino", "vinó")
    igual = propuesto(texto, "llegó", "llegó")
    solo_espacios = coma(texto, "mi tío", "mi  tío")
    salida = comprobar(texto, lectura(no_esta, igual, solo_espacios), lectura(igual))
    assert salida["puntos"] == [], salida
    assert salida["dudosos"] == 1, "lo que no está tal cual no se puede comprobar: no deja decir «bien escrito»"


def prueba_orden_del_texto_y_lugar_en_el_original() -> None:
    preparar()
    texto = "Mi tío llego  tarde.\nCompré peras\nmanzanas y uvas."
    errores = [coma(texto, "peras\nmanzanas", "peras, manzanas"), propuesto(texto, "llego", "llegó")]
    salida = comprobar(texto, lectura(*errores), lectura(*errores))
    assert [(p["n"], p["fragmento"], p["correccion"]) for p in salida["puntos"]] == [
        (1, "llego", "llegó"), (2, "peras", "peras,")], salida
    for p in salida["puntos"]:
        assert texto[p["inicio"]:p["fin"]] == p["fragmento"], p


def prueba_dudosos_que_leer_no_acepto_cuentan() -> None:
    preparar()
    salida = comprobar("Hola.", lectura(dudosos=2), lectura(dudosos=1))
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


def prueba_una_lectura_que_se_cae_cuenta_como_fallida() -> None:
    preparar()
    texto = "El exámen fue fácil."
    con_lecturas(RuntimeError("falla inesperada"), lectura(propuesto(texto, "exámen", "examen")))
    hecho = revisar.revisar(texto, FEBRERO_13)
    assert vistos(hecho) == [("exámen", "examen")], hecho
    con_lecturas(RuntimeError("falla inesperada"))
    assert revisar.revisar(texto, FEBRERO_13)["no_se_pudo"] is True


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


if __name__ == "__main__":
    pruebas = [v for k, v in sorted(globals().items()) if k.startswith("prueba_")]
    fallas = 0
    for prueba in pruebas:
        try:
            prueba()
            print("ok", prueba.__name__)
        except Exception as exc:   # noqa: BLE001 - se informa cada prueba que falla
            fallas += 1
            print("FALLA", prueba.__name__, type(exc).__name__, str(exc)[:300])
    print(f"{len(pruebas) - fallas}/{len(pruebas)} pruebas de la tarea 09")
    sys.exit(1 if fallas else 0)

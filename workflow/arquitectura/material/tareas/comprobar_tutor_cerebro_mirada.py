#!/usr/bin/env python3
"""Tarea 13, conexión: el cerebro mira la respuesta de Luna antes de enviarla, sin red.

Comprueba que una respuesta que revela vuelve a Luna una vez, en la misma conversación interna y con una nota que
nombra solo la parte de su respuesta (nunca la corrección); que si insiste se quita lo que revela; y que sin puntos
pendientes no se gasta ninguna llamada de más.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("PLUMA_SIN_RED", "1")
MATERIAL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(MATERIAL))

from tutor import cerebro, mesa, modelo, traza  # noqa: E402

TEXTO = "Las casa del barrio son bonitas."
PUNTO = {"n": 1, "tipo": "concordancia", "tema": "sustantivo", "inicio": 4, "fin": 8, "fragmento": "casa",
         "correccion": "casas", "cita": "El sustantivo concuerda en número.", "pagina": 21,
         "por_que": "Plural con «Las».", "estado": "pendiente", "ayudas": 1, "fallos": 0}


def con_punto() -> dict:
    return mesa.abrir_trabajo(mesa.vacia(), {"id": "t1", "clase": "texto", "texto": TEXTO, "puntos": [PUNTO]})


class Luna:
    """Doble de modelo.vuelta: devuelve los textos en orden y guarda lo que recibió cada vez."""

    def __init__(self, *textos):
        self.textos, self.pedidos = list(textos), []

    def __call__(self, instrucciones, entrada, herramientas=None, **_):
        self.pedidos.append({"instrucciones": instrucciones, "entrada": list(entrada), "herramientas": herramientas})
        texto = self.textos.pop(0)
        return modelo.Respuesta(texto=texto, items=[{"type": "message", "role": "assistant",
                                                     "content": [{"type": "output_text", "text": texto}]}])


class Lectura:
    """Doble de modelo.objeto (la lectura corta de mirada.txt)."""

    def __init__(self, *salidas):
        self.salidas, self.veces = list(salidas), 0

    def __call__(self, *a, **k):
        self.veces += 1
        return self.salidas.pop(0)


def conversar(luna, lectura, actual, mensaje="no sé qué hacer"):
    modelo.vuelta, modelo.objeto = luna, lectura
    return cerebro.conversar([{"role": "user", "content": mensaje}], actual, traza.Turno([]))


def prueba_revela_y_reescribe_una_vez() -> None:
    luna = Luna("Fíjate: debe decir ca-SAS. ¿Lo ves?",
                "Mira el artículo «Las»: ¿cuántas son? ¿Qué palabra debería acompañarlo?")
    lectura = Lectura({"revela": False, "parte": ""})
    hecho = conversar(luna, lectura, con_punto())
    assert hecho.texto.startswith("Mira el artículo"), hecho.texto
    assert len(luna.pedidos) == 2 and lectura.veces == 0, "Luna reescribe una vez; lo nuevo lo mira solo el código"
    segundo = luna.pedidos[1]
    assert segundo["entrada"][:len(luna.pedidos[0]["entrada"])] == luna.pedidos[0]["entrada"], "misma conversación"
    nota = segundo["entrada"][-1]["content"]
    assert segundo["entrada"][-1]["role"] == "developer" and "ca-SAS" in nota
    assert "casas" not in nota.replace("ca-SAS", ""), "la nota nombra solo su parte, nunca la corrección"
    assert segundo["herramientas"] is None, "para reescribir no se le ofrecen herramientas"


def prueba_insiste_y_se_quita() -> None:
    luna = Luna("Bien. Escribe «casas». ¿Seguimos?", "Ok, entonces escribe casas. ¿Seguimos?")
    lectura = Lectura()
    hecho = conversar(luna, lectura, con_punto())
    assert len(luna.pedidos) == 2, "una sola reescritura"
    assert "casas" not in hecho.texto.lower().replace("las casa ", "")
    assert hecho.texto.strip(), "queda algo útil (su pregunta)"


def prueba_sin_pendientes_no_gasta() -> None:
    luna = Luna("Un hiato son dos vocales en sílabas distintas, como en país. ¿Quieres practicar?")
    lectura = Lectura()
    hecho = conversar(luna, lectura, mesa.vacia(), "qué es un hiato")
    assert len(luna.pedidos) == 1 and lectura.veces == 0
    assert hecho.texto.startswith("Un hiato")


def prueba_lectura_falla_pasa() -> None:
    luna = Luna("Mira el artículo «Las»: ¿cuántas son?")

    def cae(*a, **k):
        raise modelo.Caida("x")

    hecho = conversar(luna, cae, con_punto())
    assert len(luna.pedidos) == 1 and hecho.texto.startswith("Mira el artículo")


def prueba_lo_que_el_alumno_ya_escribio_pasa() -> None:
    luna = Luna("¡Eso! «casas» va con «Las». ¿Por qué crees que es así?")
    lectura = Lectura({"revela": False, "parte": ""})
    hecho = conversar(luna, lectura, con_punto(), "creo que es casas")
    assert len(luna.pedidos) == 1 and "casas" in hecho.texto


def prueba_traza_anota_la_mirada() -> None:
    os.environ["TUTOR_TRAZA"] = "1"
    anotar = traza.Turno([])
    modelo.vuelta, modelo.objeto = Luna("Debe decir casas. ¿Ves?", "¿Cuántas son? Mira «Las»."), Lectura(
        {"revela": False, "parte": ""})
    cerebro.conversar([{"role": "user", "content": "ni idea"}], con_punto(), anotar)
    assert any(p["herramienta"] == "mirada" for p in anotar.dato["pasos"])
    assert all("casas" not in str(p["devuelve"]) for p in anotar.dato["pasos"] if p["herramienta"] == "mirada")
    del os.environ["TUTOR_TRAZA"]


def prueba_la_nota_lleva_solo_palabras_de_luna() -> None:
    luna = Luna("Mira el artículo «Las» y piensa cuántas son. ¿Qué cambia?", "¿Cuántas casas hay? Cuéntalas.")
    lectura = Lectura({"revela": True, "parte": "la corrección es casas"})
    otro = mesa.abrir_trabajo(mesa.vacia(), {"id": "t2", "clase": "texto", "texto": TEXTO,
                                              "puntos": [{**PUNTO, "correccion": "casitas"}]})
    conversar(luna, lectura, otro)
    nota = luna.pedidos[1]["entrada"][-1]["content"]
    assert "corrección es" not in nota and "casitas" not in nota, nota


def prueba_lectura_sin_parte_no_envia_lo_que_revela() -> None:
    luna = Luna("Pon una coma después de «Juan». ¿Ves?", "Lee la oración en voz alta. ¿Dónde haces una pausa?")
    lectura = Lectura({"revela": True, "parte": ""})
    coma = {**PUNTO, "tipo": "signo", "fragmento": "Juan ven", "correccion": "Juan, ven", "inicio": 0, "fin": 8}
    actual = mesa.abrir_trabajo(mesa.vacia(), {"id": "t3", "clase": "texto", "texto": "Juan ven aquí.", "puntos": [coma]})
    hecho = conversar(luna, lectura, actual)
    assert hecho.texto.startswith("Lee la oración") and lectura.veces == 1, hecho.texto
    assert "«" not in luna.pedidos[1]["entrada"][-1]["content"], "sin parte, la nota no cita nada"


def prueba_cae_la_reescritura_y_se_salva_la_primera() -> None:
    def luna(instrucciones, entrada, herramientas=None, **_):
        if len(luna.pedidos) == 1:
            raise modelo.Caida("x")
        luna.pedidos.append(1)
        return modelo.Respuesta(texto="Escribe casas. ¿Lo intentas?")
    luna.pedidos = []
    hecho = conversar(luna, Lectura(), con_punto())
    assert hecho.texto == "¿Lo intentas?", hecho.texto


if __name__ == "__main__":
    pruebas = [v for k, v in sorted(globals().items()) if k.startswith("prueba_")]
    for prueba in pruebas:
        prueba()
        print("ok", prueba.__name__)
    print(f"{len(pruebas)} pruebas de la tarea 13 (conexión)")

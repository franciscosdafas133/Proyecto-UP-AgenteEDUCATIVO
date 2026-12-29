#!/usr/bin/env python3
"""Tarea 14, arreglos de la revisión R1: varios puntos en una respuesta, un texto casi igual al del trabajo (desde la
16, una versión nueva), un fallo en un punto que nunca se mostró, una sola comparación por respuesta y `antes` en cada
turno con trabajo. Sin red.

Usa los dobles de comprobar_tutor_ensenar.py.
"""
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("PLUMA_SIN_RED", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from comprobar_tutor_ensenar import (HABLA, ORACION, PUNTO as PUNTO_ORACION, Luna, Objeto, Revisar, abierto, charla, con,  # noqa: E402
                                     con_trabajo, escribe, hay_errores, pide, salidas, turno_de)
from tutor import mesa  # noqa: E402

TEXTO = "El arbol de mi tia."
P1 = {"n": 1, "tipo": "tilde", "tema": "acentuacion", "inicio": 3, "fin": 8, "fragmento": "arbol",
      "correccion": "árbol", "cita": "Las graves terminadas en consonante llevan tilde.", "pagina": 12,
      "por_que": "Grave en l.", "estado": "pendiente", "ayudas": 2, "fallos": 1}
P2 = {"n": 2, "tipo": "tilde", "tema": "acentuacion", "inicio": 15, "fin": 18, "fragmento": "tia",
      "correccion": "tía", "cita": "En el hiato la vocal cerrada tónica lleva tilde.", "pagina": 13,
      "por_que": "Hiato.", "estado": "pendiente", "ayudas": 0, "fallos": 0}


def _prueba(*puntos, texto=TEXTO):
    t = mesa.abrir_trabajo(mesa.vacia(), {"id": "t1", "clase": "texto", "texto": texto, "puntos": list(puntos)})
    return {"tutor": mesa.guardar(t)}


def _cuentas(salida):
    return [(p["n"], p["estado"], p["ayudas"], p["fallos"]) for p in abierto(salida)["puntos"]]


def prueba_segundo_fallo_y_otro_punto_llega_la_solucion() -> None:
    luna = con(Luna(pide(("comprobar_respuesta", {"respuesta": "arból, tiá"})), escribe("Sigamos.")))
    salida = turno_de(charla(TEXTO, "Mira.", "arból, tiá"), _prueba(P1, P2))
    resultado = salidas(luna.pedidos[1])[0]
    assert resultado["siguiente"]["nivel"] == "solucion" and resultado["siguiente"]["correccion"] == "árbol", resultado
    assert _cuentas(salida) == [(1, "explicado", 2, 2), (2, "pendiente", 1, 1)], _cuentas(salida)
    assert salida["politica"] == "explicar_solucion"


def prueba_corrige_uno_y_falla_otro() -> None:
    luna = con(Luna(pide(("comprobar_respuesta", {"respuesta": "árbol, tiá"})), escribe("Bien el primero.")))
    salida = turno_de(charla(TEXTO, "Mira.", "árbol, tiá"), _prueba({**P1, "ayudas": 1, "fallos": 0}, P2))
    assert _cuentas(salida) == [(1, "resuelto", 1, 0), (2, "pendiente", 1, 1)], _cuentas(salida)
    siguiente = salidas(luna.pedidos[1])[0]["siguiente"]
    assert siguiente == {"nivel": 1, "tipo": "tilde", "oracion": TEXTO}, siguiente
    assert salida["politica"] == "felicitar"


def prueba_fallo_en_un_punto_nunca_mostrado() -> None:
    luna = con(Luna(pide(("comprobar_respuesta", {"respuesta": "tiá"})), escribe("Mira.")))
    salida = turno_de(charla(TEXTO, "Mira.", "tiá"), _prueba({**P1, "ayudas": 1, "fallos": 0}, P2))
    assert _cuentas(salida) == [(1, "pendiente", 1, 0), (2, "pendiente", 1, 1)], _cuentas(salida)
    siguiente = salidas(luna.pedidos[1])[0]["siguiente"]
    assert siguiente["nivel"] == 1 and "arbol" in siguiente["oracion"], "el punto actual sigue siendo el 1"


def prueba_revisar_la_oracion_corregida_es_una_version_nueva() -> None:
    # Tarea 16: la oración corregida es una versión nueva. Se revisa solo lo que cambió y reemplaza al trabajo.
    revisa = Revisar({"bien_escrito": True, "temas": ["acentuacion"]})
    luna = con(Luna(pide(("revisar_texto", {"texto": "Ayer compré pan en la tienda.", "pide": "corregir",
                                             "pregunta": None})), escribe("¡Muy bien!")), revisa)
    salida = turno_de(charla(*HABLA, "ya la corregí: Ayer compré pan en la tienda."), con_trabajo())
    resultado = salidas(luna.pedidos[1])[0]
    assert resultado == {"bien_escrito": True, "regla": "Revisado con los temas vistos hasta hoy: Acentuación.",
                         "corrigio": [{"tipo": "tilde", "antes": "compre", "ahora": "compré",
                                       "regla": PUNTO_ORACION["cita"]}]}, resultado   # fondo: con la regla
    assert [r[0] for r in revisa.pedidos] == ["Ayer compré pan en la tienda."]
    assert abierto(salida)["puntos"][0]["estado"] == "resuelto" and abierto(salida)["id"] == "t1"
    assert salida["prueba"]["tutor"]["pausa"] == [] and salida["politica"] == "felicitar"


def prueba_revisar_la_oracion_mal_cambiada_es_un_fallo() -> None:
    # Tarea 16: la versión nueva se revisa; el error sigue en el mismo lugar, escrito de otra forma: es un fallo.
    revisa = Revisar(hay_errores({**PUNTO_ORACION, "fragmento": "cómpre"}))
    luna = con(Luna(pide(("revisar_texto", {"texto": "Ayer cómpre pan en la tienda.", "pide": "corregir",
                                             "pregunta": None})), escribe("Casi.")), revisa)
    salida = turno_de(charla(*HABLA, "así? Ayer cómpre pan en la tienda."), con_trabajo())
    resultado = salidas(luna.pedidos[1])[0]
    assert resultado["hay_que_trabajar"] and resultado["ayuda"]["nivel"] == 2, resultado
    assert [r[0] for r in revisa.pedidos] == ["Ayer cómpre pan en la tienda."]
    assert salida["prueba"]["tutor"]["pausa"] == []
    assert abierto(salida)["puntos"][0]["fallos"] == 1


def prueba_ayuda_y_luego_comprobar_un_suceso() -> None:
    con(Luna(pide(("siguiente_ayuda", {"motivo": "se_trabo"})),
             pide(("comprobar_respuesta", {"respuesta": "va con punto"})),
             escribe("Mira.")), objeto=Objeto("no"))
    salida = turno_de(charla(*HABLA, "no sé, va con punto?"), con_trabajo())
    assert abierto(salida)["puntos"][0]["ayudas"] == 2 and abierto(salida)["puntos"][0]["fallos"] == 0


def prueba_comprobar_no_se_pudo_no_cuenta() -> None:
    luna = con(Luna(pide(("comprobar_respuesta", {"respuesta": "creo que va con mayúscula"})), escribe("No pude.")),
               objeto=Objeto("roto"))
    salida = turno_de(charla(*HABLA, "creo que va con mayúscula"), con_trabajo())
    assert salidas(luna.pedidos[1])[0]["resultado"] == "no_se_pudo"
    assert (abierto(salida)["puntos"][0]["ayudas"], abierto(salida)["puntos"][0]["fallos"]) == (1, 0)


def prueba_misma_respuesta_una_comparacion() -> None:
    objeto = Objeto("no")
    luna = con(Luna(pide(("comprobar_respuesta", {"respuesta": "va con punto"})),
                    pide(("comprobar_respuesta", {"respuesta": "va con punto"})), escribe("Mira.")), objeto=objeto)
    salida = turno_de(charla(*HABLA, "va con punto"), con_trabajo())
    assert objeto.veces["comparar"] == 1 and abierto(salida)["puntos"][0]["fallos"] == 1
    dos = salidas(luna.pedidos[2])
    assert dos[0] == dos[1], dos


def prueba_ayuda_repetida_no_es_de_un_punto_cerrado() -> None:
    luna = con(Luna(pide(("siguiente_ayuda", {"motivo": "se_trabo"})),
                    pide(("comprobar_respuesta", {"respuesta": "árbol"})),
                    pide(("siguiente_ayuda", {"motivo": "se_trabo"})), escribe("Sigamos.")))
    salida = turno_de(charla(TEXTO, "Mira.", "no sé... ¿árbol?"), _prueba({**P1, "ayudas": 1, "fallos": 0}, P2))
    ultima = salidas(luna.pedidos[3])[-1]
    assert ultima["nivel"] == 1 and "tia" in ultima["oracion"] and ultima.get("lugar") is None, ultima
    assert _cuentas(salida) == [(1, "resuelto", 2, 0), (2, "pendiente", 1, 0)], _cuentas(salida)
    assert "tía" not in json.dumps(luna.pedidos, ensure_ascii=False)


def prueba_antes_en_cada_turno_con_trabajo() -> None:
    prueba = con_trabajo()
    con(Luna(escribe("¡Hola! ¿Seguimos?")))
    salida = turno_de(charla(*HABLA, "hola de nuevo"), prueba)
    tutor = salida["prueba"]["tutor"]
    assert tutor["abierto"] == prueba["tutor"]["abierto"]
    assert tutor["antes"] == {"abierto": prueba["tutor"]["abierto"], "pausa": [],
                              "antes": {"abierto": None, "pausa": []}}, tutor["antes"]   # tarea 15: un nivel


def prueba_sin_trabajo_antes_es_el_inicio() -> None:
    con(Luna(escribe("¡Hola!")))
    # Tarea 15: también sin trabajo se guarda el inicio, para regenerar ese turno.
    assert turno_de(charla("hola"))["prueba"]["tutor"]["antes"] == {"abierto": None, "pausa": []}
    assert ORACION   # la oración de los dobles sigue igual


if __name__ == "__main__":
    pruebas = [v for k, v in sorted(globals().items()) if k.startswith("prueba_")]
    for prueba in pruebas:
        prueba()
        print("ok", prueba.__name__)
    print(f"{len(pruebas)} pruebas de la tarea 14 (revisión)")

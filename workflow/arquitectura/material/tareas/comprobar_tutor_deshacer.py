#!/usr/bin/env python3
"""Tarea 15 de la versión nueva (tutor): deshacer y regenerar sin contar de más. Sin red.

Usa los dobles de comprobar_tutor_ensenar.py. Deshacer vuelve la mesa al `antes` que llegó (el inicio del turno
anterior); un texto del alumno abierto desde entonces queda en pausa. Al regenerar, la página manda `tutor_antes` (la
mesa del inicio del turno que se regenera) y el turno parte de ahí, sin devolverlo aparte.
"""
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("PLUMA_SIN_RED", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from comprobar_tutor_ensenar import (HABLA, ORACION, PUNTO, Luna, Objeto, Revisar, abierto, charla, con,  # noqa: E402
                                     con_trabajo, escribe, hay_errores, pide, salidas, turno_de)
from tutor import herramientas, mesa, modelo, turno  # noqa: E402

DESHACER = ("deshacer", {})
OTRA = "Los niño juegan."
PUNTO_OTRA = {**PUNTO, "tipo": "concordancia", "tema": "sustantivo", "inicio": 4, "fin": 8, "fragmento": "niño",
              "correccion": "niños", "cita": "El sustantivo concuerda.", "pagina": 20}


def _cuentas(salida):
    return [(p["estado"], p["ayudas"], p["fallos"]) for p in abierto(salida)["puntos"]]


def _un_fallo():
    """Un turno en que el alumno falla en la oración abierta (ayuda 1 dada): queda con un fallo y la ayuda 2."""
    con(Luna(pide(("comprobar_respuesta", {"respuesta": "va con mayúscula"})), escribe("Casi.")), objeto=Objeto("no"))
    salida = turno_de(charla(*HABLA, "va con mayúscula"), con_trabajo())
    assert _cuentas(salida) == [("pendiente", 2, 1)], _cuentas(salida)
    return salida


# --- Ejemplos de la tarea --------------------------------------------------------------------------------------

def prueba_falla_y_luego_deshacer_fallos_en_0() -> None:
    primera = _un_fallo()
    luna = con(Luna(pide(DESHACER), escribe("Perdona, te entendí mal. ¿Qué querías decir?")))
    salida = turno_de(charla(*HABLA, "va con mayúscula", "Casi.", "no, te preguntaba otra cosa"), primera["prueba"])
    assert _cuentas(salida) == [("pendiente", 1, 0)], "vuelve a como estaba: sin el fallo"
    resultado = salidas(luna.pedidos[1])[0]
    assert resultado["hecho"] is True and isinstance(resultado["mesa"], str) and ORACION in resultado["mesa"]
    assert "compré" not in json.dumps(luna.pedidos, ensure_ascii=False), "la mesa que ve Luna no trae la corrección"
    assert salida["politica"] == "conversar", "deshacer no enseña nada: conversar"
    assert salida["texto"].endswith("Fuente: ninguna.")
    # Regenerar este turno parte de su inicio: la mesa con el fallo.
    antes = salida["prueba"]["tutor"]["antes"]
    assert (antes["abierto"], antes["pausa"]) == (abierto(primera), []) and "deshecho" in antes


def prueba_texto_abierto_por_error_queda_en_pausa() -> None:
    con(Luna(pide(("revisar_texto", {"texto": ORACION, "pide": "corregir", "pregunta": None})), escribe("Mira.")),
        Revisar(hay_errores()))
    primera = turno_de(charla(f"mi profe escribió esto: {ORACION}"))
    assert abierto(primera)["texto"] == ORACION
    con(Luna(pide(DESHACER), escribe("Entendido, no era para corregir.")))
    salida = turno_de(charla(f"mi profe escribió esto: {ORACION}", "Mira.", "no quería que la corrijas"),
                      primera["prueba"])
    tutor = salida["prueba"]["tutor"]
    assert tutor["abierto"] is None, "no queda abierto"
    assert [t["texto"] for t in tutor["pausa"]] == [ORACION], "no se borra: queda en pausa"


def prueba_texto_nuevo_por_error_vuelve_el_anterior() -> None:
    con(Luna(pide(("revisar_texto", {"texto": OTRA, "pide": "corregir", "pregunta": None})), escribe("Mira.")),
        Revisar(hay_errores(PUNTO_OTRA)))
    primera = turno_de(charla(*HABLA, f"mi hermano dice: {OTRA}"), con_trabajo())
    assert abierto(primera)["texto"] == OTRA
    con(Luna(pide(DESHACER), escribe("Ah, sigamos con tu oración.")))
    salida = turno_de(charla(*HABLA, f"mi hermano dice: {OTRA}", "Mira.", "eso no era mío"), primera["prueba"])
    tutor = salida["prueba"]["tutor"]
    assert tutor["abierto"]["id"] == "t1" and _cuentas(salida) == [("pendiente", 1, 0)]
    assert [t["texto"] for t in tutor["pausa"]] == [OTRA]


def prueba_deshacer_en_el_primer_mensaje() -> None:
    luna = con(Luna(pide(DESHACER), escribe("¡Hola! ¿En qué te ayudo?")))
    salida = turno_de(charla("holi"))
    assert salidas(luna.pedidos[1])[0]["hecho"] is True
    assert abierto(salida) is None and salida["prueba"]["tutor"]["pausa"] == []
    assert salida["texto"].startswith("¡Hola!")


def prueba_regenerar_una_ayuda_2_sigue_en_ayuda_2() -> None:
    con(Luna(pide(("siguiente_ayuda", {"motivo": "se_trabo"})), escribe("Te doy otra pista.")))
    original = turno_de(charla(*HABLA, "no sé"), con_trabajo())
    assert _cuentas(original) == [("pendiente", 2, 0)]
    # Lo que manda la página al regenerar: solo el `antes` de la mesa guardada.
    regenerar = {"tutor_antes": original["prueba"]["tutor"]["antes"]}
    luna = con(Luna(pide(("siguiente_ayuda", {"motivo": "se_trabo"})), escribe("Otra pista.")))
    salida = turno_de(charla(*HABLA, "no sé"), regenerar)
    assert salidas(luna.pedidos[1])[0]["nivel"] == 2, "sigue en la ayuda 2, no la 3"
    assert _cuentas(salida) == [("pendiente", 2, 0)]
    assert "tutor_antes" not in salida["prueba"], "no se devuelve aparte"


def prueba_regenerar_el_primer_mensaje_empieza_sin_trabajo() -> None:
    con(Luna(pide(("revisar_texto", {"texto": ORACION, "pide": "corregir", "pregunta": None})), escribe("Mira.")),
        Revisar(hay_errores()))
    original = turno_de(charla(ORACION))
    regenerar = {"tutor_antes": original["prueba"]["tutor"]["antes"]}
    luna = con(Luna(escribe("¡Hola!")))
    salida = turno_de(charla(ORACION), regenerar)
    assert "No hay trabajo abierto." in luna.pedidos[0]["entrada"][-2]["content"], "Luna no ve el trabajo de después"
    assert abierto(salida) is None and salida["prueba"]["tutor"]["pausa"] == []
    assert "tutor_antes" not in salida["prueba"]


# --- Arreglos de la revisión R1 ------------------------------------------------------------------------------

def _regenerar(salida):
    """Lo que manda la página (paraRegenerar) al regenerar el turno de `salida`."""
    antes = salida["prueba"]["tutor"].get("antes")
    return {"tutor_antes": antes} if antes else {}


def prueba_regenerar_un_turno_caido_da_la_ayuda_siguiente() -> None:
    con(Luna(pide(("siguiente_ayuda", {"motivo": "se_trabo"})), escribe("Otra pista.")))
    t1 = turno_de(charla(*HABLA, "no sé"), con_trabajo())
    con(Luna(modelo.Caida("x"), modelo.Caida("x")))   # tarea 21: cae también el segundo intento
    caido = turno_de(charla(*HABLA, "no sé", "Otra pista.", "sigo sin saber"), t1["prueba"])
    assert _cuentas(caido) == [("pendiente", 2, 0)]
    luna = con(Luna(pide(("siguiente_ayuda", {"motivo": "se_trabo"})), escribe("Pista.")))
    turno_de(charla(*HABLA, "no sé", "Otra pista.", "sigo sin saber"), _regenerar(caido))
    assert salidas(luna.pedidos[1])[0]["nivel"] == 3, "parte del inicio del turno caído, no de dos turnos atrás"


def prueba_regenerar_un_turno_con_archivo_parte_de_su_inicio() -> None:
    con(Luna(pide(("siguiente_ayuda", {"motivo": "se_trabo"})), escribe("Otra pista.")))
    t1 = turno_de(charla(*HABLA, "no sé"), con_trabajo())
    con(Luna(escribe("No pude leer el archivo.")))   # tarea 20: con archivo también responde Luna
    eventos = list(turno.fluir({"messages": charla(*HABLA, "no sé", "Otra pista.", "mira"), "prueba": t1["prueba"],
                                "adjunto": {"x": 1}, "fecha_prueba": "2027-02-13"}))
    antes = _regenerar(eventos[-1])["tutor_antes"]
    assert antes["abierto"]["puntos"][0]["ayudas"] == 2


def prueba_turno_sin_trabajo_tambien_guarda_antes() -> None:
    con(Luna(pide(("buscar_manual", {"duda": "¿Qué es un sustantivo?"})), escribe("Un sustantivo es…")))
    salida = turno_de(charla("¿qué es un sustantivo?"))
    assert salida["prueba"]["tutor"]["antes"] == {"abierto": None, "pausa": []}
    assert salida["prueba"]["tutor"]["explicado"], "la duda queda explicada"


def prueba_dos_deshacer_en_turnos_seguidos_no_traen_el_fallo() -> None:
    primera = _un_fallo()
    con(Luna(pide(DESHACER), escribe("Perdona.")))
    t2 = turno_de(charla(*HABLA, "va con mayúscula", "Casi.", "no, era otra cosa"), primera["prueba"])
    con(Luna(pide(DESHACER), escribe("Perdona otra vez.")))
    t3 = turno_de(charla(*HABLA, "va con mayúscula", "Casi.", "no, era otra cosa", "Perdona.", "tampoco"),
                  t2["prueba"])
    assert _cuentas(t2) == _cuentas(t3) == [("pendiente", 1, 0)], "el segundo deshacer seguido no hace nada"


def prueba_deshacer_tras_un_turno_caido_no_borra_lo_de_antes() -> None:
    primera = _un_fallo()
    con(Luna(modelo.Caida("x"), modelo.Caida("x")))   # tarea 21: cae también el segundo intento
    caido = turno_de(charla(*HABLA, "va con mayúscula", "Casi.", "x"), primera["prueba"])
    con(Luna(pide(DESHACER), escribe("Perdona.")))
    salida = turno_de(charla(*HABLA, "va con mayúscula", "Casi.", "x", "falló", "no te pregunté eso"), caido["prueba"])
    assert _cuentas(salida) == [("pendiente", 2, 1)], "el turno caído no contó nada: no hay qué deshacer"


def prueba_regenerar_un_deshacer_tambien_deshace() -> None:
    primera = _un_fallo()
    con(Luna(pide(DESHACER), escribe("Perdona.")))
    t2 = turno_de(charla(*HABLA, "va con mayúscula", "Casi.", "no era eso"), primera["prueba"])
    con(Luna(pide(DESHACER), escribe("Perdona.")))
    otra = turno_de(charla(*HABLA, "va con mayúscula", "Casi.", "no era eso"), _regenerar(t2))
    assert _cuentas(otra) == [("pendiente", 1, 0)]


def prueba_regenerar_conserva_lo_explicado() -> None:
    con(Luna(pide(("buscar_manual", {"duda": "¿Qué es un sustantivo?"})), escribe("Un sustantivo es…")))
    t1 = turno_de(charla("¿qué es un sustantivo?"))
    con(Luna(escribe("Hola de nuevo.")))
    t2 = turno_de(charla("¿qué es un sustantivo?", "Un sustantivo es…", "gracias"), t1["prueba"])
    con(Luna(escribe("De nada.")))
    otra = turno_de(charla("¿qué es un sustantivo?", "Un sustantivo es…", "gracias"), _regenerar(t2))
    assert otra["prueba"]["tutor"]["explicado"] == t1["prueba"]["tutor"]["explicado"] != []


def prueba_antes_guarda_un_solo_nivel() -> None:
    salida = _un_fallo()
    for _ in range(3):
        con(Luna(escribe("Sigamos.")))
        salida = turno_de(charla(*HABLA, "hola"), salida["prueba"])
    antes = salida["prueba"]["tutor"]["antes"]
    assert "antes" in antes and "antes" not in antes["antes"], "sin `antes` anidados más adentro"


# --- Más casos -------------------------------------------------------------------------------------------------

def prueba_deshacer_y_comprobar_en_el_mismo_turno_cuenta_una_vez() -> None:
    primera = _un_fallo()
    con(Luna(pide(DESHACER), pide(("comprobar_respuesta", {"respuesta": "va con mayúscula"})), escribe("Casi.")),
        objeto=Objeto("no"))
    salida = turno_de(charla(*HABLA, "va con mayúscula", "Casi.", "perdón, quise decir: va con mayúscula"),
                      primera["prueba"])
    assert _cuentas(salida) == [("pendiente", 2, 1)], "el fallo deshecho no suma con el nuevo"
    assert salida["politica"] == "pista"


def prueba_dos_deshacer_en_un_turno_es_uno() -> None:
    primera = _un_fallo()
    con(Luna(pide(DESHACER, DESHACER), escribe("Listo.")))
    salida = turno_de(charla(*HABLA, "va con mayúscula", "Casi.", "no era eso"), primera["prueba"])
    assert _cuentas(salida) == [("pendiente", 1, 0)]


def prueba_regenerar_con_tutor_antes_roto_empieza_vacia() -> None:
    for roto in ("x", [], {"abierto": "x"}, {"abierto": None, "pausa": "x"}):
        con(Luna(escribe("Hola.")))
        salida = turno_de(charla("hola"), {"tutor_antes": roto, "otra": 1})
        assert abierto(salida) is None and salida["prueba"]["tutor"]["pausa"] == [], roto
        assert salida["prueba"]["otra"] == 1 and "tutor_antes" not in salida["prueba"]


def prueba_mesa_volver_borra_un_reto_y_guarda_el_texto() -> None:
    reto = {"id": "r1", "clase": "reto", "texto": "Elige la forma correcta.", "puntos": [], "reto_id": "b7"}
    texto = {"id": "x1", "clase": "texto", "texto": OTRA, "puntos": [PUNTO_OTRA]}
    m = mesa.abrir_trabajo(mesa.abrir_trabajo(mesa.vacia(), texto), reto)
    vuelta = mesa.volver(m, {"abierto": None, "pausa": []})
    assert vuelta["abierto"] is None and [t["id"] for t in vuelta["pausa"]] == ["x1"]
    assert mesa.volver(m, None) == mesa.guardar(m), "sin un paso atrás, la mesa queda igual"


def prueba_la_herramienta_se_describe_por_lo_que_hace() -> None:
    definicion = next(d for d in herramientas.ofrecer() if d["name"] == "deshacer")
    assert definicion["parameters"]["properties"] == {} and definicion["strict"] is True
    assert "MESA" in definicion["description"] and "pausa" in definicion["description"]


if __name__ == "__main__":
    pruebas = [v for k, v in sorted(globals().items()) if k.startswith("prueba_")]
    for prueba in pruebas:
        prueba()
        print("ok", prueba.__name__)
    print(f"{len(pruebas)} pruebas de la tarea 15")

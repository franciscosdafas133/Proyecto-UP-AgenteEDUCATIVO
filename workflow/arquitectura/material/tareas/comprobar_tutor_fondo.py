#!/usr/bin/env python3
"""Arreglos de fondo de la versión nueva (tutor), tras el banco de la ronda 4. Sin red; todo con dobles.

1. Memoria: si su mensaje trae la forma corregida EN EL LUGAR de un punto pendiente (alineado con el texto del
   trabajo), el punto queda resuelto, aunque reescriba la oración, pegue el texto otra vez, corrija varios a la vez o
   mezcle palabras del chat. Nunca se resuelve un punto cuyo lugar todavía tiene el error.
2. Luna no juzga de memoria: el prompt lo dice en un solo lugar; puede revisar una palabra u oración con revisar_texto
   sin abrir un trabajo repetido; un acierto le trae la regla del punto, para que el porqué no lo invente.
3. Dos lecturas que marcan un signo en el mismo lugar, con signos distintos, dan un punto seguro: queda la corrección
   con cita válida (o la que nombra su signo en la regla citada; si empatan, la de la primera lectura) y la otra vale
   como corrección alternativa al comprobar.
"""
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("PLUMA_SIN_RED", "1")
TAREAS = Path(__file__).resolve().parent
sys.path.insert(0, str(TAREAS))
sys.path.insert(0, str(TAREAS.parent))

import comprobar_tutor_comprobar as CC  # noqa: E402
import comprobar_tutor_parrafo as P  # noqa: E402
from comprobar_tutor_ensenar import Luna, abierto, charla, con, escribe, pide, salidas, turno_de  # noqa: E402
from tutor import herramientas, mesa  # noqa: E402

PROMPT = TAREAS.parent / "tutor" / "prompts" / "eduka.txt"


# --- 1. Memoria --------------------------------------------------------------------------------------------------

NADA = [("tilde", "acentuacion", r"\b(zzz)\b", "z", 12)]   # lecturas que no ven nada
EXAMEN = "Mañana tengo examenes de lenguaje y de matematica."


def _examen():
    return CC.trabajo([CC.punto(1, EXAMEN, "examenes", "exámenes"), CC.punto(2, EXAMEN, "matematica", "matemática")],
                      EXAMEN)


def prueba_oracion_reescrita_con_charla_resuelve_los_dos() -> None:
    salida = CC.sin_ia("ya lo cambié profe: Mañana tengo exámenes de lenguaje y de matemática, ¿así?",
                       CC.mesa(_examen()))
    CC.es(salida, "corrige", [CC.p(1, "corrige"), CC.p(2, "corrige")])


def prueba_reescrita_con_otro_cambio_resuelve_solo_lo_corregido() -> None:
    salida = CC.sin_ia("Mañana tengo exámenes de Lenguaje y de matematica", CC.mesa(_examen()))
    CC.es(salida, "corrige", [CC.p(1, "corrige")])
    salida = CC.sin_ia("Mañana tengo examenes de lenguaje y de matemática.", CC.mesa(_examen()))
    assert [x["n"] for x in salida["puntos"]] == [2], "el lugar del 1 todavía tiene el error: no se resuelve"


def prueba_signo_pegado_al_lugar_no_lo_tapa() -> None:
    CC.es(CC.sin_ia("Mañana tengo exámenes, de lenguaje y de matemática.", CC.mesa(_examen())), "corrige",
          [CC.p(1, "corrige"), CC.p(2, "corrige")])


def prueba_forma_corregida_fuera_de_su_lugar_va_a_la_ia() -> None:
    CC.a_la_ia("¿exámenes va con tilde?", CC.mesa(_examen()))
    CC.a_la_ia("Mañana tengo examenes de lenguaje y de matematica.", CC.mesa(_examen()), resultado="no")


def prueba_una_oracion_reescrita_del_parrafo_con_revisar_texto() -> None:
    primera, _, _ = P._abierto_el_parrafo()
    salida, luna, lector = P._con(primera["prueba"], P.S3_BIEN, P._revisar(P.S3_BIEN))
    assert lector.pedidos == [P.S3_BIEN], "solo la oración que cambió"
    tutor = salida["prueba"]["tutor"]
    assert tutor["abierto"]["texto"] == f"{P.S1} {P.S2} {P.S3_BIEN}" and tutor["pausa"] == [], tutor
    assert P._cuentas(salida)[2][1] == "resuelto", P._cuentas(salida)
    resultado = salidas(luna.pedidos[1])[0]
    assert [c["tipo"] for c in resultado["corrigio"]] == ["concordancia"], resultado
    P._nada_pendiente(luna, salida)


def prueba_parrafo_pegado_con_charla_como_respuesta() -> None:
    primera, _, _ = P._abierto_el_parrafo()
    mensaje = f"ya está profe: Mi tía vive en el campo. {P.S2} {P.S3_BIEN} gracias"
    salida, luna, lector = P._con(primera["prueba"], mensaje, pide(("comprobar_respuesta", {"respuesta": mensaje})))
    assert [c[1] for c in P._cuentas(salida)] == ["resuelto", "pendiente", "resuelto"], P._cuentas(salida)
    assert salidas(luna.pedidos[1])[0]["resultado"] == "corrige"
    P._nada_pendiente(luna, salida)


def prueba_version_con_duda_y_signo_pegado_resuelve() -> None:
    primera, _, _ = P._abierto_el_parrafo()
    version = f"Mi tía, vive en el campo. {P.S2} {P.S3}"
    salida, luna, _ = P._con(primera["prueba"], version, P._revisar(version), lector=P.Lector(dudosos=1))
    assert P._cuentas(salida)[0][1] == "resuelto", P._cuentas(salida)
    P._nada_pendiente(luna, salida)


def prueba_version_con_el_error_aun_no_lo_resuelve() -> None:
    primera, _, _ = P._abierto_el_parrafo()
    version = f"Mi tia, vive en el campo. {P.S2} {P.S3}"
    salida, luna, _ = P._con(primera["prueba"], version, P._revisar(version), lector=P.Lector(errores=NADA))
    assert P._cuentas(salida)[0][1] == "pendiente", "las lecturas no lo vieron, pero su lugar sigue con el error"
    assert "corrigio" not in salidas(luna.pedidos[1])[0]


# --- 2. Luna no juzga de memoria ---------------------------------------------------------------------------------

def prueba_prompt_dice_que_no_juzga_de_memoria() -> None:
    lineas = [x for x in PROMPT.read_text(encoding="utf-8").splitlines() if "por tu cuenta" in x]
    assert len(lineas) == 1 and "herramienta" in lineas[0] and "regla" in lineas[0], lineas


def prueba_revisar_texto_dice_que_revisa_una_palabra() -> None:
    descripcion = herramientas.REVISAR_TEXTO["description"]
    assert "palabra" in descripcion and "no abre otro" in descripcion, descripcion


def _pregunta(texto, prueba, mensaje):
    return P._con(prueba, mensaje, pide(("revisar_texto", {"texto": texto, "pide": "corregir", "pregunta": None})))


def prueba_palabra_de_un_punto_abierto_no_abre_otro_trabajo() -> None:
    primera, _, _ = P._abierto_el_parrafo()
    salida, luna, lector = _pregunta("tia", primera["prueba"], "¿tia está bien escrito?")
    assert lector.pedidos == [], "ya está revisada en la mesa"
    assert salidas(luna.pedidos[1])[0] == {"hay_que_trabajar": True,
                                           "ayuda": {"nivel": 1, "tipo": "tilde", "oracion": P.S1}}
    assert salida["prueba"]["tutor"]["abierto"]["texto"] == P.TEXTO and salida["prueba"]["tutor"]["pausa"] == []
    P._nada_pendiente(luna, salida)


def prueba_palabra_de_un_trabajo_sin_punto_ahi() -> None:
    primera, _, _ = P._abierto_el_parrafo()
    salida, luna, lector = _pregunta("crece", primera["prueba"], "¿crece lleva tilde?")
    assert lector.pedidos == [] and salidas(luna.pedidos[1])[0]["bien_escrito"] is True
    assert salida["prueba"]["tutor"]["pausa"] == [] and abierto(salida)["texto"] == P.TEXTO
    dudoso, _, _ = P._abierto_el_parrafo(dudosos=1)
    salida, luna, lector = _pregunta("crece", dudoso["prueba"], "¿crece lleva tilde?")
    assert lector.pedidos == [] and salidas(luna.pedidos[1])[0] == {"sin_errores_seguros": True, "motivo": "duda"}


def prueba_acierto_trae_la_regla_del_punto() -> None:
    primera, _, _ = P._abierto_el_parrafo()
    salida, luna, _ = P._con(primera["prueba"], "juegan", pide(("comprobar_respuesta", {"respuesta": "juegan"})))
    resultado = salidas(luna.pedidos[1])[0]
    assert resultado["resultado"] == "corrige" and resultado["regla"] == "Regla de sustantivo.", resultado
    P._nada_pendiente(luna, salida)


def prueba_version_trae_la_regla_de_lo_corregido() -> None:
    primera, _, _ = P._abierto_el_parrafo()
    version = f"{P.S1} {P.S2} {P.S3_BIEN}"
    _, luna, _ = P._con(primera["prueba"], version, P._revisar(version))
    assert salidas(luna.pedidos[1])[0]["corrigio"] == [{"tipo": "concordancia", "antes": "juega", "ahora": "juegan",
                                                        "regla": "Regla de sustantivo."}]


def prueba_la_regla_del_acierto_tapa_lo_pendiente() -> None:
    texto = "Ayer compre un arbol."
    puntos = [CC.punto(1, texto, "compre", "compré", cita="Lleva tilde, como árbol o compré."),
              CC.punto(2, texto, "arbol", "árbol", ayudas=0)]
    tutor = mesa.abrir_trabajo(mesa.vacia(), {"id": "t1", "clase": "texto", "texto": texto, "puntos": puntos})
    luna = con(Luna(pide(("comprobar_respuesta", {"respuesta": "compré"})), escribe("¡Bien!")))
    salida = turno_de(charla(texto, "¿Qué palabra?", "compré"), {"tutor": mesa.guardar(tutor)})
    resultado = salidas(luna.pedidos[1])[0]
    assert resultado["resultado"] == "corrige" and "árbol" not in json.dumps(resultado, ensure_ascii=False), resultado
    assert "compré" in resultado["regla"], "lo ya corregido no se tapa"
    assert abierto(salida)["puntos"][1]["estado"] == "pendiente"


if __name__ == "__main__":
    pruebas = [v for k, v in globals().items() if k.startswith("prueba_")]
    fallas = 0
    for prueba in pruebas:
        try:
            prueba()
            print("ok", prueba.__name__)
        except Exception as exc:   # noqa: BLE001 - se informa cada prueba que falla
            fallas += 1
            print("FALLA", prueba.__name__, type(exc).__name__, str(exc)[:300])
    print(f"{len(pruebas) - fallas}/{len(pruebas)} pruebas de fondo pasan")
    sys.exit(1 if fallas else 0)

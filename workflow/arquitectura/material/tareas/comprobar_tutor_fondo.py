#!/usr/bin/env python3
"""Arreglos de fondo de la versión nueva (tutor), tras el banco de la ronda 4. Sin red; todo con dobles.

1. Memoria: si su mensaje trae la forma corregida EN EL LUGAR de un punto pendiente (alineado con el texto del
   trabajo), el punto queda resuelto, aunque reescriba la oración, pegue el texto otra vez, corrija varios a la vez o
   mezcle palabras del chat. Nunca se resuelve un punto cuyo lugar todavía tiene el error.
2. Luna no juzga de memoria: el prompt lo dice en un solo lugar; puede revisar una palabra u oración con revisar_texto
   sin abrir un trabajo repetido; un acierto le trae la regla del punto, para que el porqué no lo invente.
3. Dos lecturas que marcan un signo o una concordancia en el mismo lugar, con correcciones distintas, dan un punto
   seguro: queda la corrección con cita válida (o la que nombra su signo en la regla citada; si empatan, la de la primera lectura) y la otra vale
   como corrección alternativa al comprobar.
4. Dos oraciones que Luna copia de un mismo mensaje son textos nuevos con solo esas oraciones, aunque en la pausa haya
   un trabajo con esas oraciones y el comentario del alumno pegado; la misma oración reescrita sigue siendo versión.
   Retomar un trabajo dice cuántos errores quedan.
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
import comprobar_tutor_comprobar_errores as CE  # noqa: E402
import comprobar_tutor_parrafo as P  # noqa: E402
from comprobar_tutor_ensenar import Luna, abierto, charla, con, escribe, pide, salidas, turno_de  # noqa: E402
from tutor import herramientas, mesa, metodo, revisar  # noqa: E402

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
    resultado = salidas(luna.pedidos[1])[0]
    assert resultado.pop("errores")["total"] == 3, "retomar también dice cuántos quedan (29/12)"
    assert resultado == {"hay_que_trabajar": True, "ayuda": {"nivel": 1, "tipo": "tilde", "oracion": P.S1}}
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


# --- 3. Dos lecturas coinciden en el lugar del signo -------------------------------------------------------------

CITA_PUNTO = "El punto separa oraciones con sentido completo."
CITA_PYC = "El punto y coma separa oraciones relacionadas."
PEGADAS = "Comí temprano, luego salí al parque."
PAGINAS = {**CE.ENVIADAS, 82: {"tema": "coma", "texto": CITA_PUNTO}, 83: {"tema": "coma", "texto": CITA_PYC}}


def _signo(correccion, cita, pagina, fragmento=", luego"):
    return CE.propuesto(PEGADAS, fragmento, correccion, tipo="signo", tema="coma", pagina=pagina, cita=cita)


def _seguros(*lecturas):
    return revisar.comprobar(PEGADAS, [CE.lectura(x) for x in lecturas], PAGINAS)


def prueba_signos_distintos_en_el_mismo_lugar_es_seguro() -> None:
    CE.preparar()
    salida = _seguros(_signo("; luego", "Una cita que no está en el manual.", 80), _signo(". Luego", CITA_PUNTO, 82))
    [punto] = salida["puntos"]
    assert salida["dudosos"] == 0, salida
    assert (punto["fragmento"], punto["correccion"], punto["pagina"]) == (", luego", ". Luego", 82), punto
    assert punto["alternativas"] == ["; luego"], punto


def prueba_con_las_dos_citas_gana_la_que_nombra_su_signo() -> None:
    CE.preparar()
    salida = _seguros(_signo("; luego", CE.CITA_COMA, 80), _signo(". Luego", CITA_PUNTO, 82))
    [punto] = salida["puntos"]
    assert punto["correccion"] == ". Luego" and punto["alternativas"] == ["; luego"], punto
    salida = _seguros(_signo("; luego", CITA_PYC, 83), _signo(". Luego", CITA_PUNTO, 82))
    [punto] = salida["puntos"]
    assert punto["correccion"] == "; luego" and punto["alternativas"] == [". Luego"], "empate: la primera lectura"


def prueba_signo_con_otra_palabra_sigue_dudoso() -> None:
    CE.preparar()
    salida = _seguros(_signo("; luego", CITA_PYC, 83), _signo(", y luego", CE.CITA_COMA, 80))
    assert salida["puntos"] == [] and salida["dudosos"] == 2, salida


def prueba_la_alternativa_vale_al_comprobar() -> None:
    CE.preparar()
    [punto] = _seguros(_signo("; luego", CE.CITA_COMA, 80), _signo(". Luego", CITA_PUNTO, 82))["puntos"]
    t = CC.trabajo([{**punto, "ayudas": 1}], PEGADAS)
    CC.es(CC.sin_ia("Comí temprano; luego salí al parque.", CC.mesa(t)), "corrige", [CC.p(1, "corrige")])
    CC.es(CC.sin_ia("Comí temprano. Luego salí al parque.", CC.mesa(t)), "corrige", [CC.p(1, "corrige")])
    CC.a_la_ia(PEGADAS, CC.mesa(t), resultado="no")


def prueba_la_alternativa_se_guarda_y_no_llega_a_luna() -> None:
    CE.preparar()
    [punto] = _seguros(_signo("; luego", CE.CITA_COMA, 80), _signo(". Luego", CITA_PUNTO, 82))["puntos"]
    guardada = mesa.guardar(mesa.abrir_trabajo(mesa.vacia(), {"clase": "texto", "texto": PEGADAS, "puntos": [punto]}))
    assert guardada["abierto"]["puntos"][0]["alternativas"] == ["; luego"]
    assert "; luego" not in mesa.vista(guardada)
    for nivel in (1, 2, 3):
        ayuda = metodo.ayuda_para(punto, nivel, PEGADAS)
        assert "alternativas" not in ayuda and "; luego" not in json.dumps(ayuda, ensure_ascii=False), ayuda


NINOS = "Los niños jugo en el parque."


def prueba_concordancias_distintas_en_el_mismo_lugar_es_seguro() -> None:
    CE.preparar()
    salida = CE.comprobar(NINOS, CE.lectura(CE.conc(NINOS, "jugo", "jugaron")),
                          CE.lectura(CE.conc(NINOS, "niños jugo", "niños juegan")))
    [punto] = salida["puntos"]
    assert salida["dudosos"] == 0, salida
    assert (punto["fragmento"], punto["correccion"], punto["tipo"]) == ("jugo", "jugaron", "concordancia"), punto
    assert punto["alternativas"] == ["juegan"], "empate de citas: la primera lectura; la otra es alternativa"
    t = CC.trabajo([{**punto, "ayudas": 1}], NINOS)
    CC.es(CC.sin_ia("Los niños juegan en el parque.", CC.mesa(t)), "corrige", [CC.p(1, "corrige")])
    CC.es(CC.sin_ia("Los niños jugaron en el parque.", CC.mesa(t)), "corrige", [CC.p(1, "corrige")])


def prueba_concordancias_en_otro_lugar_siguen_dudosas() -> None:
    CE.preparar()
    salida = CE.comprobar(NINOS, CE.lectura(CE.conc(NINOS, "jugo", "jugaron")),
                          CE.lectura(CE.conc(NINOS, "Los niños", "El niño")))
    assert salida["puntos"] == [] and salida["dudosos"] == 2, salida


# --- 4. Dos oraciones de un mismo mensaje (prueba de Francisco, 29/12) ------------------------------------------

DOS = "mira estas dos: El examen fue dificil. y bueno la otra creo q tambien: Los niños jugo en el parque"
EX, NI = "El examen fue dificil.", "Los niños jugo en el parque"
ERRORES_DOS = [("tilde", "acentuacion", r"\b(dificil)\b", "difícil", 13),
               ("tilde", "acentuacion", r"\b(tambien)\b", "también", 13),
               ("concordancia", "sustantivo", r"\b(jugo)\b", "jugaron", 20)]


def _con_el_trozo_en_pausa():
    """La mesa de la traza: el turno anterior Luna copió el trozo entero, con el comentario, y lo deshizo; el texto
    del alumno quedó en la pausa (deshacer no lo borra)."""
    trozo = DOS.split(": ", 1)[1]
    puntos = P.Lector(errores=ERRORES_DOS)(trozo, P.FECHA)["puntos"]
    tutor = mesa.abrir_trabajo(mesa.vacia(), {"id": "t8", "clase": "texto", "texto": trozo, "puntos": puntos})
    return {"tutor": mesa.guardar(mesa.pausar(tutor))}


def _dos_llamadas(prueba, segunda=NI, mensaje=DOS):
    lector = P.Lector(errores=ERRORES_DOS)
    luna = con(Luna(pide(("revisar_texto", {"texto": EX, "pide": "corregir", "pregunta": None})),
                    pide(("revisar_texto", {"texto": segunda, "pide": "corregir", "pregunta": None})),
                    escribe("Vamos por partes.")), lector)
    salida = turno_de(charla(mensaje), prueba)
    return salida, [salidas(p)[-1] for p in luna.pedidos[1:3]], lector


def prueba_dos_oraciones_de_un_mensaje_son_textos_nuevos() -> None:
    for prueba in ({}, _con_el_trozo_en_pausa()):
        salida, (uno, dos), lector = _dos_llamadas(prueba)
        assert lector.pedidos == [EX, NI], lector.pedidos
        assert uno.pop("revisado") == EX and dos.pop("revisado") == NI   # 29/12: dice qué texto revisó
        assert uno == {"hay_que_trabajar": True, "errores": {"total": 1, "por_tipo": {"tilde": 1}},
                       "ayuda": {"nivel": 1, "tipo": "tilde", "oracion": EX}}, uno
        assert dos == {"hay_que_trabajar": True, "errores": {"total": 1, "por_tipo": {"concordancia": 1}},
                       "ayuda": {"nivel": 1, "tipo": "concordancia", "oracion": NI}}, dos
        tutor = salida["prueba"]["tutor"]
        assert tutor["abierto"]["texto"] == NI and EX in [t["texto"] for t in tutor["pausa"]]


def prueba_la_misma_oracion_reescrita_sigue_siendo_version() -> None:
    bien = "El examen fue difícil."
    salida, (uno, dos), lector = _dos_llamadas({}, bien, f"mira: {EX} y ya la corregí: {bien}")
    assert lector.pedidos == [EX, bien] and uno["errores"]["total"] == 1
    assert dos["corrigio"][0]["tipo"] == "tilde" and dos["bien_escrito"] is True, dos
    tutor = salida["prueba"]["tutor"]
    assert tutor["abierto"]["texto"] == bien and tutor["pausa"] == [], "la versión nueva reemplaza, sin pausarlo"


def prueba_retomar_dice_cuantos_errores_quedan() -> None:
    salida, luna, _ = _pregunta("tia", P._abierto_el_parrafo()[0]["prueba"], "¿tia está bien escrito?")
    assert salidas(luna.pedidos[1])[0]["errores"] == {"total": 3, "por_tipo": {"tilde": 1, "signo": 1,
                                                                                "concordancia": 1}}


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

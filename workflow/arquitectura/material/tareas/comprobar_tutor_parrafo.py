#!/usr/bin/env python3
"""Tarea 16 de la versión nueva (tutor): un párrafo con varios errores, con el mismo proceso que una oración. Sin red.

Luna, las dos lecturas de revisar y la IA de comprobar son dobles (los de comprobar_tutor_ensenar.py). El doble de
revisar encuentra cada error por su forma en el texto que recibe, así se ve qué oraciones se revisan de nuevo y que sus
lugares vuelven bien al párrafo. Se comprueban los ejemplos de la tarea: tres errores dan la ayuda 1 del primero;
corregir el tercero antes lo resuelve y sigue con el primero; una versión nueva resuelve lo corregido, conserva la cuenta
de lo que sigue igual y agrega lo nuevo, revisando solo las oraciones que cambiaron; otro párrafo deja el anterior en
pausa; un párrafo sin errores no abre trabajo. Luna nunca recibe la corrección de un punto pendiente ni los dudosos.
"""
import json
import os
import re
import sys
from datetime import date
from pathlib import Path

os.environ.setdefault("PLUMA_SIN_RED", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from comprobar_tutor_ensenar import Luna, abierto, charla, con, escribe, pide, salidas, turno_de  # noqa: E402
from tutor import mesa, revisar  # noqa: E402

S1, S2, S3 = "Mi tia vive en el campo.", "Cuando llueve el río crece mucho.", "Los niños del pueblo juega en la plaza."
TEXTO = f"{S1} {S2} {S3}"
S3_BIEN = "Los niños del pueblo juegan en la plaza."
S2_BIEN = "Cuando llueve, el río crece mucho."
OTRO = "Ayer fuimos al cine con mis primos. La pelicula fue muy larga."
FECHA = date(2027, 2, 13)
# (tipo, tema, forma del error con su lugar en el grupo 1, corrección, página)
ERRORES = [("tilde", "acentuacion", r"\b(tia)\b", "tía", 13), ("tilde", "acentuacion", r"\b(tiá)\b", "tía", 13),
           ("tilde", "acentuacion", r"\b(cámpo)\b", "campo", 12), ("tilde", "acentuacion", r"\b(pelicula)\b",
                                                                      "película", 12),
           ("signo", "coma", r"\b(llueve)(?= el)", "llueve,", 30),
           ("concordancia", "sustantivo", r"\b(juega)\b", "juegan", 20)]


class Lector:
    """Doble de revisar.revisar: halla cada error de ERRORES en el texto que recibe, con su lugar en ese texto."""

    def __init__(self, dudosos=0, salida=None, errores=None):
        self.pedidos, self.dudosos, self.salida, self.errores = [], dudosos, salida, errores or ERRORES

    def __call__(self, texto, fecha):
        self.pedidos.append(texto)
        assert fecha == FECHA
        if self.salida is not None:
            return dict(self.salida)
        puntos = []
        for tipo, tema, forma, correccion, pagina in self.errores:
            for m in re.finditer(forma, texto):
                puntos.append({"n": 0, "tipo": tipo, "tema": tema, "inicio": m.start(1), "fin": m.end(1),
                               "fragmento": m.group(1), "correccion": correccion, "cita": f"Regla de {tema}.",
                               "pagina": pagina, "por_que": f"Por {tema}.", "estado": "pendiente", "ayudas": 0,
                               "fallos": 0})
        puntos.sort(key=lambda p: p["inicio"])
        for n, p in enumerate(puntos, 1):
            p["n"] = n
        if puntos:
            return {"hay_que_trabajar": True, "puntos": puntos, "dudosos": self.dudosos}
        if self.dudosos:
            return {"sin_errores_seguros": True, "motivo": "duda", "dudosos": self.dudosos}
        return {"bien_escrito": True, "temas": ["acentuacion"]}


def _revisar(texto):
    return pide(("revisar_texto", {"texto": texto, "pide": "corregir", "pregunta": None}))


def _cuentas(salida):
    return [(p["tipo"], p["estado"], p["ayudas"], p["fallos"]) for p in abierto(salida)["puntos"]]


def _abierto_el_parrafo(dudosos=0):
    """El primer turno: el alumno manda el párrafo y Luna lo revisa. Devuelve (salida, luna, lector)."""
    lector = Lector(dudosos)
    luna = con(Luna(_revisar(TEXTO), escribe("Vamos por partes. Mira la primera oración.")), lector)
    return turno_de(charla(f"holi profe me revisas mi parrafo? {TEXTO}")), luna, lector


def _con(prueba, mensaje, *vueltas, lector=None):
    """Otro turno sobre la mesa de `prueba`."""
    lector = lector or Lector()
    luna = con(Luna(*vueltas, escribe("Sigamos.")), lector)
    salida = turno_de(charla(TEXTO, "Mira la primera oración.", mensaje), prueba)
    return salida, luna, lector


def _nada_pendiente(luna, salida):
    """Ningún resultado para Luna trae la corrección de un punto que sigue pendiente, ni cuántos dudosos hubo."""
    dicho = json.dumps([s for pedido in luna.pedidos for s in salidas(pedido)], ensure_ascii=False)
    for p in abierto(salida)["puntos"]:
        if p["estado"] in mesa.ABIERTOS:
            assert p["correccion"] not in dicho, (p["correccion"], dicho)
    assert "dudosos" not in dicho


# --- Ejemplos de la tarea --------------------------------------------------------------------------------------

def prueba_tres_errores_ayuda_1_del_primero() -> None:
    salida, luna, lector = _abierto_el_parrafo(dudosos=2)
    assert lector.pedidos == [TEXTO], "una sola revisión del párrafo entero"
    res_abre = salidas(luna.pedidos[1])
    res_abre[0].pop("revisado", None)
    assert res_abre[0].pop("errores")["total"] == 3, "dice cuántos errores, no cuáles (29/12)"
    assert res_abre == [{"hay_que_trabajar": True, "ayuda": {"nivel": 1, "tipo": "tilde", "oracion": S1}}]
    assert _cuentas(salida) == [("tilde", "pendiente", 1, 0), ("signo", "pendiente", 0, 0),
                                ("concordancia", "pendiente", 0, 0)], "un punto a la vez, cada uno con su cuenta"
    assert abierto(salida)["clase"] == "texto" and salida["politica"] == "pista"
    _nada_pendiente(luna, salida)


def prueba_corrige_el_tercero_con_la_palabra() -> None:
    primera, _, _ = _abierto_el_parrafo()
    salida, luna, lector = _con(primera["prueba"], "juegan", pide(("comprobar_respuesta", {"respuesta": "juegan"})))
    resultado = salidas(luna.pedidos[1])[0]
    assert resultado["resultado"] == "corrige" and resultado["siguiente"] == {"nivel": 1, "tipo": "tilde",
                                                                               "oracion": S1}, resultado
    assert _cuentas(salida) == [("tilde", "pendiente", 1, 0), ("signo", "pendiente", 0, 0),
                                ("concordancia", "resuelto", 0, 0)]
    assert lector.pedidos == [] and salida["politica"] == "felicitar"
    _nada_pendiente(luna, salida)


def prueba_corrige_el_tercero_en_una_version_nueva() -> None:
    primera, _, _ = _abierto_el_parrafo()
    version = f"{S1} {S2} {S3_BIEN}"
    salida, luna, lector = _con(primera["prueba"], f"ya corregí una: {version}", _revisar(version))
    assert lector.pedidos == [S3_BIEN], "solo se revisa la oración que cambió"
    resultado = salidas(luna.pedidos[1])[0]
    assert resultado == {"hay_que_trabajar": True, "ayuda": {"nivel": 1, "tipo": "tilde", "oracion": S1},
                         "corrigio": [{"tipo": "concordancia", "antes": "juega", "ahora": "juegan",
                                       "regla": "Regla de sustantivo."}]}, resultado   # fondo: con su regla
    assert _cuentas(salida) == [("tilde", "pendiente", 1, 0), ("signo", "pendiente", 0, 0),
                                ("concordancia", "resuelto", 0, 0)]
    tutor = salida["prueba"]["tutor"]
    assert tutor["abierto"]["texto"] == version and tutor["abierto"]["id"] == primera["prueba"]["tutor"]["abierto"]["id"]
    assert tutor["pausa"] == [], "la versión nueva reemplaza a la anterior, sin pausarla"
    assert salida["politica"] == "felicitar"
    _nada_pendiente(luna, salida)


def _con_cuenta(prueba):
    """La mesa con la ayuda 2 y un fallo en el primer punto."""
    tutor = mesa.guardar(prueba["tutor"])
    tutor["abierto"]["puntos"][0].update({"ayudas": 2, "fallos": 1})
    return {"tutor": tutor}


def prueba_version_con_dos_corregidos_uno_conserva_su_cuenta() -> None:
    primera, _, _ = _abierto_el_parrafo()
    version = f"{S1} {S2_BIEN} {S3_BIEN}"
    salida, luna, lector = _con(_con_cuenta(primera["prueba"]), version, _revisar(version))
    assert lector.pedidos == [f"{S2_BIEN}\n\n{S3_BIEN}"], "una sola revisión, con las dos oraciones que cambiaron"
    resultado = salidas(luna.pedidos[1])[0]
    assert resultado["ayuda"]["nivel"] == 2 and resultado["ayuda"]["oracion"] == S1, "sigue en su ayuda"
    assert resultado["corrigio"] == [{"tipo": "signo", "antes": "llueve", "ahora": "llueve,", "regla": "Regla de coma."},
                                     {"tipo": "concordancia", "antes": "juega", "ahora": "juegan",
                                      "regla": "Regla de sustantivo."}]   # fondo: con su regla
    assert _cuentas(salida) == [("tilde", "pendiente", 2, 1), ("signo", "resuelto", 0, 0),
                                ("concordancia", "resuelto", 0, 0)]
    _nada_pendiente(luna, salida)


def prueba_version_con_un_error_que_no_estaba() -> None:
    primera, _, _ = _abierto_el_parrafo()
    version = f"Mi tía vive en el cámpo. {S2_BIEN} {S3}"
    salida, luna, lector = _con(primera["prueba"], version, _revisar(version))
    assert lector.pedidos == [f"Mi tía vive en el cámpo.\n\n{S2_BIEN}"]
    assert _cuentas(salida) == [("tilde", "resuelto", 1, 0), ("tilde", "pendiente", 1, 0),
                                ("signo", "resuelto", 0, 0), ("concordancia", "pendiente", 0, 0)], _cuentas(salida)
    nuevo = abierto(salida)["puntos"][1]
    assert abierto(salida)["texto"][nuevo["inicio"]:nuevo["fin"]] == "cámpo", "su lugar, en el párrafo nuevo"
    assert len({p["n"] for p in abierto(salida)["puntos"]}) == 4
    resultado = salidas(luna.pedidos[1])[0]
    assert resultado["ayuda"] == {"nivel": 1, "tipo": "tilde", "oracion": "Mi tía vive en el cámpo."}, "orden del texto"
    assert [c["tipo"] for c in resultado["corrigio"]] == ["tilde", "signo"]
    _nada_pendiente(luna, salida)


def prueba_otro_parrafo_deja_el_anterior_en_pausa() -> None:
    primera, _, _ = _abierto_el_parrafo()
    salida, luna, lector = _con(primera["prueba"], f"y este otro? {OTRO}", _revisar(OTRO))
    assert lector.pedidos == [OTRO], "otro texto se revisa entero"
    tutor = salida["prueba"]["tutor"]
    assert tutor["abierto"]["texto"] == OTRO and [t["texto"] for t in tutor["pausa"]] == [TEXTO]
    assert "corrigio" not in salidas(luna.pedidos[1])[0]
    _nada_pendiente(luna, salida)


def prueba_parrafo_sin_errores() -> None:
    bien = f"Mi tía vive en el campo. {S2_BIEN}"
    lector = Lector()
    luna = con(Luna(_revisar(bien), escribe("¡Está bien escrito!")), lector)
    salida = turno_de(charla(f"revisa porfa: {bien}"))
    resultado = salidas(luna.pedidos[1])[0]
    assert set(resultado) == {"bien_escrito", "revisado", "regla"} and abierto(salida) is None, resultado
    assert salida["prueba"]["tutor"]["pausa"] == [] and salida["politica"] == "felicitar"


# --- Lo demás del paso 2 a 4 -----------------------------------------------------------------------------------

def prueba_todo_corregido_lo_dice() -> None:
    primera, _, _ = _abierto_el_parrafo()
    version = f"Mi tía vive en el campo. {S2_BIEN} {S3_BIEN}"
    salida, luna, lector = _con(primera["prueba"], version, _revisar(version))
    resultado = salidas(luna.pedidos[1])[0]
    assert resultado["bien_escrito"] is True and len(resultado["corrigio"]) == 3, resultado
    assert all(p["estado"] == "resuelto" for p in abierto(salida)["puntos"]) and salida["politica"] == "felicitar"


def prueba_cambio_mal_en_el_mismo_lugar_es_un_fallo() -> None:
    primera, _, _ = _abierto_el_parrafo()
    version = f"Mi tiá vive en el campo. {S2} {S3}"
    salida, luna, lector = _con(primera["prueba"], version, _revisar(version))
    assert lector.pedidos == ["Mi tiá vive en el campo."]
    resultado = salidas(luna.pedidos[1])[0]
    assert resultado["ayuda"]["nivel"] == 2 and "corrigio" not in resultado, resultado
    assert _cuentas(salida)[0] == ("tilde", "pendiente", 2, 1) and abierto(salida)["puntos"][0]["fragmento"] == "tiá"
    _nada_pendiente(luna, salida)


def prueba_un_punto_cerrado_escrito_mal_otra_vez_se_agrega() -> None:
    primera, _, _ = _abierto_el_parrafo()
    tutor = mesa.guardar(primera["prueba"]["tutor"])
    tutor["abierto"]["puntos"][0].update({"estado": "explicado", "ayudas": 3})
    version = f"Mi tiá vive en el campo. {S2} {S3}"
    salida, luna, lector = _con({"tutor": tutor}, version, _revisar(version))
    assert _cuentas(salida) == [("tilde", "explicado", 3, 0), ("tilde", "pendiente", 1, 0),
                                ("signo", "pendiente", 0, 0), ("concordancia", "pendiente", 0, 0)], _cuentas(salida)
    assert salidas(luna.pedidos[1])[0]["ayuda"]["nivel"] == 1 and "corrigio" not in salidas(luna.pedidos[1])[0]
    _nada_pendiente(luna, salida)


def prueba_version_entera_como_respuesta() -> None:
    primera, _, _ = _abierto_el_parrafo()
    version = f"Mi tía vive en el campo. {S2_BIEN} {S3}"
    salida, luna, lector = _con(primera["prueba"], version, pide(("comprobar_respuesta", {"respuesta": version})))
    assert lector.pedidos == [f"Mi tía vive en el campo.\n\n{S2_BIEN}"], "solo lo que cambió"
    resultado = salidas(luna.pedidos[1])[0]
    assert resultado["resultado"] == "corrige" and resultado["siguiente"]["tipo"] == "concordancia", resultado
    assert [c["tipo"] for c in resultado["corrigio"]] == ["tilde", "signo"]
    assert abierto(salida)["texto"] == version and salida["politica"] == "felicitar"
    _nada_pendiente(luna, salida)


def prueba_una_parte_como_respuesta_se_comprueba() -> None:
    primera, _, _ = _abierto_el_parrafo()
    salida, luna, lector = _con(primera["prueba"], S3_BIEN, pide(("comprobar_respuesta", {"respuesta": S3_BIEN})))
    assert lector.pedidos == [] and salidas(luna.pedidos[1])[0]["resultado"] == "corrige"
    assert abierto(salida)["texto"] == TEXTO and _cuentas(salida)[2][1] == "resuelto"


def prueba_version_de_un_trabajo_en_pausa() -> None:
    primera, _, _ = _abierto_el_parrafo()
    otro, _, _ = _con(primera["prueba"], OTRO, _revisar(OTRO))
    version = f"{S1} {S2} {S3_BIEN}"
    salida, luna, lector = _con(otro["prueba"], version, _revisar(version))
    tutor = salida["prueba"]["tutor"]
    assert tutor["abierto"]["texto"] == version and [t["texto"] for t in tutor["pausa"]] == [OTRO]
    assert lector.pedidos == [S3_BIEN]


def prueba_una_oracion_del_parrafo_corregida_es_una_version() -> None:
    # Arreglo de fondo (memoria): antes una oración suelta era otro texto y su punto quedaba pendiente. Ahora es una
    # versión del párrafo con esa oración escrita de nuevo (versiones.reescrita); comparar_versiones no cambia.
    primera, _, _ = _abierto_el_parrafo()
    salida, luna, lector = _con(primera["prueba"], S3_BIEN, _revisar(S3_BIEN))
    assert lector.pedidos == [S3_BIEN]
    tutor = salida["prueba"]["tutor"]
    assert tutor["abierto"]["texto"] == f"{S1} {S2} {S3_BIEN}" and _cuentas(salida)[2][1] == "resuelto"


def prueba_la_misma_version_no_se_revisa() -> None:
    primera, _, _ = _abierto_el_parrafo()
    salida, luna, lector = _con(_con_cuenta(primera["prueba"]), f"otra vez {TEXTO}", _revisar(TEXTO))
    assert lector.pedidos == [] and _cuentas(salida)[0] == ("tilde", "pendiente", 2, 1)


def prueba_no_se_pudo_deja_la_mesa() -> None:
    primera, _, _ = _abierto_el_parrafo()
    version = f"{S1} {S2} {S3_BIEN}"
    salida, luna, _ = _con(primera["prueba"], version, _revisar(version),
                           lector=Lector(salida={"no_se_pudo": True, "motivo": "Caida"}))
    assert salidas(luna.pedidos[1]) == [{"no_se_pudo": True}]
    assert abierto(salida) == primera["prueba"]["tutor"]["abierto"]


def prueba_comparar_versiones() -> None:
    misma = revisar.comparar_versiones(TEXTO, f"{S1} {S2} {S3_BIEN}")
    assert misma["texto"] == f"{S1} {S2} {S3_BIEN}"
    assert [o["texto"] for o in misma["oraciones"] if o["cambio"]] == [S3_BIEN]
    assert revisar.comparar_versiones(TEXTO, OTRO) is None, "otro párrafo"
    assert revisar.comparar_versiones("Ayer compre pan.", "Mañana iré al cine.") is None
    assert revisar.comparar_versiones("Ayer compre pan.", "Ayer compré pan.")["texto"] == "Ayer compré pan."
    assert revisar.comparar_versiones(TEXTO, S3_BIEN) is None, "una oración suelta no es el párrafo"
    junta = "Mi tia vive en el campo, cuando llueve el río crece mucho. " + S3
    assert revisar.comparar_versiones(TEXTO, junta)["texto"] == junta, "unir dos oraciones sigue siendo el mismo texto"
    otra_mitad = f"{S1} Hoy hace frío en la ciudad. Mañana vamos a la playa con mi abuela."
    assert revisar.comparar_versiones(TEXTO, otra_mitad) is None, "menos de 2/3 de sus oraciones"
    dos = "Mi tia vive en el campo. Los niños del pueblo juega en la plaza."
    assert revisar.comparar_versiones(dos, "Mi tia vive en el campo. Ayer la pelicula fue muy larga.") is None, \
        "con dos oraciones, compartir una es otro texto (R1, E2)"
    agrega = revisar.comparar_versiones(TEXTO, f"{TEXTO} Al final volvimos a casa.", con_bordes=True)
    assert [o["cambio"] for o in agrega["oraciones"]] == [False, False, False, True], "agregar oraciones vale"


# --- Arreglos de la prueba real ---------------------------------------------------------------------------------

REAL = ("El sabado fuimos al parque con mis primos. Llevamos pan queso y jugo para compartir. Las hojas de los árboles "
        "se cayó con el viento.")
REAL_V2 = ("El sábado fuímos al parque con mis primos. Llevamos pan, queso y jugo para compartir. Las hojas de los "
           "árboles se cayeron con el viento.")
PEDIDO = "listo profe aca va de nuevo: "
ERRORES_REAL = [("tilde", "acentuacion", r"\b(sabado)\b", "sábado", 12), ("tilde", "acentuacion", r"\b(fuímos)\b",
                                                                       "fuimos", 12),
                ("signo", "coma", r"\b(pan)(?= queso)", "pan,", 30), ("signo", "coma", r"\b(profe)(?= aca)", "profe,", 30),
                ("concordancia", "verbo", r"\b(se cayó)", "se cayeron", 40)]


def _real_abierto():
    lector = Lector(errores=ERRORES_REAL)
    con(Luna(_revisar(REAL), escribe("Vamos por partes.")), lector)
    return turno_de(charla(f"hola profe me revisas este parrafo porfa: {REAL}"))


def prueba_lo_que_sobra_en_los_bordes_se_pregunta() -> None:
    primera = _real_abierto()
    lector = Lector(errores=ERRORES_REAL)
    copia = {"texto": PEDIDO + REAL_V2, "pide": "corregir", "pregunta": None}
    luna = con(Luna(pide(("revisar_texto", copia)), pide(("revisar_texto", {**copia, "texto": REAL_V2})),
                    escribe("Sigamos.")), lector)
    salida = turno_de(charla(REAL, "Mira.", PEDIDO + REAL_V2), primera["prueba"])
    aviso = salidas(luna.pedidos[1])[0]
    assert "aviso" in aviso and "listo profe aca va de nuevo" in aviso["aviso"], aviso
    assert lector.pedidos == ["El sábado fuímos al parque con mis primos.\n\nLlevamos pan, queso y jugo para compartir."
                              "\n\nLas hojas de los árboles se cayeron con el viento."], "solo después de copiarlo bien"
    assert abierto(salida)["texto"] == REAL_V2
    tipos = [(p["tipo"], p["estado"], REAL_V2[p["inicio"]:p["fin"]]) for p in abierto(salida)["puntos"]]
    assert ("tilde", "pendiente", "fuímos") in tipos and ("signo", "resuelto", "pan,") in tipos, tipos


def prueba_si_luna_lo_manda_igual_es_del_texto() -> None:
    # Revisión R1 (E4): una oración nueva al inicio es del alumno: Luna la confirma mandándola igual.
    primera, _, _ = _abierto_el_parrafo()
    nuevo = "Mi pelicula favorita. " + TEXTO
    salida, luna, lector = _con(primera["prueba"], nuevo, _revisar(nuevo), _revisar(nuevo))
    assert "aviso" in salidas(luna.pedidos[1])[0]
    assert lector.pedidos == ["Mi pelicula favorita."], lector.pedidos
    assert abierto(salida)["texto"] == nuevo and _cuentas(salida)[0] == ("tilde", "pendiente", 1, 0)
    assert abierto(salida)["texto"][abierto(salida)["puntos"][0]["inicio"]:].startswith("pelicula")


def prueba_bordes_un_signo_no_sobra() -> None:
    assert revisar.comparar_versiones(REAL[:-1], REAL)["sobra"] == [], "un punto final agregado es del texto"
    assert revisar.comparar_versiones(REAL, PEDIDO + REAL_V2)["sobra"] == [PEDIDO.strip()]
    assert revisar.comparar_versiones(REAL, REAL_V2 + " gracias profe")["sobra"] == ["gracias profe"]
    assert revisar.comparar_versiones(REAL, "Ese" + REAL_V2[2:])["sobra"] == [], "un borde cambiado no sobra"


def prueba_oracion_que_desaparece_se_resuelve_en_silencio() -> None:
    # Revisión R1 (E5): su error no se corrigió en su lugar: no va en corrigio ni felicita.
    primera, _, _ = _abierto_el_parrafo()
    version = f"{S1} {S2} En la plaza hay muchos árboles."
    salida, luna, lector = _con(primera["prueba"], version, _revisar(version))
    resultado = salidas(luna.pedidos[1])[0]
    assert "corrigio" not in resultado and resultado["ayuda"]["nivel"] == 1, resultado
    assert ("concordancia", "resuelto", 0, 0) in _cuentas(salida) and salida["politica"] == "pista"


def prueba_reescrita_con_dudas_sigue_abierta() -> None:
    # Revisión R1: el error ya no se ve, pero la revisión de esa oración dudó: no cuenta como corregido.
    primera, _, _ = _abierto_el_parrafo()
    version = f"{S1} {S2} Los niños del pueblo corren en la plaza."
    salida, luna, lector = _con(primera["prueba"], version, _revisar(version), lector=Lector(dudosos=1))
    assert ("concordancia", "pendiente", 0, 0) in _cuentas(salida), _cuentas(salida)
    assert "corrigio" not in salidas(luna.pedidos[1])[0]
    salida, luna, lector = _con(primera["prueba"], version, _revisar(version))
    assert ("concordancia", "resuelto", 0, 0) in _cuentas(salida), "sin dudas, sí"


def prueba_corregir_la_oracion_de_un_analisis_la_revisa() -> None:
    # Revisión R1 (A1): un análisis abierto sobre la misma oración no es un trabajo de texto: corregirla la revisa.
    import comprobar_tutor_analisis as A
    abierta, _, _ = A.abrir(A.LEIDA, A.LEIDA)
    lector = Lector()
    luna = A.con(A.Luna(_revisar(A.ORACION), A.escribe("ok")), A.Objeto())
    revisar.revisar = lector
    salida = A.turno_de(A.charla(A.PIDE, "Veamos.", f"¿y está bien escrita? {A.ORACION}"), abierta["prueba"])
    assert lector.pedidos == [A.ORACION] and salidas(luna.pedidos[1])[0]["bien_escrito"] is True
    assert salida["politica"] == "felicitar"


if __name__ == "__main__":
    pruebas = [v for k, v in sorted(globals().items()) if k.startswith("prueba_")]
    for prueba in pruebas:
        prueba()
        print("ok", prueba.__name__)
    print(f"{len(pruebas)} pruebas de la tarea 16")

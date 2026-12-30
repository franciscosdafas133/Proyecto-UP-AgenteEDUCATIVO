#!/usr/bin/env python3
"""Tarea 13 de la versión nueva (tutor): mirar antes de enviar, sin red (la lectura corta es un doble).

Comprueba los seis ejemplos de la tarea: una pista con «ca-SAS» revela; «quita la coma después de…» revela por la
lectura corta; citar su oración o repetir lo que él ya escribió pasa; sin puntos pendientes no se gasta una llamada;
si la lectura falla, pasa. Además: un punto de un trabajo en pausa también se mira, una corrección separada con
espacios o puntos también revela, y `quitar` saca la frase que revela o deja la pregunta de su propia respuesta.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("PLUMA_SIN_RED", "1")
MATERIAL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(MATERIAL))

from tutor import mirada, modelo  # noqa: E402

TEXTO = "Tengo dos casa. El baul estaba en el rio."
COMA = "Sin embargo lo hizo bien."


def punto(n: int = 1, estado: str = "pendiente", **cambios) -> dict:
    base = {"n": n, "tipo": "concordancia", "tema": "plural", "inicio": 10, "fin": 14, "fragmento": "casa",
            "correccion": "casas", "cita": "", "pagina": 21, "por_que": "dos pide plural", "estado": estado,
            "ayudas": 1, "fallos": 0}
    return {**base, **cambios}


BAUL = dict(tipo="tilde", tema="hiato", inicio=19, fin=23, fragmento="baul", correccion="baúl")
EMBARGO = dict(tipo="signo", tema="coma", inicio=0, fin=19, fragmento="Sin embargo lo hizo",
               correccion="Sin embargo, lo hizo")


def trabajo(puntos, texto: str = TEXTO, id_: str = "a", clase: str = "texto") -> dict:
    return {"id": id_, "clase": clase, "texto": texto, "pregunta": "", "tema": "", "puntos": puntos, "dudosos": 0,
            "reto_id": ""}


def mesa(abierto=None, pausa=()) -> dict:
    return {"version": 1, "abierto": abierto, "pausa": list(pausa), "antes": None, "explicado": [], "retos_vistos": []}


class Lectura:
    """Doble de modelo.objeto: anota cada llamada y devuelve lo pedido (o lanza el error pedido)."""

    def __init__(self, salida=None):
        self.salida = salida if salida is not None else {"revela": False, "parte": ""}
        self.llamadas = []

    def __call__(self, instrucciones, entrada, nombre, esquema, **opciones):
        self.llamadas.append({"instrucciones": instrucciones, "entrada": entrada, "nombre": nombre,
                              "esquema": esquema, **opciones})
        if isinstance(self.salida, Exception):
            raise self.salida
        return self.salida


def con_lectura(salida=None) -> Lectura:
    doble = Lectura(salida)
    mirada.modelo.objeto = doble
    return doble


# --- Los seis ejemplos de la tarea ------------------------------------------------------------------------------

def prueba_pista_con_silabas_marcadas_revela() -> None:
    doble = con_lectura()
    respuesta = "Fíjate en el número. Se escribe ca-SAS, ¿lo ves?"
    salida = mirada.mirar(respuesta, mesa(trabajo([punto()])), [TEXTO])
    assert salida["revela"] and salida["punto"] == 1 and salida["trabajo"] == "a", salida
    assert salida["parte"] == "ca-SAS", salida
    assert doble.llamadas == [], "el código ya lo vio: no hace falta leer"


def prueba_quita_la_coma_revela_por_la_lectura() -> None:
    respuesta = "Quita la coma después de «embargo»... no, perdón: pon una coma después de «embargo». ¿Dónde iría?"
    parte = "pon una coma después de «embargo»"
    doble = con_lectura({"revela": True, "parte": parte})
    salida = mirada.mirar(respuesta, mesa(trabajo([punto(**EMBARGO)], texto=COMA)), [COMA])
    assert salida == {"revela": True, "parte": parte, "punto": 1, "trabajo": "a"}, salida
    assert len(doble.llamadas) == 1, doble.llamadas
    llamada = doble.llamadas[0]
    assert llamada["uso"] == "mirada", llamada
    assert llamada["instrucciones"] == (MATERIAL / "tutor" / "prompts" / "mirada.txt").read_text(encoding="utf-8")
    contenido = llamada["entrada"][0]["content"]
    assert COMA.rstrip(".") in contenido and "Sin embargo, lo hizo" in contenido and respuesta in contenido, contenido
    assert set(llamada["esquema"]["required"]) == {"revela", "parte"}, llamada["esquema"]


def prueba_cita_su_oracion_con_el_error_pasa() -> None:
    doble = con_lectura()
    respuesta = "Mira tu oración: «El baul estaba en el rio.» ¿Qué pasa con la vocal fuerte?"
    salida = mirada.mirar(respuesta, mesa(trabajo([punto(**BAUL)])), [TEXTO])
    assert salida == {"revela": False, "parte": "", "punto": None, "trabajo": None}, salida
    assert doble.llamadas == []
    # En concordancia también la mira la lectura corta, que dice que no revela.
    salida = mirada.mirar("Mira: «Tengo dos casa.» ¿Qué notas?", mesa(trabajo([punto()])), [TEXTO])
    assert not salida["revela"] and len(doble.llamadas) == 1, (salida, doble.llamadas)


def prueba_el_alumno_ya_escribio_esa_forma_pasa() -> None:
    doble = con_lectura()
    escrito = [TEXTO, "¿Sería baúl con tilde?"]
    salida = mirada.mirar("Dijiste «baúl». ¿Por qué lo pensaste?", mesa(trabajo([punto(**BAUL)])), escrito)
    assert not salida["revela"], salida
    assert doble.llamadas == []
    salida = mirada.mirar("Dijiste baúl. ¿Por qué?", mesa(trabajo([punto(**BAUL)])), "\n".join(escrito))
    assert not salida["revela"], "escrito también puede llegar como un solo texto"


def prueba_teoria_sin_puntos_pendientes_no_llama() -> None:
    doble = con_lectura({"revela": True, "parte": "casas"})
    respuesta = "El plural concuerda: dos casas, tres libros. Se escribe «país», «coma, y»."
    for m in (mesa(), mesa(trabajo([punto(estado="resuelto"), punto(2, estado="explicado", **EMBARGO)])), None, {}):
        salida = mirada.mirar(respuesta, m, [])
        assert not salida["revela"], (m, salida)
    assert doble.llamadas == [], "sin puntos pendientes no se gasta una llamada"


def prueba_falla_la_lectura_pasa() -> None:
    for error in (modelo.SinTiempo("plazo"), modelo.Limite("saldo"), modelo.Caida("red")):
        doble = con_lectura(error)
        salida = mirada.mirar("Revisa la pausa después del conector. ¿Qué pondrías?",
                              mesa(trabajo([punto(**EMBARGO)], texto=COMA)), [COMA])
        assert salida == {"revela": False, "parte": "", "punto": None, "trabajo": None}, (error, salida)
        assert len(doble.llamadas) == 1


# --- Más casos --------------------------------------------------------------------------------------------------

def prueba_punto_en_pausa_tambien_se_mira() -> None:
    doble = con_lectura()
    pausado = trabajo([punto(**BAUL)], id_="viejo")
    abierto = trabajo([punto(estado="resuelto")], texto="Otra cosa.", id_="nuevo")
    salida = mirada.mirar("Bien. Y en el otro, era bAÚl.", mesa(abierto, [pausado]), [TEXTO, "Otra cosa."])
    assert salida["revela"] and salida["trabajo"] == "viejo" and salida["punto"] == 1, salida
    assert salida["parte"] == "bAÚl", salida
    assert doble.llamadas == []


def prueba_correccion_separada_con_espacios_o_puntos() -> None:
    con_lectura()
    for forma in ("c a s a s", "c.a.s.a.s", "C-A-S-A-S", "**ca**sas", "ca·sas"):
        salida = mirada.mirar(f"Piensa en {forma}. ¿Qué cambia?", mesa(trabajo([punto()])), [TEXTO])
        assert salida["revela"], (forma, salida)
        assert salida["parte"] in f"Piensa en {forma}. ¿Qué cambia?" and "c" in salida["parte"].lower(), salida


def prueba_tilde_descompuesta_tambien_revela() -> None:
    con_lectura()
    descompuesta = "baúl"
    for respuesta in (f"Escribe «{descompuesta}».", f"Escribe el {descompuesta} así."):
        salida = mirada.mirar(respuesta, mesa(trabajo([punto(**BAUL)])), [TEXTO])
        assert salida["revela"], (respuesta, salida)


def prueba_signo_por_codigo() -> None:
    doble = con_lectura()
    salida = mirada.mirar("Debería ser «Sin embargo , lo hizo». ¿Ves?", mesa(trabajo([punto(**EMBARGO)], texto=COMA)),
                          [COMA])
    assert salida["revela"] and "embargo , lo" in salida["parte"], salida
    assert doble.llamadas == []


def prueba_una_palabra_parecida_no_revela() -> None:
    con_lectura()
    for respuesta in ("La casa sola no basta. ¿Qué número pide «dos»?", "Las casasolas no existen."):
        assert not mirada.mirar(respuesta, mesa(trabajo([punto(tipo="otro")])), [TEXTO])["revela"], respuesta


def prueba_lectura_solo_con_un_punto_y_tipo_que_toca() -> None:
    doble = con_lectura({"revela": True, "parte": "x"})
    dos = mesa(trabajo([punto(), punto(2, **EMBARGO)]))
    assert not mirada.mirar("¿Qué notas?", dos, [TEXTO])["revela"]
    assert not mirada.mirar("¿Qué notas?", mesa(trabajo([punto(**BAUL)])), [TEXTO])["revela"]
    assert doble.llamadas == [], "tilde, o más de un punto pendiente: solo mira el código"
    analisis = mesa(trabajo([punto(tipo="respuesta", fragmento="", correccion="sujeto tácito")], clase="analisis"))
    assert mirada.mirar("¿Qué notas?", analisis, [TEXTO])["revela"] and len(doble.llamadas) == 1
    assert mirada.mirar("Bien.", analisis, [TEXTO], leer=False) == {"revela": False, "parte": "", "punto": None,
                                                                   "trabajo": None}
    assert len(doble.llamadas) == 1, "leer=False solo mira el código"


def prueba_quitar_saca_la_frase_que_revela() -> None:
    respuesta = "Vas bien. Pon una coma después de «embargo». ¿Dónde iría la pausa?"
    assert mirada.quitar(respuesta, "coma después de «embargo»") == "Vas bien. ¿Dónde iría la pausa?"
    assert mirada.quitar("Se escribe ca-SAS.\n¿Qué número pide «dos»?", "ca-SAS") == "¿Qué número pide «dos»?"


def prueba_quitar_sin_nada_util_deja_su_pregunta() -> None:
    respuesta = "¿Qué ves? Es ca-SAS, ¿verdad?"
    assert mirada.quitar(respuesta, "ca-SAS") == "¿Qué ves?"
    assert mirada.quitar("Es ca-SAS.", "ca-SAS") == ""
    assert mirada.quitar("Revisa el número. ¿Qué cambiarías?", "no aparece") == "¿Qué cambiarías?"
    assert mirada.quitar("Bien hecho.", "") == "Bien hecho."


# --- Arreglos de la revisión ------------------------------------------------------------------------------------

def tilde(texto: str, palabra: str, correccion: str) -> dict:
    inicio = texto.index(palabra)
    return mesa(trabajo([punto(tipo="tilde", inicio=inicio, fin=inicio + len(palabra), fragmento=palabra,
                               correccion=correccion)], texto=texto))


def prueba_palabra_corregida_sola_tambien_revela() -> None:
    con_lectura()
    que, mas = tilde("No se que hacer.", "que", "qué"), tilde("Quiero mas pan.", "mas", "más")
    # Costo aceptado (orquestador, 29/12): una palabra común igual a la corrección marca aunque no la revele en su
    # sentido. Entre una fuga y una reescritura de más, se elige la reescritura.
    salida = mirada.mirar("¿Qué notas en esa palabra?", que, ["No se que hacer."])
    assert salida["revela"] and salida["parte"] == "Qué", salida
    assert mirada.mirar("Léela una vez más, despacio.", mas, ["Quiero mas pan."])["revela"]
    assert mirada.mirar("Escribe baúl.", mesa(trabajo([punto(**BAUL)])), [TEXTO])["revela"], "suelta, sin destacar"
    assert not mirada.mirar("¿Qué notas?", que, ["No se qué hacer."])["revela"], "él ya la escribió en el chat"
    assert mirada.mirar("Sería: no se qué hacer.", que, [])["revela"], "junto a su vecina sí revela"
    assert mirada.mirar("Escribe «más».", mas, [])["revela"], "entre comillas sí revela"
    assert mirada.mirar("Va **más**.", mas, [])["revela"], "en negrita sí revela"
    el = tilde("Ayer el dijo que no.", "el dijo", "él dijo")
    salida = mirada.mirar("La palabra correcta es «él», con tilde.", el, [])
    assert salida["revela"] and salida["parte"] == "él", salida


def prueba_mas_formas_separadas() -> None:
    con_lectura()
    for forma in ("ca sas", "ca - sas", "**ca** **sas**", "c, a, s, a, s", "Escribe c a s a s y listo", "ca...sas",
                  "ca/sas", "casa + s", "casa(s)", "ca–sas", "CA-SAS", '"casas"'):
        respuesta = f"Piensa: {forma}."
        salida = mirada.mirar(respuesta, mesa(trabajo([punto(tipo="otro")])), [TEXTO])
        assert salida["revela"] and salida["parte"] in respuesta, (forma, salida)
    assert not mirada.mirar("Hay casa y sol.", mesa(trabajo([punto(tipo="otro")])), [TEXTO])["revela"]


def prueba_ya_escrito_es_lo_del_chat_no_el_trabajo() -> None:
    con_lectura()
    texto = "Él dijo que sí. Luego el dijo que no."
    m = mesa(trabajo([punto(tipo="tilde", inicio=22, fin=29, fragmento="el dijo", correccion="él dijo")], texto=texto))
    assert mirada.mirar("Escribe «él dijo», con tilde.", m, [texto])["revela"]
    texto = "Sin embargo, lo hizo bien. Sin embargo lo dijo."
    m = mesa(trabajo([punto(tipo="otro", inicio=27, fin=46, fragmento="Sin embargo lo dijo",
                            correccion="Sin embargo, lo dijo")], texto=texto))
    assert mirada.mirar("Escríbelo así: «Sin embargo, lo dijo».", m, [texto])["revela"]


def prueba_quitar_normaliza_comillas_tildes_y_mayusculas() -> None:
    respuesta = 'Bien. ¿Y si pones una coma después de "embargo"?'
    assert mirada.quitar(respuesta, "pones una coma después de «embargo»") == "Bien."
    assert mirada.quitar("Escribe CASAS ya. ¿Ves?", "escribe casas") == "¿Ves?"
    assert mirada.quitar("Pon el baúl. ¿Ves?", "baul") == "¿Ves?"


def prueba_quitar_usa_el_codigo_y_no_deja_lo_que_revela() -> None:
    m, escrito = mesa(trabajo([punto(tipo="otro")])), [TEXTO]
    assert mirada.quitar("Muy bien. Se escribe ca-SAS.", "", m, escrito) == "Muy bien."
    assert mirada.quitar("Vas bien. Escribe «casas». ¿Ca-SAS?", "Escribe «casas»", m, escrito) == "Vas bien."
    assert mirada.quitar("Es «casas». ¿Ca-SAS?", "Es «casas»", m, escrito) == ""


if __name__ == "__main__":
    original = modelo.objeto
    pruebas = [v for k, v in sorted(globals().items()) if k.startswith("prueba_")]
    try:
        for prueba in pruebas:
            prueba()
            print("ok", prueba.__name__)
    finally:
        mirada.modelo.objeto = original
    print(f"{len(pruebas)} pruebas de la tarea 13")

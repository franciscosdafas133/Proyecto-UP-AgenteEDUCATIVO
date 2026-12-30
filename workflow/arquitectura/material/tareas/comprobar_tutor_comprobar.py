#!/usr/bin/env python3
"""Tarea 12 de la versión nueva (tutor): ¿lo que propone el alumno resuelve el punto? Sin red.

La IA es un doble de modelo.objeto que guarda cada pedido. En los casos que decide el código se comprueba que no
hubo ninguna llamada. Aquí no se cuentan fallos: eso es de metodo.py.
"""
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("PLUMA_SIN_RED", "1")
MATERIAL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(MATERIAL))

from tutor import comprobar, modelo  # noqa: E402

PROMPT = MATERIAL / "tutor" / "prompts" / "comparar.txt"
TEXTO = "Ellos come pan. El baul estaba en el rio."


def punto(n, texto, fragmento, correccion, tipo="tilde", estado="pendiente", desde=0, **cambios):
    inicio = texto.index(fragmento, desde)
    base = {"n": n, "tipo": tipo, "tema": "", "inicio": inicio, "fin": inicio + len(fragmento),
            "fragmento": fragmento, "correccion": correccion, "cita": "Regla del manual.", "pagina": 8,
            "por_que": "porque sí", "estado": estado, "ayudas": 1, "fallos": 0}
    return {**base, **cambios}


def tres_puntos(texto=TEXTO):
    return [punto(1, texto, "come", "comen", tipo="concordancia"), punto(2, texto, "baul", "baúl"),
            punto(3, texto, "rio", "río")]


def trabajo(puntos=None, texto=TEXTO, id_="a", clase="texto", pregunta=""):
    return {"id": id_, "clase": clase, "texto": texto, "pregunta": pregunta, "tema": "", "dudosos": 0,
            "reto_id": "", "puntos": tres_puntos(texto) if puntos is None else puntos}


def mesa(abierto=None, pausa=()):
    return {"version": 1, "abierto": trabajo() if abierto is None else abierto, "pausa": list(pausa),
            "antes": None, "explicado": [], "retos_vistos": []}


class IA:
    """Doble de modelo.objeto: guarda cada pedido y devuelve lo que se le dio (o lanza el fallo)."""

    def __init__(self, respuesta=None):
        self.respuesta, self.pedidos = respuesta, []

    def __call__(self, instrucciones, entrada, nombre, esquema, **opciones):
        self.pedidos.append({"instrucciones": instrucciones, "entrada": json.loads(json.dumps(entrada)),
                             "esquema": esquema, "opciones": opciones})
        if isinstance(self.respuesta, Exception):
            raise self.respuesta
        if self.respuesta is None:
            raise AssertionError("este caso lo decide el código: no debía llamar a la IA")
        return dict(self.respuesta)


def con(respuesta=None):
    ia = IA(respuesta)
    modelo.objeto = ia
    return ia


def sin_ia(respuesta, m=None):
    ia = con()
    salida = comprobar.comprobar(respuesta, m or mesa())
    assert ia.pedidos == [], ia.pedidos
    return salida


def a_la_ia(respuesta, m=None, resultado="no_responde"):
    """Lo decide la IA (una llamada), aunque el código pudiera adivinar: devuelve el pedido."""
    ia = con({"resultado": resultado, "razon": "ninguna", "porque": "doble"})
    salida = comprobar.comprobar(respuesta, m or mesa())
    assert len(ia.pedidos) == 1, (respuesta, salida, ia.pedidos)
    assert salida["resultado"] == resultado, (respuesta, salida)
    return ia.pedidos[0]


def es(salida, resultado, puntos, razon="ninguna"):
    assert salida == {"resultado": resultado, "razon": razon, "puntos": puntos}, salida


def p(n, resultado, trabajo_="a"):
    return {"trabajo": trabajo_, "n": n, "resultado": resultado}


# --- Lo que decide el código, sin llamar a la IA ----------------------------------------------------------------

def prueba_palabra_sola_corrige() -> None:
    es(sin_ia("comen"), "corrige", [p(1, "corrige")])
    es(sin_ia("«comen»"), "corrige", [p(1, "corrige")])


def prueba_tramo_corrige() -> None:
    es(sin_ia("ellos comen"), "corrige", [p(1, "corrige")])
    es(sin_ia("comen pan"), "corrige", [p(1, "corrige")])


def prueba_oracion_entera_corrige() -> None:
    es(sin_ia("Ellos comen pan."), "corrige", [p(1, "corrige")])
    es(sin_ia("ellos comen pan"), "corrige", [p(1, "corrige")])


def prueba_signos_en_los_bordes() -> None:
    es(sin_ia("comen."), "corrige", [p(1, "corrige")])
    es(sin_ia("¡baúl!"), "corrige", [p(2, "corrige")])


def prueba_texto_repetido_elige_el_actual() -> None:
    texto = "El baul y el baul."
    t = trabajo([punto(1, texto, "baul", "baúl"), punto(2, texto, "baul", "baúl", desde=5)], texto)
    es(sin_ia("baúl", mesa(t)), "corrige", [p(1, "corrige")])
    t["puntos"][0]["estado"] = "resuelto"
    es(sin_ia("baúl", mesa(t)), "corrige", [p(2, "corrige")])


def prueba_nombra_la_palabra_encuentra() -> None:
    es(sin_ia("come"), "encuentra", [p(1, "encuentra")])
    es(sin_ia("«come»"), "encuentra", [p(1, "encuentra")])
    es(sin_ia("come."), "encuentra", [p(1, "encuentra")])


def prueba_nombrar_con_otras_palabras_va_a_la_ia() -> None:
    for respuesta in ("es come", "come está bien", "no, come está bien", "come es correcto", "yo dejaría come"):
        a_la_ia(respuesta, resultado="encuentra")


def prueba_tilde_en_otra_letra_no() -> None:
    es(sin_ia("bául"), "no", [p(2, "no")])
    es(sin_ia("El bául estaba en el rio."), "no", [p(2, "no")])
    es(sin_ia("ríó"), "no", [p(3, "no")])


def prueba_repite_su_oracion_no_corrige() -> None:
    for respuesta in ("Ellos come pan.", "ellos come", "el baul", "El baul estaba en el rio"):
        a_la_ia(respuesta, resultado="no")


def prueba_otra_diferencia_fuera_del_error_la_ve_el_codigo() -> None:
    # Arreglo de fondo (memoria): la corrección escrita en el lugar del punto lo resuelve, aunque cambie otra cosa.
    for respuesta in ("Ellos comen pán.", "Éllos comen pan.", "ellos Comen pan"):
        es(sin_ia(respuesta), "corrige", [p(1, "corrige")])
    es(sin_ia("El baúl estába en el río."), "corrige", [p(2, "corrige"), p(3, "corrige")])
    es(sin_ia("Ellos comen pan El baúl"), "corrige", [p(1, "corrige"), p(2, "corrige")])
    es(sin_ia("Ellos comen pan El baúl estaba en el río."), "corrige", [p(1, "corrige"), p(2, "corrige"),
                                                                       p(3, "corrige")])


def prueba_corrige_dos_puntos() -> None:
    es(sin_ia("El baúl estaba en el río."), "corrige", [p(2, "corrige"), p(3, "corrige")])
    es(sin_ia("Ellos comen pan. El baúl estaba en el río."), "corrige",
       [p(1, "corrige"), p(2, "corrige"), p(3, "corrige")])
    es(sin_ia("comen; baúl"), "corrige", [p(1, "corrige"), p(2, "corrige")])
    es(sin_ia("baúl\nrío"), "corrige", [p(2, "corrige"), p(3, "corrige")])
    es(sin_ia("comen, baúl, río"), "corrige", [p(1, "corrige"), p(2, "corrige"), p(3, "corrige")])
    es(sin_ia("Ellos comen pan, El baúl"), "corrige", [p(1, "corrige"), p(2, "corrige")])   # fondo: en su lugar


def prueba_corrige_otro_que_el_actual() -> None:
    es(sin_ia("río"), "corrige", [p(3, "corrige")])


def prueba_uno_bien_y_otro_mal() -> None:
    es(sin_ia("El baúl estaba en el ríó."), "corrige", [p(2, "corrige"), p(3, "no")])
    es(sin_ia("Ellos comen pan. El bául"), "corrige", [p(1, "corrige"), p(2, "no")])


def prueba_puntos_cerrados_no_cuentan() -> None:
    puntos = tres_puntos()
    puntos[0]["estado"] = "resuelto"
    es(sin_ia("Ellos comen pan. El baúl", mesa(trabajo(puntos))), "corrige", [p(2, "corrige")])


def prueba_nombre_oculto() -> None:
    texto = "Ayer [nombre] llego tarde."
    t = trabajo([punto(1, texto, "[nombre] llego", "[nombre] llegó")], texto)
    es(sin_ia("rosa llegó", mesa(t)), "corrige", [p(1, "corrige")])
    es(sin_ia("Ayer rosa llegó tarde.", mesa(t)), "corrige", [p(1, "corrige")])
    es(sin_ia("[nombre] llegó", mesa(t)), "corrige", [p(1, "corrige")])
    es(sin_ia("ROSA llegó", mesa(t)), "corrige", [p(1, "corrige")])
    a_la_ia("ROSA LLEGÓ", mesa(t))
    a_la_ia("COMEN")
    for respuesta in ("Ayer rosa llego tarde.", "Ayer llegó tarde.", "Ayer ana maría llegó tarde.", "llegó"):
        a_la_ia(respuesta, mesa(t))


def prueba_mayuscula_cuenta_solo_si_es_el_punto() -> None:
    texto = "ayer vino juan."
    t = trabajo([punto(1, texto, "juan", "Juan", tipo="otro")], texto)
    es(sin_ia("Juan", mesa(t)), "corrige", [p(1, "corrige")])
    a_la_ia("ayer vino juan", mesa(t))
    es(sin_ia("Comen"), "corrige", [p(1, "corrige")])


def prueba_signo_que_sobra() -> None:
    texto = "El niño, come pan."
    t = trabajo([punto(1, texto, ",", "", tipo="signo")], texto)
    es(sin_ia("El niño come pan.", mesa(t)), "corrige", [p(1, "corrige")])
    es(sin_ia("niño come", mesa(t)), "corrige", [p(1, "corrige")])
    a_la_ia("El niño, come pan.", mesa(t))


def prueba_signo_que_falta() -> None:
    texto = "Juan ven aquí."
    inicio = texto.index(" ven")
    t = trabajo([{**punto(1, texto, "Juan", "Juan,", tipo="signo"), "inicio": inicio, "fin": inicio,
                  "fragmento": "", "correccion": ","}], texto)
    es(sin_ia("Juan, ven aquí.", mesa(t)), "corrige", [p(1, "corrige")])
    a_la_ia("Juan ven aquí", mesa(t))


def prueba_trabajo_en_pausa() -> None:
    texto = "Leia mucho."
    pausado = trabajo([punto(1, texto, "Leia", "Leía")], texto, id_="b")
    es(sin_ia("Leía", mesa(pausa=[pausado])), "corrige", [p(1, "corrige", "b")])
    es(sin_ia("comen", mesa(pausa=[pausado])), "corrige", [p(1, "corrige")])


def prueba_respuesta_exacta_de_analisis() -> None:
    texto = "Juan come pan."
    t = trabajo([{**punto(1, texto, "Juan", "Juan", tipo="respuesta"), "inicio": 0, "fin": 0, "fragmento": ""}],
                texto, clase="analisis", pregunta="¿Cuál es el sujeto?")
    es(sin_ia("juan", mesa(t)), "corrige", [p(1, "corrige")])


def prueba_sin_respuesta_o_sin_trabajo() -> None:
    es(sin_ia("   "), "no_responde", [])
    vacia = {"version": 1, "abierto": None, "pausa": [], "antes": None, "explicado": [], "retos_vistos": []}
    es(sin_ia("comen", vacia), "no_responde", [])
    es(sin_ia("comen", "rota"), "no_responde", [])


def prueba_no_cambia_la_mesa() -> None:
    m = mesa(pausa=[trabajo(id_="b")])
    copia = json.loads(json.dumps(m))
    sin_ia("Ellos comen pan. El baúl", m)
    assert m == copia


# --- Lo que necesita la IA --------------------------------------------------------------------------------------

def prueba_razon_falsa_se_juzga_aparte() -> None:
    ia = con({"resultado": "corrige", "razon": "falsa", "porque": "forma bien, razón no"})
    salida = comprobar.comprobar("comen, porque come es un sustantivo", mesa())
    es(salida, "corrige", [p(1, "corrige")], razon="falsa")
    assert len(ia.pedidos) == 1
    pedido = ia.pedidos[0]
    assert pedido["instrucciones"] == PROMPT.read_text(encoding="utf-8")
    assert pedido["opciones"].get("uso", "revisar") == "revisar"
    entrada = json.dumps(pedido["entrada"], ensure_ascii=False)
    for dato in ("TRABAJO", "PUNTO", "MENSAJE", "comen", "come es un sustantivo", "Regla del manual."):
        assert dato in entrada, (dato, entrada)
    assert "baúl" not in entrada, "solo va el punto actual"
    assert set(pedido["esquema"]["required"]) == {"resultado", "razon", "porque"}


def prueba_la_ia_lee_el_punto_de_ese_lugar() -> None:
    pedido = a_la_ia("el rio va con tilde en la i", resultado="encuentra")
    entrada = json.dumps(pedido["entrada"], ensure_ascii=False)
    assert "río" in entrada and "comen" not in entrada, entrada
    con({"resultado": "encuentra", "razon": "ninguna", "porque": "doble"})
    es(comprobar.comprobar("el rio va con tilde en la i", mesa()), "encuentra", [p(3, "encuentra")])
    con({"resultado": "no_responde", "razon": "ninguna", "porque": "doble"})
    pedido = a_la_ia("no sé")
    assert "comen" in json.dumps(pedido["entrada"], ensure_ascii=False), "sin pista de lugar, el punto actual"


def prueba_sin_la_coma_va_a_la_ia() -> None:
    texto = "El niño, come pan."
    t = trabajo([punto(1, texto, ",", "", tipo="signo")], texto)
    ia = con({"resultado": "encuentra", "razon": "ninguna", "porque": "describe"})
    es(comprobar.comprobar("sin la coma", mesa(t)), "encuentra", [p(1, "encuentra")])
    assert len(ia.pedidos) == 1


def prueba_otra_manera_de_corregir_va_a_la_ia() -> None:
    ia = con({"resultado": "corrige", "razon": "ninguna", "porque": "otra manera válida"})
    es(comprobar.comprobar("Él come pan.", mesa()), "corrige", [p(1, "corrige")])
    assert len(ia.pedidos) == 1


def prueba_analisis_va_a_la_ia() -> None:
    texto = "Juan come pan."
    t = trabajo([{**punto(1, texto, "Juan", "Juan", tipo="respuesta"), "inicio": 0, "fin": 0, "fragmento": ""}],
                texto, clase="analisis", pregunta="¿Cuál es el sujeto?")
    ia = con({"resultado": "parcial", "razon": "ninguna", "porque": "a medias"})
    es(comprobar.comprobar("el sujeto es Juan come", mesa(t)), "parcial", [p(1, "parcial")])
    assert "¿Cuál es el sujeto?" in json.dumps(ia.pedidos[0]["entrada"], ensure_ascii=False)


def prueba_no_responde_no_marca_puntos() -> None:
    con({"resultado": "no_responde", "razon": "ninguna", "porque": "habla de otra cosa"})
    es(comprobar.comprobar("me gusta el fútbol", mesa()), "no_responde", [])


def prueba_la_ia_no_responde() -> None:
    for fallo in (modelo.Caida("x"), modelo.SinTiempo("x"), modelo.Limite("x")):
        con(fallo)
        es(comprobar.comprobar("sin la coma", mesa()), "no_se_pudo", [])


def prueba_la_ia_responde_algo_raro() -> None:
    con({"resultado": "quizas", "razon": "ninguna", "porque": ""})
    es(comprobar.comprobar("sin la coma", mesa()), "no_se_pudo", [])
    con({"resultado": "corrige", "razon": 3, "porque": ""})
    es(comprobar.comprobar("sin la coma", mesa()), "no_se_pudo", [])


def prueba_prompt_y_motores_viejos() -> None:
    assert comprobar.INSTRUCCIONES == PROMPT.read_text(encoding="utf-8")
    viejos = ("agente", "flujo", "revision", "respaldo", "juez", "entender", "comprension", "detector", "dos_pasos",
              "tabla_turno", "filtro_salida")
    for linea in (MATERIAL / "tutor" / "comprobar.py").read_text(encoding="utf-8").splitlines():
        palabras = linea.replace(",", " ").split()
        if palabras[:1] in (["import"], ["from"]):
            assert not set(palabras[1:]) & set(viejos), linea


if __name__ == "__main__":
    OBJETO = modelo.objeto
    pruebas = [v for k, v in sorted(globals().items()) if k.startswith("prueba_")]
    for prueba in pruebas:
        try:
            prueba()
        finally:
            modelo.objeto = OBJETO
        print("ok", prueba.__name__)
    print(f"{len(pruebas)} pruebas de la tarea 12")

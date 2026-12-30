#!/usr/bin/env python3
"""Tarea 18 de la versión nueva (tutor): analizar en vez de corregir, sin red.

Luna, la búsqueda del manual y las dos resoluciones (modelo.objeto «analizar») son dobles. Se comprueban los ejemplos
de la tarea: pedir el sujeto abre un trabajo `analisis` con la ayuda 1; si las dos resoluciones no coinciden se abre
sin respuesta y nunca se dice que acierta; contestar bien con otras palabras corrige; sin teoría en el manual se dice
y no se abre. Además: las dos resoluciones van a la vez, con razonamiento alto y solo con la teoría del tema.
"""
import json
import os
import sys
import threading
from datetime import date
from pathlib import Path

os.environ.setdefault("PLUMA_SIN_RED", "1")
MATERIAL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(MATERIAL))

import config  # noqa: E402
from tutor import analisis, manual, mesa, modelo, revisar, turno  # noqa: E402

ORACION = "Los niños del barrio juegan fútbol en el parque."
PREGUNTA = "¿Cuál es el sujeto de la oración?"
RESPUESTA = "Los niños del barrio"
P98 = {"id": "m:p98", "pagina": 98, "titulo": "El sujeto", "tipo": "teoria", "parecido": 0.8,
       "texto": "El sujeto es la persona, animal o cosa que realiza la acción del verbo y concuerda con él."}
P99 = {"id": "m:p99", "pagina": 99, "titulo": "Clases de sujeto", "tipo": "teoria", "texto": "El sujeto tácito…"}
P20 = {"id": "m:p20", "pagina": 20, "titulo": "El sustantivo", "tipo": "teoria", "texto": "El sustantivo…"}
LEIDA = {"responde": True, "respuesta": RESPUESTA, "pagina": 98,
         "cita": "realiza la acción del verbo y concuerda con él", "por_que": "Concuerda con «juegan»."}


# --- Dobles ---------------------------------------------------------------------------------------------------

def escribe(texto):
    return modelo.Respuesta(texto=texto, items=[{"type": "message", "role": "assistant",
                                                  "content": [{"type": "output_text", "text": texto}]}])


def pide(*llamadas):
    hechas = [{"nombre": n, "args": a, "id": f"c{i}"} for i, (n, a) in enumerate(llamadas)]
    items = [{"type": "function_call", "name": h["nombre"], "arguments": json.dumps(h["args"]), "call_id": h["id"]}
             for h in hechas]
    return modelo.Respuesta(llamadas=hechas, items=items)


class Luna:
    def __init__(self, *vueltas):
        self.vueltas, self.pedidos = list(vueltas), []

    def __call__(self, instrucciones, entrada, herramientas=None, **opciones):
        self.pedidos.append({"entrada": json.loads(json.dumps(entrada)), "herramientas": herramientas})
        return self.vueltas.pop(0)


class Objeto:
    """Doble de modelo.objeto. «analizar» devuelve, en orden, las lecturas dadas y exige que las dos vayan a la vez
    (una barrera de dos); «comparar» devuelve `resultado`; «mirada» nunca ve nada."""

    def __init__(self, *lecturas, resultado="no", a_la_vez=True):
        self.lecturas, self.resultado, self.pedidos = list(lecturas), resultado, []
        self.barrera = threading.Barrier(2, timeout=3) if a_la_vez else None
        self.candado = threading.Lock()

    def veces(self, nombre):
        return sum(p["nombre"] == nombre for p in self.pedidos)

    def __call__(self, instrucciones, entrada, nombre, esquema, **opciones):
        with self.candado:
            self.pedidos.append({"nombre": nombre, "instrucciones": instrucciones, "entrada": entrada, **opciones})
            lectura = self.lecturas.pop(0) if nombre == "analizar" else None
        if nombre == "analizar":
            if self.barrera:
                self.barrera.wait()
            return dict(lectura)
        if nombre == "comparar":
            return {"resultado": self.resultado, "razon": "ninguna", "porque": ""}
        return {"revela": False, "parte": ""}


def con(luna, objeto, buscar=None, teoria=None):
    config.FLUJO = "tutor"
    modelo.vuelta, modelo.objeto = luna, objeto
    revisar.revisar = lambda texto, fecha: (_ for _ in ()).throw(AssertionError("analizar no busca errores"))
    manual.buscar = buscar or (lambda duda: {"encontrado": True, "paginas": [P98, P20]})
    manual.teoria_de = teoria or (lambda temas: [P98, P99] if temas == ["sujeto"] else [P20])
    return luna


def turno_de(messages, prueba=None, fecha="2027-02-13"):
    eventos = list(turno.fluir({"messages": messages, "prueba": prueba or {}, "cuenta_prueba": True,
                                "fecha_prueba": fecha}))
    assert [e["tipo"] for e in eventos] == ["trozo", "fin"], eventos
    return eventos[1]


def charla(*textos):
    return [{"role": ("user", "assistant")[i % 2], "content": t} for i, t in enumerate(textos)]


def salidas(pedido):
    return [json.loads(i["output"]) for i in pedido["entrada"] if i.get("type") == "function_call_output"]


def abierto(salida):
    return salida["prueba"]["tutor"]["abierto"]


ANALIZAR = ("revisar_texto", {"texto": ORACION, "pide": "analizar", "pregunta": PREGUNTA})
PIDE = f"profe, ¿cuál es el sujeto de {ORACION}"


def abrir(*lecturas):
    """Un turno que abre el análisis; devuelve (salida, luna, objeto)."""
    objeto = Objeto(*lecturas)
    luna = con(Luna(pide(ANALIZAR), escribe("Veamos. ¿Quién realiza la acción?")), objeto)
    return turno_de(charla(PIDE)), luna, objeto


# --- Ejemplos de la tarea --------------------------------------------------------------------------------------

def prueba_pide_el_sujeto() -> None:
    otra = {**LEIDA, "respuesta": "los niños del barrio."}
    salida, luna, objeto = abrir(LEIDA, otra)
    assert salidas(luna.pedidos[1]) == [{"hay_que_trabajar": True,
                                         "ayuda": {"nivel": 1, "tipo": "respuesta", "oracion": ORACION}}]
    trabajo = abierto(salida)
    assert trabajo["clase"] == "analisis" and trabajo["texto"] == ORACION and trabajo["pregunta"] == PREGUNTA
    assert trabajo["tema"] == "sujeto" and len(trabajo["puntos"]) == 1
    punto = trabajo["puntos"][0]
    assert (punto["tipo"], punto["correccion"], punto["pagina"], punto["ayudas"]) == ("respuesta", RESPUESTA, 98, 1)
    assert punto["cita"] == LEIDA["cita"] and punto["estado"] == "pendiente"
    assert salida["politica"] == "pista" and salida["texto"].endswith("Fuente: material del curso (p. 98).")
    assert RESPUESTA.lower() not in json.dumps(luna.pedidos, ensure_ascii=False).lower().replace(
        ORACION.lower(), ""), "Luna nunca recibe la respuesta antes de su nivel"


def prueba_resuelve_dos_veces_a_la_vez_solo_con_la_teoria() -> None:
    _, _, objeto = abrir(LEIDA, LEIDA)   # la barrera del doble falla si no van a la vez
    leidas = [p for p in objeto.pedidos if p["nombre"] == "analizar"]
    assert len(leidas) == 2 and all(p.get("uso") == "revisar" for p in leidas), "razonamiento alto: uso revisar"
    datos = json.dumps(leidas[0]["entrada"], ensure_ascii=False)
    assert P98["texto"] in datos and P99["texto"] in datos and P20["texto"] not in datos, "solo la teoría del tema"
    assert ORACION in datos and PREGUNTA in datos
    assert leidas[0]["instrucciones"] == analisis.INSTRUCCIONES


def prueba_no_coinciden_se_abre_sin_respuesta() -> None:
    salida, luna, objeto = abrir(LEIDA, {**LEIDA, "respuesta": "fútbol"})
    assert salidas(luna.pedidos[1])[0]["hay_que_trabajar"] is True
    punto = abierto(salida)["puntos"][0]
    assert punto["correccion"] == "" and punto["tipo"] == "respuesta" and punto["ayudas"] == 1
    # Propone una respuesta: nadie puede decir que acierta, no se le pregunta a la IA ni se cuenta nada.
    luna = con(Luna(pide(("comprobar_respuesta", {"respuesta": "los niños del barrio"})), escribe("Pensemos.")),
               Objeto(resultado="corrige"))
    otra = turno_de(charla(PIDE, "Veamos.", "es los niños del barrio"), salida["prueba"])
    resultado = salidas(luna.pedidos[1])[0]
    assert resultado["resultado"] not in ("corrige", "parcial", "encuentra") and "correct" not in json.dumps(resultado)
    assert modelo.objeto.veces("comparar") == 0
    assert abierto(otra)["puntos"][0]["estado"] == "pendiente" and abierto(otra)["puntos"][0]["fallos"] == 0
    assert otra["politica"] != "felicitar"


def prueba_contesta_bien_con_otras_palabras() -> None:
    salida, _, _ = abrir(LEIDA, LEIDA)
    luna = con(Luna(pide(("comprobar_respuesta", {"respuesta": "los chicos del barrio, porque juegan"})),
                    escribe("¡Bien!")), Objeto(resultado="corrige"))
    otra = turno_de(charla(PIDE, "Veamos.", "los chicos del barrio, porque juegan"), salida["prueba"])
    assert salidas(luna.pedidos[1])[0]["resultado"] == "corrige" and modelo.objeto.veces("comparar") == 1
    assert abierto(otra)["puntos"][0]["estado"] == "resuelto" and otra["politica"] == "felicitar"


def prueba_sin_teoria_lo_dice_y_no_abre() -> None:
    objeto = Objeto()
    luna = con(Luna(pide(ANALIZAR), escribe("Eso no está en el material.")), objeto,
               buscar=lambda duda: {"encontrado": False})
    salida = turno_de(charla(PIDE))
    assert salidas(luna.pedidos[1]) == [{"encontrado": False}] and abierto(salida) is None
    assert objeto.veces("analizar") == 0 and salida["politica"] == "no_tengo_soporte"


# --- Lo demás ---------------------------------------------------------------------------------------------------

def prueba_la_teoria_no_alcanza() -> None:
    nada = {"responde": False, "respuesta": "", "pagina": None, "cita": "", "por_que": ""}
    salida, luna, _ = abrir(nada, nada)
    assert salidas(luna.pedidos[1]) == [{"encontrado": False}] and abierto(salida) is None


def prueba_tema_aun_no_visto() -> None:
    objeto = Objeto()
    luna = con(Luna(pide(ANALIZAR), escribe("Eso lo verán más adelante.")), objeto)
    salida = turno_de(charla(PIDE), fecha="2027-01-12")
    assert salidas(luna.pedidos[1]) == [{"sin_errores_seguros": True, "motivo": "tema_no_visto"}]
    assert abierto(salida) is None and objeto.veces("analizar") == 0


def prueba_las_dos_fallan() -> None:
    salida, luna, _ = abrir({"x": 1}, {"x": 2})
    assert salidas(luna.pedidos[1]) == [{"no_se_pudo": True}] and abierto(salida) is None


def prueba_sin_pregunta_avisa() -> None:
    objeto = Objeto()
    luna = con(Luna(pide(("revisar_texto", {"texto": ORACION, "pide": "analizar", "pregunta": None})),
                    escribe("¿Qué quieres saber?")), objeto)
    turno_de(charla(PIDE))
    assert "aviso" in salidas(luna.pedidos[1])[0] and objeto.veces("analizar") == 0


def prueba_lo_copiado_no_esta() -> None:
    objeto = Objeto()
    luna = con(Luna(pide(("revisar_texto", {"texto": "Mañana vendré", "pide": "analizar", "pregunta": PREGUNTA})),
                    escribe("¿Me pegas la oración?")), objeto)
    turno_de(charla(PIDE))
    assert "aviso" in salidas(luna.pedidos[1])[0] and objeto.veces("analizar") == 0


def prueba_la_misma_pregunta_se_retoma() -> None:
    salida, _, _ = abrir(LEIDA, LEIDA)
    objeto = Objeto()
    luna = con(Luna(pide(ANALIZAR), escribe("Sigamos.")), objeto)
    otra = turno_de(charla(PIDE, "Veamos.", PIDE), salida["prueba"])
    assert objeto.veces("analizar") == 0 and abierto(otra)["id"] == abierto(salida)["id"]
    assert salidas(luna.pedidos[1])[0]["ayuda"]["nivel"] == 1


def prueba_resolver_analisis_directo() -> None:
    con(Luna(), Objeto(LEIDA, {**LEIDA, "respuesta": "«Los  niños del barrio»"}))
    hecho = analisis.resolver_analisis(ORACION, PREGUNTA, date(2027, 2, 13))
    assert hecho["tema"] == "sujeto" and hecho["coinciden"] is True
    assert hecho["punto"]["correccion"] == RESPUESTA and hecho["punto"]["fragmento"] == ORACION


# --- Arreglos de la prueba real -----------------------------------------------------------------------------------

def prueba_las_descripciones_separan_teoria_de_ejercicio() -> None:
    """Luna buscaba en el manual y respondía el sujeto: las descripciones dicen qué hace cada una."""
    from tutor import herramientas
    revisa = herramientas.REVISAR_TEXTO["description"].lower()
    assert "ejercicio" in revisa and "analiz" in revisa and "clase de una palabra" in revisa and "ayuda" in revisa
    busca = herramientas.BUSCAR_MANUAL["description"].lower()
    assert "teoría" in busca and "general" in busca and "no trae la respuesta" in busca


def prueba_sin_respuesta_la_escalera_no_inventa_solucion() -> None:
    salida, _, _ = abrir(LEIDA, {**LEIDA, "respuesta": "fútbol"})
    prueba = salida["prueba"]
    for _ in range(3):
        luna = con(Luna(pide(("siguiente_ayuda", {"motivo": "se_trabo"})), escribe("Pensemos.")), Objeto())
        otra = turno_de(charla(PIDE, "Veamos.", "no sé"), prueba)
        prueba = otra["prueba"]
    ayuda = salidas(luna.pedidos[1])[0]
    assert ayuda["nivel"] == "solucion" and ayuda.get("sin_respuesta_segura") is True, ayuda
    assert not ({"correccion", "por_que", "lugar"} & set(ayuda)), "nada que afirmar ni inventar"
    assert ayuda["regla"] == LEIDA["cita"] and ayuda["pagina"] == 98, "guía con la teoría"


# --- Arreglos de la revisión R1 ------------------------------------------------------------------------------------

def _con_punto(respuesta):
    from tutor import mesa as M
    punto = {**analisis._punto(ORACION, "sujeto", respuesta, "cita", 98, "pq"), "ayudas": 1}
    return M.abrir_trabajo(M.vacia(), {"clase": "analisis", "texto": ORACION, "pregunta": "q", "tema": "sujeto",
                                       "puntos": [punto]})


def prueba_mirada_ve_la_respuesta_destacada() -> None:
    from tutor import mirada
    m, chat = _con_punto(RESPUESTA), [PIDE]
    for revela in ("El sujeto es «Los niños del barrio».", "El sujeto es **los niños del barrio**.",
                   'Sería "los niños del barrio", ¿no?'):
        assert mirada.mirar(revela, m, chat, leer=False)["revela"], revela
    for pasa in (f"Lee otra vez: «{ORACION}» ¿Quién juega?", "Pregúntate quién juega: ¿los niños?",
                 "El núcleo es «niños».", "¿Qué palabra concuerda con «juegan»?"):
        assert not mirada.mirar(pasa, m, chat, leer=False)["revela"], pasa


def prueba_mirada_ve_la_clase_afirmada() -> None:
    from tutor import mirada
    m = _con_punto("adverbio")
    for chat in ("¿qué clase de palabra es «en el parque»?", "¿es adverbio o adjetivo en el parque?"):
        assert mirada.mirar("Es un adverbio.", m, [chat], leer=False)["revela"], chat
        assert mirada.mirar("Es un *adverbio*, mira.", m, [chat], leer=False)["revela"], chat
    for pasa in ("¿Crees que es un adverbio o un adjetivo?", "Piensa qué clase de palabra modifica al verbo."):
        assert not mirada.mirar(pasa, m, ["¿qué clase es?"], leer=False)["revela"], pasa


def prueba_la_misma_pregunta_dicha_de_otra_forma_se_retoma() -> None:
    salida, _, _ = abrir(LEIDA, LEIDA)
    objeto = Objeto()
    luna = con(Luna(pide(("revisar_texto", {"texto": ORACION, "pide": "analizar", "pregunta": "¿Quién es el sujeto?"})),
                    escribe("Sigamos.")), objeto)
    otra = turno_de(charla(PIDE, "Veamos.", f"no entiendo, quién era el sujeto en {ORACION}"), salida["prueba"])
    tutor = otra["prueba"]["tutor"]
    assert objeto.veces("analizar") == 0 and tutor["abierto"]["id"] == abierto(salida)["id"] and tutor["pausa"] == []
    assert salidas(luna.pedidos[1])[0]["ayuda"]["nivel"] == 1


def prueba_otra_pregunta_de_otro_tema_abre_otro() -> None:
    salida, _, _ = abrir(LEIDA, LEIDA)
    objeto = Objeto({**LEIDA, "respuesta": "fútbol"}, {**LEIDA, "respuesta": "fútbol"})
    con(Luna(pide(("revisar_texto", {"texto": ORACION, "pide": "analizar", "pregunta": "¿Cuál es el sustantivo?"})),
             escribe("Veamos.")), objeto, buscar=lambda duda: {"encontrado": True, "paginas": [P20]})
    otra = turno_de(charla(PIDE, "Veamos.", f"y el sustantivo de {ORACION}"), salida["prueba"])
    assert objeto.veces("analizar") == 2 and abierto(otra)["tema"] == "sustantivo"


def prueba_pide_describe_analizar_y_corregir() -> None:
    from tutor import herramientas
    pide = herramientas.REVISAR_TEXTO["parameters"]["properties"]["pide"]["description"].lower()
    assert "clase de una palabra" in pide and "bien escrito" in pide and "corregir" in pide


if __name__ == "__main__":
    pruebas = [v for k, v in sorted(globals().items()) if k.startswith("prueba_")]
    fallas = 0
    for prueba in pruebas:
        try:
            prueba()
            print(f"ok    {prueba.__name__}")
        except Exception as exc:  # noqa: BLE001
            fallas += 1
            print(f"FALLA {prueba.__name__}: {type(exc).__name__}: {exc}")
    print(f"{len(pruebas) - fallas}/{len(pruebas)} pasan")
    sys.exit(1 if fallas else 0)

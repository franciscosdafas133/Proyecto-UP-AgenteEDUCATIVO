#!/usr/bin/env python3
"""Tarea 14 de la versión nueva (tutor): corregir una oración de principio a fin, sin red.

Luna, las dos lecturas de revisar, la IA de comprobar y la teoría del manual son dobles. Se comprueban los ejemplos de
la tarea: revisar abre el trabajo y da la ayuda 1; bien escrito y dudoso no abren nada; la teoría a mitad no toca la
mesa; una palabra correcta resuelve y felicita; con dos fallos llega la solución; dos pedidos de ayuda en un turno
avanzan un solo nivel. Al final, una prueba al azar: ningún resultado para Luna antes de la solución trae la
corrección, el porqué ni el subtipo.
"""
import json
import os
import random
import sys
from datetime import date
from pathlib import Path

os.environ.setdefault("PLUMA_SIN_RED", "1")
MATERIAL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(MATERIAL))

import config  # noqa: E402
from tutor import manual, mesa, modelo, revisar, turno  # noqa: E402

ORACION = "Ayer compre pan en la tienda."
PUNTO = {"n": 1, "tipo": "tilde", "tema": "acentuacion", "inicio": 5, "fin": 11, "fragmento": "compre",
         "correccion": "compré", "cita": "Las palabras agudas terminadas en vocal llevan tilde, como compré.",
         "pagina": 12, "por_que": "Es aguda y termina en vocal.", "estado": "pendiente", "ayudas": 0, "fallos": 0}
PAGINA_12 = {"id": "m:p12", "pagina": 12, "titulo": "Reglas generales", "texto": "Las palabras agudas…",
             "tipo": "teoria"}
PAGINA_20 = {"id": "m:p20", "pagina": 20, "titulo": "El sustantivo", "texto": "El sustantivo…", "tipo": "teoria",
             "parecido": 0.7}
PROHIBIDOS = ("correccion", "por_que", "tema")


# --- Dobles ---------------------------------------------------------------------------------------------------

def escribe(texto):
    return modelo.Respuesta(texto=texto, items=[{"type": "message", "role": "assistant",
                                                  "content": [{"type": "output_text", "text": texto}]}])


def pide(*llamadas):
    """Una vuelta en que Luna pide una o más herramientas: pide(("nombre", {args}), …)."""
    hechas = [{"nombre": n, "args": a, "id": f"c{i}"} for i, (n, a) in enumerate(llamadas)]
    items = [{"type": "function_call", "name": h["nombre"], "arguments": json.dumps(h["args"]), "call_id": h["id"]}
             for h in hechas]
    return modelo.Respuesta(llamadas=hechas, items=items)


class Luna:
    def __init__(self, *vueltas):
        self.vueltas, self.pedidos = list(vueltas), []

    def __call__(self, instrucciones, entrada, herramientas=None, **opciones):
        self.pedidos.append({"entrada": json.loads(json.dumps(entrada)), "herramientas": herramientas})
        vuelta = self.vueltas.pop(0)
        if isinstance(vuelta, Exception):
            raise vuelta
        return vuelta


class Revisar:
    def __init__(self, salida):
        self.salida, self.pedidos = salida, []

    def __call__(self, texto, fecha):
        self.pedidos.append((texto, fecha))
        return json.loads(json.dumps(self.salida))


class Objeto:
    """Doble de modelo.objeto: «comparar» (comprobar.py) devuelve lo pedido; «mirada» nunca ve nada."""

    def __init__(self, resultado="no"):
        self.resultado, self.veces = resultado, {"comparar": 0, "mirada": 0}

    def __call__(self, instrucciones, entrada, nombre, esquema, **opciones):
        self.veces[nombre] = self.veces.get(nombre, 0) + 1
        if nombre == "comparar":
            return {"resultado": self.resultado, "razon": "ninguna", "porque": ""}
        return {"revela": False, "parte": ""}


def hay_errores(*puntos):
    return {"hay_que_trabajar": True, "puntos": [dict(p) for p in (puntos or [PUNTO])], "dudosos": 0}


def con(luna, revisa=None, objeto=None, buscar=None):
    config.FLUJO = "tutor"
    modelo.vuelta = luna
    modelo.objeto = objeto or Objeto()
    revisar.revisar = revisa or Revisar(hay_errores())
    manual.teoria_de = lambda temas: [PAGINA_12]
    manual.buscar = buscar or (lambda duda: {"encontrado": True, "paginas": [PAGINA_20]})
    return luna


def turno_de(messages, prueba=None):
    eventos = list(turno.fluir({"messages": messages, "prueba": prueba or {}, "cuenta_prueba": True,
                                "fecha_prueba": "2027-02-13"}))
    assert [e["tipo"] for e in eventos] == ["trozo", "fin"], eventos
    return eventos[1]


def charla(*textos):
    return [{"role": ("user", "assistant")[i % 2], "content": t} for i, t in enumerate(textos)]


def salidas(pedido):
    return [json.loads(i["output"]) for i in pedido["entrada"] if i.get("type") == "function_call_output"]


def abierto(salida):
    return salida["prueba"]["tutor"]["abierto"]


def con_trabajo(**cambios):
    """Una prueba con la oración ya abierta y la ayuda 1 dada."""
    punto = {**PUNTO, "ayudas": 1, **cambios}
    tutor = mesa.abrir_trabajo(mesa.vacia(), {"id": "t1", "clase": "texto", "texto": ORACION, "puntos": [punto]})
    return {"tutor": mesa.guardar(tutor)}


HABLA = charla(f"holi profe, me revisas esto porfa {ORACION}", "Mira la oración. ¿Qué palabra indica la acción?")


# --- Ejemplos de la tarea --------------------------------------------------------------------------------------

def prueba_oracion_con_un_error() -> None:
    revisa = Revisar(hay_errores())
    luna = con(Luna(pide(("revisar_texto", {"texto": "Ayer compre pan en la tienda.", "pide": "corregir",
                                             "pregunta": None})),
                    escribe("¡Hola! Mira tu oración: hay una palabra a la que le falta algo. ¿La buscas?")), revisa)
    salida = turno_de(charla(f"holi profe, me revisas esto porfa {ORACION}"))
    assert revisa.pedidos == [(ORACION, date(2027, 2, 13))], "revisa lo del alumno, tal cual, con la fecha del turno"
    res_abre = salidas(luna.pedidos[1])
    res_abre[0].pop("revisado", None)
    assert res_abre[0].pop("errores")["total"] >= 1, "dice cuántos errores, no cuáles (29/12)"
    assert res_abre == [{"hay_que_trabajar": True, "ayuda": {"nivel": 1, "tipo": "tilde", "oracion": ORACION}}]
    trabajo = abierto(salida)
    assert trabajo["clase"] == "texto" and trabajo["texto"] == ORACION
    assert trabajo["puntos"][0]["ayudas"] == 1 and trabajo["puntos"][0]["estado"] == "pendiente"
    assert salida["prueba"]["tutor"]["antes"] == {"abierto": None, "pausa": []}, "un paso atrás, para deshacer"
    assert salida["politica"] == "pista" and len(luna.pedidos) == 2
    assert salida["texto"].endswith("Fuente: material del curso (p. 12).")
    assert salida["pasajes"] == [{"page": 12, "title": "Reglas generales"}]
    assert "compré" not in json.dumps(luna.pedidos, ensure_ascii=False), "Luna nunca recibe la corrección"


def prueba_lo_copiado_no_esta() -> None:
    revisa = Revisar(hay_errores())
    luna = con(Luna(pide(("revisar_texto", {"texto": "Mañana vendré temprano", "pide": "corregir", "pregunta": None})),
                    escribe("¿Me pegas otra vez tu oración?")), revisa)
    salida = turno_de(charla(f"revisa: {ORACION}"))
    assert revisa.pedidos == [] and "aviso" in salidas(luna.pedidos[1])[0]
    assert abierto(salida) is None and salida["politica"] == "conversar"


def prueba_texto_de_un_mensaje_anterior() -> None:
    revisa = Revisar(hay_errores())
    con(Luna(pide(("revisar_texto", {"texto": ORACION, "pide": "corregir", "pregunta": None})), escribe("Veamos.")),
        revisa)
    turno_de(charla(ORACION, "¿Quieres que la revise?", "sí, porfa"))
    assert revisa.pedidos and revisa.pedidos[0][0] == ORACION


def prueba_bien_escrita() -> None:
    luna = con(Luna(pide(("revisar_texto", {"texto": "Ayer compré pan.", "pide": "corregir", "pregunta": None})),
                    escribe("Está bien escrita.")), Revisar({"bien_escrito": True, "temas": ["acentuacion"]}))
    salida = turno_de(charla("¿está bien? Ayer compré pan."))
    resultado = salidas(luna.pedidos[1])[0]
    assert set(resultado) == {"bien_escrito", "revisado", "regla"} and resultado["bien_escrito"] is True   # 29/12: dice qué revisó
    assert "Acentuación" in json.dumps(resultado, ensure_ascii=False), "dice con qué se revisó"
    assert abierto(salida) is None and salida["prueba"]["tutor"]["antes"] == {"abierto": None, "pausa": []}, \
        "no abre trabajo (tarea 15: `antes` guarda el inicio de cada turno)"
    assert salida["politica"] == "felicitar"


def prueba_un_dudoso_sin_errores_seguros() -> None:
    for motivo in ("duda", "tema_no_visto"):
        crudo = {"sin_errores_seguros": True, "motivo": motivo, **({"dudosos": 1} if motivo == "duda" else {})}
        luna = con(Luna(pide(("revisar_texto", {"texto": ORACION, "pide": "corregir", "pregunta": None})),
                        escribe("No vi nada claro que corregir.")), Revisar(crudo))
        salida = turno_de(charla(ORACION))
        assert [{k: v for k, v in x.items() if k != "revisado"} for x in salidas(luna.pedidos[1])] == \
            [{"sin_errores_seguros": True, "motivo": motivo}]
        assert abierto(salida) is None and salida["politica"] == "no_tengo_soporte"


def prueba_no_se_pudo_revisar() -> None:
    luna = con(Luna(pide(("revisar_texto", {"texto": ORACION, "pide": "corregir", "pregunta": None})),
                    escribe("No pude revisarla ahora.")), Revisar({"no_se_pudo": True, "motivo": "Caida: x"}))
    salida = turno_de(charla(ORACION))
    assert [{k: v for k, v in x.items() if k != "revisado"} for x in salidas(luna.pedidos[1])] == [{"no_se_pudo": True}] \
        and abierto(salida) is None


def prueba_analizar_no_busca_errores() -> None:
    """Analizar es la tarea 18 (comprobar_tutor_analisis.py): aquí solo, que no pasa por la revisión de errores."""
    revisa = Revisar(hay_errores())
    con(Luna(pide(("revisar_texto", {"texto": ORACION, "pide": "analizar", "pregunta": "¿cuál es el sujeto?"})),
             escribe("Veamos.")), revisa)
    turno_de(charla(f"¿cuál es el sujeto de {ORACION}"))
    assert revisa.pedidos == []


def prueba_teoria_a_mitad_no_toca_la_mesa() -> None:
    prueba = con_trabajo()
    luna = con(Luna(pide(("buscar_manual", {"duda": "¿Qué es un sustantivo?"})), escribe("Un sustantivo es…")))
    salida = turno_de(charla(*HABLA, "oye, ¿qué es un sustantivo?"), prueba)
    nueva = salida["prueba"]["tutor"]
    assert nueva["abierto"] == prueba["tutor"]["abierto"] and nueva["pausa"] == prueba["tutor"]["pausa"]
    # Revisión R1: cada turno con trabajo deja en `antes` la mesa de su inicio, aunque no cambie nada (desde la 15,
    # con su propio `antes` de un nivel).
    assert nueva["antes"] == {"abierto": prueba["tutor"]["abierto"], "pausa": [],
                              "antes": {"abierto": None, "pausa": []}}
    assert salida["politica"] == "explicar" and salida["texto"].endswith("(p. 20).")
    assert len(luna.pedidos) == 2


def prueba_una_palabra_correcta() -> None:
    objeto = Objeto()
    luna = con(Luna(pide(("comprobar_respuesta", {"respuesta": "compré"})),
                    escribe("¡Exacto! «compré» lleva tilde porque es aguda y termina en vocal.")), objeto=objeto)
    salida = turno_de(charla(*HABLA, "compré"), con_trabajo())
    assert salidas(luna.pedidos[1]) == [{"resultado": "corrige", "razon": "ninguna", "siguiente": "terminado",
                                         "regla": PUNTO["cita"]}]   # fondo: el acierto trae su regla
    assert abierto(salida)["puntos"][0]["estado"] == "resuelto"
    assert salida["politica"] == "felicitar" and salida["texto"].startswith("¡Exacto! «compré»")
    assert len(luna.pedidos) == 2 and objeto.veces["comparar"] == 0, "decide el código; la mirada ve la mesa final"
    assert salida["texto"].endswith("(p. 12).")


def prueba_una_palabra_sin_tilde_es_encontrar() -> None:
    luna = con(Luna(pide(("comprobar_respuesta", {"respuesta": "compre"})), escribe("¡Esa es! ¿Cómo la escribirías?")))
    salida = turno_de(charla(*HABLA, "compre"), con_trabajo())
    resultado = salidas(luna.pedidos[1])[0]
    assert resultado["resultado"] == "encuentra" and resultado["siguiente"]["nivel"] == 1
    punto = abierto(salida)["puntos"][0]
    assert punto["estado"] == "encontrado" and punto["ayudas"] == 1 and punto["fallos"] == 0
    assert salida["politica"] == "pista"


def prueba_dos_fallos_llega_la_solucion() -> None:
    con(Luna(pide(("comprobar_respuesta", {"respuesta": "creo que va con mayúscula"})), escribe("Casi. Mira la regla.")),
        objeto=Objeto("no"))
    primera = turno_de(charla(*HABLA, "creo que va con mayúscula"), con_trabajo())
    assert abierto(primera)["puntos"][0]["fallos"] == 1 and primera["politica"] == "pista"
    luna = con(Luna(pide(("comprobar_respuesta", {"respuesta": "entonces va con punto al final"})),
                    escribe("Se escribe compré, con tilde, porque es aguda terminada en vocal. ¿Me lo cuentas tú?")),
               objeto=Objeto("no"))
    segunda = turno_de(charla(*HABLA, "creo que va con mayúscula", "Casi.", "entonces va con punto al final"),
                       primera["prueba"])
    resultado = salidas(luna.pedidos[1])[0]
    assert resultado["resultado"] == "no" and resultado["siguiente"]["nivel"] == "solucion"
    ayuda = resultado["siguiente"]
    assert ayuda["correccion"] == "compré" and ayuda["pagina"] == 12 and ayuda["por_que"] and ayuda["regla"]
    assert abierto(segunda)["puntos"][0]["estado"] == "explicado"
    assert segunda["politica"] == "explicar_solucion" and "compré" in segunda["texto"], "la solución ya se puede decir"
    assert len(luna.pedidos) == 2


def prueba_dos_veces_la_misma_ayuda() -> None:
    luna = con(Luna(pide(("siguiente_ayuda", {"motivo": "se_trabo"}), ("siguiente_ayuda", {"motivo": "se_trabo"})),
                    pide(("siguiente_ayuda", {"motivo": "pide_respuesta"})), escribe("Mira la regla.")))
    salida = turno_de(charla(*HABLA, "no sé"), con_trabajo())
    niveles = [s["nivel"] for s in salidas(luna.pedidos[-1])]
    assert niveles == [2, 2, 2], niveles
    assert abierto(salida)["puntos"][0]["ayudas"] == 2 and salida["politica"] == "pista"


def prueba_dos_comprobaciones_un_fallo() -> None:
    luna = con(Luna(pide(("comprobar_respuesta", {"respuesta": "va con mayúscula"}),
                         ("comprobar_respuesta", {"respuesta": "o con punto"})), escribe("Ninguna de las dos.")),
               objeto=Objeto("no"))
    salida = turno_de(charla(*HABLA, "va con mayúscula o con punto"), con_trabajo())
    assert abierto(salida)["puntos"][0]["fallos"] == 1 and abierto(salida)["puntos"][0]["ayudas"] == 2
    assert [s["siguiente"]["nivel"] for s in salidas(luna.pedidos[1])] == [2, 2]


def prueba_trabarse_tres_veces() -> None:
    prueba, niveles = con_trabajo(), []
    for i in range(3):
        luna = con(Luna(pide(("siguiente_ayuda", {"motivo": "se_trabo"})), escribe("Vamos de a poco.")))
        prueba = turno_de(charla(*HABLA, f"ni idea {i}"), prueba)["prueba"]
        niveles.append(salidas(luna.pedidos[1])[0]["nivel"])
    assert niveles == [2, 3, "solucion"], niveles
    assert prueba["tutor"]["abierto"]["puntos"][0]["estado"] == "explicado"


def prueba_luna_no_elige_el_nivel() -> None:
    luna = con(Luna(pide(("siguiente_ayuda", {"motivo": "se_trabo", "nivel": "solucion"})), escribe("Mira.")))
    turno_de(charla(*HABLA, "no sé"), con_trabajo())
    assert salidas(luna.pedidos[1])[0]["nivel"] == 2
    luna = con(Luna(pide(("siguiente_ayuda", {"motivo": "dame todo"})), escribe("Mira.")))
    salida = turno_de(charla(*HABLA, "no sé"), con_trabajo())
    assert "aviso" in salidas(luna.pedidos[1])[0] and abierto(salida)["puntos"][0]["ayudas"] == 1


def prueba_sin_trabajo_no_hay_ayuda() -> None:
    luna = con(Luna(pide(("siguiente_ayuda", {"motivo": "se_trabo"})), escribe("¿Con qué te ayudo?")))
    salida = turno_de(charla("no sé"))
    assert "aviso" in salidas(luna.pedidos[1])[0] and abierto(salida) is None


def prueba_la_mirada_ve_el_texto_nuevo() -> None:
    luna = con(Luna(pide(("revisar_texto", {"texto": ORACION, "pide": "corregir", "pregunta": None})),
                    escribe("Debe decir compré. ¿Ves?"), escribe("Fíjate en la palabra de la acción. ¿Qué le falta?")))
    salida = turno_de(charla(ORACION))
    assert len(luna.pedidos) == 3 and salida["texto"].startswith("Fíjate"), "el punto nuevo cuenta como pendiente"


def prueba_mismo_texto_dos_veces_una_revision() -> None:
    revisa = Revisar(hay_errores())
    luna = con(Luna(pide(("revisar_texto", {"texto": ORACION, "pide": "corregir", "pregunta": None}),
                         ("revisar_texto", {"texto": ORACION, "pide": "corregir", "pregunta": None})), escribe("Mira.")),
               revisa)
    salida = turno_de(charla(ORACION))
    assert len(revisa.pedidos) == 1 and salidas(luna.pedidos[1])[0] == salidas(luna.pedidos[1])[1]
    assert salida["prueba"]["tutor"]["pausa"] == [], "no abre dos veces el mismo trabajo"


def prueba_texto_nuevo_deja_el_anterior_en_pausa() -> None:
    otra = "Los niño juegan."
    punto = {**PUNTO, "tipo": "concordancia", "tema": "sustantivo", "inicio": 4, "fin": 8, "fragmento": "niño",
             "correccion": "niños", "cita": "El sustantivo concuerda.", "pagina": 20}
    con(Luna(pide(("revisar_texto", {"texto": otra, "pide": "corregir", "pregunta": None})), escribe("Mira.")),
        Revisar(hay_errores(punto)))
    salida = turno_de(charla(*HABLA, f"y esta? {otra}"), con_trabajo())
    tutor = salida["prueba"]["tutor"]
    assert tutor["abierto"]["texto"] == otra and [t["id"] for t in tutor["pausa"]] == ["t1"]
    assert tutor["antes"]["abierto"]["id"] == "t1", "deshacer vuelve al trabajo de antes"


def prueba_fallo_del_modelo_deja_la_mesa() -> None:
    prueba = con_trabajo()
    # Tarea 21: Luna tiene un segundo intento; aquí cae también.
    con(Luna(pide(("siguiente_ayuda", {"motivo": "se_trabo"})), modelo.Caida("x"), modelo.Caida("x")))
    salida = turno_de(charla(*HABLA, "no sé"), prueba)
    # Tarea 15: la mesa queda como estaba, con su inicio en `antes` para poder regenerar el turno caído.
    assert salida["prueba"]["tutor"] == mesa.recordar_antes(prueba["tutor"])
    assert salida["texto"].startswith(turno.FRASE_FALLO)


def prueba_sin_herramientas_conversa() -> None:
    con(Luna(escribe("¡Hola!")))
    salida = turno_de(charla("hola"), con_trabajo())
    assert salida["politica"] == "conversar" and salida["texto"].endswith("Fuente: ninguna.")


# --- Al azar: nada se adelanta ---------------------------------------------------------------------------------

def _fuera_de_solucion(valor) -> list:
    """Claves prohibidas y la corrección, en todo lo que no esté dentro de una ayuda de nivel solución."""
    if isinstance(valor, dict):
        if valor.get("nivel") == "solucion":
            return []
        if valor.get("resultado") == "corrige":   # fondo: la regla de lo que acaba de corregir ya no adelanta nada
            valor = {k: v for k, v in valor.items() if k != "regla"}
        malas = [k for k in valor if k in PROHIBIDOS]
        return malas + [m for v in valor.values() for m in _fuera_de_solucion(v)]
    if isinstance(valor, list):
        return [m for v in valor for m in _fuera_de_solucion(v)]
    return ["compré"] if isinstance(valor, str) and "compré" in valor else []


def _llamada(azar: random.Random):
    return azar.choice([
        ("revisar_texto", {"texto": ORACION, "pide": "corregir", "pregunta": None}),
        ("revisar_texto", {"texto": ORACION, "pide": azar.choice(["analizar", "otra"]), "pregunta": "x"}),
        ("comprobar_respuesta", {"respuesta": azar.choice(["compre", "compré", "comprê", "no sé", "va con punto", ""])}),
        ("siguiente_ayuda", {"motivo": azar.choice(["se_trabo", "pide_respuesta", "otro"])}),
        ("buscar_manual", {"duda": "¿Qué es una palabra aguda?"}),
        ("dar_ejercicio", {"tema": "tildes"}),
    ])


def prueba_misma_oracion_otro_turno_no_reinicia() -> None:
    revisa = Revisar(hay_errores())
    con(Luna(pide(("revisar_texto", {"texto": ORACION, "pide": "corregir", "pregunta": None})), escribe("Mira.")),
        revisa)
    prueba = con_trabajo(fallos=1, ayudas=2)
    salida = turno_de(charla(*HABLA, f"otra vez: {ORACION}"), prueba)
    assert revisa.pedidos == [], "ya está en la mesa: no se revisa de nuevo"
    punto = abierto(salida)["puntos"][0]
    assert (punto["ayudas"], punto["fallos"]) == (2, 1) and abierto(salida)["id"] == "t1"


def prueba_corrige_uno_en_pausa_y_lo_retoma() -> None:
    otra = "Los niño juegan."
    dos = [PUNTO, {**PUNTO, "n": 2, "inicio": 16, "fin": 21, "fragmento": "tienda", "correccion": "tiénda"}]
    tutor = mesa.abrir_trabajo(mesa.vacia(), {"id": "t1", "clase": "texto", "texto": ORACION,
                                              "puntos": [{**p, "ayudas": 1 if p["n"] == 1 else 0} for p in dos]})
    tutor = mesa.abrir_trabajo(tutor, {"id": "t2", "clase": "texto", "texto": otra, "puntos": [
        {**PUNTO, "inicio": 4, "fin": 8, "fragmento": "niño", "correccion": "niños", "ayudas": 1}]})
    luna = con(Luna(pide(("comprobar_respuesta", {"respuesta": "compré"})), escribe("¡Bien!")))
    salida = turno_de(charla(ORACION, "Mira.", otra, "Mira.", "compré"), {"tutor": mesa.guardar(tutor)})
    nueva = salida["prueba"]["tutor"]
    assert nueva["abierto"]["id"] == "t1" and [t["id"] for t in nueva["pausa"]] == ["t2"]
    assert [p["estado"] for p in nueva["abierto"]["puntos"]] == ["resuelto", "pendiente"]
    assert salidas(luna.pedidos[1])[0]["siguiente"]["nivel"] == 1 and salida["politica"] == "felicitar"


def prueba_al_azar_nada_se_adelanta() -> None:
    azar, niveles = random.Random(14), set()
    for _ in range(150):
        prueba = {}
        for _ in range(azar.randint(1, 6)):
            vueltas = [pide(*[_llamada(azar) for _ in range(azar.randint(1, 3))]) for _ in range(azar.randint(1, 3))]
            luna = con(Luna(*vueltas, escribe("Sigamos.")), objeto=Objeto(azar.choice(["no", "parcial", "no_responde"])))
            salida = turno_de(charla(ORACION), prueba)
            for pedido in luna.pedidos[1:]:
                for resultado in salidas(pedido):
                    assert not _fuera_de_solucion(resultado), resultado
                    if not isinstance(resultado, dict):
                        continue   # páginas de buscar_manual
                    ayuda = resultado.get("ayuda") or resultado.get("siguiente") or resultado
                    niveles.add(ayuda.get("nivel") if isinstance(ayuda, dict) else ayuda)
            prueba = salida["prueba"]
            for p in (prueba["tutor"]["abierto"] or {"puntos": []})["puntos"]:
                assert 0 <= p["ayudas"] <= 3 and 0 <= p["fallos"] <= 2
    assert {1, 2, 3, "solucion", "terminado"} <= niveles, niveles


def prueba_revisar_dice_cuantos_errores_sin_decir_cuales() -> None:
    """29/12: con dos tildes, Luna dijo «un detalle de tilde» porque la herramienta no decía cuántos."""
    from tutor import herramientas_texto as X
    salida = X._cuantos([{"tipo": "tilde", "correccion": "mamá"}, {"tipo": "tilde", "correccion": "cocinó"},
                         {"tipo": "signo", "correccion": "pollo."}])
    assert salida == {"total": 3, "por_tipo": {"tilde": 2, "signo": 1}}, salida
    assert "mamá" not in str(salida) and "cocinó" not in str(salida)


if __name__ == "__main__":
    pruebas = [v for k, v in sorted(globals().items()) if k.startswith("prueba_")]
    for prueba in pruebas:
        prueba()
        print("ok", prueba.__name__)
    print(f"{len(pruebas)} pruebas de la tarea 14")

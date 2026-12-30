#!/usr/bin/env python3
"""Tarea 06 de la versión nueva (tutor): Luna conversa y busca en el manual, sin red.

Luna y el manual son dobles: modelo.vuelta devuelve vueltas escritas de antemano y guarda lo que recibió;
manual.buscar devuelve páginas fijas. Se comprueba el orden de lo que recibe Luna, las vueltas, la línea Fuente,
la política que sale de las herramientas, lo anotado en la mesa y que un fallo deja una respuesta honesta.
"""
import json
import os
import re
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("PLUMA_SIN_RED", "1")
MATERIAL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(MATERIAL))

import numpy as np  # noqa: E402

import config  # noqa: E402
import error_proveedor  # noqa: E402
import proveedor_openai as PO  # noqa: E402
import responder_pluma as RP  # noqa: E402
from tutor import manual, mesa, modelo, traza, turno  # noqa: E402

BUSCAR_REAL = manual.buscar

PROMPT = MATERIAL / "tutor" / "prompts" / "eduka.txt"
PAGINA_13 = {"id": "m:p13", "pagina": 13, "titulo": "El hiato", "texto": "Hay hiato cuando…", "tipo": "teoria",
             "parecido": 0.71}
PAGINA_14 = {"id": "m:p14", "pagina": 14, "titulo": "Tildes en el hiato", "texto": "Se tilda la vocal…",
             "tipo": "teoria", "parecido": 0.66}


def escribe(texto):
    return modelo.Respuesta(texto=texto, items=[{"type": "message", "role": "assistant",
                                                  "content": [{"type": "output_text", "text": texto}]}])


def pide(nombre, args, call_id="c1"):
    item = {"type": "function_call", "name": nombre, "arguments": json.dumps(args), "call_id": call_id}
    return modelo.Respuesta(llamadas=[{"nombre": nombre, "args": args, "id": call_id}], items=[item])


class Luna:
    """Doble de modelo.vuelta: guarda cada pedido y devuelve las vueltas en orden (o lanza un fallo)."""

    def __init__(self, *vueltas):
        self.vueltas, self.pedidos = list(vueltas), []

    def __call__(self, instrucciones, entrada, herramientas=None, **opciones):
        self.pedidos.append({"instrucciones": instrucciones, "entrada": json.loads(json.dumps(entrada)),
                             "herramientas": herramientas, "opciones": opciones})
        vuelta = self.vueltas.pop(0) if len(self.vueltas) > 1 else self.vueltas[0]
        if isinstance(vuelta, Exception):
            raise vuelta
        return vuelta


class Manual:
    def __init__(self, respuesta):
        self.respuesta, self.dudas = respuesta, []

    def __call__(self, duda):
        self.dudas.append(duda)
        if isinstance(self.respuesta, Exception):
            raise self.respuesta
        return self.respuesta


def con(luna, buscar=None):
    config.FLUJO = "tutor"
    modelo.vuelta = luna
    manual.buscar = buscar or Manual({"encontrado": True, "paginas": [PAGINA_13]})
    return luna


def charla(*textos):
    roles = ["user", "assistant"]
    return [{"role": roles[i % 2], "content": t} for i, t in enumerate(textos)]


def fin(messages, prueba=None):
    eventos = list(turno.fluir({"messages": messages, "prueba": prueba or {}}))
    assert [e["tipo"] for e in eventos] == ["trozo", "fin"], eventos
    assert eventos[0]["texto"] == eventos[1]["texto"] and eventos[1]["estado"] == "ok"
    return eventos[1]


def salidas(pedido):
    return [json.loads(i["output"]) for i in pedido["entrada"] if i.get("type") == "function_call_output"]


def prueba_contesta_sin_herramientas() -> None:
    luna = con(Luna(escribe("¡Hola! Jaja, buena esa. ¿En qué te ayudo?")))
    salida = fin(charla("hola, ¿me cuentas un chiste?"))
    assert len(luna.pedidos) == 1, "una sola llamada"
    assert salida["texto"] == "¡Hola! Jaja, buena esa. ¿En qué te ayudo?\n\nFuente: ninguna."
    assert salida["politica"] == "conversar" and salida["pasajes"] == []
    assert salida["traza_pasajes"] == {"recuperados": [], "enviados": [], "citados": []}


def prueba_instrucciones_iguales_y_orden() -> None:
    luna = con(Luna(escribe("Claro.")))
    fin(charla("hola"))
    fin(charla("hola", "¡Hola!", "¿qué es un hiato?"))
    primero, segundo = luna.pedidos
    assert primero["instrucciones"] == segundo["instrucciones"] == PROMPT.read_text(encoding="utf-8")
    assert [h["name"] for h in primero["herramientas"]] == ["buscar_manual", "revisar_texto", "comprobar_respuesta",
                                                             "siguiente_ayuda", "deshacer", "dar_ejercicio",
                                                             "consultar_rae"], "las del plan, hasta la 21"
    entrada = segundo["entrada"]
    assert entrada[0] == {"role": "user", "content": "hola"} and entrada[1] == {"role": "assistant", "content": "¡Hola!"}
    assert "MESA" in entrada[2]["content"] and "No hay trabajo abierto." in entrada[2]["content"]
    assert entrada[3] == {"role": "user", "content": "¿qué es un hiato?"}, "el mensaje va al final"
    assert len(entrada) == 4


def prueba_herramienta_descrita_por_lo_que_hace() -> None:
    luna = con(Luna(escribe("Claro.")))
    fin(charla("hola"))
    buscar = luna.pedidos[0]["herramientas"][0]
    assert buscar["type"] == "function" and buscar["parameters"]["required"] == ["duda"]
    assert "manual" in buscar["description"] and "«" not in buscar["description"], "sin frases que la activen"


def prueba_pide_buscar() -> None:
    buscar = Manual({"encontrado": True, "paginas": [PAGINA_13, PAGINA_14]})
    luna = con(Luna(pide("buscar_manual", {"duda": "¿Qué es un hiato?"}), escribe("Un hiato es…")), buscar)
    salida = fin(charla("qué es un hiato"))
    assert len(luna.pedidos) == 2 and buscar.dudas == ["¿Qué es un hiato?"]
    segunda = luna.pedidos[1]
    assert segunda["entrada"][-2]["type"] == "function_call", "lleva lo que pidió en la primera"
    assert salidas(segunda) == [[{"pagina": 13, "titulo": "El hiato", "texto": "Hay hiato cuando…"},
                                 {"pagina": 14, "titulo": "Tildes en el hiato", "texto": "Se tilda la vocal…"}]]
    assert salida["texto"] == "Un hiato es…\n\nFuente: material del curso (p. 13, p. 14)."
    assert salida["politica"] == "explicar"
    assert salida["pasajes"] == [{"page": 13, "title": "El hiato"}, {"page": 14, "title": "Tildes en el hiato"}]
    for lista in ("recuperados", "enviados", "citados"):
        assert [p["page"] for p in salida["traza_pasajes"][lista]] == [13, 14], lista
    assert salida["prueba"]["tutor"]["explicado"] == [{"duda": "¿Qué es un hiato?", "paginas": [13, 14]}]


def prueba_una_pagina() -> None:
    con(Luna(pide("buscar_manual", {"duda": "¿Qué es un hiato?"}), escribe("Un hiato es…")))
    assert fin(charla("qué es un hiato"))["texto"].endswith("\n\nFuente: material del curso (p. 13).")


def prueba_no_encontrado() -> None:
    luna = con(Luna(pide("buscar_manual", {"duda": "¿Cómo se deriva una función?"}), escribe("Eso no es del curso.")),
               Manual({"encontrado": False}))
    salida = fin(charla("cómo derivo x al cuadrado"))
    assert salidas(luna.pedidos[1]) == [{"encontrado": False}]
    assert salida["texto"].endswith("Fuente: ninguna.") and salida["pasajes"] == []
    assert salida["politica"] == "no_tengo_soporte"
    assert salida["prueba"]["tutor"]["explicado"] == []


def prueba_pide_sin_parar() -> None:
    luna = con(Luna(pide("buscar_manual", {"duda": "¿Qué es un hiato?"}), pide("buscar_manual", {"duda": "otra"}),
                    pide("buscar_manual", {"duda": "y otra"}), escribe("Listo, te explico.")))
    salida = fin(charla("qué es un hiato"))
    assert len(luna.pedidos) == 4, "a la cuarta vuelta responde"
    assert all(p["herramientas"] for p in luna.pedidos[:3]) and not luna.pedidos[3]["herramientas"]
    assert salida["texto"].startswith("Listo, te explico.") and salida["texto"].endswith("(p. 13).")


def prueba_herramienta_que_no_existe() -> None:
    # consultar_rae existe desde la tarea 21: la que no existe es otra.
    luna = con(Luna(pide("traducir", {"palabra": "baul"}), escribe("Te cuento.")))
    salida = fin(charla("cómo se dice baul en inglés"))
    assert len(luna.pedidos) == 2
    aviso = salidas(luna.pedidos[1])[0]
    assert "buscar_manual" in json.dumps(aviso, ensure_ascii=False) and "traducir" in json.dumps(aviso, ensure_ascii=False)
    assert salida["politica"] == "conversar" and salida["texto"].endswith("Fuente: ninguna.")


def prueba_duda_vacia_no_es_busqueda() -> None:
    buscar = Manual({"encontrado": False})
    luna = con(Luna(pide("buscar_manual", {"duda": "  "}), escribe("¿Qué querías saber?")), buscar)
    salida = fin(charla("eso"))
    assert buscar.dudas == [] and "duda" in json.dumps(salidas(luna.pedidos[1])[0], ensure_ascii=False)
    assert salida["politica"] == "conversar"


def prueba_saludo_despues_de_explicar() -> None:
    con(Luna(pide("buscar_manual", {"duda": "¿Qué es un hiato?"}), escribe("Un hiato es…")))
    primero = fin(charla("qué es un hiato"))
    luna = con(Luna(escribe("¡De nada! ¿Seguimos?")))
    segundo = fin(charla("qué es un hiato", primero["texto"], "gracias jaja"), primero["prueba"])
    assert segundo["texto"].endswith("\n\nFuente: ninguna.") and segundo["pasajes"] == []
    assert segundo["politica"] == "conversar"
    anterior = luna.pedidos[0]["entrada"][1]
    assert anterior["role"] == "assistant" and "Fuente:" not in anterior["content"], "Luna no ve la línea del sistema"
    assert segundo["prueba"]["tutor"]["explicado"] == primero["prueba"]["tutor"]["explicado"]
    assert "¿Qué es un hiato?" in luna.pedidos[0]["entrada"][2]["content"], "la MESA dice qué ya se explicó"


def prueba_luna_no_pone_su_fuente() -> None:
    con(Luna(escribe("Hola.\n\nFuente: material del curso (p. 99).")))
    assert fin(charla("hola"))["texto"] == "Hola.\n\nFuente: ninguna."


def prueba_explicado_sin_repetir_y_con_tope() -> None:
    prueba = {}
    for i in [*range(8), 3]:
        con(Luna(pide("buscar_manual", {"duda": f"duda {i}"}), escribe("Te explico.")))
        prueba = fin(charla(f"pregunta {i}"), prueba)["prueba"]
    dudas = [e["duda"] for e in prueba["tutor"]["explicado"]]
    assert dudas == ["duda 2", "duda 4", "duda 5", "duda 6", "duda 7", "duda 3"], dudas


def prueba_fallo_del_modelo_responde_honesto() -> None:
    guardada = mesa.guardar({**mesa.vacia(), "explicado": [{"duda": "antes", "paginas": [9]}]})
    for fallo in (modelo.Caida("x"), modelo.SinTiempo("x"), modelo.Limite("x")):
        luna = con(Luna(fallo))
        salida = fin(charla("hola"), {"otra": 1, "tutor": guardada})
        # Tarea 21: si se cae o se le acaba el plazo, un segundo intento; un límite de uso no se reintenta.
        assert len(luna.pedidos) == (1 if isinstance(fallo, modelo.Limite) else 2), "Luna sí fue llamada"
        assert salida["texto"] == turno.FRASE_FALLO + "\n\nFuente: ninguna.", "la frase honesta sale por el fallo"
        assert salida["politica"] == "conversar" and salida["pasajes"] == []
        # Tarea 15: la mesa queda como estaba, con su inicio en `antes` para poder regenerar el turno caído.
        assert salida["prueba"] == {"otra": 1, "tutor": mesa.recordar_antes(guardada)}, "la mesa queda como estaba"


def prueba_fallo_despues_de_buscar() -> None:
    luna = con(Luna(pide("buscar_manual", {"duda": "¿Qué es un hiato?"}), modelo.SinTiempo("x")))
    salida = fin(charla("qué es un hiato"))
    assert len(luna.pedidos) == 3 and salida["texto"] == turno.FRASE_FALLO + "\n\nFuente: ninguna."   # tarea 21: 2.º intento
    assert salida["texto"].endswith("Fuente: ninguna.") and salida["pasajes"] == []
    assert salida["politica"] == "conversar" and salida["prueba"]["tutor"]["explicado"] == []


def prueba_indice_caido_responde_honesto() -> None:
    buscar = Manual(manual.IndiceCaido("sin índice"))
    luna = con(Luna(pide("buscar_manual", {"duda": "¿Qué es un hiato?"}), escribe("Ahora no pude consultar el material.")),
               buscar)
    salida = fin(charla("qué es un hiato"))
    # Tarea 21: la herramienta que falla le dice a Luna no_se_pudo (no {"encontrado": false}) y Luna lo cuenta.
    assert len(luna.pedidos) == 2 and buscar.dudas == ["¿Qué es un hiato?"]
    assert salidas(luna.pedidos[1]) == [{"no_se_pudo": True}], "no se inventa que el manual no lo trata"
    assert salida["texto"] == "Ahora no pude consultar el material.\n\nFuente: ninguna."
    assert salida["politica"] == "conversar" and salida["texto"].endswith("Fuente: ninguna.")


def prueba_ultima_vuelta_vacia_responde_honesto() -> None:
    luna = con(Luna(escribe("\n\nFuente: ninguna.")))
    salida = fin(charla("hola"))
    assert len(luna.pedidos) == 2 and salida["texto"] == turno.FRASE_FALLO + "\n\nFuente: ninguna."   # tarea 21


def _manual_doble() -> None:
    """El manual.buscar real sobre un índice pequeño; los embeddings, un doble de PO.embedir que falla."""
    config.CAMINO, config.PREFIJO_EMBED, config.PISO, config.PROVEEDOR = "dpr", False, "", "openai"
    corpus = {"m:p13": {"id": "m:p13", "page": 13, "title": "El hiato", "text": "Hay hiato cuando…"}}
    RP._indice = {"corpus": corpus, "passage_ids": ["m:p13"], "pmatrix": np.asarray([[1.0, 0.0]], dtype=np.float32),
                  "version_indice": "doble"}
    meta = Path(tempfile.mkdtemp()) / "embeddings-meta.json"
    meta.write_text(json.dumps({"modelo": config.MODELO_EMBED, "piso": 0.3}), encoding="utf-8")
    manual.META = meta


def prueba_embeddings_caidos_responden_honesto() -> None:
    _manual_doble()
    antes = PO.embedir
    for tipo in ("limite", "plazo", "red"):
        def embedir(*args, **opciones):
            raise error_proveedor.ErrorProveedor(f"falla de {tipo}", tipo)
        PO.embedir = embedir
        try:
            luna = con(Luna(pide("buscar_manual", {"duda": f"¿Qué es un hiato? ({tipo})"}),
                            escribe("No pude consultar el material.")), BUSCAR_REAL)
            salida = fin(charla("qué es un hiato"))
        finally:
            PO.embedir = antes
        # Tarea 21: Luna sigue, pero sabe que no se pudo buscar (no que el manual no lo trata).
        assert len(luna.pedidos) == 2 and salidas(luna.pedidos[1]) == [{"no_se_pudo": True}], tipo
        assert salida["texto"] == "No pude consultar el material.\n\nFuente: ninguna.", salida["texto"]
        assert salida["politica"] == "conversar" and salida["prueba"]["tutor"]["explicado"] == []


def prueba_citados_son_los_de_la_fuente() -> None:
    buscar = Manual({"encontrado": True, "paginas": [PAGINA_13, PAGINA_14]})
    con(Luna(pide("buscar_manual", {"duda": "¿Qué es un hiato?"}), escribe("Un hiato es…")), buscar)
    salida = fin(charla("qué es un hiato"))
    en_fuente = [int(n) for n in re.findall(r"p\. (\d+)", salida["texto"].rsplit("Fuente:", 1)[1])]
    assert [p["page"] for p in salida["traza_pasajes"]["citados"]] == en_fuente == [13, 14]
    assert [p["passage_id"] for p in salida["traza_pasajes"]["citados"]] == ["m:p13", "m:p14"]


def prueba_cada_herramienta_queda_en_la_traza() -> None:
    con(Luna(pide("buscar_manual", {"duda": "¿Qué es un hiato?"}), pide("dar_ejercicio", {"tema": "x"}),
             escribe("Un hiato es…")))
    anotados = []
    antes = traza.Turno.paso
    traza.Turno.paso = lambda self, h, p, d: anotados.append((h, p, d)) or antes(self, h, p, d)
    try:
        fin(charla("qué es un hiato"))
    finally:
        traza.Turno.paso = antes
    assert [a[0] for a in anotados] == ["buscar_manual", "dar_ejercicio"], anotados
    assert anotados[0][1] == {"duda": "¿Qué es un hiato?"} and anotados[0][2][0]["pagina"] == 13


def prueba_tutor_no_importa_motores_viejos() -> None:
    viejos = ("agente", "flujo", "revision", "respaldo", "juez", "entender", "comprension", "detector", "dos_pasos",
              "tabla_turno", "filtro_salida")
    for archivo in (MATERIAL / "tutor").glob("*.py"):
        for linea in archivo.read_text(encoding="utf-8").splitlines():
            palabras = linea.replace(",", " ").split()
            if palabras[:1] in (["import"], ["from"]):
                assert not set(palabras[1:]) & set(viejos), (archivo.name, linea)


if __name__ == "__main__":
    pruebas = [v for k, v in sorted(globals().items()) if k.startswith("prueba_")]
    for prueba in pruebas:
        prueba()
        print("ok", prueba.__name__)
    print(f"{len(pruebas)} pruebas de la tarea 06")

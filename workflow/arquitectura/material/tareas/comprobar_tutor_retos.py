#!/usr/bin/env python3
"""Tarea 19 de la versión nueva (tutor): dar un ejercicio del banco y corregirlo con su clave, sin red.

El banco es un doble con ejercicios INVENTADOS (el banco real sale de los solucionarios, que no van al repositorio).
Luna, la IA de comprobar y la mirada son dobles. Se comprueban los ejemplos de la tarea: pide tildes y recibe uno de
acentuación; pide otro y recibe uno distinto; la mesa guardada no tiene la clave; banco caído o tema vacío da
`no_hay`; responder bien corrige comparando con la clave. Además: sin tema reconocible se prefieren los temas ya
vistos, la clave que no se puede buscar al comprobar no inventa un resultado, y la mirada ve la clave del reto.
"""
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("PLUMA_SIN_RED", "1")
MATERIAL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(MATERIAL))

import config  # noqa: E402
import ejercicios  # noqa: E402
from tutor import herramientas, mesa, modelo, retos, turno  # noqa: E402

# Ejercicios inventados para la prueba: no son del banco del curso.
CRUDOS = {
    "acentuacion": [
        {"formato": "texto", "enunciado": "Escribe la palabra con su tilde.", "texto": "camion",
         "campos": [{"etiqueta": "Palabra"}], "soluciones": [{"0": "camión"}], "explicacion": "Aguda terminada en n."},
        {"formato": "texto", "enunciado": "Escribe la palabra con su tilde.", "texto": "cancion",
         "campos": [{"etiqueta": "Palabra"}], "soluciones": [{"0": "canción"}], "explicacion": "Aguda terminada en n."},
    ],
    "coma": [
        {"formato": "eleccion", "enunciado": "¿Qué oración lleva bien la coma?", "texto": "",
         "campos": [{"etiqueta": "Elige una", "opciones": ["Ana, ven acá.", "Ana ven, acá."]}],
         "soluciones": [{"0": "Ana, ven acá."}], "explicacion": "El vocativo va entre comas."},
    ],
    "correo": [   # un tema que el 13/2/2027 todavía no se vio
        {"formato": "eleccion", "enunciado": "¿Cómo se saluda en un correo formal?", "texto": "",
         "campos": [{"etiqueta": "Elige una", "opciones": ["Estimada profesora:", "Holi profe"]}],
         "soluciones": [{"0": "Estimada profesora:"}], "explicacion": "Saludo formal con dos puntos."},
    ],
}
CLAVES = ("camión", "canción", "Ana, ven acá", "Vocativo", "Aguda terminada", "Estimada profesora:")


class Banco:
    """Doble de quiz_practico.banco_aprobado: ejercicios inventados, ya preparados como los del banco."""

    def __init__(self, crudos=None, caido=False):
        self.crudos, self.caido, self.pedidos = CRUDOS if crudos is None else crudos, caido, []

    def __call__(self, tema):
        self.pedidos.append(tema)
        if self.caido:
            raise OSError("banco caído")
        return [i for c in self.crudos.get(tema, []) if (i := ejercicios.preparar(c, tema))]


def escribe(texto):
    return modelo.Respuesta(texto=texto, items=[{"type": "message", "role": "assistant",
                                                  "content": [{"type": "output_text", "text": texto}]}])


def pide(nombre, args):
    items = [{"type": "function_call", "name": nombre, "arguments": json.dumps(args), "call_id": "c0"}]
    return modelo.Respuesta(llamadas=[{"nombre": nombre, "args": args, "id": "c0"}], items=items)


class Luna:
    def __init__(self, *vueltas):
        self.vueltas, self.pedidos = list(vueltas), []

    def __call__(self, instrucciones, entrada, herramientas=None, **opciones):
        self.pedidos.append({"entrada": json.loads(json.dumps(entrada)), "herramientas": herramientas})
        return self.vueltas.pop(0)


class Objeto:
    """Doble de modelo.objeto: «comparar» devuelve lo pedido y guarda lo que leyó; «mirada» nunca ve nada."""

    def __init__(self, resultado="no"):
        self.resultado, self.leidos = resultado, []

    def __call__(self, instrucciones, entrada, nombre, esquema, **opciones):
        if nombre == "comparar":
            self.leidos.append(entrada[0]["content"])
            return {"resultado": self.resultado, "razon": "ninguna", "porque": ""}
        return {"revela": False, "parte": ""}


def con(luna, banco=None, objeto=None):
    config.FLUJO = "tutor"
    modelo.vuelta = luna
    modelo.objeto = objeto or Objeto()
    retos.banco = banco or Banco()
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


def sin_clave(valor, nombre):
    texto = json.dumps(valor, ensure_ascii=False)
    for clave in CLAVES:
        if clave != "Estimada profesora:" or "Holi profe" not in texto:   # una opción a la vista no es la clave
            assert clave.lower() not in texto.lower(), (nombre, clave, texto)


def dar(pedido="tildes", prueba=None, banco=None):
    luna = con(Luna(pide("dar_ejercicio", {"tema": pedido}), escribe("Aquí va un ejercicio para ti.")), banco)
    salida = turno_de(charla(f"quiero practicar {pedido}"), prueba)
    return salidas(luna.pedidos[1])[0], salida


# --- Ejemplos de la tarea --------------------------------------------------------------------------------------

def prueba_pide_tildes_da_uno_de_acentuacion() -> None:
    dado, salida = dar("tildes")
    assert set(dado) == {"enunciado", "opciones"} and dado["opciones"] == [], dado
    assert "Escribe la palabra con su tilde." in dado["enunciado"], dado
    assert "camion" in dado["enunciado"] or "cancion" in dado["enunciado"], dado
    trabajo = salida["prueba"]["tutor"]["abierto"]
    assert trabajo["clase"] == "reto" and trabajo["tema"] == "acentuacion" and trabajo["reto_id"], trabajo
    assert trabajo["texto"] == dado["enunciado"], "la mesa guarda el enunciado que se mostró"
    assert salida["prueba"]["tutor"]["retos_vistos"] == [trabajo["reto_id"]]


def prueba_pide_otro_da_uno_distinto() -> None:
    _, primera = dar("tildes")
    dado, segunda = dar("tildes", primera["prueba"])
    uno, otro = primera["prueba"]["tutor"]["abierto"], segunda["prueba"]["tutor"]["abierto"]
    assert uno["reto_id"] != otro["reto_id"] and uno["texto"] != otro["texto"]
    assert segunda["prueba"]["tutor"]["retos_vistos"] == [uno["reto_id"], otro["reto_id"]]
    vacio, _ = dar("tildes", segunda["prueba"])
    assert vacio == {"no_hay": True}, "ya se dieron todos: no se repite ni se inventa"


def prueba_la_mesa_guardada_no_tiene_la_clave() -> None:
    dado, salida = dar("tildes")
    sin_clave(dado, "resultado de dar_ejercicio")
    sin_clave(salida["prueba"], "mesa guardada")
    coma, salida = dar("coma")
    assert coma["opciones"] == ["a) Ana, ven acá.", "b) Ana ven, acá."], coma
    assert all(p["correccion"] == "" and p["por_que"] == "" for p in salida["prueba"]["tutor"]["abierto"]["puntos"])


def prueba_banco_caido_o_tema_vacio() -> None:
    for banco in (Banco(caido=True), Banco(crudos={})):
        dado, salida = dar("tildes", banco=banco)
        assert dado == {"no_hay": True}, dado
        assert salida["prueba"]["tutor"]["abierto"] is None and salida["prueba"]["tutor"]["retos_vistos"] == []
    luna = con(Luna(pide("dar_ejercicio", {"tema": "verboides"}),
                    escribe("Todavía no tengo ejercicios de ese tema. ¿Me escribes una oración tuya y la vemos?")))
    salida = turno_de(charla("quiero practicar verboides"))
    assert salidas(luna.pedidos[1]) == [{"no_hay": True}]
    assert "oración tuya" in salida["texto"]


def _con_reto(pedido="tildes"):
    _, salida = dar(pedido, banco=Banco(crudos={"acentuacion": CRUDOS["acentuacion"][:1], "coma": CRUDOS["coma"]}))
    return salida["prueba"]


def prueba_responde_bien_corrige_con_la_clave() -> None:
    prueba, objeto = _con_reto(), Objeto("no")
    luna = con(Luna(pide("comprobar_respuesta", {"respuesta": "camión"}), escribe("¡Muy bien!")),
               Banco(crudos={"acentuacion": CRUDOS["acentuacion"][:1]}), objeto)
    salida = turno_de(charla("quiero practicar tildes", "Escribe la palabra con su tilde: camion", "camión"), prueba)
    dado = salidas(luna.pedidos[1])[0]
    assert dado["resultado"] == "corrige" and dado["siguiente"] == "terminado", dado
    assert objeto.leidos == [], "la clave decide por código: no se gasta la IA"
    assert salida["politica"] == "felicitar"
    assert salida["prueba"]["tutor"]["abierto"]["puntos"][0]["estado"] == "resuelto"
    sin_clave(salida["prueba"], "mesa tras corregir")


def prueba_responde_mal_y_luego_bien() -> None:
    prueba, objeto = _con_reto(), Objeto("no")
    luna = con(Luna(pide("comprobar_respuesta", {"respuesta": "camion"}), escribe("Casi. Mira la sílaba fuerte.")),
               Banco(crudos={"acentuacion": CRUDOS["acentuacion"][:1]}), objeto)
    salida = turno_de(charla("tildes", "Escribe la palabra con su tilde: camion", "camion"), prueba)
    dado = salidas(luna.pedidos[1])[0]
    assert dado["resultado"] == "no" and dado["siguiente"]["nivel"] in (1, 2), dado
    sin_clave(dado, "resultado de un fallo")
    assert len(objeto.leidos) == 1 and "camión" in objeto.leidos[0], "la IA compara con la clave buscada por id"
    sin_clave(salida["prueba"], "mesa tras fallar")
    assert salida["prueba"]["tutor"]["abierto"]["puntos"][0]["fallos"] == 1
    luna = con(Luna(pide("comprobar_respuesta", {"respuesta": "Camión."}), escribe("¡Eso es!")),
               Banco(crudos={"acentuacion": CRUDOS["acentuacion"][:1]}))
    salida = turno_de(charla("tildes", "…", "camion", "Casi.", "Camión."), salida["prueba"])
    assert salidas(luna.pedidos[1])[0]["resultado"] == "corrige"


def prueba_con_dos_fallos_la_solucion_trae_la_clave() -> None:
    prueba, banco = _con_reto(), Banco(crudos={"acentuacion": CRUDOS["acentuacion"][:1]})
    for respuesta in ("camion", "camíon"):
        luna = con(Luna(pide("comprobar_respuesta", {"respuesta": respuesta}), escribe("Veamos.")), banco, Objeto("no"))
        salida = turno_de(charla("tildes", "…", respuesta), prueba)
        prueba = salida["prueba"]
    dado = salidas(luna.pedidos[1])[0]
    assert dado["siguiente"]["nivel"] == "solucion" and dado["siguiente"]["correccion"] == "camión", dado
    assert dado["siguiente"]["por_que"] == "Aguda terminada en n."
    assert salida["politica"] == "explicar_solucion"
    sin_clave(salida["prueba"], "mesa tras la solución")


def prueba_eleccion_por_codigo() -> None:
    prueba, objeto = _con_reto("coma"), Objeto("corrige")
    luna = con(Luna(pide("comprobar_respuesta", {"respuesta": "Ana ven, acá."}), escribe("Mira de nuevo.")),
               Banco(crudos={"coma": CRUDOS["coma"]}), objeto)
    turno_de(charla("coma", "¿Qué oración lleva bien la coma?", "Ana ven, acá."), prueba)
    assert salidas(luna.pedidos[1])[0]["resultado"] == "no" and objeto.leidos == []


def prueba_clave_que_no_se_encuentra() -> None:
    prueba, objeto = _con_reto(), Objeto("corrige")
    luna = con(Luna(pide("comprobar_respuesta", {"respuesta": "camión"}), escribe("No pude revisarlo ahora.")),
               Banco(caido=True), objeto)
    salida = turno_de(charla("tildes", "…", "camión"), prueba)
    dado = salidas(luna.pedidos[1])[0]
    assert dado["resultado"] == "no_se_pudo" and objeto.leidos == [], dado
    assert salida["prueba"]["tutor"]["abierto"]["puntos"][0]["estado"] == "pendiente"


def prueba_prefiere_temas_vistos() -> None:
    dado, _ = dar("", banco=Banco(crudos={"correo": CRUDOS["correo"], "coma": CRUDOS["coma"]}))
    assert "coma" in dado["enunciado"], "sin tema nombrado, uno de un tema ya visto"
    for pedido in ("algo", "las lecturas del curso"):
        dado, _ = dar(pedido, banco=Banco(crudos={"correo": CRUDOS["correo"], "coma": CRUDOS["coma"]}))
        assert dado == {"no_hay": True}, (pedido, dado)   # nunca otro tema distinto del pedido
    dado, _ = dar("correo formal", banco=Banco(crudos={"correo": CRUDOS["correo"], "coma": CRUDOS["coma"]}))
    assert "correo" in dado["enunciado"], "si lo pide, se le da aunque no se haya visto"


def prueba_la_mirada_ve_la_clave() -> None:
    prueba = _con_reto()
    luna = con(Luna(escribe("Es camión, con tilde en la o."), escribe("Piensa dónde cae la fuerza de voz.")),
               Banco(crudos={"acentuacion": CRUDOS["acentuacion"][:1]}))
    salida = turno_de(charla("tildes", "Escribe la palabra con su tilde: camion", "dime la respuesta"), prueba)
    assert len(luna.pedidos) == 2 and "camión" not in salida["texto"], salida["texto"]
    sin_clave(salida["prueba"], "mesa tras mirar")
    assert herramientas.para_mirar(mesa.vacia()) == mesa.vacia()


CLASIFICAR = {"formato": "texto", "enunciado": "Escribe la palabra como corresponde y clasifícala.", "texto": "",
              "campos": [{"etiqueta": "pajaro"}], "soluciones": [{"0": "pájaro, esdrújula"}], "explicacion": "."}


def prueba_el_enunciado_llega_completo_y_se_muestra() -> None:
    banco = Banco(crudos={"acentuacion": [CLASIFICAR]})
    dado, salida = dar("tildes", banco=banco)
    assert "clasifícala" in dado["enunciado"] and "pajaro" in dado["enunciado"], dado
    luna = con(Luna(pide("dar_ejercicio", {"tema": "tildes"}),
                    escribe("¡Vamos! Clasifica la palabra según su acento.")), banco)
    salida = turno_de(charla("quiero practicar tildes"))
    assert dado["enunciado"] in salida["texto"], "si Luna no lo mostró tal cual, va completo en su respuesta"
    assert salida["texto"].startswith("¡Vamos!")
    luna = con(Luna(pide("dar_ejercicio", {"tema": "tildes"}), escribe("Aquí va:\n\n" + dado["enunciado"])), banco)
    salida = turno_de(charla("quiero practicar tildes"))
    assert salida["texto"].count("pajaro") == 1, "si ya lo mostró, no se repite"
    definicion = next(d for d in herramientas.ofrecer() if d["name"] == "dar_ejercicio")
    assert "tal cual" in definicion["description"] and "completo" in definicion["description"]


def prueba_herramienta_ofrecida() -> None:
    nombres = [d["name"] for d in herramientas.ofrecer()]
    assert "dar_ejercicio" in nombres
    definicion = next(d for d in herramientas.ofrecer() if d["name"] == "dar_ejercicio")
    assert definicion["parameters"]["required"] == ["tema"]


def prueba_tema_de_lista_cerrada() -> None:
    """31/12: «quiero practicar tildacion» daba no_hay. Luna elige el tema de la lista (lo traduce ella); el código
    lo usa tal cual. Así ningún modo de escribir el tema depende de una lista de palabras."""
    definicion = next(d for d in herramientas.ofrecer() if d["name"] == "dar_ejercicio")
    lista = definicion["parameters"]["properties"]["tema"]["enum"]
    assert lista[0] == "" and set(lista[1:]) == set(ejercicios.TEMAS) - {"repaso"}, lista
    for tema in lista[1:]:
        assert tema in definicion["parameters"]["properties"]["tema"]["description"], tema
    con(Luna(pide("dar_ejercicio", {"tema": "acentuacion"}), escribe("Te dejo uno de tildes.")))
    salida = turno_de(charla("quiero practicar tildacion"))
    assert salida["prueba"]["tutor"]["abierto"]["tema"] == "acentuacion", salida["prueba"]["tutor"]
    assert salida["texto"].count("Escribe la palabra con su tilde.") == 1, "el ejercicio va una sola vez"


def prueba_luna_cita_el_ejercicio_con_otros_signos() -> None:
    """31/12: Luna lo citó entre comillas o cerró la consigna con dos puntos, y el código lo pegaba otra vez.
    Las comillas y el signo final no cuentan; los signos de adentro sí (en un ejercicio de comas son la pregunta)."""
    necesario = [{"completo": "X", "necesario": ["Indique el sujeto de la oración.", "Mi abuela recibirá una multa."]}]
    assert retos.falta_mostrar("Indique el sujeto de la oración: «Mi abuela recibirá una multa».", necesario) == []
    assert retos.falta_mostrar("a) Ana ven acá", [{"completo": "Y", "necesario": ["Ana, ven acá."]}]) == ["Y"]


if __name__ == "__main__":
    BANCO, OBJETO = retos.banco if hasattr(retos, "banco") else None, modelo.objeto
    pruebas = [v for k, v in sorted(globals().items()) if k.startswith("prueba_")]
    fallas = 0
    for prueba in pruebas:
        try:
            prueba()
            print("ok", prueba.__name__)
        except Exception as exc:  # noqa: BLE001
            fallas += 1
            print("FALLA", prueba.__name__, type(exc).__name__, exc)
    print(f"{len(pruebas) - fallas}/{len(pruebas)} pruebas de la tarea 19")
    sys.exit(1 if fallas else 0)

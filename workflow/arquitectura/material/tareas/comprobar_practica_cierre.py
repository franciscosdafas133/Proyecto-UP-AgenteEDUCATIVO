#!/usr/bin/env python3
"""Qué cierra un ejercicio de la práctica y qué no. Sin red: el juez es un guion.

El modelo da el veredicto y las partes; el código decide. Aquí se comprueba el código: qué hace con cada
veredicto, qué pasa si no llega y que una práctica empezada antes del cambio se puede terminar.
"""

import copy
import itertools
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import error_proveedor
import esquemas
import socratico as s

TODAVIA = "todavía no"
VEREDICTOS = ("correcta", "incompleta", "incorrecta", "no_evaluable")
BANCOS = {r.stem: json.loads(r.read_text(encoding="utf-8")) for r in sorted((s.BANCOS / "nivelacion-lenguaje").glob("*.json"))}


def juez(partes, veredicto, error=None):
    return lambda sistema, usuario: json.dumps({"partes": partes, "veredicto": veredicto, "error": error})


def responde(banco, texto, modelo, estado=None):
    estado, vista, evento = s.paso(banco, estado or s.nuevo_estado(), "responder", texto, generar_json=modelo)
    return estado, " ".join(m["texto"] for m in vista["mensajes"]), evento


def en(tema, caso=0, fase="principal"):
    """(banco, estado, ítem) en ese ejercicio."""
    estado = {**s.nuevo_estado(), "caso": caso, "fase": fase}
    return BANCOS[tema], estado, s.item_actual(BANCOS[tema], estado)


def ejercicios():
    for tema, banco in BANCOS.items():
        for caso, fase in itertools.product(range(len(banco["casos"])), ("principal", "comprobacion")):
            yield (f"{tema} {caso + 1} {fase}", *en(tema, caso, fase))
        yield (f"{tema} cierre", *en(tema, 0, "cierre"))


def sin_tipo(banco):
    viejo = copy.deepcopy(banco)
    for item in [*(i for c in viejo["casos"] for i in c.values()), viejo["cierre"]]:
        for parte in item["partes"]:
            del parte["tipo"]
    return viejo


def prueba_cada_parte_tiene_tipo():
    assert len(BANCOS) == 22
    for donde, _, _, item in ejercicios():
        tipos = [p.get("tipo") for p in item["partes"]]
        assert set(tipos) <= {"respuesta", "porque"} and "respuesta" in tipos, (donde, tipos)


def prueba_la_respuesta_sin_porque_cierra():
    """«y murió», «que contiene» y también elegir entre dos opciones: se cierra y EDÜKA pone el porqué."""
    for (tema, caso), texto in {("verboides", 0): "y murió", ("verboides", 1): "que contiene", ("adjetivo", 1): "no"}.items():
        banco, estado, item = en(tema, caso)
        for veredicto in ("correcta", "incompleta"):  # al faltar el porqué, el modelo puede decir cualquiera de los dos
            final, dicho, evento = responde(banco, texto, juez([True, False], veredicto), estado)
            assert evento["rama"] == "completa" and evento["resultado"] == "construida" and final["listo"], (texto, evento)
            assert dicho.startswith("Correcto") and f"La respuesta completa: {item['idea']}" in dicho, dicho


def prueba_la_oracion_bien_escrita_no_es_copia():
    """La oración corregida puede estar en el material: escribirla entera también es acertar."""
    banco, estado, item = en("verboides", 1)
    entera = "Ana ha encontrado un cofre que contiene antiguas fotografías"
    assert s.copia_material(entera, [item["frase"], item["pasaje"]])
    assert responde(banco, entera, juez([True, False], "correcta"), estado)[2]["rama"] == "completa"


def prueba_una_parte():
    """Falta una parte: «Vas bien, falta…» y solo eso. El porqué suelto es un avance, y no se le muestra la
    pregunta de la respuesta («¿cómo se reemplaza el gerundio usando un pronombre relativo…?»), que casi la dice."""
    banco, estado, item = en("sujeto")
    estado, dicho, evento = responde(banco, "buenos amigos", juez([True, False], "incompleta"), estado)
    assert evento["rama"] == "parcial" and dicho.startswith("Vas bien, falta") and item["partes"][1]["pregunta"] in dicho
    assert item["partes"][0]["pregunta"] not in dicho
    assert responde(banco, "amigos", juez([False, True], "correcta"), estado)[2]["rama"] == "completa"
    banco, estado, item = en("verboides")
    estado, dicho, evento = responde(banco, "gerundio de posterioridad", juez([False, True], "incompleta"), estado)
    assert evento["rama"] == "parcial" and dicho == "Ya tienes el porqué. Te falta: la respuesta a la pregunta.", dicho
    _, dicho, _ = responde(banco, "no sé", None, estado)
    assert dicho == "Ya tienes el porqué. Te falta: la respuesta a la pregunta.", dicho
    _, dicho, _ = responde(banco, "muriendo", juez([False, False], "incorrecta"), estado)
    assert dicho.startswith("Todavía no, pero ya tienes el porqué. Te doy una pista."), dicho
    # Con parte de la respuesta y el porqué, se repite solo la respuesta que dio.
    banco, estado, item = en("sujeto", 1)
    _, dicho, _ = responde(banco, "x", juez([True, False, True], "incorrecta"), estado)
    assert dicho.startswith(f"Todavía no, pero ya tienes: {item['partes'][0]['texto'].rstrip('.')}, y el porqué. "), dicho


def formas(texto):
    return {c.strip("«»\"“”'").strip(" .-").casefold() for c in s.FORMA_CITADA.findall(texto)}


def regalo(item, logradas, dicho):
    """Lo que el comentario no debe traer: el texto del porqué o de una respuesta que falta, o la forma que se pide."""
    dicho = dicho.casefold()
    dichas = " ".join(p["texto"] for p, ok in zip(item["partes"], logradas) if ok and p["tipo"] != "porque")
    visto = f"{item['pregunta']} {item['reformulacion']} {dichas}".casefold()
    for parte, ok in zip(item["partes"], logradas):
        entera = parte["texto"].rstrip(".").casefold()
        if (parte["tipo"] == "porque" or not ok) and entera not in visto and entera in dicho:
            return entera
    for forma in set().union(*(formas(p["texto"]) for p, ok in zip(item["partes"], logradas) if p["tipo"] != "porque" and not ok)):
        if forma and forma not in visto and re.search(rf"(?<!\w){re.escape(forma)}(?!\w)", dicho):
            return forma
    return None


def prueba_ningun_comentario_regala_ni_niega():
    """Todos los ejercicios, con cada combinación de lo ya logrado, lo logrado ahora y el veredicto."""
    comentarios = 0
    for donde, banco, inicio, item in ejercicios():
        cierre, total = inicio["fase"] == "cierre", len(item["partes"])
        errores = [None, *(e["id"] for e in item["errores"])]
        combinaciones = list(itertools.product([True, False], repeat=total))
        for previas in combinaciones:
            if not s._faltan(item, previas, cierre):
                continue
            for avance in ({}, {"nivel": 1, "parcial": 1}, {"nivel": 2, "parcial": 1, "alt": True, "errores": {"e1": 1}, "mejor": total}):
                estado = {**inicio, **avance, "logradas": list(previas)}
                pasos = [(partes, veredicto, error) for partes in combinaciones for veredicto in VEREDICTOS for error in errores]
                for caso in [None, *pasos]:
                    if caso is None:
                        partes, veredicto, error = (False,) * total, None, None
                        final, vista, _ = s.paso(banco, estado, "no_se")
                    else:
                        partes, veredicto, error = caso
                        final, vista, _ = s.paso(banco, estado, "responder", "x", generar_json=juez(list(partes), veredicto, error))
                    aqui = (donde, previas, avance, caso)
                    dicho = " ".join(m["texto"] for m in vista["mensajes"])
                    comentarios += 1
                    logradas = [a or b for a, b in zip(previas, partes)] if veredicto != "no_evaluable" else previas
                    completa = not s._faltan(item, logradas, cierre)
                    porques = [ok for p, ok in zip(item["partes"], logradas) if p["tipo"] == "porque"]
                    if "el motivo no es el que diste" in dicho:
                        assert veredicto == "incorrecta" and porques and not any(porques), (aqui, dicho)
                    # Sin porqué que errar, completar con una «incorrecta» lo ya logrado es contradecirse.
                    contradice = (veredicto == "incorrecta" and not error and not porques and completa
                                  and s._faltan(item, partes, cierre))
                    if contradice and not cierre:
                        assert not final["listo"] and final["logradas"] == list(partes), (aqui, "cerró una contradicción", dicho)
                    if final["listo"]:
                        continue
                    sin_pista = dicho.replace("si no sabes cómo empezar", "")  # aviso fijo; «si no» es la respuesta de nexos 1
                    assert not regalo(item, final["logradas"], sin_pista), (aqui, dicho)
                    if cierre:
                        continue
                    assert error or contradice or not completa, (aqui, "negó el acierto", dicho)
                    if not completa:
                        assert final["logradas"] == list(logradas), (aqui, "olvidó una parte")
                    if TODAVIA in dicho.lower():
                        for parte, ok in zip(item["partes"], final["logradas"]):
                            nombre = "el porqué" if parte["tipo"] == "porque" else parte["texto"].rstrip(".")
                            assert not ok or nombre in dicho, (aqui, "negó una parte", dicho)
    assert comentarios > 10_000, comentarios


def prueba_completa_la_parte_que_faltaba_con_otro_motivo():
    banco, estado, item = en("sujeto", 1)
    estado, _, _ = responde(banco, "negocios sin licencia", juez([True, False, False], "incompleta"), estado)
    texto = "indirecto, porque va al final"
    final, dicho, evento = responde(banco, texto, juez([False, True, False], "incorrecta"), estado)
    assert final["listo"] and (evento["rama"], evento["resultado"]) == ("otro_motivo", "construida"), evento
    assert dicho.startswith("Tu respuesta es correcta, pero el motivo no es el que diste.") and item["idea"] in dicho, dicho
    assert texto not in final["ideas"][-1]["texto"]
    # El error frecuente marcado no completa el ejercicio, ni en este mensaje ni en el siguiente.
    final, _, evento = responde(banco, texto, juez([False, True, False], "incorrecta", "e1"), estado)
    assert evento["rama"] == "error" and not final["listo"] and final["logradas"] == [True, False, False]
    # Si ya había dado el porqué, o el ejercicio no lo tiene, no se le objeta un motivo.
    banco, estado, _ = en("verboides")
    estado, _, _ = responde(banco, "posterioridad", juez([False, True], "incompleta"), estado)
    assert responde(banco, "y murió", juez([True, False], "incorrecta"), estado)[1].startswith("Correcto. ")
    banco, estado, _ = en("objetos", 2)
    assert responde(banco, "directo e indirecto", juez([True, True], "incorrecta"), estado)[1].startswith("Correcto. ")


def prueba_copiar_la_ayuda_4():
    """Se compara con la respuesta que el alumno vio, también si la idea está oculta y la respuesta es corta."""
    nunca = juez([], "correcta")  # si llegara al juez, su salida no serviría y la rama sería «no_evaluable»
    for donde, banco, estado, _ in ejercicios():
        if estado["fase"] == "cierre":
            continue
        for oculta in (False, True):
            banco = copy.deepcopy(banco)
            item = s.item_actual(banco, estado)
            item["ocultar_idea"] = oculta
            abierta = {**estado, "nivel": 4, "reescribir": True}
            vista = s.armar_vista(banco, abierta, [], None)["ayuda"]["texto"]
            for copia in (vista, re.sub(r"[«»\"'.]", "", vista)):
                assert responde(banco, copia, nunca, abierta)[2]["rama"] == "copia", (donde, oculta, copia)


def prueba_una_respuesta_vaga_recibe_la_reformulacion():
    for donde, banco, estado, item in ejercicios():
        if estado["fase"] == "cierre":
            continue
        _, vista, evento = s.paso(banco, estado, "responder", "creo que algo está mal",
                                  generar_json=juez([False] * len(item["partes"]), "incompleta"))
        dicho = " ".join(m["texto"] for m in vista["mensajes"])
        assert evento["rama"] == "vaga" and vista["alt"] == item["reformulacion"] and vista["nivel"] == 0, donde
        assert not any(p["pregunta"] in dicho for p in item["partes"]), (donde, dicho)


def prueba_acierta_con_otro_motivo():
    """«carácter, porque es esdrújula»: se reconoce la respuesta, se dice que el motivo es otro y se cierra."""
    banco, estado, item = en("acentuacion")
    texto = "carácter, porque es esdrújula"
    final, dicho, evento = responde(banco, texto, juez([True, False, False], "incorrecta"), estado)
    assert final["listo"] and (evento["rama"], evento["resultado"]) == ("otro_motivo", "construida"), evento
    assert dicho.startswith("Tu respuesta es correcta, pero el motivo no es el que diste.") and item["idea"] in dicho, dicho
    assert final["ideas"][-1]["texto"] == item["partes"][0]["texto"]  # «Lo que ya construiste» no guarda el motivo errado
    # Con un error frecuente marcado, diga lo que diga el veredicto: ayuda, sin acreditar partes.
    for veredicto in ("incorrecta", "correcta", "incompleta"):
        final, dicho, evento = responde(banco, texto, juez([True, False, False], veredicto, "e1"), estado)
        assert evento["rama"] == "error" and not final["listo"] and not any(final["logradas"]), evento
        assert dicho == f"Todavía no. {item['errores'][0]['repregunta']}", dicho
    # En el cierre el porqué cuenta: no cierra aunque el modelo marque todas las partes.
    banco, estado, item = en("adverbio", fase="cierre")
    for partes in ([True, False], [True, True]):
        final, dicho, evento = responde(banco, "una explicación", juez(partes, "incorrecta"), estado)
        assert evento["rama"] == "error" and not final["listo"], (partes, evento)
        assert dicho.startswith("Todavía no. Piensa en esto: ") and "Te falta algo" not in dicho, dicho


def prueba_incompleta_con_todo_logrado_cierra():
    """Las partes mandan sobre «incompleta»: si lo exigido está, no se pide nada más."""
    banco, estado, _ = en("circunstancial")
    assert responde(banco, "temprano, de tiempo", juez([True, True], "incompleta"), estado)[2]["rama"] == "completa"


def prueba_todavia_no_reconoce_lo_logrado():
    banco, estado, _ = en("circunstancial")
    _, dicho, _ = responde(banco, "temprano, de modo", juez([True, False], "incorrecta"), estado)
    assert dicho.startswith("Todavía no, pero ya tienes: El complemento circunstancial es 'temprano'. Te doy"), dicho


def prueba_idea_por_corregir_no_se_muestra():
    """Tarea 5.1: mientras la idea tenga un error de contenido, no sale al acertar, en la ayuda 4 ni para repasar."""
    assert not [donde for donde, _, _, item in ejercicios() if item.get("ocultar_idea")]  # las dos que había ya se corrigieron
    for tema, caso in (("letras", 1), ("pronombres", 2)):
        banco = copy.deepcopy(BANCOS[tema])
        estado = {**s.nuevo_estado(), "caso": caso, "fase": "comprobacion"}
        item = s.item_actual(banco, estado)
        item["ocultar_idea"] = True
        vistas = [s.paso(banco, estado, "responder", "bien", generar_json=juez([True] * len(item["partes"]), "correcta"))[1]]
        for _ in range(4):
            estado, vista, _ = s.paso(banco, estado, "ayuda")
            vistas.append(vista)
        assert vistas[-1]["ayuda"]["texto"] == s._respuesta(item)
        estado, vista, _ = s.paso(banco, estado, "saltar")
        assert item["idea"] not in json.dumps([vistas, vista, estado["ideas"]], ensure_ascii=False), tema


def prueba_ningun_aviso_se_repite_sin_fin():
    """El alumno reenvía lo mismo y el modelo dice siempre lo mismo: cada combinación avanza hasta una salida."""
    for tema in ("verboides", "circunstancial", "acentuacion"):
        for fase in ("principal", "cierre"):
            banco, inicio, item = en(tema, fase=fase)
            for partes in itertools.product([True, False], repeat=len(item["partes"])):
                for veredicto, error in itertools.product(VEREDICTOS, (None, item["errores"][0]["id"])):
                    estado, dichos = inicio, []
                    while not (estado["listo"] or estado["reescribir"]):
                        estado, dicho, _ = responde(banco, "lo mismo", juez(list(partes), veredicto, error), estado)
                        assert dicho not in dichos and dicho != s.SIN_REVISAR, (tema, fase, partes, veredicto, error, dicho)
                        dichos.append(dicho)


def prueba_lo_equivocado_no_cierra():
    for tema, texto in (("verboides", "muriendo"), ("articulo", "la aula"), ("acentuacion", "se debe escribir caracter, sin tilde")):
        banco, estado, item = en(tema)
        for error in (None, "e1"):
            final, dicho, evento = responde(banco, texto, juez([False] * len(item["partes"]), "incorrecta", error), estado)
            assert evento["rama"] == "error" and not final["listo"] and dicho.lower().startswith(TODAVIA), (texto, dicho)
            # Con el error conocido, primero su repregunta; si no, la ayuda que toca.
            assert final["nivel"] == (0 if error else 1), (texto, final["nivel"])


def prueba_el_error_frecuente_nunca_cierra():
    """Marque lo que marque el modelo en las partes, con el error frecuente o el veredicto «incorrecta» no se cierra."""
    for donde, banco, estado, item in ejercicios():
        for partes in itertools.product([True, False], repeat=len(item["partes"])):
            for veredicto, error in [*((v, item["errores"][0]["id"]) for v in VEREDICTOS), ("incorrecta", None)]:
                if error is None and not s._faltan(item, partes, estado["fase"] == "cierre") and estado["fase"] != "cierre":
                    continue  # acertó con otro motivo: prueba_acierta_con_otro_motivo
                final, _, evento = responde(banco, item["errores"][0]["texto"], juez(list(partes), veredicto, error), estado)
                assert not final["listo"] and evento["rama"] != "completa", (donde, partes, veredicto)


def prueba_todavia_no_solo_con_incorrecta():
    for donde, banco, estado, item in ejercicios():
        for partes in itertools.product([True, False], repeat=len(item["partes"])):
            for veredicto in VEREDICTOS:
                _, dicho, _ = responde(banco, "una respuesta", juez(list(partes), veredicto), estado)
                assert "Ajá" not in dicho
                cumple = not s._faltan(item, list(partes), estado["fase"] == "cierre")
                acierta = cumple and estado["fase"] != "cierre"  # con otro motivo; en el cierre el motivo cuenta
                assert (TODAVIA in dicho.lower()) == (veredicto == "incorrecta" and not acierta), (donde, veredicto, dicho)


def prueba_una_incorrecta_no_deja_resuelto_el_ejercicio():
    """Lo logrado en varios mensajes se suma, pero lo que faltaba no se completa con un error frecuente ni contradiciéndose."""
    for error in ("e1", None):
        banco, estado, _ = en("sujeto")
        estado, _, _ = responde(banco, "buenos amigos", juez([True, False], "incompleta"), estado)
        estado, _, evento = responde(banco, "los fines de semana, núcleo amigos", juez([False, True], "incorrecta", error), estado)
        assert evento["rama"] == "error" and not estado["listo"]
        assert responde(banco, "algo", juez([False, False], "incompleta"), estado)[2]["rama"] == "parcial"
    # «En ambas es directo» y luego «en ambas es indirecto»: se le reconoce solo lo que acertó ahora.
    banco, estado, item = en("objetos", 2)
    estado, _, _ = responde(banco, "en ambas es directo", juez([True, False], "incorrecta", "e1"), estado)
    estado, dicho, evento = responde(banco, "entonces en ambas es indirecto", juez([False, True], "incorrecta"), estado)
    assert evento["rama"] == "error" and not estado["listo"] and estado["logradas"] == [False, True], estado
    assert dicho.startswith(f"Todavía no, pero ya tienes: {item['partes'][1]['texto'].rstrip('.')}. "), dicho
    assert responde(banco, "en la primera es directo", juez([True, False], "incompleta"), estado)[2]["rama"] == "completa"


def prueba_en_el_cierre_cuenta_todo():
    banco, estado, _ = en("adverbio", fase="cierre")
    marcado = copy.deepcopy(banco)
    marcado["cierre"]["partes"][0]["tipo"] = "porque"  # la regla: en el cierre el porqué también cuenta
    final, dicho, _ = responde(marcado, "están muy contentas", juez([False, True], "incompleta"), estado)
    assert not final["listo"] and marcado["cierre"]["partes"][0]["pregunta"] in dicho
    assert responde(marcado, "es invariable: están muy contentas", juez([True, True], "correcta"), estado)[0]["listo"]


def lento(sistema, usuario):
    time.sleep(0.6)
    return json.dumps({"partes": [True, True], "veredicto": "correcta", "error": None})


def caido(sistema, usuario):
    raise error_proveedor.ErrorProveedor("caído")


def cortado(sistema, usuario):
    raise SystemExit("sin clave")


def prueba_sin_modelo_no_se_califica():
    """Apagado, caído, lento o con una salida inválida: ni cierra, ni cuenta el intento, ni dice que está mal."""
    invalida = json.dumps({"partes": [True, True], "error": None})  # sin veredicto
    plazo, s.PLAZO_CLASIFICAR_S = s.PLAZO_CLASIFICAR_S, 0.2
    try:
        modelos = {"apagado": None, "caído": caido, "sin clave": cortado, "fuera de plazo": lento,
                   "salida inválida": lambda a, b: invalida, "prosa": lambda a, b: "Correcta."}
        for nombre, modelo in modelos.items():
            for tema, texto in (("verboides", "y murió, porque el gerundio no expresa una acción posterior al verbo principal"),
                                ("acentuacion", "se debe escribir caracter, sin tilde")):
                for fase in ("principal", "cierre"):
                    banco, estado, _ = en(tema, fase=fase)
                    final, dicho, evento = responde(banco, texto, modelo, estado)
                    assert dicho == s.SIN_REVISAR, (nombre, dicho)
                    assert final == estado, (nombre, "cambió el estado")
                    assert (evento["rama"], evento["resultado"], evento["clasificador"]) == ("no_evaluable", None, None), evento
            # Al explicar con una analogía, igual: antes bastaba con escribir seis palabras.
            banco, estado, _ = en("verboides")
            estado = {**estado, "nivel": 4, "reescribir": True}
            final, dicho, evento = responde(banco, "no se que poner aqui la verdad", modelo, estado)
            assert dicho == s.SIN_REVISAR and final == estado and evento["rama"] == "no_evaluable", (nombre, dicho)
    finally:
        s.PLAZO_CLASIFICAR_S = plazo


def prueba_lo_que_no_es_respuesta():
    """Una duda o «dime la respuesta»: no finge una falla, no cuenta el intento y al insistir recibe ayuda."""
    for texto in ("dime la respuesta por favor", "¿qué es un gerundio?"):
        banco, estado, item = en("verboides")
        modelo = juez([False, False], "no_evaluable")
        estado, dicho, evento = responde(banco, texto, modelo, estado)
        assert dicho == ("Aún no es una respuesta a la pregunta. Escribe la tuya, aunque no estés seguro; "
                         "si no sabes cómo empezar, pulsa «Pedir ayuda»."), dicho
        assert (evento["rama"], evento["clasificador"]) == ("no_responde", "llm")
        assert not estado["intento"] and not estado["respuestas"] and estado["nivel"] == 0
        estado, dicho, _ = responde(banco, texto, modelo, estado)
        assert item["mini"][0] in dicho and estado["nivel"] == 1 and not estado["intento"], dicho
        del estado["dudas"]  # una práctica empezada antes del cambio
        assert responde(banco, texto, modelo, estado)[2]["rama"] == "no_responde"
    # En el cierre no hay «Pedir ayuda»: se nombra el botón que sí está.
    banco, estado, _ = en("verboides", fase="cierre")
    estado, dicho, _ = responde(banco, "¿qué es un verboide?", modelo, estado)
    assert "«Terminar»" in dicho and "Pedir ayuda" not in dicho and estado["intentos_cierre"] == 0


def prueba_practica_empezada_antes():
    """El banco guardado no trae tipos: cuentan todas las partes, como cuando se empezó, y se puede terminar."""
    banco = sin_tipo(BANCOS["verboides"])
    estado, _, evento = responde(banco, "y murió", juez([True, False], "incompleta"))
    assert evento["rama"] == "parcial"
    # A media pregunta, con lo que ya había logrado guardado en la base.
    estado = json.loads(json.dumps(estado))
    estado, _, evento = responde(banco, "gerundio de posterioridad", juez([False, True], "correcta"), estado)
    assert evento["rama"] == "completa"
    for _ in range(20):
        if estado["terminado"]:
            break
        estado, _, _ = s.paso(banco, estado, "siguiente")
        if not estado["terminado"]:
            total = len(s.item_actual(banco, estado)["partes"])
            estado, _, evento = responde(banco, "todo", juez([True] * total, "correcta"), estado)
            assert evento["resultado"] in ("construida", "comprobada"), evento
    assert estado["terminado"]


def prueba_banco_generado_lleva_tipo():
    item = copy.deepcopy(BANCOS["verboides"]["casos"][0]["principal"])
    fuentes = [{"page": 1, "title": "", "text": item["frase"]}]
    assert [p["tipo"] for p in s._armar(item, fuentes)["partes"]] == ["respuesta", "porque"]


def prueba_el_modelo_recibe_el_tipo_y_la_vista_no():
    pedidos = []

    def modelo(sistema, usuario, esquema=None):
        pedidos.append((usuario, esquema))
        return juez([False, True], "incompleta")(sistema, usuario)

    banco, estado, item = en("verboides")
    _, vista, _ = s.paso(banco, estado, "responder", "por la posterioridad", generar_json=modelo)
    usuario, (_, esquema) = pedidos[0]
    assert "1. [respuesta]" in usuario and "2. [porqué]" in usuario
    assert esquema["properties"]["veredicto"]["enum"] == list(VEREDICTOS)
    assert "veredicto" in esquemas.para_openai(esquema)["required"]
    crudo = json.dumps(vista, ensure_ascii=False)
    for clave in ('"partes"', '"claves"', '"idea"', '"porque"', '"respuesta"', '"veredicto"', item["idea"], item["partes"][0]["texto"]):
        assert clave not in crudo, clave


def main():
    pruebas = [f for nombre, f in globals().items() if nombre.startswith("prueba_")]
    for prueba in pruebas:
        prueba()
        print(f"✓ {prueba.__name__[7:].replace('_', ' ')}")
    print(f"comprobar_practica_cierre: ok ({len(pruebas)} pruebas)")


if __name__ == "__main__":
    main()

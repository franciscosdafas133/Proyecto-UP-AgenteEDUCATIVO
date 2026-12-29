#!/usr/bin/env python3
"""El tutor ayuda cuando le piden una pista, la solución o un significado. Sin red: el modelo, la RAE y la búsqueda son dobles.

1. Al regenerar, el turno parte de la memoria de antes: misma ayuda, misma guardia, y no cuenta dos veces.
2. Sin esa memoria, o con la de otro mensaje, todo funciona como antes.
3. El significado de una palabra es una consulta: RAE o, sin ella, el manual.
4. M2, M3, M4 y M7 de la auditoría 3 del manual 2027 (M1 está en comprobar_agente.py).
5. «X es aguda» se comprueba también con las palabras que el manual trae sin tilde en sus ejercicios.
"""
from __future__ import annotations

import json
import os
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ["PLUMA_SIN_RED"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import agente  # noqa: E402
import config  # noqa: E402
import entender  # noqa: E402
import responder_pluma as RP  # noqa: E402

CASOS = {c["id"]: c["mensajes"] for c in map(json.loads, (agente.RP.ROOT / "extraido/eval/conversaciones-v1.jsonl")
                                              .read_text(encoding="utf-8").splitlines())}
CONDOR = "Revisa si la tilde está bien en: El condor es el ave que vuela mas alto."
RECHAZO = "Ese tema no está en el material del curso."


def charla(*textos: str) -> list[dict]:
    """Alterna alumno y EDÜKA, empezando por el alumno."""
    return [{"role": "assistant" if n % 2 else "user", "content": t} for n, t in enumerate(textos)]


class Base(unittest.TestCase):
    def setUp(self):
        self.pedidos, self.busquedas, self.rae, self.pagina, self.revela = [], [], [], None, []
        self.comprobados, self.errores, self.eventos = [], [], []
        for objeto, nombre, doble in (
                (config, "JUEZ", False), (agente, "tildes_propuestas", lambda mensaje: []),
                (agente, "errores_del_caso", lambda caso: self.comprobados.append(caso) or self.errores), (agente, "buscar", self.buscar),
                (agente, "revela_solucion", lambda *a: (self.revela.pop(0) if self.revela else False, "")),
                (agente, "revisar", lambda *a, **k: {"revela": (r := agente.revela_solucion(*a[:4]))[0], "que": r[1],
                                                     "metodo_ok": True, "falla": ""})):
            parche = patch.object(objeto, nombre, doble)
            parche.start()
            self.addCleanup(parche.stop)

    def buscar(self, consulta, usados, en_ejercicio):
        self.busquedas.append(consulta)
        if self.pagina is None:
            return "Nada del manual se parece a esta búsqueda."
        p = next(v for v in RP.indice()["corpus"].values() if v["page"] == self.pagina)
        usados.append({"passage_id": p["id"], "page": p["page"], "title": p["title"], "text": p["text"], "score": 0.6})
        return agente._bloque(usados, 1)

    def turno(self, messages, accion, *textos, prueba=None, ejercicio="abierto", juicio="no_aplica", rae="", mas=()):
        """Un turno. Devuelve el evento final y todo lo que el modelo recibió del servidor."""
        registro = {"name": "registrar_turno", "id": "c1",
                    "args": {"lectura": "", "accion": accion, "ejercicio": ejercicio, "juicio": juicio}}
        rondas = [[{"functionCall": ll} for ll in (registro, *mas)], *([{"text": t}] if t else [] for t in textos or ("Mira tu caso.",))]
        self.pedidos = []

        def modelo(body):
            self.pedidos.append(json.dumps(body["contents"], ensure_ascii=False))
            yield from rondas.pop(0)
            yield {"fin": "STOP", "uso": {}}

        def consulta_rae(palabra):
            self.rae.append(palabra)
            return rae.get(palabra, "") if isinstance(rae, dict) else rae

        with patch.object(RP, "pedir_flujo", modelo), patch.object(RP, "consulta_rae", consulta_rae):
            eventos = list(agente.fluir({"messages": messages, "prueba": prueba if prueba is not None else {}}))
        self.assertEqual(rondas, [], "el modelo recibió menos pedidos que los del guion")
        self.eventos = eventos
        return eventos[-1], self.pedidos[1]


class Regenerar(Base):
    """Lo que hace la ruta del chat: guarda `prueba` tras cada turno y, al regenerar, manda solo `agente.antes`."""

    def jugar(self, pasos):
        """La charla turno a turno. Devuelve, por turno, (mensajes, acción, juicio, memoria guardada, política, nota)."""
        textos, prueba, salida = [], {}, []
        for texto, accion, juicio in pasos:
            textos.append(texto)
            fin, nota = self.turno(charla(*textos), accion, prueba=prueba, juicio=juicio)
            prueba = json.loads(json.dumps(fin["prueba"]))
            salida.append((charla(*textos), accion, juicio, prueba, fin["politica"], nota))
            textos.append(f"Mira tu caso ({len(textos)}).")
        return salida

    def regenerar(self, mensajes, accion, juicio, guardada, *textos):
        return self.turno(mensajes, accion, *textos, prueba={"agente_antes": json.loads(json.dumps(guardada["agente"]["antes"]))}, juicio=juicio)

    def test_cada_turno_regenerado_vuelve_a_su_etapa(self):
        ayuda = ("otra pista", "pide_ayuda", "no_aplica")
        abre = (CONDOR, "abre_ejercicio", "no_aplica")
        for pasos, politicas in (
                ([abre, ayuda, ayuda, ayuda], ["pista", "pista", "pista", "explicar_solucion"]),
                ([abre, ("ya dime la respuesta", "pide_solucion", "no_aplica")], ["pista", "pista"]),
                ([abre, ("creo que es ave", "responde_ejercicio", "incorrecta"), ("entonces es vuela", "responde_ejercicio", "incorrecta"),
                  ("porque es llana y acaba en r", "explica_con_sus_palabras", "correcta")], ["pista", "pista", "explicar_solucion", "felicitar"]),
                ([abre, ("cóndor y más llevan tilde", "responde_ejercicio", "correcta")], ["pista", "felicitar"]),
                ([abre, ("Corrige: «Ana vino ayer y trajo pan»", "abre_ejercicio", "no_aplica"), ayuda], ["pista"] * 3),
                # T16: insistir con una razón es un intento fallido; la primera vez, otra ayuda (no la solución).
                ([abre, ("eso está mal", "objeta", "no_aplica")], ["pista", "pista"])):
            turnos = self.jugar(pasos)
            self.assertEqual([t[4] for t in turnos], politicas)
            for mensajes, accion, juicio, guardada, politica, nota in turnos:
                for vez in (1, 2):
                    fin, otra = self.regenerar(mensajes, accion, juicio, guardada)
                    self.assertEqual((fin["politica"], otra), (politica, nota), (mensajes[-1], vez))
                    self.assertEqual(fin["prueba"]["agente"], guardada["agente"], (mensajes[-1], vez))

    def test_lo_regenerado_pasa_por_la_guardia(self):
        mensajes, accion, juicio, guardada, *_ = self.jugar([(CONDOR, "abre_ejercicio", "no_aplica"), ("otra pista", "pide_ayuda", "no_aplica")])[-1]
        self.revela = [True, False]
        fin, nota = self.regenerar(mensajes, accion, juicio, guardada, "Cóndor y más llevan tilde.", "¿Qué palabras son llanas?")
        self.assertIn("ayuda 2 de 3", nota)
        self.assertTrue(fin["texto"].startswith("¿Qué palabras son llanas?"), fin["texto"])

    def test_la_copia_no_se_anida_ni_crece(self):
        turnos = self.jugar([(CONDOR, "abre_ejercicio", "no_aplica")] + [("ya dime la respuesta", "pide_solucion", "no_aplica")] * 6)
        for *_, guardada, _, _ in turnos:
            self.assertNotIn("antes", guardada["agente"]["antes"])
        largos = [len(json.dumps(t[3])) for t in turnos[2:]]
        self.assertLess(max(largos) - min(largos), 5)
        # A4: el único texto del alumno en la memoria es el enunciado del ejercicio abierto; nada más.
        sin_enunciado = json.loads(json.dumps(turnos[-1][3]), object_hook=lambda d: {k: v for k, v in d.items() if k != "enunciado"})
        self.assertNotIn("condor", json.dumps(sin_enunciado))

    def test_la_copia_de_otro_mensaje_o_sin_copia_no_vale(self):
        turnos = self.jugar([(CONDOR, "abre_ejercicio", "no_aplica"), ("otra pista", "pide_ayuda", "no_aplica"), ("otra pista", "pide_ayuda", "no_aplica")])
        mensajes = turnos[2][0]
        # La del turno anterior tampoco, aunque el mensaje diga lo mismo: cambia lo que EDÜKA había dicho.
        for prueba in ({"agente_antes": turnos[1][3]["agente"]["antes"]}, {"agente_antes": None}, {"agente_antes": "x"}, {}):
            fin, _ = self.turno(mensajes, "pide_ayuda", prueba=prueba)
            self.assertIsNone(fin["prueba"]["agente"]["ejercicio"])
        # Una memoria guardada antes de este cambio, sin copia, sigue contando en el turno normal.
        vieja = {"agente": {k: v for k, v in turnos[1][3]["agente"].items() if k != "antes"}}
        self.assertEqual(self.turno(mensajes, "pide_ayuda", prueba=vieja)[0]["prueba"]["agente"]["ejercicio"]["pasos"], 2)

    def test_la_huella_no_la_parte_el_filtro_de_celulares(self):
        self.assertRegex(agente._estado({"messages": charla(CONDOR)})["antes"]["turno"], r"^[0-9a-f]{7}$")

    def test_un_reto_regenerado_es_el_mismo(self):
        import flujo
        def pedir(prueba, tema="coma"):
            with patch.object(RP, "pedir_flujo", lambda body: iter([{"functionCall": {"name": "pedir_reto", "id": "r", "args": {"tema": tema}}},
                                                                    {"fin": "STOP", "uso": {}}])):
                return list(agente.fluir({"messages": charla("quiero practicar"), "prueba": prueba}))[-1]
        items = [{"id": f"x{n}", "enunciado": f"Reto {n}.", "formato": "abierto"} for n in range(50)]
        with patch.object(flujo, "_banco", lambda tema: items), patch.object(flujo, "texto_del_reto", lambda i: "Reto: " + i["enunciado"]):
            fin = pedir({})
            for tema in ("coma", "acentuacion", "coma"):
                otra = pedir({"agente_antes": fin["prueba"]["agente"]["antes"]}, tema)
                self.assertEqual((otra["texto"], otra["prueba"]["agente"]), (fin["texto"], fin["prueba"]["agente"]))


class Significado(Base):
    PREGUNTA = charla("¿Qué significa «empero» según la RAE?")

    def test_con_la_rae(self):
        for accion in ("pregunta_teoria", "pide_ayuda"):
            self.revela = [True]                 # la red de «saber o hacer» no lo convierte en ejercicio
            fin, nota = self.turno(self.PREGUNTA, accion, "Según la RAE, equivale a «pero».", rae="Consulta RAE para «empero». Pero.")
            self.assertEqual(fin["texto"], "Según la RAE, equivale a «pero».\n\nFuente: RAE.")
            self.assertEqual((fin["politica"], fin["prueba"]["agente"]["ejercicio"], self.busquedas), ("citar_rae", None, []))
            self.assertIn("Consulta RAE para «empero»", nota)

    def test_sin_la_rae_lo_dice_y_da_el_manual(self):
        self.pagina = 70
        fin, nota = self.turno(charla("¿Qué significa empero?"), "pregunta_teoria", "Es un nexo que une ideas [P1]." + " Sirve para oponer dos ideas." * 20)
        self.assertTrue(fin["texto"].startswith(f"{agente.SIN_RAE} Es un nexo que une ideas (p. 70)."), fin["texto"])
        self.assertTrue(fin["texto"].endswith("\n\nFuente: material del curso (p. 70)."), fin["texto"])
        self.assertIn("no se pudo consultar la RAE", nota)
        self.assertEqual(len(self.eventos), 2, "nada sale antes de saber si le atribuye algo a la RAE")

    def test_sin_la_rae_no_se_le_atribuye_nada(self):
        self.pagina = 70
        fin, _ = self.turno(self.PREGUNTA, "pregunta_teoria", "Según la RAE, es «pero» [P1].", "Es un nexo [P1].")
        self.assertNotIn("Según la RAE", fin["texto"])
        fin, _ = self.turno(self.PREGUNTA, "pregunta_teoria", "Según la RAE, es «pero» [P1].", "La RAE dice que es «pero».")
        self.assertTrue(fin["texto"].startswith(agente.SIN_RAE), fin["texto"])
        self.assertNotIn("dice", fin["texto"])

    def test_la_misma_palabra_se_consulta_una_vez(self):
        self.turno(self.PREGUNTA, "pregunta_teoria", "Según la RAE, «pero».", rae="Consulta RAE.",
                   mas=[{"name": "consultar_rae", "id": "c2", "args": {"palabra": "Empero"}}])
        self.assertEqual(self.rae, ["empero"])

    def test_otra_palabra_sin_ficha_no_borra_la_primera(self):
        fin, _ = self.turno(self.PREGUNTA, "pregunta_teoria", "Según la RAE, «pero».", rae={"empero": "Consulta RAE."},
                            mas=[{"name": "consultar_rae", "id": "c2", "args": {"palabra": "otra"}}])
        self.assertEqual((self.rae, fin["texto"]), (["empero", "otra"], "Según la RAE, «pero».\n\nFuente: RAE."))

    def test_g2_g3_manda_la_accion_que_registra_la_ia(self):
        for texto in ("Pon las comas que faltan: «Si llueve iremos» y dime qué significa «iremos»",
                      "Reescribe «El condor vuela mas alto» sin errores. ¿Qué significa «condor»?"):
            self.revela = [True, False]
            fin, _ = self.turno(charla(texto), "abre_ejercicio", "Si llueve, iremos.", "¿Qué va primero?", rae="Consulta RAE.")
            self.assertEqual((fin["politica"], self.rae), ("pista", []), texto)
            self.assertTrue(fin["texto"].startswith("¿Qué va primero?"), texto)
        # Si el mensaje entero es la pregunta, no hay ejercicio que abrir, lo registre como lo registre.
        for texto in ("¿Qué significa «empero» según la RAE?", "Hola, ¿y qué significa empero? Gracias"):
            for accion in ("abre_ejercicio", "responde_ejercicio"):
                self.rae = []
                fin, _ = self.turno(charla(texto), accion, "Según la RAE, «pero».", rae="Consulta RAE.")
                self.assertEqual((fin["politica"], self.rae, fin["prueba"]["agente"]["ejercicio"]), ("citar_rae", ["empero"], None), (texto, accion))
        for texto in ("La tilde cambia el significado de «mas»: con tilde es cantidad.", "Sin la tilde cambia el significado de ambas."):
            prueba = {"agente": {"ejercicio": agente.nuevo_ejercicio(entender.huella(CONDOR))}}
            fin, _ = self.turno(charla(CONDOR, "¿Por qué?", texto), "responde_ejercicio", "¡Muy bien!", prueba=prueba, juicio="correcta")
            self.assertEqual((fin["politica"], fin["prueba"]["agente"]["ejercicio"]), ("felicitar", None), texto)

    def test_objetar_no_es_una_consulta(self):
        fin, _ = self.turno(self.PREGUNTA, "objeta", rae="Consulta RAE.")
        self.assertEqual((fin["politica"], self.rae), ("revisar_material", []))

    def test_g5_lo_rehecho_por_la_rae_tambien_pasa_por_la_guardia(self):
        prueba = {"agente": {"ejercicio": agente.nuevo_ejercicio(entender.huella(CONDOR))}}
        self.revela = [False, True]
        fin, _ = self.turno(charla(CONDOR, "¿Qué palabra?", "¿Qué significa «cóndor»?"), "pregunta_teoria", "Según la RAE, un ave.",
                            "Cóndor lleva tilde en la o y más también.", prueba=prueba)
        self.assertIn(agente.PISTA_FIJA, fin["texto"])
        self.assertNotIn("lleva tilde", fin["texto"])

    def test_con_un_ejercicio_abierto_no_lo_cambia_ni_deja_la_guardia(self):
        prueba = {"agente": {"ejercicio": agente.nuevo_ejercicio(entender.huella(CONDOR))}}
        self.revela = [True, False]
        fin, _ = self.turno(charla(CONDOR, "¿Qué palabra?", "¿Qué significa «cóndor»?"), "pregunta_teoria", "revela", "Un ave.",
                            prueba=prueba, rae="Consulta RAE.")
        self.assertEqual(fin["prueba"]["agente"]["ejercicio"]["abre"], entender.huella(CONDOR))
        self.assertEqual((fin["politica"], fin["prueba"]["agente"]["pendientes"]), ("explicar", []))
        self.assertTrue(fin["texto"].startswith("Un ave."))

    def test_que_es_pedir_un_significado(self):
        for texto, palabra in (("¿Qué significa «empero» según la RAE?", "empero"), ("que significa reservar", "reservar"),
                               ("¿Qué quiere decir la palabra mitigar?", "mitigar"), ("¿Qué significa «sin embargo»?", "sin embargo"),
                               ("Hola, ¿qué significa «empero»?", "empero"), ("Buenas tardes. ¿Y qué significa empero? Muchas gracias", "empero"),
                               ("¿Qué significa gracias?", "gracias"), ("Profe, ¿qué significa empero?", "empero"), ("Buen día, ¿qué significa «empero»?", "empero"), ("Gracias. ¿Qué significa «empero» según la RAE, por favor?", "empero"),
                               ("Hola, ¿qué significa «x1»? Corrige esto", ""), ("¿Y eso qué significa?", ""),
                               ("¿Qué significa «x1»? Corrige: «El condor vuela»", ""), ("¿Qué significa la coma en esta oración?", ""),
                               ("¿Qué significa eso?", ""), ("¿Qué quiere decir esa?", ""), ("¿qué quiere decir ahí?", ""), ("¿Qué significa todo?", ""),
                               ("¿Qué significa «todo»?", "todo"), ("La tilde cambia el significado de «mas»: con tilde es cantidad.", ""), ("¿Está bien «haya» según la RAE?", ""), ("¿Qué es un adverbio?", "")):
            self.assertEqual(agente.significado_pedido(texto), palabra, texto)


class Rechazo(Base):
    P27 = {"passage_id": "p27", "page": 27, "title": "Coma", "text": "La coma separa elementos."}

    def cerrar(self, crudo, rae="", **prep):
        return RP.cerrar({"rae": rae, "politica": "explicar", "usados": [self.P27], "ultimo": "¿?", "usuarios": [], **prep}, crudo)

    def test_m2_reconoce_las_otras_frases(self):
        for frase in ("No tengo soporte en el material del curso para ese tema.", "Ese tema está fuera del material.",
                      "Lo siento, ese tema queda fuera del curso."):
            self.assertTrue(RP.es_rechazo(frase), frase)
            self.assertEqual(self.cerrar(f"{frase} En [P1] solo se nombra.")[1], "Fuente: ninguna.")
        for frase in ("La coma está fuera del curso de la oración principal.", "Aunque eso está fuera del curso, aquí estoy.",
                      "No tengo soporte en el material para la segunda parte, pero la coma separa elementos."):
            self.assertFalse(RP.es_rechazo(frase), frase)

    def test_m2_con_la_marca_no_pasa_la_explicacion_externa(self):
        self.assertEqual(self.cerrar("Eso no está en el material del curso; [P1] solo lo nombra. Es una región de gravedad extrema. [SIN_SOPORTE]"),
                         (RP.FRASE_SIN_SOPORTE, "Fuente: ninguna."))

    def test_m3_la_rae_conserva_su_fuente(self):
        for frase in ("La RAE la define como adaptación.", "La RAE también lo recoge.", "Es la capacidad de adaptarse (RAE)."):
            self.assertEqual(self.cerrar(f"Ese tema no está en el material. {frase}", rae="ficha")[1], "Fuente: RAE.", frase)
        self.assertFalse(RP.atribuye_rae("Consulta la página de la Real Academia Española (RAE)."))

    def test_m4_un_rechazo_no_muestra_paginas_como_fuente(self):
        self.assertEqual(self.cerrar(f"{RECHAZO} Lo más cercano es la coma [P1]."), (f"{RECHAZO} Lo más cercano es la coma.", "Fuente: ninguna."))
        self.assertEqual(self.cerrar(f"{RECHAZO} Mira la (p. 27) y (p. 27, 28).")[0], f"{RECHAZO} Mira la (p. 27) y (p. 27, 28).")
        self.assertEqual(self.cerrar(f"{RECHAZO} Lo más cercano es la coma (p. 27) y (p. 28).")[0], f"{RECHAZO} Lo más cercano es la coma.")
        self.assertIn("En (p. 27) solo", self.cerrar(f"{RECHAZO} En [P1] solo se nombra.")[0])
        self.assertIn("(p. 27)", self.cerrar("La coma separa elementos [P1].")[0])

    def test_m7_en_medio_de_un_ejercicio_no_dice_que_no_esta(self):
        self.assertEqual(self.cerrar("[SIN_SOPORTE] ¿Seguimos con puntuación?", en_tarea=True), (RP.FRASE_SEGUIR_EJERCICIO, "Fuente: ninguna."))

    def test_m7_la_oferta_es_la_ultima_y_el_rechazo_vale_en_negrita(self):
        crudo = "[SIN_SOPORTE] Podemos practicar redacción. ¿Seguimos con puntuación?"
        self.assertEqual(self.cerrar(crudo)[0], f"{RP.FRASE_SIN_SOPORTE} ¿Seguimos con puntuación?")
        self.assertTrue(RP.es_rechazo("**Ese tema** no está en el **material** del curso."))

    def test_m7_un_rechazo_cortado_no_ofrece_seguir(self):
        mensajes = charla("¿Qué es un quásar?")
        prep = {"rae": "", "politica": "explicar", "usados": [self.P27], "ultimo": mensajes[0]["content"], "usuarios": [], "contenidos": []}
        with patch.object(RP, "hablar_flujo", lambda *a: iter([{"crudo": "[SIN_SOPORTE] ¿Seguimos con puntuación?", "motivo": "MAX_TOKENS"}])):
            fin = list(RP.responder_turno(prep, {}, mensajes, [], None, time.perf_counter(), "explicar"))[-1]
        self.assertNotIn(RP.AVISO_CORTE, fin["texto"])

    def test_m7_si_solo_llama_herramientas_al_rehacer_queda_el_respaldo(self):
        with patch.object(agente, "_llamar_modelo", lambda contenidos: iter([{"functionCall": {"name": "buscar_manual", "args": {}}}])):
            self.assertEqual(agente._rehacer([], "x", "nota", respaldo="RESPALDO"), "RESPALDO")


class Acento(Base):
    def test_solo_marca_lo_falso_y_seguro(self):
        for falso in ("«Cóndor» es aguda.", "«Cóndor» es aguda, ¿lo ves?", "La palabra **cóndor** es una palabra aguda.", "“lápiz” es esdrújula", "«volumen» es aguda",
                      "Tienes razón en que «cóndor» es aguda.", "La palabra cóndor es aguda.", "Dices que «cóndor» es aguda y es verdad.",
                      "Cóndor es aguda.", "Cóndor es una palabra aguda porque termina en r.", "‘cóndor’ es aguda", "**Cóndor** es **aguda**.",
                      "Bien. - Cóndor es aguda.", "No lleva tilde porque cóndor es aguda.", "Es cierto que cóndor es aguda.",
                      "Te equivocaste: «lápiz» es aguda, no grave.", "Dijiste que es grave, pero «lápiz» es aguda.",
                      "Escribiste «lapiz» sin tilde, pero «lápiz» es aguda.", "Es decir, «lápiz» es aguda.",
                      "Si la separas en sílabas, «lápiz» es aguda.",
                      # Le da la razón o repite lo que dijo: las dos se rehacen, porque no se pueden separar con seguridad.
                      "Tienes razón al decir que «lápiz» es aguda.", "Tienes razón al pensar que «lápiz» es aguda.",
                      "¡Muy bien! Acertaste al decir que «lápiz» es aguda.", "Por eso podemos decir que «lápiz» es aguda.",
                      "Es correcto lo que dices: «lápiz» es aguda.", "Correcto, dijiste que «lápiz» es aguda.", "Como bien dijiste: «lápiz» es aguda.",
                      "Haces bien en pensar que «lápiz» es aguda.", "No es falso que «lápiz» es aguda.", "No te equivocas al decir que «lápiz» es aguda.",
                      "Tu respuesta es correcta: «cóndor» es aguda.",
                      "Tu respuesta es correcta: la palabra «cóndor» es aguda porque su última sílaba es la fuerte.",
                      "¡Muy bien! Acertaste: «cóndor» es aguda.", "Como dijiste, «cóndor» es aguda.", "Bien, identificaste que «cóndor» es aguda.",
                      "¡Exacto! Lograste ver que «cóndor» es aguda.", "Muy bien: reconociste que «cóndor» es una palabra aguda.",
                      "Así es, como señalaste, «cóndor» es aguda.", "Tienes razón: «cóndor» es aguda.", "Sí, «cóndor» es aguda, como dijiste.",
                      "Es importante que notes que «cóndor» es aguda.", "Fíjate en que «cóndor» es aguda.",
                      "Esto significa que «cóndor» es aguda.", "«Lápiz» lleva tilde, ya que «lápiz» es aguda.",
                      "No lleva tilde, puesto que «cóndor» es aguda.", "La sílaba que suena más fuerte es la última: «cóndor» es aguda.",
                      "El error está en la tilde: «cóndor» es aguda.", "Si te fijas, «cóndor» es aguda.", "No hay error: «cóndor» es aguda.",
                      "Eso quiere decir que «cóndor» es aguda.", "Como termina en r, «cóndor» es aguda."):
            self.assertEqual(len(agente.clasificaciones_falsas(falso)), 1, falso)
        for bien in ("Cóndor es grave.", "«condor» es grave", "«condor» es aguda", "software es grave", "brú-ju-la es esdrújula",
                     "¿«Cóndor» es aguda o es grave?", "examen es grave", "camión es aguda", "«esta» es aguda", "«kiwi» es aguda", "La penúltima es aguda.",
                     "Tu palabra es aguda.", "La primera es esdrújula.", "La tónica es aguda.", "La palabra no es grave.", "La palabra también es grave.",
                     "No es cierto que «cóndor» es aguda.",
                     "La palabra correcta es aguda.", "La palabra siguiente es aguda.", "La palabra anterior es aguda.", "La palabra siempre es aguda.",
                     "La **penúltima** es aguda.", "La sílaba **tónica** es aguda.", "Una **palabra** es aguda si su última sílaba es la fuerte.",
                     "La palabra **correcta** es aguda.", "La palabra última es aguda.", "Además es grave.", "Así es grave.", "Perdón, es grave.", "Fíjate, es aguda.",
                     "Es falso que «cóndor» sea aguda.", "Es falso que «cóndor» es aguda.", "No digas que «cóndor» es aguda.",
                     "Te equivocas al decir que «cóndor» es aguda.",
                      "Si «cóndor» es aguda, no llevaría tilde.", "No es verdad que la palabra cóndor es aguda.",
                        "«cancíon» es aguda",
                     "«Cóndor» es aguda o grave: decide tú.", "Tu afirmación («cóndor» es aguda) no es correcta.",
                     "«Cóndor» es aguda: falso.", "Te equivocas al creer que «lápiz» es aguda.", "Comprueba si «lápiz» es aguda.", "Es un error creer que «lápiz» es aguda.", "a) «cóndor» es aguda"):
            self.assertEqual(agente.clasificaciones_falsas(bien), [], bien)

    def test_se_rehace_una_vez_y_sin_dar_la_solucion(self):
        mensajes = charla("¿Por qué se tilda la palabra cóndor?")
        fin, _ = self.turno(mensajes, "pregunta_teoria", "«Cóndor» es aguda.", "«Cóndor» es grave.")
        self.assertTrue(fin["texto"].startswith("«Cóndor» es grave."))
        self.assertIn("la hace llana", self.pedidos[-1])
        prueba = {"agente": {"ejercicio": agente.nuevo_ejercicio(entender.huella(CONDOR))}}
        abierto = charla(CONDOR, "¿Qué palabra?", "no sé")
        # Lo rehecho por el acento es lo que revisa la guardia.
        self.revela = [True, False]
        fin, _ = self.turno(abierto, "pide_ayuda", "«Lápiz» es aguda.", "Escribe la solución.", "¿Qué sílaba suena más?", prueba=prueba)
        self.assertTrue(fin["texto"].startswith("¿Qué sílaba suena más?"), fin["texto"])
        # Si al rehacer por la guardia vuelve un dato falso, sale la pista fija y no se llama otra vez al modelo.
        self.revela = [True, False]
        fin, _ = self.turno(abierto, "pide_ayuda", "Escribe la solución.", "«Lápiz» es aguda.", prueba=prueba)
        self.assertTrue(fin["texto"].startswith(agente.PISTA_FIJA), fin["texto"])

    def test_lo_rehecho_por_el_acento_pasa_por_la_red_sin_ejercicio_abierto(self):
        resuelve = "Cóndor y más llevan tilde."
        # T39: la red reabre el ejercicio solo si el caso tiene un error comprobado (aquí, «condor»).
        con_error = [{"fragmento": "condor", "correccion": "cóndor", "tipo": "tilde", "tema": "acentuacion", "estado": "pendiente"}]
        with patch.object(agente, "revela_solucion", lambda tarea, texto, *_: (texto == resuelve, "")), \
                patch.object(agente, "errores_del_caso", lambda caso: con_error):
            fin, _ = self.turno(charla("¿Está bien «El condor vuela mas alto»?"), "pregunta_teoria", "«Cóndor» es aguda.", resuelve, "¿Qué palabra revisarías?")
        self.assertTrue(fin["texto"].startswith("¿Qué palabra revisarías?"), fin["texto"])
        self.assertEqual(fin["politica"], "pista")


    def test_una_duda_sobre_algo_bien_escrito_no_se_reabre_como_ejercicio(self):
        # T39 (ronda 3, T05): «¿ti lleva tilde?» no tiene errores comprobados: manda la respuesta directa de la IA.
        directo = "No, «ti» no lleva tilde (p. 14)."
        with patch.object(agente, "revela_solucion", lambda tarea, texto, *_: (True, "")), \
                patch.object(agente, "errores_del_caso", lambda caso: []):
            fin, _ = self.turno(charla("¿«ti» lleva tilde?"), "pregunta_teoria", directo)
        self.assertTrue(fin["texto"].startswith("No, «ti» no lleva tilde"), fin["texto"])


if __name__ == "__main__":
    unittest.main()

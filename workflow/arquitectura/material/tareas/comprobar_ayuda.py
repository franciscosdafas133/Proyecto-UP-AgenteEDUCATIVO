#!/usr/bin/env python3
"""El tutor ayuda cuando le piden una pista, la solución o un significado. Sin red: el modelo, la RAE y la búsqueda son dobles.

1. Un ejercicio que está en los mensajes y no en la memoria se recupera con sus ayudas; lo que no es un ejercicio, no.
2. El método es el mismo que con la memoria completa, turno a turno.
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
        for objeto, nombre, doble in (
                (config, "JUEZ", False), (agente, "tildes_propuestas", lambda mensaje: []),
                (agente, "errores_del_caso", lambda caso: []), (agente, "buscar", self.buscar),
                (agente, "revela_solucion", lambda *a: (self.revela.pop(0) if self.revela else False, ""))):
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
            return rae

        with patch.object(RP, "pedir_flujo", modelo), patch.object(RP, "consulta_rae", consulta_rae):
            eventos = list(agente.fluir({"messages": messages, "prueba": prueba if prueba is not None else {}}))
        self.assertEqual(rondas, [], "el modelo recibió menos pedidos que los del guion")
        return eventos[-1], self.pedidos[1]


class Perdido(Base):
    def test_c02_c03_c04_con_y_sin_memoria_dan_la_misma_ayuda(self):
        acciones = {"C02": [("abre_ejercicio", ""), ("pide_ayuda", "")], "C03": [("abre_ejercicio", ""), ("pide_ayuda", "")],
                    "C04": [("abre_ejercicio", ""), ("responde_ejercicio", "incorrecta"), ("pide_solucion", "")]}
        for caso, pasos in acciones.items():
            mensajes, prueba = CASOS[caso], {}
            for n, (accion, juicio) in enumerate(pasos):       # la charla real: la memoria pasa de un turno al otro
                real, nota_real = self.turno(mensajes[:2 * n + 1], accion, prueba=prueba, juicio=juicio or "no_aplica")
                prueba = json.loads(json.dumps(real["prueba"]))
            for ejercicio in ("abierto", "ninguno"):
                sola, nota = self.turno(mensajes, pasos[-1][0], ejercicio=ejercicio)
                self.assertEqual((sola["politica"], real["politica"]), ("pista", "pista"), caso)
                self.assertIn("ayuda 2 de 3", nota_real, caso)
                self.assertIn("ayuda 2 de 3", nota, caso)
                self.assertNotIn("pregúntale qué quiere trabajar", nota)
                for clave in ("abre", "pasos", "fallidos"):
                    self.assertEqual(sola["prueba"]["agente"]["ejercicio"][clave], real["prueba"]["agente"]["ejercicio"][clave], caso)

    def test_agotadas_las_ayudas_explica_y_antes_no(self):
        previos = [CONDOR, "¿Qué palabra revisarías?"]
        for n in range(4):
            fin, _ = self.turno(charla(*previos, "explícame la solución"), "pide_solucion")
            self.assertEqual(fin["politica"], "explicar_solucion" if n == 3 else "pista", n)
            previos += ["no sé", "Mira este otro ejemplo."]

    def test_teoria_en_medio(self):
        mensajes = charla(CONDOR, "¿Qué palabra revisarías?", "¿Qué es una palabra grave?", "Es la que…", "dame otra pista")
        fin, _ = self.turno(mensajes, "pide_ayuda", ejercicio="abierto")
        self.assertEqual(fin["politica"], "pista")
        # Si la IA dice que no es sobre el ejercicio, después de otra cosa, no se insiste.
        fin, _ = self.turno(mensajes[:-1] + [{"role": "user", "content": "no entiendo"}], "pide_ayuda", ejercicio="ninguno")
        self.assertIsNone(fin["prueba"]["agente"]["ejercicio"])

    def test_pregunta_de_teoria_o_saludo_no_abre_nada(self):
        for texto, accion in (("¿Qué es un adverbio?", "pregunta_teoria"), ("gracias", "conversa")):
            fin, _ = self.turno(charla(CONDOR, "Mira las palabras.", texto), accion)
            self.assertIsNone(fin["prueba"]["agente"]["ejercicio"], texto)

    def test_lo_que_no_es_un_ejercicio_sin_resolver(self):
        parrafo = "Corrige: " + "La experimentación en los animales es un acto que se considera cruel pero trae beneficios. " * 4
        for nombre, textos in {
            "teoría": ("¿Qué es una oración simple?", "Es la que…"),
            "teoría con un caso citado": ("¿Cuál es la diferencia entre «porque» y «por qué»? ¿Está bien decirlo así?", "Una…"),
            "saludo": ("hola", "¡Hola!"),
            "párrafo": (parrafo, "¿Qué temas han visto?"),
            "párrafo corto": ("Corrige mi párrafo: Ayer fui al parque con mis amigos.", "Mira la primera oración."),
            "párrafo después de un ejercicio": (CONDOR, "¿Qué palabra?", parrafo, "Empecemos por la primera."),
            "resuelto": (CONDOR, "¿Qué palabra?", "cóndor y más llevan tilde", "¡Muy bien! Las dos la llevan."),
            "lo dio por terminado": (CONDOR, "¿Qué palabra?", "ya lo entendí", "¡Qué bueno!"),
            "otra práctica": (CONDOR, "¿Qué palabra?", "quiero practicar comas", "Reto: uno que ya no está en el banco"),
            "pedido sin el caso": (CONDOR, "¿Qué palabra?", "corrige esta otra", "¿Cuál?"),
        }.items():
            fin, nota = self.turno(charla(*textos, "dame una pista"), "pide_ayuda")
            self.assertIsNone(fin["prueba"]["agente"]["ejercicio"], nombre)
            self.assertIn("No hay un ejercicio abierto", nota, nombre)

    def test_cerrado_en_la_memoria_o_con_texto_en_revision_no_vuelve(self):
        mensajes = charla(CONDOR, "¿Qué palabra?", "dame una pista")
        for prueba in ({"agente": {"cerradas": [entender.huella(CONDOR)]}}, {"revision": {"errores": []}}):
            fin, _ = self.turno(mensajes, "pide_ayuda", prueba=prueba)
            self.assertIsNone(fin["prueba"]["agente"]["ejercicio"], prueba)

    def test_una_pista_que_pregunta_si_es_correcto_no_lo_cierra(self):
        for respuesta in ("¿Te parece correcto escribirlo así?", "Eso no es correcto todavía.", "Eso es el sujeto, no el objeto."):
            perdido = agente.ejercicio_perdido(charla(CONDOR, "¿Qué palabra?", "creo que es ave", respuesta, "otra pista"), agente._estado({}))
            self.assertEqual(perdido["ejercicio"]["fallidos"], 1, respuesta)

    def test_ante_la_duda_cuenta_de_menos(self):
        for texto, respuesta in (("ni idea", "Mira."), ("ok", "Dime."), ("dame la respuesta", "Aún no."), ("más lleva tilde", "Esa parte está bien, falta otra.")):
            perdido = agente.ejercicio_perdido(charla(CONDOR, "¿Qué palabra?", texto, respuesta, "otra pista"), agente._estado({}))
            self.assertEqual(perdido["ejercicio"]["fallidos"], 0, texto)

    def test_reto_del_banco_vuelve_con_su_clave(self):
        import flujo
        item = {"id": "x1", "enunciado": "Corrige la oración.", "formato": "abierto"}
        with patch.object(flujo, "_banco", lambda tema: [item] if tema == "coma" else []), \
                patch.object(flujo, "texto_del_reto", lambda i: "Reto: " + i["enunciado"]):
            perdido = agente.ejercicio_perdido(charla("quiero practicar comas", "Reto: Corrige la oración.\n\nFuente: x", "no sé"), agente._estado({}))
        self.assertEqual(perdido["ejercicio"]["reto"], {"tema": "coma", "id": "x1"})


class Significado(Base):
    PREGUNTA = charla("¿Qué significa «empero» según la RAE?")

    def test_con_la_rae(self):
        for accion in ("abre_ejercicio", "pregunta_teoria", "pide_ayuda"):
            self.revela = [True]                 # la red de «saber o hacer» no lo convierte en ejercicio
            fin, nota = self.turno(self.PREGUNTA, accion, "Según la RAE, equivale a «pero».", rae="Consulta RAE para «empero». Pero.")
            self.assertEqual(fin["texto"], "Según la RAE, equivale a «pero».\n\nFuente: RAE.")
            self.assertEqual((fin["politica"], fin["prueba"]["agente"]["ejercicio"], self.busquedas), ("citar_rae", None, []))
            self.assertIn("Consulta RAE para «empero»", nota)

    def test_sin_la_rae_lo_dice_y_da_el_manual(self):
        self.pagina = 70
        fin, nota = self.turno(self.PREGUNTA, "abre_ejercicio", "Es un nexo que une ideas [P1].")
        self.assertEqual(fin["texto"], f"{agente.SIN_RAE} Es un nexo que une ideas (p. 70).\n\nFuente: material del curso (p. 70).")
        self.assertIn("no se pudo consultar la RAE", nota)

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

    def test_con_un_ejercicio_abierto_no_lo_cambia_ni_deja_la_guardia(self):
        prueba = {"agente": {"ejercicio": agente.nuevo_ejercicio(entender.huella(CONDOR))}}
        self.revela = [True, False]
        fin, _ = self.turno(charla(CONDOR, "¿Qué palabra?", "¿Qué significa «cóndor»?"), "abre_ejercicio", "revela", "Un ave.",
                            prueba=prueba, rae="Consulta RAE.")
        self.assertEqual(fin["prueba"]["agente"]["ejercicio"]["abre"], entender.huella(CONDOR))
        self.assertEqual((fin["politica"], fin["prueba"]["agente"]["pendientes"]), ("explicar", []))
        self.assertTrue(fin["texto"].startswith("Un ave."))

    def test_que_es_pedir_un_significado(self):
        for texto, palabra in (("¿Qué significa «empero» según la RAE?", "empero"), ("que significa reservar", "reservar"),
                               ("¿Qué quiere decir la palabra mitigar?", "mitigar"), ("¿Qué significa «sin embargo»?", "sin embargo"),
                               ("¿Qué significa «x1»? Corrige: «El condor vuela»", ""), ("¿Qué significa la coma en esta oración?", ""),
                               ("¿Qué significa eso?", ""), ("¿Está bien «haya» según la RAE?", ""), ("¿Qué es un adverbio?", "")):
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
        for falso in ("«Cóndor» es aguda.", "«Cóndor» es aguda, ¿lo ves?", "La palabra **cóndor** es una palabra aguda.", "“lápiz” es esdrújula", "volumen es aguda"):
            self.assertEqual(len(agente.clasificaciones_falsas(falso)), 1, falso)
        for bien in ("Cóndor es grave.", "«condor» es grave", "«condor» es aguda", "software es grave", "brú-ju-la es esdrújula",
                     "¿«Cóndor» es aguda o es grave?", "examen es grave", "camión es aguda", "mas es aguda"):
            self.assertEqual(agente.clasificaciones_falsas(bien), [], bien)

    def test_se_rehace_una_vez_y_sin_dar_la_solucion(self):
        mensajes = charla("¿Por qué se tilda la palabra cóndor?")
        fin, _ = self.turno(mensajes, "pregunta_teoria", "«Cóndor» es aguda.", "«Cóndor» es grave.")
        self.assertTrue(fin["texto"].startswith("«Cóndor» es grave."))
        self.assertIn("la hace llana", self.pedidos[-1])
        prueba = {"agente": {"ejercicio": agente.nuevo_ejercicio(entender.huella(CONDOR))}}
        self.revela = [False, True]
        fin, _ = self.turno(charla(CONDOR, "¿Qué palabra?", "no sé"), "pide_ayuda", "«Lápiz» es aguda.", "Escribe la solución.", prueba=prueba)
        self.assertTrue(fin["texto"].startswith(agente.PISTA_FIJA), fin["texto"])


if __name__ == "__main__":
    unittest.main()

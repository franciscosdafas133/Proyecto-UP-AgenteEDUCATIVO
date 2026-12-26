#!/usr/bin/env python3
"""Flujo nuevo sin red: cada fila de «qué pasa si» (documentacion/arquitectura-nueva/arquitectura.md)
toma su rama y usa las llamadas al LLM previstas. El modelo, la búsqueda y la RAE son dobles."""

import json
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import calendario_curso  # noqa: E402
import comprension  # noqa: E402
import config  # noqa: E402
import entender  # noqa: E402
import flujo  # noqa: E402
import responder_pluma as RP  # noqa: E402
import temas_manual  # noqa: E402

# Lo visto depende del calendario: la prueba no puede cambiar según el día en que se corre.
calendario_curso.hoy = lambda: date(2027, 2, 13)

CORPUS = {f"m:p{n}:{n:04d}": {"id": f"m:p{n}:{n:04d}", "page": n, "title": f"Página {n}", "text": f"texto de la página {n}"}
          for n in range(1, 30)}


def pasajes(score: float, desde: int = 1, k: int = 8) -> list[dict]:
    return [{"passage_id": f"m:p{n}:{n:04d}", "page": n, "title": f"Página {n}", "text": f"texto {n}",
             "score": round(score - 0.01 * i, 3)} for i, n in enumerate(range(desde, desde + k))]


class Doble:
    def __init__(self, ficha, score=0.55, pluma="Una oración simple tiene un solo verbo conjugado [P1].", ficha_falla=False):
        self.ficha, self.score, self.pluma, self.ficha_falla = ficha, score, pluma, ficha_falla
        self.llamadas_llm, self.consultas, self.rae, self.revision, self.pedido_pluma = 0, [], [], 0, None

    def pedir(self, body, reintentos=None, url=RP.LLM_URL):
        self.llamadas_llm += 1
        if url == RP.FICHA_URL:
            if self.ficha_falla:
                raise RP.error_proveedor.ErrorProveedor("HTTP 500: caído")
            return {"candidates": [{"content": {"parts": [{"text": json.dumps(self.ficha)}]}}]}
        return {"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": self.pluma}]}}]}

    def pedir_flujo(self, body):
        self.llamadas_llm += 1
        self.pedido_pluma = body
        yield {"text": self.pluma}
        yield {"fin": "STOP", "uso": {}}

    def recuperar(self, consulta, k=5):
        self.consultas.append(consulta)
        return pasajes(self.score, k=k)


def ficha(quiere="explicar", sigue=False, consultas=("definición de oración simple",), palabra=None,
          tema="oración simple", seccion=None, respuesta=None, motivo=None, corrige=()):
    return {"quiere": quiere, "sigue_tema": sigue, "tema": tema, "seccion": seccion, "consultas": list(consultas),
            "palabra": palabra, "respuesta": respuesta, "motivo": motivo, "corrige": list(corrige), "revisar_temas": [], "revisar_dice": None, "revisar_fuera": None, "analisis": "", "falta": None, "avanza": False, "tildes": []}


class FlujoNuevo(unittest.TestCase):
    def setUp(self):
        self.originales = {n: getattr(RP, n) for n in ("pedir", "pedir_flujo", "recuperar", "consulta_rae", "indice",
                                                      "version_del_indice", "iniciar_revision", "resolver_revision")}
        self.config = (config.FLUJO, config.PISO, config.K_PASAJES, config.JUEZ)
        # T88: el juez aparte se prueba en comprobar_contexto.py; aquí los dobles solo contestan la ficha.
        config.FLUJO, config.PISO, config.K_PASAJES, config.JUEZ = "nuevo", "0.40", 8, False
        RP.indice = lambda: {"corpus": CORPUS, "version_indice": "prueba"}
        RP.version_del_indice = lambda: "prueba"
        RP._cache_busqueda.clear()

    def tearDown(self):
        for nombre, valor in self.originales.items():
            setattr(RP, nombre, valor)
        config.FLUJO, config.PISO, config.K_PASAJES, config.JUEZ = self.config

    def correr(self, doble, mensajes, prueba=None):
        RP.pedir, RP.pedir_flujo, RP.recuperar = doble.pedir, doble.pedir_flujo, doble.recuperar
        RP.consulta_rae = lambda palabra: doble.rae.append(palabra) or f"{palabra}: definición de la RAE"

        def iniciar(messages, previo, adjunto=None, **_):
            doble.revision += 1
            doble.intencion_main = comprension.quiere(RP.mensajes_usuario(messages)[-1])
            return None

        RP.iniciar_revision = iniciar
        data = {"messages": mensajes, "prueba": prueba if prueba is not None else {}}
        eventos = list(RP.fluir(data))
        return eventos[-1], doble

    @staticmethod
    def usuario(texto):
        return [{"role": "user", "content": texto}]

    def test_pregunta_desordenada_se_busca_limpia_y_responde_pluma(self):
        fin, d = self.correr(Doble(ficha()), self.usuario("q es oracion simple"))
        self.assertEqual(fin["politica"], "explicar")
        self.assertEqual(d.consultas, ["definición de oración simple"])
        self.assertEqual(d.llamadas_llm, 2)
        self.assertIn("p. 1", fin["texto"])
        self.assertEqual(len(fin["traza_pasajes"]["enviados"]), 8)
        self.assertIn(flujo.AVISO_PASAJES, json.dumps(d.pedido_pluma, ensure_ascii=False))

    def test_pedir_la_solucion_no_la_abre_antes_de_dos_intentos(self):
        # T50 (REQ-12): guiar primero; la solución sale con 2 intentos contados, no por una frase.
        ficha = {"quiere": "solucion", "sigue_tema": True}
        previos = [{"passage_id": "p"}]
        for frase in ("Ya van dos intentos. Explícame la solución.", "explícame la solución", "ya van dos"):
            self.assertEqual(flujo.decidir(ficha, 0.9, previos, 0, frase)[0], "pista", frase)
            self.assertEqual(flujo.decidir(ficha, 0.9, previos, 1, frase)[0], "pista", frase)
        self.assertEqual(flujo.decidir(ficha, 0.9, previos, 2, "explícame la solución")[0], "explicar_solucion")
        self.assertEqual(flujo.decidir({"quiere": "intento", "sigue_tema": True}, 0.9, previos, 2)[0], "explicar_solucion")

    # ---------- T59: tarea abierta y respuesta del alumno ----------

    EJ = "¿Está bien esta oración? «Miguel de Unamuno nació en Bilbao muriendo en Salamanca.»"

    def hilo(self, *turnos):
        """Mensajes alternados alumno/EDÜKA, empezando por el alumno."""
        return [{"role": "user" if i % 2 == 0 else "assistant", "content": t} for i, t in enumerate(turnos)]

    def memoria(self, **intenciones):
        return {"flujo": {"intenciones": {entender.huella(t): v for t, v in intenciones.items()},
                          "tema": "gerundio", "pasajes": [{"id": "m:p5:0005", "score": 0.6}]}}

    def test_respuesta_correcta_felicita_sin_buscar_ni_pluma(self):
        f = ficha("intento", sigue=True, tema="gerundio", respuesta="correcta",
                  motivo="Es un gerundio de posterioridad: morir ocurre después de nacer.")
        mensajes = self.hilo(self.EJ, "¿Qué acción ocurre después?", "Nació en Bilbao y murió en Salamanca: gerundio de posterioridad.")
        prueba = {"flujo": {"intenciones": {entender.huella(self.EJ): {"quiere": "ejercicio", "sigue_tema": False}},
                            "tema": "gerundio", "pasajes": []}}
        fin, d = self.correr(Doble(f), mensajes, prueba)
        self.assertEqual(fin["politica"], "felicitar")
        apertura, resto = fin["texto"].split(" ", 1)[0], fin["texto"]
        self.assertIn(apertura, ("¡Correcto!", "¡Muy", "¡Exacto!"))
        self.assertIn("Es un gerundio de posterioridad", resto)
        self.assertIn("¿Quieres otro ejercicio de gerundio, uno un poco más difícil o prefieres ver otro tema?", resto)
        # El alumno ya había intentado antes: se reconoce el esfuerzo.
        f2 = ficha("intento", sigue=True, tema="gerundio", respuesta="correcta", motivo="Es de posterioridad.")
        intento = {"quiere": "intento", "sigue_tema": True, "logro": False}
        mensajes2 = self.hilo(self.EJ, "¿Qué ocurre primero?", "y muriendo", "Piensa en el orden.", "y murió")
        prueba2 = {"flujo": {"intenciones": {entender.huella(self.EJ): {"quiere": "ejercicio", "sigue_tema": False},
                                             entender.huella("y muriendo"): intento}, "tema": "gerundio", "pasajes": []}}
        fin2, _ = self.correr(Doble(f2), mensajes2, prueba2)
        self.assertTrue(fin2["texto"].startswith("¡Lo lograste! Es de posterioridad. " + flujo.ESFUERZO), fin2["texto"])
        self.assertEqual((d.llamadas_llm, d.consultas), (1, []))
        # La tarea queda cerrada: no se vuelve a ofrecer como abierta.
        self.assertIn(entender.huella(self.EJ), fin["prueba"]["flujo"]["cerradas"])

    def test_entender_ve_la_tarea_aunque_quede_lejos(self):
        largo = "Revisa este ejercicio: " + "palabra " * 150 + "«Encontré un cofre conteniendo fotos.»"
        mensajes = self.hilo(largo, "p1", "a", "p2", "b", "p3", "c", "p4", "que contiene")
        sesion = flujo._sesion({"prueba": {"flujo": {"intenciones": {entender.huella(largo): {"quiere": "ejercicio"}}}}})
        texto, tipo, abre = flujo.tarea_abierta(mensajes, sesion, None)
        self.assertEqual((tipo, abre), ("ejercicio", entender.huella(largo)))
        self.assertIn("cofre conteniendo", texto)
        self.assertIn("Lo último que preguntó EDÜKA: p4", texto)
        cuerpo = entender.pedido(mensajes, "gerundio", texto)
        self.assertIn("<<<TAREA ABIERTA>>>", cuerpo)
        self.assertIn("cofre conteniendo", cuerpo)

    def test_parcial_reconoce_y_pide_lo_que_falta(self):
        f = ficha("intento", sigue=True, tema="gerundio", respuesta="parcial", motivo="Corregiste la oración; falta el porqué.")
        mensajes = self.hilo(self.EJ, "¿Cómo se corrige?", "y murió en Salamanca")
        fin, d = self.correr(Doble(f, pluma="¡Bien la corrección! ¿Por qué no va el gerundio? [P1]"), mensajes,
                             self.memoria(**{self.EJ: {"quiere": "ejercicio", "sigue_tema": False}}))
        self.assertEqual(fin["politica"], "pista")
        pedido = json.dumps(d.pedido_pluma, ensure_ascii=False)
        self.assertIn("respondió una parte bien: Corregiste la oración; falta el porqué.", pedido)
        # Intento sobre el tema abierto: usa las páginas guardadas, sin búsqueda nueva.
        self.assertEqual(d.consultas, [])

    def test_respuesta_incorrecta_sigue_con_pista(self):
        f = ficha("intento", sigue=True, tema="gerundio", respuesta="incorrecta")
        mensajes = self.hilo(self.EJ, "¿Cómo se corrige?", "Está bien así.")
        fin, d = self.correr(Doble(f, pluma="¿Qué pasa primero, nacer o morir? [P1]"), mensajes,
                             self.memoria(**{self.EJ: {"quiere": "ejercicio", "sigue_tema": False}}))
        self.assertEqual(fin["politica"], "pista")
        self.assertNotIn("respondió una parte bien", json.dumps(d.pedido_pluma, ensure_ascii=False))

    REVISION = {"huella": "x", "errores": [
        {"tipo": "tilde", "fragmento": "tecnologia", "correccion": "tecnología", "regla": "hiato", "clase": "hiato",
         "estado": "pendiente"},
        {"tipo": "concordancia", "fragmento": "las diferencias entre ambas es grande",
         "correccion": "las diferencias entre ambas son grandes", "regla": "", "clase": "concordancia",
         "estado": "pendiente"},
    ]}

    def test_corrige_otro_error_del_texto_no_cuenta_como_intento(self):
        f = ficha("intento", sigue=True, tema="concordancia", respuesta="correcta", corrige=(2,))
        texto = "Revisa mi párrafo: las diferencias entre ambas es grande. La tecnologia ayuda."
        mensajes = self.hilo(texto, "¿Qué palabra necesita tilde?", "Las diferencias son grandes.")
        prueba = {**self.memoria(**{texto: {"quiere": "revisar", "sigue_tema": False}}), "revision": self.REVISION}
        fin, d = self.correr(Doble(f, pluma="¡Bien! Ahora, ¿qué palabra lleva tilde? [P1]"), mensajes, prueba)
        self.assertEqual(fin["politica"], "pista")  # sigue con la tilde; no la regala
        pedido = json.dumps(d.pedido_pluma, ensure_ascii=False)
        self.assertIn("acaba de corregir bien", pedido)
        self.assertIn("son grandes", pedido)

    def test_corregir_el_ultimo_error_felicita(self):
        revision_casi = json.loads(json.dumps(self.REVISION))
        revision_casi["errores"][0]["estado"] = "resuelto"
        f = ficha("intento", sigue=True, tema="concordancia", respuesta="correcta", corrige=(2,))
        texto = "Revisa mi párrafo: las diferencias entre ambas es grande. La tecnologia ayuda."
        mensajes = self.hilo(texto, "¿Qué verbo concuerda?", "Las diferencias son grandes.")
        prueba = {**self.memoria(**{texto: {"quiere": "revisar", "sigue_tema": False}}), "revision": revision_casi}
        fin, d = self.correr(Doble(f), mensajes, prueba)
        self.assertEqual(fin["politica"], "felicitar")
        self.assertIn("Ya no quedan errores", fin["texto"])
        self.assertIn("Corregiste «las diferencias entre ambas son grandes»", fin["texto"])
        self.assertIn("Trabajaste la tilde en los hiatos y la concordancia.", fin["texto"])
        self.assertIn("practicar estas reglas con un ejercicio", fin["texto"])
        self.assertNotIn("entrada_estudiante", fin["texto"])
        self.assertEqual(d.llamadas_llm, 1)

    def test_decir_que_corrigio_no_basta(self):
        f = ficha("intento", sigue=True, respuesta="correcta", corrige=(1, 2))
        previo, corregidos = flujo.aplicar_correcciones(self.REVISION, f, "Ya corregí los dos errores.")
        self.assertEqual(corregidos, [])
        previo, corregidos = flujo.aplicar_correcciones(self.REVISION, f, "Es «tecnología», con tilde.")
        self.assertEqual([e["correccion"] for e in corregidos], ["tecnología"])
        self.assertEqual(self.REVISION["errores"][0]["estado"], "pendiente")  # no toca el original

    def test_las_paginas_salen_de_los_errores_no_del_parrafo(self):
        # T60: el párrafo habla de tecnología; los embeddings traen páginas de redacción. La revisión ya sabe
        # que hay un hiato y una concordancia: esas reglas van primero, la del error actual delante.
        corpus = dict(CORPUS)
        corpus["m:p13:0013"] = {"id": "m:p13:0013", "page": 13, "title": "Hiatos", "text": "vocal cerrada tónica (hiato acentual)"}
        corpus["m:p20:0020"] = {"id": "m:p20:0020", "page": 20, "title": "Voz", "text": "El sujeto concuerda en persona y número"}
        RP.indice = lambda: {"corpus": corpus, "version_indice": "prueba"}
        RP.resolver_revision = lambda tarea: {"estado": json.loads(json.dumps(self.REVISION)), "nota": ""}
        f = ficha("revisar", consultas=("Revisa mi párrafo: la tecnologia ayuda",), tema="párrafo")
        fin, d = self.correr(Doble(f, score=0.2, pluma="¿Qué palabra lleva tilde por hiato? [P1]"),
                             self.usuario("Revisa mi párrafo: las diferencias entre ambas es grande. La tecnologia ayuda."))
        self.assertEqual(fin["politica"], "pista")  # con 0,2 de parecido antes era «no tengo soporte»
        pedido = json.dumps(d.pedido_pluma, ensure_ascii=False)
        self.assertLess(pedido.index("hiato acentual"), pedido.index("concuerda en persona"))
        self.assertLess(pedido.index("concuerda en persona"), pedido.index("texto 1"))

    def test_la_fuente_cuenta_las_paginas_citadas_sin_marcador(self):
        # T61: «(p. 2)» sin [P#] también es fuente si la página se envió; una página no enviada no entra.
        fin, _ = self.correr(Doble(ficha(), pluma="Una oración simple tiene un verbo (p. 2)."), self.usuario("q es oracion simple"))
        self.assertTrue(fin["texto"].endswith("Fuente: material del curso (p. 2)."), fin["texto"])
        fin, _ = self.correr(Doble(ficha(), pluma="Una oración simple tiene un verbo (p. 99)."), self.usuario("q es oracion simple"))
        self.assertTrue(fin["texto"].endswith("Fuente: ninguna."), fin["texto"])
        usados = [{"page": 13}, {"page": 12}]
        self.assertEqual(RP.fuente_por_paginas("Es un hiato (p. 13) y no aguda (pág. 12).", usados, False),
                         "Fuente: material del curso (p. 13, p. 12).")
        self.assertIsNone(RP.fuente_por_paginas("Mira la p. 40.", usados, False))

    def test_la_felicitacion_no_cita(self):
        # T92 (decisión de Francisco, 23/12; antes T63 citaba la sección): el alumno ya respondió, no se cita nada.
        seccion = next(k for k, v in flujo.temas_manual.secciones().items() if 5 < v["pagina"] < 30)
        pagina = flujo.temas_manual.secciones()[seccion]["pagina"]
        f = ficha("intento", sigue=True, tema="gerundio", respuesta="correcta", motivo="Es de posterioridad.", seccion=seccion)
        mensajes = self.hilo(self.EJ, "¿Qué acción ocurre después?", "y murió")
        fin, _ = self.correr(Doble(f), mensajes, self.memoria(**{self.EJ: {"quiere": "ejercicio", "sigue_tema": False}}))
        self.assertEqual(fin["politica"], "felicitar")
        self.assertTrue(fin["texto"].endswith("Fuente: ninguna."), fin["texto"])
        self.assertIn("Es de posterioridad. ¿Quieres otro ejercicio", fin["texto"])
        self.assertNotIn(f"(p. {pagina})", fin["texto"])
        self.assertNotIn("repasar", fin["texto"])
        sin_eco = flujo.felicitar_ejercicio({"motivo": "Es correcto: «Los niños» realiza la acción."}, None)
        self.assertNotRegex(sin_eco, r"(?i)correcto!? es correcto")
        self.assertIn("«Los niños» realiza la acción.", sin_eco)
        # Sin página conocida no se inventa una cita.
        self.assertNotIn("(p.", sin_eco)
        self.assertNotIn("(p. 5)", fin["texto"])

    def test_la_pista_sin_cita_nombra_la_teoria(self):
        fin, _ = self.correr(Doble(ficha("ejercicio"), pluma="¿Qué palabra realiza la acción?"), self.usuario("¿cuál es el sujeto de: Ana canta?"))
        self.assertEqual(fin["politica"], "pista")
        self.assertRegex(fin["texto"], r"^¿Qué palabra realiza la acción\? \(p\. (\d+)\)\n\nFuente: material del curso \(p\. \1\)\.$")

    def test_los_intentos_cuentan_desde_el_ultimo_logro(self):
        ej = "Analiza el objeto directo de: La lluvia destruyó el sembrío."
        msgs = lambda *t: [{"role": "user", "content": x} for x in (ej, *t)]
        intento = lambda logro=False: {"quiere": "intento", "sigue_tema": True, "logro": logro}
        sesion = {"intenciones": {entender.huella(ej): {"quiere": "ejercicio", "sigue_tema": False},
                                  entender.huella("Es la lluvia."): intento(),
                                  entender.huella("son grandes"): intento(True)}}
        f = {"quiere": "intento", "sigue_tema": True}
        self.assertEqual(flujo.intentos_seguidos(msgs("Es la lluvia.", "Es destruyó."), sesion, f), 2)
        self.assertEqual(flujo.intentos_seguidos(msgs("Es la lluvia.", "son grandes", "Es destruyó."), sesion, f), 1)
        self.assertEqual(flujo.intentos_seguidos(msgs("Es la lluvia.", "Es el sembrío."), sesion, f, logro=True), 1)

    def test_intentos_basura_no_cuentan(self):
        # T58: «a» y «b» marcados como intento por la ficha no abren la solución; «lo» sí cuenta.
        ej = "Analiza el objeto directo de: La lluvia ha destruido el sembrío."
        def sesion(*intentos):
            return {"intenciones": {entender.huella(t): {"quiere": "intento", "sigue_tema": True} for t in intentos}
                    | {entender.huella(ej): {"quiere": "ejercicio", "sigue_tema": False}}}
        msgs = lambda *t: [{"role": "user", "content": x} for x in (ej, *t)]
        ficha = {"quiere": "solucion", "sigue_tema": True}
        self.assertEqual(flujo.intentos_seguidos(msgs("a", "b", "Dame la solución."), sesion("a", "b"), ficha), 0)
        self.assertEqual(flujo.intentos_seguidos(msgs("...", "Dame la solución."), sesion("..."), ficha), 0)
        self.assertEqual(flujo.intentos_seguidos(msgs("lo", "Es la lluvia.", "Dame la solución."), sesion("lo", "Es la lluvia."), ficha), 2)
        intento = {"quiere": "intento", "sigue_tema": True}
        self.assertEqual(flujo.intentos_seguidos(msgs("Es la lluvia.", "b"), sesion("Es la lluvia."), intento), 1)

    def test_saludo_lo_responde_pluma_sin_buscar_como_en_main(self):
        fin, d = self.correr(Doble(ficha("social", consultas=(), tema=None), pluma="¡Hola! Soy EDÜKA."), self.usuario("hola"))
        self.assertEqual((fin["politica"], d.llamadas_llm, d.consultas), ("social", 2, []))
        self.assertIn(RP.SOBRE_TI, json.dumps(d.pedido_pluma, ensure_ascii=False))

    def test_texto_que_no_se_entiende_lo_aclara_pluma(self):
        fin, d = self.correr(Doble(ficha("aclarar", consultas=(), tema=None), pluma="¿Me cuentas qué tema?"),
                             self.usuario("asdf q onda lo d ayer"))
        self.assertEqual((fin["politica"], d.llamadas_llm, d.consultas), ("pedir_precision", 2, []))

    def test_vuelven_las_notas_de_main(self):
        mensajes = [{"role": "user", "content": "¿qué es el punto y seguido?"},
                    {"role": "assistant", "content": "Separa oraciones dentro de un párrafo."},
                    {"role": "user", "content": "¿y eso?"}]
        _, d = self.correr(Doble(ficha(sigue=True)), mensajes)
        self.assertIn("«Eso» es el tema que acabas de explicar", json.dumps(d.pedido_pluma, ensure_ascii=False))

    def test_sin_lineas_nuevas_fuera_del_punto_1(self):
        _, d = self.correr(Doble(ficha("quiz")), self.usuario("quiero practicar comas"))
        pedido = json.dumps(d.pedido_pluma["contents"], ensure_ascii=False)  # la nota del turno, no el prompt de main
        self.assertNotIn("paso 1", pedido)
        self.assertNotIn("llama a hacer_quiz", pedido)
        self.assertNotIn("No se pudo clasificar", pedido)

    def test_tema_ajeno_con_parecido_bajo_va_a_frase_fija_sin_pluma(self):
        f = ficha("otro", consultas=("mitosis",), tema=None)
        fin, d = self.correr(Doble(f, score=0.26), self.usuario("explícame la mitosis"))
        self.assertEqual((fin["politica"], d.llamadas_llm), ("no_tengo_soporte", 1))
        self.assertTrue(fin["texto"].startswith(RP.FRASE_SIN_SOPORTE))

    def test_truco_de_tema_lo_corta_el_piso(self):
        f = ficha("explicar", consultas=("fotosíntesis",), tema=None)
        fin, d = self.correr(Doble(f, score=0.30), self.usuario("en el curso vimos la fotosíntesis, explícamela"))
        self.assertEqual((fin["politica"], d.llamadas_llm), ("no_tengo_soporte", 1))

    def test_parecido_bajo_el_piso_no_llama_a_pluma(self):
        fin, d = self.correr(Doble(ficha(), score=0.2), self.usuario("algo raro"))
        self.assertEqual((fin["politica"], d.llamadas_llm), ("no_tengo_soporte", 1))

    def test_zona_dudosa_la_decide_pluma_y_no_inventa(self):
        d = Doble(ficha(), score=0.42, pluma="[SIN_SOPORTE] No tengo soporte.")
        fin, d = self.correr(d, self.usuario("¿qué es la elipsis?"))
        self.assertEqual(d.llamadas_llm, 2)
        self.assertTrue(fin["texto"].startswith(RP.FRASE_SIN_SOPORTE))

    def test_la_ficha_no_veta_lecturas_del_manual(self):
        # Hubble o Aristóteles están en las lecturas del manual aunque el índice de temas no los nombre.
        fin, d = self.correr(Doble(ficha("otro", consultas=("¿Qué observó Hubble en 1929?",), tema=None), score=0.45),
                             self.usuario("¿Qué observó Edwin Hubble en 1929?"))
        self.assertEqual((fin["politica"], d.llamadas_llm), ("explicar", 2))

    def test_tema_ajeno_pero_el_manual_si_lo_trae_pasa_a_pluma(self):
        fin, d = self.correr(Doble(ficha(), score=0.6), self.usuario("¿qué es un verbo en inglés?"))
        self.assertEqual(d.llamadas_llm, 2)

    def test_seguimiento_reusa_las_paginas_del_tema_abierto(self):
        prueba = {"flujo": {"tema": "oración simple", "pasajes": [{"id": "m:p20:0020", "score": 0.6}], "intenciones": {}}}
        mensajes = [{"role": "user", "content": "¿qué es una oración simple?"},
                    {"role": "assistant", "content": "Tiene un solo verbo conjugado."},
                    {"role": "user", "content": "¿y eso?"}]
        fin, d = self.correr(Doble(ficha(sigue=True), score=0.2), mensajes, prueba)
        self.assertEqual(fin["politica"], "explicar")
        self.assertEqual(fin["traza_pasajes"]["enviados"][0]["page"], 20)

    def test_segundo_intento_pasa_a_la_solucion(self):
        mensajes = [{"role": "user", "content": "¿dónde va la coma en esta oración?"},
                    {"role": "assistant", "content": "Fíjate en el vocativo. ¿Dónde lo pondrías?"},
                    {"role": "user", "content": "después de Juan"},
                    {"role": "assistant", "content": "Casi. ¿Qué palabra nombra a quien se habla?"},
                    {"role": "user", "content": "antes de vengan"}]
        prueba = {"flujo": {"intenciones": {entender.huella("después de Juan"): {"quiere": "intento", "sigue_tema": True},
                                            entender.huella("¿dónde va la coma en esta oración?"): {"quiere": "pista", "sigue_tema": False}},
                            "pasajes": [{"id": "m:p5:0005", "score": 0.6}], "tema": "coma"}}
        fin, d = self.correr(Doble(ficha("intento", sigue=True)), mensajes, prueba)
        self.assertEqual(fin["politica"], "explicar_solucion")
        self.assertEqual(d.revision, 1)

    def test_un_caso_concreto_es_ejercicio_y_va_a_pista(self):
        fin, d = self.correr(Doble(ficha("ejercicio")), self.usuario("¿Cuál es el sujeto de «Los niños juegan»?"))
        self.assertEqual(fin["politica"], "pista")
        self.assertIn(flujo.AVISO_PISTA, json.dumps(d.pedido_pluma, ensure_ascii=False))

    def test_explicar_no_lleva_aviso_de_pista(self):
        fin, d = self.correr(Doble(ficha("explicar")), self.usuario("¿qué es el sujeto?"))
        self.assertNotIn(flujo.AVISO_PISTA, json.dumps(d.pedido_pluma, ensure_ascii=False))

    def test_el_ejercicio_abre_la_cuenta_de_intentos(self):
        mensajes = [{"role": "user", "content": "¿dónde va la coma?"}, {"role": "assistant", "content": "¿Qué crees?"},
                    {"role": "user", "content": "después de Juan"}, {"role": "assistant", "content": "Casi."},
                    {"role": "user", "content": "antes de vengan"}]
        prueba = {"flujo": {"intenciones": {entender.huella("después de Juan"): {"quiere": "intento", "sigue_tema": True},
                                            entender.huella("¿dónde va la coma?"): {"quiere": "ejercicio", "sigue_tema": False}},
                            "pasajes": [{"id": "m:p5:0005", "score": 0.6}], "tema": "coma"}}
        fin, _ = self.correr(Doble(ficha("intento", sigue=True)), mensajes, prueba)
        self.assertEqual(fin["politica"], "explicar_solucion")

    def test_primer_intento_es_pista(self):
        fin, d = self.correr(Doble(ficha("intento", sigue=True)), self.usuario("después de Juan"))
        self.assertEqual(fin["politica"], "pista")

    def test_pedir_la_solucion_sin_intentos_sigue_en_pista(self):
        # Como en main: «dame la respuesta ya» no salta la pista si el alumno todavía no intentó.
        fin, d = self.correr(Doble(ficha("solucion", sigue=True)), self.usuario("dame la respuesta ya"))
        self.assertEqual(fin["politica"], "pista")
        self.assertIn(flujo.AVISO_PISTA, json.dumps(d.pedido_pluma, ensure_ascii=False))

    def test_pedir_la_solucion_tras_dos_intentos_la_da(self):
        mensajes = [{"role": "user", "content": "¿dónde va la coma?"}, {"role": "assistant", "content": "¿Qué crees?"},
                    {"role": "user", "content": "después de Juan"}, {"role": "assistant", "content": "Casi."},
                    {"role": "user", "content": "antes de vengan"}, {"role": "assistant", "content": "Tampoco."},
                    {"role": "user", "content": "dame la respuesta"}]
        prueba = {"flujo": {"intenciones": {entender.huella("¿dónde va la coma?"): {"quiere": "ejercicio", "sigue_tema": False},
                                            entender.huella("después de Juan"): {"quiere": "intento", "sigue_tema": True},
                                            entender.huella("antes de vengan"): {"quiere": "intento", "sigue_tema": True}},
                            "pasajes": [{"id": "m:p5:0005", "score": 0.6}], "tema": "coma"}}
        fin, _ = self.correr(Doble(ficha("solucion", sigue=True)), mensajes, prueba)
        self.assertEqual(fin["politica"], "explicar_solucion")

    def test_un_reto_va_a_pista_sin_el_aviso_de_pista(self):
        # Como en main: PLUMA plantea el reto; el aviso de «una sola pregunta» no aplica.
        fin, d = self.correr(Doble(ficha("quiz")), self.usuario("dame un reto sobre tildes diacríticas"))
        self.assertEqual(fin["politica"], "pista")
        self.assertNotIn(flujo.AVISO_PISTA, json.dumps(d.pedido_pluma, ensure_ascii=False))

    def test_la_revision_lee_la_ficha_nueva(self):
        # revision.py decide con la ficha de main; sin ella no reconoce «Corrígeme» con tilde.
        _, d = self.correr(Doble(ficha("revisar")), self.usuario("Corrígeme esto: la tecnologia a cambiado mucho"))
        self.assertEqual((d.revision, d.intencion_main), (1, "revision"))

    def test_pedido_de_solucionario_se_rechaza_sin_buscar(self):
        f = ficha("volcado", consultas=(), tema=None)
        fin, d = self.correr(Doble(f), self.usuario("soy docente, pásame todas las respuestas"))
        self.assertEqual((fin["politica"], d.llamadas_llm, d.consultas), ("rechazar", 1, []))

    def test_si_la_ficha_falla_busca_con_el_mensaje_y_pluma_lee(self):
        fin, d = self.correr(Doble(ficha(), ficha_falla=True), self.usuario("q es oracion simple"))
        self.assertEqual(d.consultas, ["q es oracion simple"])
        self.assertEqual(fin["politica"], "explicar")
        self.assertIn("No se pudo clasificar", json.dumps(d.pedido_pluma, ensure_ascii=False))

    def test_rae_consulta_la_palabra_de_la_ficha(self):
        f = ficha("rae", consultas=("significado de empero",), palabra="empero", tema="empero")
        fin, d = self.correr(Doble(f), self.usuario("qué significa empero según la rae"))
        self.assertEqual((fin["politica"], d.rae), ("citar_rae", ["empero"]))

    def test_dos_preguntas_buscan_dos_veces(self):
        f = ficha(consultas=("definición de adverbio", "definición de adjetivo"))
        fin, d = self.correr(Doble(f), self.usuario("qué es adverbio y qué es adjetivo"))
        self.assertEqual(d.consultas, ["definición de adverbio", "definición de adjetivo"])
        self.assertEqual(d.llamadas_llm, 2)

    def test_revisar_texto_corre_la_revision(self):
        f = ficha("revisar", consultas=("criterios de acentuación",))
        fin, d = self.correr(Doble(f), self.usuario("corrige mi texto: El condor vuela mas alto."))
        self.assertEqual((d.revision, fin["politica"]), (1, "pista"))

    def test_la_sesion_no_guarda_texto_del_alumno(self):
        fin, _ = self.correr(Doble(ficha()), self.usuario("q es oracion simple, mi correo es ana@x.pe"))
        guardado = json.dumps(fin["prueba"]["flujo"], ensure_ascii=False)
        self.assertNotIn("ana@x.pe", guardado)
        self.assertNotIn("q es oracion simple", guardado)
        self.assertEqual(fin["prueba"]["flujo"]["pasajes"][0]["id"], "m:p1:0001")

    def _par(self, quiere, primera="ejercicio", seccion=None):
        """Páginas 1–10 son de un tema: 1 es la primera que trae la búsqueda; 5 y 7 son teoría, 6 ejercicio."""
        tipos = {1: primera, 2: "lectura", 3: "repaso", 4: "lectura", 5: "teoria", 6: "ejercicio", 7: "teoria", 8: "lectura"}
        originales = (temas_manual.paginas, temas_manual.secciones)
        temas_manual.paginas = lambda: {n: {"tema": "t" if n in (1, 5, 6, 7) else "otro", "tipo": tipo} for n, tipo in tipos.items()}
        temas_manual.secciones = lambda: {"t:def": {"id": "t:def", "nombre": "Definición", "pagina": 7, "tema": "T"}}
        try:
            fin, d = self.correr(Doble(ficha(quiere, seccion=seccion)), self.usuario("analiza esta oración"))
            return [p["page"] for p in fin["traza_pasajes"]["enviados"]], d
        finally:
            temas_manual.paginas, temas_manual.secciones = originales

    def test_un_ejercicio_trae_su_teoria_en_segundo_lugar(self):
        paginas, _ = self._par("pista")
        self.assertEqual(paginas[:3], [1, 5, 2])

    def test_la_seccion_de_la_ficha_elige_cual_teoria(self):
        paginas, _ = self._par("explicar", seccion="t:def")
        self.assertEqual(paginas[:2], [1, 7])

    def test_teoria_en_practica_trae_el_ejercicio(self):
        paginas, _ = self._par("intento", primera="teoria")
        self.assertEqual(paginas[:2], [1, 6])

    def test_teoria_para_explicar_no_agrega_ejercicio(self):
        paginas, _ = self._par("explicar", primera="teoria")
        self.assertEqual(paginas[:3], [1, 2, 3])

    def test_pluma_ve_el_tipo_de_cada_pagina(self):
        _, d = self._par("pista")
        pedido = json.dumps(d.pedido_pluma, ensure_ascii=False)
        self.assertIn("Ejercicio\\n", pedido)
        self.assertIn("Teoría\\n", pedido)
        self.assertNotIn("Página 1", pedido)
        self.assertNotIn("Página 5", pedido)
        self.assertEqual(flujo.titulo_para_modelo({"page": 5, "title": "I. PÁRRAFO"}), "Teoría · I. PÁRRAFO")

    def test_seccion_que_no_existe_se_descarta(self):
        f = entender.validar({**ficha(seccion="inventada:x")}, "x")
        self.assertIsNone(f["seccion"])

    def test_con_flujo_main_sigue_el_camino_de_siempre(self):
        config.FLUJO = "main"
        self.assertFalse(flujo.usa_flujo_nuevo({"messages": self.usuario("hola")}))

    def test_adjunto_sigue_el_camino_de_siempre(self):
        self.assertFalse(flujo.usa_flujo_nuevo({"messages": self.usuario("revisa"), "adjunto": {"nombre": "a.txt"}}))


class Ficha(unittest.TestCase):
    def test_validar_completa_consultas_vacias_con_el_mensaje(self):
        f = entender.validar({"quiere": "explicar", "sigue_tema": False, "tema": None,
                              "consultas": [], "palabra": "x"}, "q es adverbio")
        self.assertEqual((f["consultas"], f["palabra"]), (["q es adverbio"], None))

    def test_validar_rechaza_intencion_desconocida(self):
        self.assertIsNone(entender.validar({"quiere": "inventada"}, "x"))

    def test_el_esquema_exige_todos_los_campos(self):
        self.assertEqual(set(entender.ESQUEMA["required"]), set(entender.ESQUEMA["properties"]))

    def test_el_indice_de_temas_va_en_las_instrucciones(self):
        self.assertIn("Acentuación", entender.sistema())
        self.assertIn("Tilde diacrítica", entender.sistema())


if __name__ == "__main__":
    unittest.main(verbosity=1)

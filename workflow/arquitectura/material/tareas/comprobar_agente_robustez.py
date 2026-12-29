"""Pruebas sin red de los arreglos A1-A6 del agente (documentacion/entrega/tareas.md, parte 5). No llaman a OpenAI.

A1. Si OpenAI corta la respuesta, el alumno lee el aviso de corte.
A2. El turno tiene un plazo: vencido, no se empieza otra llamada y responde el código, nunca un error.
A3. Si el revisor de la solución no da veredicto, no sale una respuesta sin revisar.
A4. El ejercicio guarda su enunciado: en una conversación larga el juez y la guardia siguen sabiendo qué se resuelve.
A6. Lo que la IA entendió al llamar a revisar_texto llega a la revisión, que no vuelve a llamar al modelo para eso.
"""
from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path

os.environ["PLUMA_SIN_RED"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import agente  # noqa: E402
import comprobar_revision_tema as CRT  # noqa: E402
import doble_revisor  # noqa: E402
import config  # noqa: E402
import entender  # noqa: E402
import flujo  # noqa: E402
import responder_pluma as RP  # noqa: E402

EJERCICIO = "Corrige: «El cartero dejó la carta, regresando a su casa dos horas después»"


def registro(accion: str, ejercicio: str = "abierto") -> dict:
    return {"lectura": "", "accion": accion, "ejercicio": ejercicio, "juicio": "no_aplica", "temas": [], "tildes": []}


def conversacion(*usuarios: str) -> list[dict]:
    mensajes = []
    for n, texto in enumerate(usuarios):
        mensajes.append({"role": "user", "content": texto})
        if n < len(usuarios) - 1:
            mensajes.append({"role": "assistant", "content": f"¿Qué parte te parece rara, número {n}?"})
    return mensajes


def con_ejercicio(**extra) -> dict:
    return {"agente": {"ejercicio": {**agente.nuevo_ejercicio(entender.huella(EJERCICIO), enunciado=EJERCICIO), **extra}}}


class Base(unittest.TestCase):
    def setUp(self):
        self.guardado = (RP.pedir_flujo, agente.buscar, agente.revela_solucion, config.JUEZ, agente.juzgar,
                         agente.errores_del_caso, config.PLAZO_TURNO_S)
        config.JUEZ = False
        agente.juzgar = lambda messages, ejercicio: None
        agente.buscar = lambda consulta, usados, en_ejercicio: "[P1] página 65 · Teoría · Gerundio\n(texto)"
        agente.errores_del_caso = lambda caso: []
        self.revisados = []
        agente.revela_solucion = lambda tarea, texto, clave, pregunta="": (self.revisados.append(texto) or False, "")
        self.revisar_real, agente.revisar = agente.revisar, doble_revisor.adaptador(agente)
        self.llamadas = 0

    def tearDown(self):
        (RP.pedir_flujo, agente.buscar, agente.revela_solucion, config.JUEZ, agente.juzgar,
         agente.errores_del_caso, config.PLAZO_TURNO_S) = self.guardado
        agente.revisar = self.revisar_real

    def guion(self, *rondas, fin="STOP"):
        """Cada ronda devuelve sus partes; la última termina con `fin` (las demás con STOP)."""
        rondas = list(rondas)

        def falso(body):
            self.llamadas += 1
            partes = rondas.pop(0)
            yield from partes
            yield {"fin": fin if not rondas else "STOP", "uso": {}}
        RP.pedir_flujo = falso

    def correr(self, messages, prueba=None):
        return list(agente.fluir({"messages": messages, "prueba": prueba or {}}))


class A1Corte(Base):
    def test_respuesta_cortada_por_tope_lleva_el_aviso(self):
        self.guion([{"functionCall": {"name": "registrar_turno", "id": "c1", "args": registro("conversa", "ninguno")}}],
                   [{"text": "¡Hola! Te cuento que el curso tiene muchos temas y el primero es"}], fin="MAX_TOKENS")
        fin = self.correr([{"role": "user", "content": "hola, de qué trata el curso?"}])[-1]
        self.assertIn(RP.AVISO_CORTE, fin["texto"])
        self.assertEqual(fin.get("fin_modelo"), "MAX_TOKENS")

    def test_respuesta_cortada_sin_cierre_lleva_el_aviso(self):
        self.guion([{"functionCall": {"name": "registrar_turno", "id": "c1", "args": registro("conversa", "ninguno")}}],
                   [{"text": "¡Hola! El curso trata de"}], fin="")
        fin = self.correr([{"role": "user", "content": "hola, de qué trata el curso?"}])[-1]
        self.assertIn(RP.AVISO_CORTE, fin["texto"])

    def test_respuesta_completa_no_lleva_aviso(self):
        self.guion([{"functionCall": {"name": "registrar_turno", "id": "c1", "args": registro("conversa", "ninguno")}}],
                   [{"text": "¡Hola! ¿Qué tema del curso quieres trabajar hoy?"}])
        fin = self.correr([{"role": "user", "content": "hola"}])[-1]
        self.assertNotIn(RP.AVISO_CORTE, fin["texto"])

    def test_si_la_guardia_la_cambio_no_se_avisa_un_corte_que_ya_no_esta(self):
        agente.revela_solucion = lambda tarea, texto, clave, pregunta="": (True, "da la corrección")
        self.guion([{"functionCall": {"name": "registrar_turno", "id": "c1", "args": registro("pide_solucion")}}],
                   [{"text": "La respuesta es: dejó la carta y regresó a"}], fin="MAX_TOKENS")
        rehacer = agente._rehacer
        agente._rehacer = lambda contenidos, crudo, nota, respaldo=agente.PISTA_FIJA: "y regresó a su casa"
        try:
            fin = self.correr(conversacion(EJERCICIO, "dámela"), con_ejercicio())[-1]
        finally:
            agente._rehacer = rehacer
        self.assertNotIn(RP.AVISO_CORTE, fin["texto"])
        self.assertNotIn("regresó", fin["texto"])


class A2Plazo(Base):
    def test_sin_tiempo_no_empieza_otra_vuelta_y_no_es_un_error(self):
        config.PLAZO_TURNO_S = 0
        self.guion([{"functionCall": {"name": "registrar_turno", "id": "c1", "args": registro("pregunta_teoria", "ninguno")}},
                    {"functionCall": {"name": "buscar_manual", "id": "c2", "args": {"consulta": "gerundio"}}}],
                   [{"text": "no debería llegar a pedirse"}])
        eventos = self.correr([{"role": "user", "content": "¿Qué es un gerundio?"}])
        self.assertEqual(self.llamadas, 1)
        self.assertEqual(eventos[-1]["estado"], "ok")
        self.assertTrue(eventos[-1]["texto"].startswith(agente.SIN_TIEMPO))

    def test_sin_tiempo_con_ejercicio_abierto_sale_la_pista_del_codigo(self):
        config.PLAZO_TURNO_S = 0
        self.guion([{"functionCall": {"name": "registrar_turno", "id": "c1", "args": registro("pide_ayuda")}}],
                   [{"text": "La respuesta es: y regresó a su casa."}])
        fin = self.correr(conversacion(EJERCICIO, "no sé"), con_ejercicio())[-1]
        self.assertEqual(self.llamadas, 1)
        self.assertNotIn("regresó", fin["texto"])
        self.assertEqual(fin["politica"], "pista")
        self.assertEqual(self.revisados, [])      # no se gasta otra llamada en revisar un texto del código

    def test_sin_tiempo_la_memoria_no_avanza(self):
        # Le tocaba la solución (3.er pedido de ayuda): vencido el plazo no la recibe, así que no queda como explicada.
        config.PLAZO_TURNO_S = 0
        prueba = con_ejercicio(pasos=2)
        self.guion([{"functionCall": {"name": "registrar_turno", "id": "c1", "args": registro("pide_ayuda")}}],
                   [{"text": "no debería llegar a pedirse"}])
        fin = self.correr(conversacion(EJERCICIO, "no sé", "sigo sin saber", "ni idea"), prueba)[-1]
        ejercicio = fin["prueba"]["agente"]["ejercicio"]
        self.assertFalse(ejercicio["explico"])
        self.assertEqual(ejercicio["pasos"], 2)

    def test_con_tiempo_todo_sigue_igual(self):
        config.PLAZO_TURNO_S = 60
        self.guion([{"functionCall": {"name": "registrar_turno", "id": "c1", "args": registro("pregunta_teoria", "ninguno")}}],
                   [{"text": "El gerundio es una forma no personal del verbo [P1]."}])
        fin = self.correr([{"role": "user", "content": "¿Qué es un gerundio?"}])[-1]
        self.assertIn("forma no personal", fin["texto"])
        self.assertEqual(self.llamadas, 2)


class A3RevisorCaido(Base):
    def test_sin_veredicto_con_ejercicio_abierto_no_sale_el_texto_sin_revisar(self):
        agente.revela_solucion = lambda tarea, texto, clave, pregunta="": (self.revisados.append(texto) and None, "")
        self.guion([{"functionCall": {"name": "registrar_turno", "id": "c1", "args": registro("pide_ayuda")}}],
                   [{"text": "Fíjate: debería ser «y regresó a su casa»."}])
        fin = self.correr(conversacion(EJERCICIO, "ayúdame"), con_ejercicio())[-1]
        self.assertEqual(len(self.revisados), 1)
        self.assertNotIn("regresó", fin["texto"])
        self.assertEqual(fin["politica"], "pista")

    def test_el_revisor_que_falla_devuelve_none_y_no_false(self):
        original = RP.pedir

        def caido(body, reintentos=None, url=None):
            raise RuntimeError("OpenAI no responde")
        RP.pedir = caido
        agente.revisar = self.revisar_real          # la real, no el doble de las demás pruebas
        try:
            self.assertEqual(self.guardado[2]("ejercicio", "texto", "clave"), (None, ""))
            self.assertEqual(agente.revisar("ejercicio", "texto", "clave", metodo={})["revela"], None)
        finally:
            RP.pedir = original

    def test_la_guardia_de_los_parrafos_tampoco_deja_pasar_sin_veredicto(self):
        prep = {"usados": [], "guardia_salida": {"revisar": lambda visible: (None, ""), "nota": lambda que: "",
                                                 "respaldo": "PISTA SEGURA"}}
        original = RP._completa
        RP._completa = lambda p: ("La palabra mal escrita es «mama».", "STOP")
        try:
            self.assertEqual(RP.con_guardia(prep), ("PISTA SEGURA", "STOP"))
        finally:
            RP._completa = original


RETO = "Corrige la oración: «Los alumnos estaba cansados»."


class A4Enunciado(unittest.TestCase):
    def test_un_caso_del_alumno_guarda_su_enunciado(self):
        estado = agente._estado({})
        agente.paso_del_metodo(registro("abre_ejercicio", "ninguno"), estado, None, [{"role": "user", "content": EJERCICIO}])
        self.assertEqual(estado["ejercicio"]["enunciado"], EJERCICIO)
        self.assertEqual(agente.nuevo_ejercicio("h", {"tema": "verbo", "id": "r1"}, enunciado=RETO)["enunciado"], RETO)

    def test_en_una_conversacion_larga_el_juez_sigue_teniendo_el_caso_del_alumno(self):
        ejercicio = agente.nuevo_ejercicio(entender.huella(EJERCICIO), enunciado=EJERCICIO)
        larga = conversacion(*[f"otra cosa {n}" for n in range(20)], "y regresó a su casa")   # EJERCICIO ya no está
        tarea = agente.texto_de_tarea(larga, ejercicio)
        self.assertIn("regresando a su casa dos horas después", tarea)
        self.assertIn("Lo último que preguntó EDÜKA", tarea)

    def test_en_una_conversacion_larga_el_juez_sigue_teniendo_el_reto(self):
        ejercicio = agente.nuevo_ejercicio("h", {"tema": "verbo", "id": "r1"}, enunciado=RETO)
        larga = conversacion(*[f"otra cosa {n}" for n in range(20)], "los alumnos estaban cansados")
        tarea = agente.texto_de_tarea(larga, ejercicio)
        self.assertIn("Los alumnos estaba cansados", tarea)
        self.assertIn("Lo último que preguntó EDÜKA", tarea)

    def test_sin_enunciado_guardado_queda_como_antes(self):
        ejercicio = agente.nuevo_ejercicio(entender.huella(EJERCICIO))
        self.assertNotIn("enunciado", ejercicio)
        self.assertEqual(agente.texto_de_tarea(conversacion("hola", "y regresó"), ejercicio), "")


    def test_el_enunciado_tiene_tope(self):
        largo = "x" * 5000
        self.assertEqual(len(agente.nuevo_ejercicio("h", enunciado=largo)["enunciado"]), agente.MAX_ENUNCIADO)

    def test_con_el_mensaje_en_el_historial_se_usa_el_historial(self):
        ejercicio = agente.nuevo_ejercicio(entender.huella(EJERCICIO), enunciado="otro texto guardado")
        tarea = agente.texto_de_tarea(conversacion(EJERCICIO, "y regresó"), ejercicio)
        self.assertIn("regresando", tarea)
        self.assertNotIn("otro texto guardado", tarea)


class A6FichaDelAgente(unittest.TestCase):
    # Los dobles de la revisión por tema (comprobar_revision_tema), sin heredar sus pruebas.
    setUp = CRT.RevisionPorTema.setUp
    tearDown = CRT.RevisionPorTema.tearDown

    def test_los_temas_valen_solo_si_el_alumno_los_nombro(self):
        mensaje = "Revisa las tildes y la cohesión de mi texto: Ayer fui al cine con mi mama."
        ficha = agente.ficha_de_revision({"temas": [{"tema": "acentuacion", "palabras": "las tildes"},
                                                    {"tema": "coma", "palabras": "las comas"}],
                                          "fuera": "la cohesión"}, mensaje)
        self.assertEqual((ficha["quiere"], ficha["revisar_temas"], ficha["revisar_fuera"]),
                         ("revisar", ["acentuacion"], "la cohesión"))
        sin_nombrar = agente.ficha_de_revision({"temas": [{"tema": "verbo", "palabras": "los verbos"}], "fuera": ""},
                                               "Corrige mi párrafo: Ayer fui al cine.")
        # T15: sin un tema nombrado no hay menú: se revisa lo visto en clase («todos») y se le avisa.
        self.assertEqual((sin_nombrar["revisar_temas"], sin_nombrar["revisar_fuera"], sin_nombrar.get("todos_por_defecto")),
                         (["todos"], None, True))

    def test_una_oracion_suelta_se_lee_como_siempre(self):
        llamadas = []
        original = entender.entender
        entender.entender = lambda messages, llamar, sesion: llamadas.append(1) or original(messages, llamar, sesion)
        try:
            RP.pedir = lambda body, reintentos=None, url=RP.LLM_URL: {"candidates": []}
            ficha = agente.ficha_de_revision({"temas": [], "fuera": ""}, "Revisa esta oración: «Los libros, son buenos.»")
            list(flujo.fluir({"messages": [{"role": "user", "content": "Revisa esta oración: «Los libros, son buenos.»"}],
                              "prueba": {}, "agente_revisar": True, "ficha_agente": ficha}))
        except Exception:  # noqa: BLE001 — aquí solo importa si se llamó a entender
            pass
        finally:
            entender.entender = original
        self.assertEqual(llamadas, [1])

    def test_la_revision_usa_la_ficha_del_agente_sin_llamar_al_modelo(self):
        doble = CRT.Doble([])          # sin fichas: si la revisión llamara a entender, se notaría
        llamadas_ficha = []
        original = doble.pedir
        doble.pedir = lambda body, reintentos=None, url=RP.LLM_URL: llamadas_ficha.append(url) or original(body)
        RP.pedir, RP.pedir_flujo, RP.recuperar = doble.pedir, doble.pedir_flujo, doble.recuperar
        RP.generar_revision = doble.generar_revision
        # Un párrafo (más de 200 caracteres): la ficha del agente vale solo con un texto de verdad.
        parrafo = ("Fíjate solo en las tildes de esto que escribí: " + CRT.TEXTO.split(": ", 1)[1]
                   + " Después volvimos caminando a la casa y conversamos sobre la historia durante un buen rato.")
        self.assertGreaterEqual(len(parrafo), 200)
        ficha = agente.ficha_de_revision({"temas": [{"tema": "acentuacion", "palabras": "las tildes"}], "fuera": ""}, parrafo)
        mensajes = [{"role": "user", "content": parrafo}]
        fin = list(flujo.fluir({"messages": mensajes, "prueba": {}, "agente_revisar": True, "ficha_agente": ficha}))[-1]
        self.assertEqual(llamadas_ficha, [])
        self.assertEqual(fin["politica"], "pista")
        self.assertEqual(doble.detecciones, 1)

    def test_con_una_revision_en_curso_se_lee_el_mensaje_como_siempre(self):
        previo = {"por_tema": True, "elegidos": [], "texto": "", "errores": []}
        self.assertTrue(flujo._revision_en_curso(previo))
        self.assertFalse(flujo._revision_en_curso(None))
        self.assertFalse(flujo._revision_en_curso({"por_tema": True, "elegidos": ["acentuacion"], "detectados": ["acentuacion"],
                                                   "errores": [{"tema": "acentuacion", "estado": "corregido"}]}))

    def test_lo_que_no_se_pudo_comprobar_vuelve_a_la_revision(self):
        # PR #103: tras «No pude revisar ahora…», el mensaje siguiente tiene que llegar a la revisión para reintentar.
        previo = {"por_tema": True, "elegidos": ["acentuacion"], "detectados": ["acentuacion"], "texto": "",
                  "errores": [{"tema": "acentuacion", "fragmento": "mama", "estado": "pendiente", "respaldo": "sin_comprobar"}]}
        self.assertTrue(agente._texto_pendiente({"prueba": {"revision": previo}}))
        self.assertTrue(flujo._revision_en_curso(previo))
        previo["errores"][0]["respaldo"] = "no"          # buscó y el manual no la trae: ya no queda nada
        self.assertFalse(agente._texto_pendiente({"prueba": {"revision": previo}}))

    def test_revisar_texto_declara_temas_y_fuera(self):
        decl = next(d for d in agente.herramientas()[0]["functionDeclarations"] if d["name"] == "revisar_texto")
        # T14: también dónde empieza y termina su texto (el saludo y el pedido quedan fuera).
        self.assertEqual(sorted(decl["parameters"]["properties"]), ["fin", "fuera", "inicio", "temas"])
        self.assertIn("todos", json.dumps(decl, ensure_ascii=False))


# ---------- R1 · con un texto en revisión, la IA lee primero cada mensaje ----------

REVISION_ABIERTA = {"por_tema": True, "elegidos": ["acentuacion"], "detectados": ["acentuacion"], "huella": "h", "fecha": "2027-02-13",
                    "errores": [{"tema": "acentuacion", "caso": "tilde en palabra aguda", "tipo": "tilde", "fragmento": "mama",
                                 "correccion": "mamá", "estado": "pendiente", "respaldo": "si", "pagina": 12,
                                 "cita": "Las palabras agudas llevan tilde cuando terminan en vocal, n o s."}]}
PARRAFO = "Revisa las tildes de mi párrafo: Ayer fui al cine con mi mama y despues comimos."


class R1LeePrimero(Base):
    def setUp(self):
        super().setUp()
        self.delegados, self.lecturas = [], []
        self.delegar = agente._delegar

        def falso(data, estado, revisar=False, ficha=None, temas=None, lectura=None, recorte=None):
            self.delegados.append({"revisar": revisar, "temas": temas})
            self.lecturas.append(lectura)
            yield {"tipo": "fin", "texto": "(revisión)", "politica": "pista", "estado": "ok"}
        agente._delegar = falso

    def tearDown(self):
        agente._delegar = self.delegar
        super().tearDown()

    def con_texto(self, *usuarios):
        return conversacion(PARRAFO, *usuarios), {"revision": json.loads(json.dumps(REVISION_ABIERTA)), "flujo": {"x": 1}}

    def test_si_sigue_con_su_texto_pasa_a_la_revision(self):
        self.guion([{"functionCall": {"name": "seguir_revision", "id": "c1", "args": {}}}])
        self.correr(*self.con_texto("mama"))
        self.assertEqual(self.delegados, [{"revisar": False, "temas": None}])

    def test_si_pide_otro_tema_la_revision_recibe_esos_temas(self):
        args = {"temas": [{"tema": "verbo", "palabras": "verbo"}], "fuera": ""}
        self.guion([{"functionCall": {"name": "revisar_texto", "id": "c1", "args": args}}])
        self.correr(*self.con_texto("quiero tocar temas ahora de verbo"))
        self.assertEqual(self.delegados[0]["temas"], ["verbo"])

    def test_la_nota_le_dice_que_hay_un_texto_en_revision_con_sus_errores(self):
        notas = []

        def falso(body):
            notas.append(json.dumps(body["contents"], ensure_ascii=False))
            yield {"functionCall": {"name": "seguir_revision", "id": "c1", "args": {}}}
            yield {"fin": "STOP", "uso": {}}
        RP.pedir_flujo = falso
        self.correr(*self.con_texto("no sé"))
        # T13: la IA ve los errores comprobados, numerados y con su corrección, para leer lo que responde el alumno.
        self.assertIn("Hay un texto suyo en revisión", notas[0])
        self.assertIn("acentuación", notas[0].lower())
        self.assertIn("1. [por corregir; es el que se trabaja ahora]", notas[0])
        self.assertIn("mamá", notas[0])

    def test_si_pregunta_otra_cosa_responde_y_la_revision_no_se_pierde(self):
        self.guion([{"functionCall": {"name": "registrar_turno", "id": "c1", "args": registro("pregunta_teoria", "ninguno")}}],
                   [{"text": "Un verbo expresa una acción, un estado o un proceso [P1]."}])
        mensajes, prueba = self.con_texto("¿qué es un verbo?")
        fin = self.correr(mensajes, prueba)[-1]
        self.assertEqual(self.delegados, [])
        self.assertIn("Un verbo expresa", fin["texto"])
        self.assertEqual(fin["prueba"]["revision"], REVISION_ABIERTA)        # el guardado reemplaza todo: se conserva
        self.assertEqual(fin["prueba"]["flujo"], {"x": 1})
        self.assertIn("mamá", "".join(self.revisados) + json.dumps(REVISION_ABIERTA, ensure_ascii=False))

    def test_si_su_respuesta_revela_la_correccion_no_sale(self):
        claves = []
        agente.revela_solucion = lambda tarea, texto, clave, pregunta="": (claves.append(clave) or "mamá" in texto, "la corrección")
        rehacer = agente._rehacer
        agente._rehacer = lambda contenidos, crudo, nota, respaldo=agente.PISTA_FIJA: "Se escribe mamá, con tilde."
        try:
            self.guion([{"functionCall": {"name": "registrar_turno", "id": "c1", "args": registro("pregunta_teoria", "ninguno")}}],
                       [{"text": "En tu texto, «mama» se escribe mamá."}])
            fin = self.correr(*self.con_texto("¿cómo se escribe mama?"))[-1]
        finally:
            agente._rehacer = rehacer
        self.assertIn("mamá", claves[0])                                    # la guardia conoce la corrección pendiente
        self.assertTrue(fin["texto"].startswith(agente.TEXTO_EN_ESPERA))
        self.assertNotIn("mamá", fin["texto"])

    def test_sin_veredicto_tampoco_sale(self):
        agente.revela_solucion = lambda tarea, texto, clave, pregunta="": (None, "")
        self.guion([{"functionCall": {"name": "registrar_turno", "id": "c1", "args": registro("conversa", "ninguno")}}],
                   [{"text": "¡Claro! Cuando quieras seguimos."}])
        fin = self.correr(*self.con_texto("gracias"))[-1]
        self.assertTrue(fin["texto"].startswith(agente.TEXTO_EN_ESPERA))

    def test_sin_texto_en_revision_seguir_revision_no_delega(self):
        self.guion([{"functionCall": {"name": "seguir_revision", "id": "c1", "args": {}}}],
                   [{"text": "¡Hola! ¿Qué tema quieres trabajar?"}])
        fin = self.correr([{"role": "user", "content": "hola"}])[-1]
        self.assertEqual(self.delegados, [])
        self.assertIn("¿Qué tema quieres trabajar?", fin["texto"])


class R1TemasEnLaRevision(unittest.TestCase):
    setUp = CRT.RevisionPorTema.setUp
    tearDown = CRT.RevisionPorTema.tearDown

    def test_los_temas_que_leyo_el_agente_cambian_los_de_la_revision(self):
        # «quiero tocar temas ahora de verbo»: ENTENDER lo leyó como «explicar», pero la IA del agente leyó el tema.
        doble = CRT.Doble([CRT.ficha(), CRT.ficha("intento", ["acentuacion"], sigue=True, dice="las tildes"), CRT.ficha("explicar")])
        _, segundo = self.conversar_dos(doble)
        mensajes = [{"role": "user", "content": CRT.TEXTO}, {"role": "assistant", "content": "¿Qué reviso?"},
                    {"role": "user", "content": "las tildes"}, {"role": "assistant", "content": segundo["texto"]},
                    {"role": "user", "content": "quiero tocar temas ahora de verbo"}]
        fin = list(flujo.fluir({"messages": mensajes, "prueba": segundo["prueba"], "temas_agente": ["verbo"]}))[-1]
        self.assertEqual(fin["prueba"]["revision"]["elegidos"], ["verbo"])

    def conversar_dos(self, doble):
        return CRT.RevisionPorTema.conversar(self, doble, [CRT.TEXTO, "las tildes"])


if __name__ == "__main__":
    unittest.main(verbosity=1)

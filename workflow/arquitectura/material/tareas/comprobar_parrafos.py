#!/usr/bin/env python3
"""Corregir párrafos, sin red: solo lo visto en clase, sin inventar errores y reconociendo la corrección bien hecha.

Corre por el camino publicado (flujo agente, que pasa los párrafos a flujo.py). El detector, el juez, la búsqueda y el
modelo que escribe son dobles; la fecha se fija como en una cuenta de prueba. Los párrafos son inventados.
"""
from __future__ import annotations

import json
import os
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from pathlib import Path

os.environ["PLUMA_SIN_RED"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import agente  # noqa: E402
import calendario_curso  # noqa: E402
import config  # noqa: E402
import entender  # noqa: E402
import error_proveedor  # noqa: E402
import esquemas  # noqa: E402
import flujo  # noqa: E402
import responder_pluma as RP  # noqa: E402
import revision  # noqa: E402
import temas_manual  # noqa: E402

CORPUS = {f"m:p{n}": {"id": f"m:p{n}", "page": n, "title": f"Página {n}", "text": f"texto de la página {n}"}
          for n in range(1, 170)}

# Un error por tema (dos si el calendario lo parte): (tema del detector, caso, tipo, fragmento, corrección, oración).
ERRORES = [
    ("coma", "oraciones separadas con coma", "puntuacion", "temprano, Nadie", "temprano. Nadie", "Llegamos temprano, Nadie abrió la puerta."),
    ("acentuacion", "tilde en hiato", "tilde", "tecnologia", "tecnología", "La tecnologia ayuda en casa."),
    ("acentuacion", "más, adverbio de cantidad", "tilde", "mas", "más", "Hoy leemos mas que antes."),
    ("letras", "b/v", "otro", "absorver", "absorber", "La esponja puede absorver el agua."),
    ("sustantivo", "género del sustantivo", "concordancia", "Las problemas", "Los problemas", "Las problemas siguen."),
    ("adjetivo", "apócope del adjetivo numeral", "otro", "primer semana", "primera semana", "Fue la primer semana de clases."),
    ("adjetivo", "grado comparativo", "otro", "más mejor", "mejor", "Este libro es más mejor."),
    ("articulo", "artículo ante a tónica", "otro", "la aula", "el aula", "Limpiamos la aula grande."),
    ("adverbio", "adverbio invariable", "otro", "media cansada", "medio cansada", "Rosa quedó media cansada."),
    ("pronombres", "posesivo tras adverbio", "otro", "detrás mío", "detrás de mí", "Se sentó detrás mío."),
    ("verbo", "haber impersonal", "otro", "Habían muchas", "Había muchas", "Habían muchas sillas."),
    ("verboides", "gerundio de posterioridad", "otro", "cayó, rompiéndose", "cayó y se rompió", "El vaso cayó, rompiéndose luego."),
    ("nexos", "dequeísmo", "otro", "Pienso de que", "Pienso que", "Pienso de que vendrá."),
    ("coma", "coma entre sujeto y verbo", "puntuacion", "alumnos, leen", "alumnos leen", "Los alumnos, leen mucho."),
    ("punto-y-coma", "punto y coma ante sin embargo", "puntuacion", "llovía, sin embargo", "llovía; sin embargo", "Ayer llovía, sin embargo salimos."),
    ("oracion", "locución", "otro", "a grosso modo", "grosso modo", "Lo explicó a grosso modo."),
    ("sujeto", "concordancia sujeto y verbo", "concordancia", "es grande", "son grandes", "Las diferencias es grande."),
    ("objetos", "leísmo", "otro", "le vi", "la vi", "A María le vi ayer."),
    ("circunstancial", "régimen del complemento", "otro", "bajo a mi", "desde mi", "Lo miro bajo a mi ventana."),
    ("predicativos", "concordancia del predicativo subjetivo", "concordancia", "llegaron cansado", "llegaron cansados", "Ellos llegaron cansado."),
    ("voz-pasiva", "pasiva refleja", "concordancia", "se vende casas", "se venden casas", "Aquí se vende casas."),
    ("correo", "despedida del correo", "otro", "Chau nomás", "Atentamente", "Chau nomás."),
]
PARRAFO = "Revisa mi párrafo: " + " ".join(e[5] for e in ERRORES)
SEMANA_1 = ["temprano. Nadie", "tecnología", "más", "absorber", "Los problemas", "primera semana"]
HASTA_13 = [*SEMANA_1, "mejor", "el aula", "medio cansada"]
HASTA_30 = [*HASTA_13, "detrás de mí", "Había muchas", "cayó y se rompió", "Pienso que", "alumnos leen", "llovía; sin embargo"]
ESPERADO = {
    "2027-01-05": ["temprano. Nadie"],
    "2027-01-08": SEMANA_1,
    "2027-01-13": HASTA_13,
    "2027-01-19": [*HASTA_13, "detrás de mí"],
    "2027-01-22": [*HASTA_13, "detrás de mí", "Había muchas"],
    "2027-01-30": HASTA_30,
    "2027-02-13": [*HASTA_30, "grosso modo", "son grandes", "la vi", "desde mi", "llegaron cansados", "se venden casas"],
}
GIULIANA = ("Revisa mi párrafo: La tecnologia cambió la forma de estudiar. Lo más importante es la manera y técnica que se usa "
            "más que el medio. Ademas, las diferencias entre ambos metodos es grande, segun varios autores.")


def propuesta(tema, caso, tipo, fragmento, correccion, *_):
    return {"tema": tema, "caso": caso, "tipo": tipo, "fragmento": fragmento, "correccion": correccion, "regla": "regla del caso"}


def ficha(quiere="revisar", temas=(), dice=None, corrige=(), consultas=("revisión",)):
    return {"analisis": "", "quiere": quiere, "sigue_tema": True, "tema": None, "seccion": None, "consultas": list(consultas),
            "palabra": None, "respuesta": None, "motivo": None, "corrige": list(corrige), "revisar_temas": list(temas),
            "revisar_dice": dice, "falta": None, "avanza": False, "tildes": []}


def llamada(nombre, **args):
    return {"functionCall": {"name": nombre, "id": "c", "args": args}}


def registro(accion, temas=(), **args):
    return llamada("registrar_turno", **{"lectura": "", "accion": accion, "ejercicio": "abierto", "juicio": "no_aplica",
                                         "temas": list(temas), "tildes": [], **args})


class Base(unittest.TestCase):
    def setUp(self):
        nombres = ("pedir", "pedir_flujo", "recuperar", "indice", "version_del_indice", "generar_revision", "_revisor")
        self.antes = {n: getattr(RP, n) for n in nombres}
        self.config = config.FLUJO, config.PISO, config.JUEZ
        config.FLUJO, config.PISO, config.JUEZ = "agente", "0.40", True
        RP.indice = lambda: {"corpus": CORPUS, "version_indice": "prueba"}
        RP.version_del_indice = lambda: "prueba"
        RP.recuperar, RP.pedir, RP.pedir_flujo, RP.generar_revision = self.recuperar, self.pedir, self.pedir_flujo, self.detector
        # Hilo propio por prueba: un juez en segundo plano de una prueba anterior no puede caer en la siguiente.
        RP._revisor = ThreadPoolExecutor(max_workers=config.HILOS_CHAT)
        RP._cache_busqueda.clear()
        self.propuestas, self.solo_tildes = [propuesta(*e) for e in ERRORES], [propuesta(*ERRORES[1]), propuesta(*ERRORES[2])]
        self.caido, self.cae_segunda, self.detecciones, self.fichas, self.guion, self.notas, self.claves = False, False, 0, [], [], [], []
        self.veredicto = "incorrecta"
        self.fijar("2027-02-13")

    def tearDown(self):
        RP._revisor.shutdown(wait=True)
        for n, valor in self.antes.items():
            setattr(RP, n, valor)
        config.FLUJO, config.PISO, config.JUEZ = self.config
        os.environ.pop("PLUMA_FECHA_PRUEBA", None)

    def fijar(self, dia):
        os.environ["PLUMA_FECHA_PRUEBA"] = dia

    # ---------- Dobles ----------

    def recuperar(self, consulta, k=5):
        """La búsqueda del tema trae su teoría; cualquier otra, nada parecido."""
        tema = max((t for t in temas_manual._temas() if consulta.startswith(t["tema"])), key=lambda t: len(t["tema"]), default=None)
        desde, score = (tema["paginas"][0], 0.7) if tema else (1, 0.1)
        return [{"passage_id": f"m:p{n}", "page": n, "title": f"Página {n}", "text": "teoría", "score": score}
                for n in range(desde, desde + 2)]

    def detector(self, sistema, usuario, esquema=None):
        self.detecciones += 1
        if self.caido or (self.cae_segunda and sistema == revision.SISTEMA_TILDES):
            raise error_proveedor.ErrorProveedor("HTTP 503")
        if sistema == revision.SISTEMA_TILDES:
            return json.dumps({"errores": [{k: e[k] for k in ("tipo", "fragmento", "correccion", "regla")} for e in self.solo_tildes]})
        if sistema == revision.SISTEMA_DETECTAR:
            return json.dumps({"errores": [{k: e[k] for k in ("tipo", "fragmento", "correccion", "regla")}
                                           for e in self.propuestas if e["tipo"] in ("tilde", "puntuacion", "concordancia")]})
        return json.dumps({"errores": [e for e in self.propuestas if f"{e['tema']} = " in sistema]})

    def pedir(self, body, reintentos=None, url=None):
        nombre = body["generationConfig"].get("nombreEsquema")
        if nombre == "ficha":
            dato = self.fichas.pop(0)
        else:
            self.claves.append(body["contents"][0]["parts"][0]["text"])
            dato = ({"revela": False, "que": None} if nombre == "revisor" else
                    {"analisis": "", "respuesta": self.veredicto, "motivo": None, "falta": None, "avanza": False})
        return {"candidates": [{"content": {"parts": [{"text": json.dumps(dato)}]}}]}

    def pedir_flujo(self, body):
        self.notas.append(json.dumps([c for c in body["contents"] if c["role"] != "model"], ensure_ascii=False))
        yield self.guion.pop(0) if self.guion else {"text": "Mira esa oración: ¿qué cambiarías? [P1]"}
        yield {"fin": "STOP", "uso": {}}

    # ---------- Conversación ----------

    def abrir(self):
        self.mensajes, self.prueba = [], {}

    def decir(self, texto, *fichas, guion=(), cuenta_prueba=True):
        self.fichas, self.guion, self.notas, self.claves = list(fichas), list(guion), [], []
        self.mensajes.append({"role": "user", "content": texto})
        fin = list(RP.fluir({"messages": self.mensajes, "prueba": self.prueba, "cuenta_prueba": cuenta_prueba}))[-1]
        self.mensajes.append({"role": "assistant", "content": fin["texto"]})
        self.prueba = json.loads(json.dumps(fin.get("prueba") or {}))
        return fin

    def pegar(self, parrafo, **kw):
        self.abrir()
        return self.decir(parrafo, ficha(), guion=[llamada("revisar_texto")], **kw)

    def pedir_tema(self, dice, *temas):
        return self.decir(dice, ficha("intento", temas, dice))

    def actual(self):
        estado = self.prueba["revision"]
        return revision.error_actual(estado, [])

    def recorrer(self):
        """Corrige cada error que EDÜKA le pone delante y devuelve cuáles fueron."""
        vistos = []
        while (error := self.actual()) is not None:
            vistos.append(error["correccion"])
            fin = self.decir(error["correccion"], ficha("intento"))
            self.assertNotEqual((self.actual() or {}).get("correccion"), error["correccion"], "no reconoció la corrección")
        return vistos, fin


class SoloLoVisto(Base):
    def test_todo_es_exactamente_lo_visto_en_las_siete_fechas(self):
        for dia, esperado in ESPERADO.items():
            with self.subTest(dia=dia):
                self.fijar(dia)
                self.pegar(PARRAFO)
                self.pedir_tema("todo", "todos")
                ocultos = [e for e in ERRORES if e[4] not in esperado]
                for e in ocultos:
                    self.assertFalse(any(f"→ <entrada_estudiante>{e[4]}<" in n for n in self.notas), f"{dia}: {e[4]}")
                vistos, fin = self.recorrer()
                self.assertCountEqual(vistos, esperado)
                self.assertEqual(fin["politica"], "felicitar")
                self.assertNotIn("Ya no quedan errores", fin["texto"])   # quedan los de lo no visto
                self.assertIn("la estructura del párrafo", fin["texto"])  # se vio el 4/1: también es «todo»

    def test_el_mismo_texto_otra_semana_muestra_mas_sin_volver_a_detectar(self):
        self.fijar("2027-01-05")
        self.pegar(PARRAFO)
        self.pedir_tema("todo", "todos")
        antes = self.detecciones
        self.assertEqual(len(revision.visibles(self.prueba["revision"])), 1)
        self.fijar("2027-01-08")
        self.decir("sigue revisando todo", ficha("revisar", ["todos"], "todo"))
        self.assertEqual(len(revision.visibles(self.prueba["revision"])), len(SEMANA_1))
        self.assertEqual(self.detecciones, antes)

    def test_un_texto_terminado_no_se_reabre_solo_al_dia_siguiente(self):
        self.fijar("2027-01-05")
        self.pegar(PARRAFO)
        self.pedir_tema("todo", "todos")
        self.recorrer()
        self.fijar("2027-01-08")
        fin = self.decir("hola", guion=[registro("conversa", ejercicio="ninguno"), {"text": "¡Hola! ¿Qué quieres trabajar?"}])
        self.assertEqual(fin["politica"], "social")

    def test_lo_que_se_vio_entre_dos_mensajes_ya_cuenta(self):
        self.fijar("2027-01-05")
        self.pegar(PARRAFO)
        self.pedir_tema("todo", "todos")
        self.fijar("2027-01-08")
        fin = self.decir("temprano. Nadie", ficha("intento"))
        self.assertEqual(fin["politica"], "pista")                 # no da el texto por terminado
        self.assertEqual(self.actual()["correccion"], "tecnología")

    def test_el_menu_sale_del_calendario(self):
        casos = {"2027-01-05": (["párrafo y oración"], ["acentuación", "coma", "verbo"]),
                 "2027-01-06": (["acentuación (reglas generales"], ["diacrítica", "letras", "coma"]),
                 "2027-01-08": (["acentuación", "ortografía de letras", "sustantivo", "adjetivo (clases)"], ["coma", "verbo", "grados"]),
                 "2027-01-30": (["la coma", "punto y coma", "nexos"], ["sujeto", "pasiva", "correo"])}
        for dia, (si, no) in casos.items():
            self.fijar(dia)
            texto = self.pegar(PARRAFO)["texto"]
            for nombre in si:
                self.assertIn(nombre, texto, dia)
            for nombre in no:
                self.assertNotIn(nombre, texto, dia)

    def test_antes_de_empezar_el_curso_no_nombra_temas(self):
        self.fijar("2026-12-28")
        self.assertIn("Todavía no han visto temas en clase", self.pegar(PARRAFO)["texto"])
        fin = self.pedir_tema("todo", "todos")
        self.assertIn("Todavía no han visto temas en clase", fin["texto"])
        self.assertIsNone(self.actual())

    def test_si_se_quito_algo_dice_que_reviso(self):
        self.fijar("2027-01-05")
        self.propuestas = [propuesta(*ERRORES[1])]
        self.pegar(PARRAFO)
        self.pedir_tema("todo", "todos")
        self.assertIn("Se corrige solo lo que ya vieron en clase (párrafo y oración)", self.notas[-1])
        self.assertIn("no digas que el texto está libre de errores", self.notas[-1])
        self.assertIn("cinco o seis oraciones", self.notas[-1])     # la estructura sí se vio
        self.assertNotIn("tecnología", self.notas[-1].split("Revisión verificada")[1])
        estado = {**self.prueba["revision"], "fecha": "2027-01-06"}
        self.assertIn("Revisé lo que ya vieron en clase (párrafo y oración", flujo.frase_sin_pendientes({**estado, "errores": []}))

    def test_el_tema_que_nombra_se_revisa_aunque_no_se_haya_visto(self):
        self.fijar("2027-01-05")
        self.pegar(PARRAFO)
        self.pedir_tema("las comas", "coma")
        self.assertEqual({e["correccion"] for e in revision.visibles(self.prueba["revision"])}, {"alumnos leen", "temprano. Nadie"})
        self.assertEqual(self.pedir_tema("la voz pasiva", "voz-pasiva")["politica"], "pista")
        self.assertEqual(self.actual()["correccion"], "se venden casas")

    def test_la_vispera_entra_lo_de_la_evaluacion(self):
        def ve(dia, n):
            return revision.visto(dict(propuesta(*ERRORES[n]), tipo=ERRORES[n][2]), date.fromisoformat(dia))
        adverbio, verbo, oracion, predicativo = 8, 10, 15, 19
        for n, clase, vispera in ((adverbio, "2027-01-11", "2027-01-12"), (verbo, "2027-01-20", "2027-01-21"),
                                  (oracion, "2027-01-31", "2027-02-01"), (predicativo, "2027-02-07", "2027-02-08")):
            self.assertFalse(ve(clase, n), clase)
            self.assertTrue(ve(vispera, n), vispera)
        # Sin evaluación al día siguiente, lo dictado ese día espera a mañana.
        self.assertFalse(ve("2027-01-25", 11))
        self.assertTrue(ve("2027-01-26", 11))

    def test_tema_a_medias_sin_marca_espera_al_tema_entero(self):
        suelto = {"tema": "adjetivo", "tipo": "otro", "caso": "uso del adjetivo", "correccion": "x"}
        self.assertFalse(revision.visto(suelto, date(2027, 1, 8)))
        self.assertTrue(revision.visto(suelto, date(2027, 1, 12)))
        mente = {"tema": "acentuacion", "tipo": "tilde", "clase": "esdrújula", "correccion": "fácilmente"}
        self.assertFalse(revision.visto(mente, date(2027, 1, 6)))
        self.assertTrue(revision.visto(mente, date(2027, 1, 7)))

    def test_las_marcas_usan_los_subtemas_del_calendario(self):
        pares = {(c["tema"], c["subtema"]) for c in calendario_curso.CALENDARIO["contenidos"]}
        self.assertEqual(set(revision.MARCAS_SUBTEMA) - pares, set())

    def test_un_adjunto_sigue_la_misma_regla(self):
        errores = [{"tipo": "tilde", "clase": "hiato", "fragmento": "tecnologia", "correccion": "tecnología", "regla": "", "estado": "pendiente"},
                   {"tipo": "puntuacion", "clase": "puntuacion", "fragmento": "a, b", "correccion": "a b", "regla": "", "estado": "pendiente"}]

        def tipos(dia, consulta):
            self.fijar(dia)
            rev = {"estado": {"huella": "x", "errores": errores}}
            RP.situar_revision(rev, {"cuenta_prueba": True}, [{"role": "user", "content": consulta}])
            return [e["tipo"] for e in revision.visibles(rev["estado"])], revision.nota_revision(rev["estado"], [], "pista", "a, b")
        vistos, nota = tipos("2027-01-05", "revisa mi archivo")
        self.assertEqual(vistos, [])
        self.assertNotIn("No encontré errores de tildes", nota)
        self.assertEqual(tipos("2027-01-08", "revisa mi archivo")[0], ["tilde"])
        self.assertEqual(tipos("2027-01-05", "revisa las comas de mi archivo")[0], ["puntuacion"])


class FechaDePrueba(Base):
    def setUp(self):
        super().setUp()
        self.hoy, calendario_curso.hoy = calendario_curso.hoy, lambda: date(2027, 1, 5)
        self.fijar("2027-02-13")

    def tearDown(self):
        calendario_curso.hoy = self.hoy
        super().tearDown()

    def test_solo_vale_para_una_cuenta_de_prueba(self):
        fecha = calendario_curso.fecha_del_turno
        self.assertEqual(fecha({"cuenta_prueba": True}), date(2027, 2, 13))
        for data in ({}, {"cuenta_prueba": False}, {"cuenta_prueba": "true"}, {"cuenta_prueba": 1},
                     {"PLUMA_FECHA_PRUEBA": "2027-02-13"}, {"prueba": {"cuenta_prueba": True}}):
            self.assertEqual(fecha(data), date(2027, 1, 5), data)
        self.fijar("13/2/2027")
        self.assertEqual(fecha({"cuenta_prueba": True}), date(2027, 1, 5))

    def test_un_alumno_real_no_cambia_la_fecha_con_su_mensaje_ni_con_lo_guardado(self):
        self.pegar(PARRAFO, cuenta_prueba=False)
        self.prueba["revision"]["fecha"] = "2027-02-13"
        self.decir("todo", ficha("intento", ["todos"], "todo"), cuenta_prueba=False)
        self.assertEqual([e["correccion"] for e in revision.visibles(self.prueba["revision"])], ESPERADO["2027-01-05"])

    def test_la_hora_es_la_de_lima(self):
        self.assertEqual(self.hoy(datetime(2027, 1, 7, 4, 59, tzinfo=timezone.utc)), date(2027, 1, 6))


class SinInventar(Base):
    def test_detector_caido_lo_dice_y_lo_intenta_en_el_siguiente(self):
        self.pegar(PARRAFO)
        self.caido = True
        fin = self.pedir_tema("las tildes", "acentuacion")
        self.assertTrue(fin["texto"].startswith("No pude revisar ahora"))
        self.assertNotIn("No encontré errores", fin["texto"])
        self.assertEqual(self.prueba["revision"]["detectados"], [])
        # Sigue caído y pregunta otra cosa: se le responde, sin dar el texto por revisado.
        fin = self.decir("¿qué es un hiato?", ficha("explicar", consultas=["Acentuación: hiato"]))
        self.assertEqual(fin["politica"], "explicar")
        self.assertIn("No se pudo revisar ahora", self.notas[-1])
        self.assertNotIn("No encontré errores", self.notas[-1])
        self.caido = False
        self.decir("ya", ficha("aclarar"))
        self.assertEqual({e["correccion"] for e in revision.visibles(self.prueba["revision"])}, {"tecnología", "más"})

    def test_respuesta_invalida_o_plazo_vencido_tampoco_es_sin_errores(self):
        self.assertIsNone(revision.detectar("texto", lambda *a: "no es json"))
        self.assertIsNone(revision.detectar("texto", lambda *a: '{"errores": "x"}'))
        self.assertEqual(revision.detectar("texto", lambda *a: '{"errores": []}'), [])
        self.pegar(PARRAFO)
        original = RP.resolver_revision
        RP.resolver_revision = lambda tarea: {"estado": None, "nota": RP.REVISION_CAIDA}
        try:
            fin = self.pedir_tema("las tildes", "acentuacion")
        finally:
            RP.resolver_revision = original
        self.assertTrue(fin["texto"].startswith("No pude revisar ahora"))
        self.assertEqual(self.prueba["revision"]["elegidos"], ["acentuacion"])   # no pierde lo elegido

    def test_adjunto_con_el_detector_caido(self):
        self.caido = True
        adjunto = {"texto": GIULIANA}
        rev = RP.resolver_revision(RP.iniciar_revision([{"role": "user", "content": "revisa mi párrafo"}], None, adjunto=adjunto))
        self.assertIsNone(rev["estado"])
        self.assertIn("No pude revisar ahora", RP.nota_de_revision(rev, [], "pista"))

    def test_mas_sin_comprobar_no_se_senala(self):
        falsa = propuesta("acentuacion", "mas, conjunción", "tilde", "más", "mas")
        self.propuestas = [propuesta(*ERRORES[1]), falsa]
        self.solo_tildes = [propuesta(*ERRORES[1])]
        self.pegar(GIULIANA)
        self.pedir_tema("las tildes", "acentuacion")
        self.assertEqual([e["correccion"] for e in self.prueba["revision"]["errores"]], ["tecnología"])
        # Al resolver la única confirmada, no afirma que ya no quedan errores de acentuación.
        fin = self.decir("tecnología", ficha("intento"))
        self.assertEqual(fin["politica"], "felicitar")
        self.assertNotIn("Ya no quedan errores de acentuación", fin["texto"])
        # Si la única propuesta era la diacrítica en duda, no se señala ni dice que no hay errores.
        self.propuestas, self.solo_tildes = [falsa], []
        self.pegar(GIULIANA)
        fin = self.pedir_tema("las tildes", "acentuacion")
        self.assertEqual(self.prueba["revision"]["errores"], [])
        self.assertNotIn("No encontré errores", fin["texto"])
        self.assertNotIn("más", fin["texto"])
        # En adjunto tampoco afirma que no hay errores de tildes cuando quedó una diacrítica en duda.
        adj = revision.revisar_texto(GIULIANA, self.detector)
        self.assertEqual(adj["errores"], [])
        nota = revision.nota_revision(adj, [], "pista", texto_explicito=GIULIANA)
        self.assertNotIn("No encontré errores de tildes", nota)
        self.assertIn("no se pudo confirmar", nota)
        # Con dos revisiones que coinciden sí se señala.
        self.propuestas, self.solo_tildes = [propuesta(*ERRORES[1]), falsa], [falsa]
        self.pegar(GIULIANA)
        self.pedir_tema("las tildes", "acentuacion")
        self.assertEqual([e["correccion"] for e in self.prueba["revision"]["errores"]], ["tecnología", "mas"])

    def test_segunda_deteccion_caida_no_dice_sin_errores_y_reintenta(self):
        solo_mas = propuesta(*ERRORES[2])
        self.propuestas, self.solo_tildes = [solo_mas], [solo_mas]
        self.cae_segunda = True
        self.pegar("Revisa mi párrafo: Hoy leemos mas que antes y queremos mejorar nuestro estilo.")
        fin = self.pedir_tema("las tildes", "acentuacion")
        self.assertTrue(fin["texto"].startswith("No pude revisar ahora"), fin["texto"])
        self.assertNotIn("No encontré errores", fin["texto"])
        self.assertEqual(self.prueba["revision"]["detectados"], [])
        # Al recuperarse en el siguiente mensaje, vuelve a intentar y encuentra «más».
        self.cae_segunda = False
        fin = self.decir("intenta otra vez", ficha("revisar"))
        self.assertEqual([e["correccion"] for e in revision.visibles(self.prueba["revision"])], ["más"])
        self.assertEqual(fin["politica"], "pista")
        # Lo mismo en adjunto: falla en la segunda llamada → revisión caída, no «sin errores».
        self.cae_segunda = True
        adjunto = {"texto": "Hoy leemos mas que antes y queremos mejorar nuestro estilo."}
        rev = RP.resolver_revision(RP.iniciar_revision([{"role": "user", "content": "revisa mi párrafo"}], None, adjunto=adjunto))
        self.assertIsNone(rev["estado"])
        self.assertIn("No pude revisar ahora", RP.nota_de_revision(rev, [], "pista"))

    def test_trece_tildes_y_mas_al_final_no_pierde_la_diacritica(self):
        palabras = [
            ("tecnologia", "tecnología"), ("ademas", "además"), ("segun", "según"), ("metodo", "método"),
            ("analisis", "análisis"), ("publico", "público"), ("musica", "música"), ("telefono", "teléfono"),
            ("numero", "número"), ("tambien", "también"), ("pagina", "página"), ("titulo", "título"),
            ("ultimo", "último"),
        ]
        texto = "Revisa mi párrafo: " + " ".join(p for p, _ in palabras) + " y hoy leemos mas que antes."
        tildes = [propuesta("acentuacion", "tilde", "tilde", orig, corr) for orig, corr in palabras]
        mas = propuesta("acentuacion", "más, adverbio de cantidad", "tilde", "mas", "más")
        self.propuestas = [*tildes, mas]
        self.solo_tildes = [*tildes, mas]
        self.pegar(texto)
        self.pedir_tema("las tildes", "acentuacion")
        correcciones = [e["correccion"] for e in self.prueba["revision"]["errores"]]
        self.assertEqual(len(correcciones), 14)
        self.assertIn("más", correcciones)

    def test_mas_en_un_caso_entre_comillas(self):
        falsa = propuesta("acentuacion", "mas, conjunción", "tilde", "más", "mas")
        respuestas = [[propuesta(*ERRORES[1]), falsa], [propuesta(*ERRORES[1])]]
        RP.generar_revision = lambda *a, **k: json.dumps({"errores": respuestas.pop()})
        self.assertEqual([e["correccion"] for e in agente.errores_del_caso("La tecnologia es más útil")], ["tecnología"])
        respuestas = [[falsa], [falsa]]
        self.assertEqual([e["correccion"] for e in agente.errores_del_caso("La tecnologia es más útil")], ["mas"])
        self.caido, RP.generar_revision = True, self.detector
        self.assertIsNone(agente.errores_del_caso("La tecnologia es más útil"))


class ReconocerYCerrar(Base):
    ES = {"tipo": "concordancia", "fragmento": "es grande", "correccion": "son grandes"}

    def concordancia(self):
        self.propuestas = [propuesta("sujeto", "concordancia sujeto y verbo", "concordancia", "ambos metodos es grande",
                                     "ambos métodos son grandes")]
        self.pegar(GIULIANA)
        self.assertEqual(self.pedir_tema("la concordancia", "sujeto")["politica"], "pista")

    def test_las_respuestas_correctas_cierran_al_primer_intento(self):
        for respuesta in ("son", "son grandes", "Son grandes.", "debe decir son grandes", "las diferencias son grandes",
                          "ya te respondí: son grandes", "no es grande, son grandes", "No, son grandes"):
            with self.subTest(respuesta=respuesta):
                self.concordancia()
                fin = self.decir(respuesta, ficha("intento"))
                self.assertEqual(fin["politica"], "felicitar")
                self.assertIn("¡Muy bien!", fin["texto"])
                self.assertIsNone(self.actual())

    def test_una_respuesta_equivocada_no_cierra(self):
        for respuesta in ("es", "es grandes", "son grande", "grandes", "¿es o son?", "son o es", "no son grandes", "está bien así",
                          "las comas son el problema en esa parte", "serán grande", "métodos",
                          "son chicos", "¿es grande o son grandes?", "son pequeños", "no sé si es grande o son grandes"):
            with self.subTest(respuesta=respuesta):
                self.concordancia()
                fin = self.decir(respuesta, ficha("intento"))
                self.assertNotEqual(fin["politica"], "felicitar")
                self.assertIsNotNone(self.actual())
        # Aunque ENTENDER se equivoque y diga que la corrigió.
        for respuesta in ("es grandes", "son grande", "no son grandes", "son chicos", "¿es grande o son grandes?"):
            self.assertFalse(flujo.corrige_de_verdad(self.ES, respuesta, senalado=True), respuesta)

    def test_en_la_duda_no_cierra_errores_de_varias_palabras_o_sin_palabras_nuevas(self):
        casos = [
            ("verboides", "gerundio", "otro", "cayó, rompiéndose", "cayó y se rompió",
             "El vaso cayó, rompiéndose luego y dejando agua en el piso.",
             ["cayó y se rompió", "El vaso cayó y se rompió luego."],
             ["cayó y rompe", "y no sé", "cayó y rompió", "se rompió", "y la otra parte"]),
            ("pronombres", "posesivo", "otro", "detrás mío", "detrás de mí",
             "Se sentó detrás mío durante toda la reunión de la tarde.",
             ["detrás de mí", "Se sentó detrás de mí."],
             ["detrás de yo", "detrás de ti", "de", "¿detrás mío o detrás de mí?"]),
            ("nexos", "dequeísmo", "otro", "Pienso de que", "Pienso que",
             "Pienso de que vendrá mañana con todos los apuntes del curso.",
             ["Pienso que", "Pienso que vendrá"],
             ["yo pienso que está bien", "pienso que no tiene error", "¿Pienso de que o Pienso que?"]),
            ("oracion", "locución", "otro", "a grosso modo", "grosso modo",
             "Lo explicó a grosso modo antes de empezar el ejercicio.",
             ["grosso modo", "Lo explicó grosso modo"],
             ["Lo explicó a grosso modo", "no sé si a grosso modo o grosso modo"]),
        ]
        for tema, caso, tipo, frag, corr, parrafo, buenas, malas in casos:
            for respuesta in malas:
                with self.subTest(corr=corr, mala=respuesta):
                    self.propuestas = [propuesta(tema, caso, tipo, frag, corr)]
                    self.pegar("Revisa mi párrafo: " + parrafo)
                    self.pedir_tema("revisa esto", tema)
                    fin = self.decir(respuesta, ficha("intento"))
                    self.assertNotEqual(fin["politica"], "felicitar", respuesta)
                    self.assertIsNotNone(self.actual(), respuesta)
            for respuesta in buenas:
                with self.subTest(corr=corr, buena=respuesta):
                    self.propuestas = [propuesta(tema, caso, tipo, frag, corr)]
                    self.pegar("Revisa mi párrafo: " + parrafo)
                    self.pedir_tema("revisa esto", tema)
                    fin = self.decir(respuesta, ficha("intento"))
                    self.assertEqual(fin["politica"], "felicitar", respuesta)
                    self.assertIsNone(self.actual(), respuesta)
        # También directo en aplicar_correcciones, sin texto adjunto.
        rev_pienso = {"huella": "x", "errores": [
            {"tipo": "otro", "fragmento": "Pienso de que", "correccion": "Pienso que", "estado": "pendiente"}]}
        _, hechos = flujo.aplicar_correcciones(rev_pienso, ficha("intento"), "yo pienso que está bien")
        self.assertEqual(hechos, [])

    def test_diacritica_no_se_cierra_con_ayuda_ni_con_otra_frase(self):
        # «mas → más»
        mas = propuesta("acentuacion", "más, adverbio de cantidad", "tilde", "mas", "más")
        parrafo_mas = "Revisa mi párrafo: Hoy leemos mas que antes para preparar la clase."
        malas_mas = [
            ("no entiendo, explícame más", "pista"),
            ("no entiendo, explícame más", "aclarar"),
            ("dame una pista más", "pista"),
            ("creo que está en la oración más larga", "intento"),
            ("necesito más ayuda con esto", "pista"),
            ("¿me das un ejemplo más?", "pista"),
            ("creo que es la palabra más difícil", "intento"),
        ]
        for respuesta, quiere in malas_mas:
            with self.subTest(caso="mas", respuesta=respuesta, quiere=quiere):
                self.propuestas, self.solo_tildes = [mas], [mas]
                self.pegar(parrafo_mas)
                self.pedir_tema("las tildes", "acentuacion")
                fin = self.decir(respuesta, ficha(quiere))
                self.assertNotEqual(fin["politica"], "felicitar")
                self.assertIsNotNone(self.actual())
        for buena in ("más", "leemos más", "Hoy leemos más que antes."):
            with self.subTest(caso="mas", buena=buena):
                self.propuestas, self.solo_tildes = [mas], [mas]
                self.pegar(parrafo_mas)
                self.pedir_tema("las tildes", "acentuacion")
                fin = self.decir(buena, ficha("intento"))
                self.assertEqual(fin["politica"], "felicitar")
                self.assertIsNone(self.actual())
        # «si → sí»
        si = propuesta("acentuacion", "sí, adverbio de afirmación", "tilde", "si", "sí")
        parrafo_si = "Revisa mi párrafo: Dijo que si vendría mañana a la reunión del grupo."
        malas_si = [
            ("sí", "pista"),
            ("sí", "aclarar"),
            ("sí", "intento"),
            ("sí, dame una pista", "pista"),
            ("sí, dame una pista", "intento"),
            ("sí, está bien así", "intento"),
            ("sí, por favor explícame", "pista"),
            ("sí, creo que no falta nada", "intento"),
        ]
        for respuesta, quiere in malas_si:
            with self.subTest(caso="si", respuesta=respuesta, quiere=quiere):
                self.propuestas, self.solo_tildes = [si], [si]
                self.pegar(parrafo_si)
                self.pedir_tema("las tildes", "acentuacion")
                fin = self.decir(respuesta, ficha(quiere))
                self.assertNotEqual(fin["politica"], "felicitar")
                self.assertIsNotNone(self.actual())
        for buena in ("que sí", "Dijo que sí vendría."):
            with self.subTest(caso="si", buena=buena):
                self.propuestas, self.solo_tildes = [si], [si]
                self.pegar(parrafo_si)
                self.pedir_tema("las tildes", "acentuacion")
                fin = self.decir(buena, ficha("intento"))
                self.assertEqual(fin["politica"], "felicitar")
                self.assertIsNone(self.actual())

    def test_caben_cuatro_temas_pedidos_con_tope(self):
        cuatro = ["acentuacion", "sujeto", "verbo", "adjetivo"]
        crudo = ficha("revisar", cuatro, "tildes y concordancia")
        # El esquema admite los cuatro temas y mantiene un tope.
        forma = entender.esquema()
        tope = forma["properties"]["revisar_temas"]["maxItems"]
        self.assertGreaterEqual(tope, 4)
        self.assertIsNotNone(esquemas.leer(json.dumps(crudo), forma, "prueba"))
        validada = entender.validar(crudo, "revisa las tildes y concordancia")
        self.assertEqual(validada["revisar_temas"], cuatro)
        exceso = ficha("revisar", temas_manual.temas_revisables()[:tope + 1], "todo")
        self.assertIsNone(esquemas.leer(json.dumps(exceso), forma, "prueba"))
        # En la conversación llegan los errores de los cuatro temas, incluido el cuarto (adjetivo).
        self.pegar(PARRAFO)
        self.pedir_tema("tildes y concordancia", *cuatro)
        temas_visibles = {e["tema"] for e in revision.visibles(self.prueba["revision"])}
        self.assertEqual(temas_visibles, set(cuatro))

    def test_se_reconoce_aunque_entender_no_vea_el_intento(self):
        self.concordancia()
        fin = self.decir("ambos métodos son grandes", ficha("explicar"))
        self.assertEqual(fin["politica"], "felicitar")

    def test_elegir_el_tema_no_se_juzga_como_respuesta(self):
        self.veredicto = "correcta"
        self.concordancia()          # «la concordancia» elige qué revisar: guía, no felicita

    def test_otros_tipos_de_error(self):
        casos = [("tilde", "mama", "mamá", ["mamá", "es mamá"], ["mama", "está bien"]),
                 ("puntuacion", "alumnos, leen", "alumnos leen", ["los alumnos leen mucho"], ["alumnos, no", "sin la coma"]),
                 ("otro", "Pienso de que", "Pienso que", ["pienso que vendrá"], ["pienso de que", "de"]),
                 ("otro", "la aula", "el aula", ["el", "el aula", "limpiamos el aula grande"], ["la aula", "creo que el verbo está mal"]),
                 ("otro", "convencido que", "convencido de que", ["de", "convencido de que"], ["creo que falta una tilde de más"]),
                 ("otro", "no habían", "no había", ["no había", "había"], ["no habían"])]
        for tipo, fragmento, correccion, bien, mal in casos:
            error = {"tipo": tipo, "fragmento": fragmento, "correccion": correccion}
            for respuesta in bien:
                self.assertTrue(flujo.corrige_de_verdad(error, respuesta), respuesta)
            for respuesta in mal:
                self.assertFalse(flujo.corrige_de_verdad(error, respuesta), respuesta)

    def test_reconoce_lo_corregido_aunque_falle_la_revision_de_otro_tema(self):
        self.concordancia()
        self.prueba["revision"]["elegidos"].append("coma")
        self.caido = True
        fin = self.decir("son grandes", ficha("intento"))
        self.assertIn("¡Muy bien! Corregiste", fin["texto"])
        self.assertIn("No pude revisar ahora", fin["texto"])


class EjercicioSuelto(Base):
    CASO = "Corrige: «Nos dijo de que la tecnologia avanza»"

    def setUp(self):
        super().setUp()
        self.propuestas = [propuesta("nexos", "dequeísmo", "otro", "dijo de que", "dijo que"), propuesta(*ERRORES[1])]
        self.abrir()

    def abre(self, mensaje=CASO, temas=()):
        return self.decir(mensaje, guion=[registro("abre_ejercicio", temas), {"text": "¿Qué parte te suena rara? [P1]"}])

    def test_solo_senala_lo_visto(self):
        self.fijar("2027-01-08")
        self.abre()
        self.assertIn("son 1 y son todos", self.notas[-1])
        self.assertIn("no digas que la oración está bien o completa", self.notas[-1])
        self.assertNotIn("dequeísmo", self.notas[-1])
        self.assertNotIn("dijo que", "".join(self.claves))
        # Al resolver lo visto con otro error aún oculto, la felicitación no pide decir que la oración está bien.
        self.veredicto = "correcta"
        fin = self.decir("tecnología", guion=[registro("responde_ejercicio", juicio="correcta"),
                                              {"text": "¡Bien! Corregiste la tilde de «tecnología»."}])
        self.assertEqual(fin["politica"], "felicitar")
        self.assertNotIn("Di por qué está bien", self.notas[-1])
        self.assertIn("no digas que la oración está bien o completa", self.notas[-1])
        # Con todos los temas ya vistos, no hay error oculto y la felicitación sí pide decir por qué está bien.
        self.fijar("2027-01-28")
        self.abrir()
        self.abre()
        self.assertIn("son 2 y son todos", self.notas[-1])
        self.assertNotIn("se ocultó un error", self.notas[-1])
        fin = self.decir("Nos dijo que la tecnología avanza", guion=[registro("responde_ejercicio", juicio="correcta"),
                                                                     {"text": "¡Bien! Corregiste todo."}])
        self.assertEqual(fin["politica"], "felicitar")
        self.assertIn("Di por qué está bien", self.notas[-1])

    def test_el_tema_que_nombra_si_se_corrige(self):
        self.fijar("2027-01-08")
        self.abre("¿Hay dequeísmo en «Nos dijo de que la tecnologia avanza»?", [{"tema": "nexos", "palabras": "dequeísmo"}])
        self.assertIn("son 2 y son todos", self.notas[-1])
        # Un tema que el alumno no nombró, o que solo está en el caso copiado, no abre nada.
        for dice in ("los nexos", "de que"):
            self.assertEqual(agente.temas_nombrados({"temas": [{"tema": "nexos", "palabras": dice}]}, self.CASO), [])

    def test_si_todo_es_de_un_tema_no_visto_no_lo_insinua(self):
        self.fijar("2027-01-05")
        fin = self.abre()
        self.assertEqual(fin["politica"], "pista")
        self.assertIn("no hay nada que corregir de eso", self.notas[-1])
        self.assertNotIn("dequeísmo", self.notas[-1])
        self.assertIn(agente.CLAVE_OCULTA, self.claves[-1])
        ejercicio = self.prueba["agente"]["ejercicio"]
        self.assertIn("Revisé tu caso con lo que ya vieron en clase", agente.pista_de_respaldo(ejercicio))
        # Por más que insista, no se llega a explicar un error que no han visto.
        for _ in range(4):
            fin = self.decir("no sé", guion=[registro("pide_ayuda"), {"text": "¿Quieres verlo por un tema?"}])
            self.assertEqual(fin["politica"], "pista")
        # Cuando nombra el tema, se trabaja.
        self.decir("míralo por el dequeísmo", guion=[registro("pide_ayuda", [{"tema": "nexos", "palabras": "dequeísmo"}]),
                                                     {"text": "¿Dirías «nos dijo de eso»?"}])
        self.assertIn("son 1 y son todos", self.notas[-1])

    def test_las_tildes_de_su_respuesta(self):
        tildes = [{"tipo": "tilde", "clase": "hiato", "fragmento": "tecnologia", "correccion": "tecnología"}]

        def quedan(dia, **ejercicio):
            return len(agente.tildes_vistas(tildes, {"fecha": dia, **ejercicio}))
        self.assertEqual(quedan("2027-01-05"), 0)
        self.assertEqual(quedan("2027-01-06"), 1)
        self.assertEqual(quedan("2027-01-05", reto={"tema": "acentuacion"}), 1)
        self.assertEqual(quedan("2027-01-05", temas=["acentuacion"]), 1)

    def test_el_juez_no_recibe_lo_no_visto_y_una_respuesta_mala_no_cierra(self):
        self.fijar("2027-01-08")
        self.abre()
        self.decir("tecnologia", guion=[registro("responde_ejercicio", juicio="correcta"), {"text": "Todavía no. ¿Y la vocal? [P1]"}])
        self.assertIsNotNone(self.prueba["agente"]["ejercicio"])     # manda el juez: «incorrecta»
        self.assertFalse(any("dijo que" in c for c in self.claves))

    def test_preguntar_por_un_tema_no_visto_se_responde_normal(self):
        self.fijar("2027-01-05")
        fin = self.decir("¿qué es la voz pasiva?", guion=[registro("pregunta_teoria", ejercicio="ninguno"), {"text": "Es la que… [P1]"}])
        self.assertEqual(fin["politica"], "explicar")
        self.assertNotIn("todavía no ven", self.notas[-1])


if __name__ == "__main__":
    unittest.main()

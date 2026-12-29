#!/usr/bin/env python3
"""TASK-64 sin red: revisión de un texto por tema.

1. El alumno manda su texto: EDÜKA pregunta el tema al instante (sin llamar al modelo para revisar).
2. El alumno elige el tema: el modelo busca solo los errores de ese tema y se hace UNA búsqueda en el manual
   con el tema y los casos de sus errores.
3. Solo quedan los errores con teoría de su tema entre lo hallado (el modelo lo ve Y el manual lo respalda).
4. PLUMA guía el error actual con esas páginas; elegir el tema no cuenta como intento.

El modelo, la búsqueda y PLUMA son dobles.
"""

import json
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import calendario_curso  # noqa: E402
import config  # noqa: E402
import error_proveedor  # noqa: E402
import flujo  # noqa: E402
import responder_pluma as RP  # noqa: E402
import respaldo  # noqa: E402
import revision  # noqa: E402
import temas_manual  # noqa: E402

# Lo visto depende del calendario: la prueba no puede cambiar según el día en que se corre.
calendario_curso.hoy = lambda: date(2027, 2, 13)

CORPUS = {f"m:p{n}:{n:04d}": {"id": f"m:p{n}:{n:04d}", "page": n, "title": f"Página {n}", "text": f"texto de la página {n}"}
          for n in range(1, 170)}
TEXTO = ("Revisa mi texto: Ayer fui al cine con mi mama y despues comimos. "
         "La pelicula fue buena, pero el final no me gusto nada.")
# Lo que «ve» el modelo: tildes, una coma de más y un error que no está en el texto (se descarta).
DETECTADOS = [
    {"tema": "acentuacion", "caso": "tilde en palabra aguda", "tipo": "tilde", "fragmento": "mama", "correccion": "mamá",
     "regla": "Aguda terminada en vocal."},
    {"tema": "acentuacion", "caso": "tilde en palabra aguda", "tipo": "tilde", "fragmento": "despues",
     "correccion": "después", "regla": "Aguda terminada en s."},
    {"tema": "acentuacion", "caso": "tilde en palabra esdrújula", "tipo": "tilde", "fragmento": "pelicula",
     "correccion": "película", "regla": "Esdrújula."},
    {"tema": "acentuacion", "caso": "tilde en palabra aguda", "tipo": "tilde", "fragmento": "gusto",
     "correccion": "gustó", "regla": "Aguda terminada en vocal."},
    {"tema": "verbo", "caso": "haber impersonal", "tipo": "otro", "fragmento": "habían muchos", "correccion": "había muchos",
     "regla": "Haber impersonal va en singular."},
]
PLUMA = "¿Qué palabra de la primera oración es aguda y termina en vocal? Mira la regla de las agudas [P1]."


def pasajes(desde: int, k: int = 8, score: float = 0.6) -> list[dict]:
    return [{"passage_id": f"m:p{n}:{n:04d}", "page": n, "title": f"Página {n}", "text": f"texto de la regla de la página {n}",
             "score": round(score - 0.01 * i, 3)} for i, n in enumerate(range(desde, desde + k))]


def ficha(quiere="revisar", temas=(), sigue=False, corrige=(), dice=None):
    return {"quiere": quiere, "sigue_tema": sigue, "tema": None, "seccion": None, "consultas": ["revisión de un texto"],
            "palabra": None, "respuesta": None, "motivo": None, "corrige": list(corrige), "revisar_temas": list(temas),
            "revisar_dice": dice, "revisar_fuera": None, "analisis": "", "falta": None, "avanza": False, "tildes": []}


class Doble:
    def __init__(self, fichas, detectados=DETECTADOS, desde_tema=12, pluma=PLUMA):
        self.fichas, self.detectados, self.desde_tema, self.pluma = list(fichas), detectados, desde_tema, pluma
        self.consultas, self.detecciones, self.pedidos_pluma, self.sistemas = [], 0, [], []
        self.respaldos = []   # T11: pedidos de cita del manual

    def pedir(self, body, reintentos=None, url=RP.LLM_URL):
        return {"candidates": [{"content": {"parts": [{"text": json.dumps(self.fichas.pop(0))}]}}]}

    def pedir_flujo(self, body):
        self.pedidos_pluma.append(body)
        # Una lista: una respuesta por pedido (la guardia de T9 puede pedir la pista de nuevo).
        texto = self.pluma.pop(0) if isinstance(self.pluma, list) else self.pluma
        yield {"text": texto}
        yield {"fin": "STOP", "uso": {}}

    def recuperar(self, consulta, k=5):
        self.consultas.append(consulta)
        # La búsqueda de una tilde (T11: su caso y su regla) trae las páginas de Acentuación (12-19); cualquier
        # otra, el principio del manual.
        de_tildes = consulta.startswith("Acentuación") or "tilde" in consulta.casefold()
        return pasajes(self.desde_tema if de_tildes else 1, k=k)

    def generar_revision(self, sistema, usuario, esquema=None):
        if sistema == respaldo.SISTEMA:
            # T11: cita la teoría de Acentuación (pp. 12-15) si llegó entre los pasajes; si no, null.
            self.respaldos.append(usuario)
            import re
            teoria = [(ref, texto) for ref, pag, texto in re.findall(r"^\[(P\d+)\] \(p\. (\d+)\) (.*)$", usuario, re.M)
                      if 12 <= int(pag) <= 15]
            n_errores = len(re.findall(r"^\d+\. ", usuario.split("<<<ERRORES>>>")[1], re.M))
            ref, texto = teoria[0] if teoria else (None, None)
            return json.dumps({"reglas": [{"n": n, "pasaje": ref, "cita": texto} for n in range(1, n_errores + 1)]},
                              ensure_ascii=False)
        assert revision.MARCA_POR_TEMA in sistema, "el flujo nuevo revisa por tema"
        self.detecciones += 1
        self.sistemas.append(sistema)
        # Como OpenAI con el esquema estricto: solo errores de los temas pedidos.
        return json.dumps({"errores": [e for e in self.detectados if f"{e['tema']} = " in sistema]}, ensure_ascii=False)


class RevisionPorTema(unittest.TestCase):
    def setUp(self):
        self.originales = {n: getattr(RP, n) for n in ("pedir", "pedir_flujo", "recuperar", "indice", "version_del_indice",
                                                      "generar_revision", "consulta_rae")}
        self.config = (config.FLUJO, config.PISO, config.K_PASAJES, config.JUEZ, config.GUARDIA_REVISION)
        # Estas pruebas cuentan las detecciones: una pasada (la unión de dos se prueba en comprobar_ia_conversa).
        self.detecciones_texto, config.DETECCIONES_TEXTO = config.DETECCIONES_TEXTO, 1
        # T88: el juez aparte se prueba en comprobar_contexto.py; aquí los dobles solo contestan la ficha.
        # T9: la guardia de la pista se prueba en GuardiaDeLaPista (abajo).
        config.FLUJO, config.PISO, config.K_PASAJES, config.JUEZ, config.GUARDIA_REVISION = "nuevo", "0.40", 8, False, False
        RP.indice = lambda: {"corpus": CORPUS, "version_indice": "prueba"}
        RP.version_del_indice = lambda: "prueba"
        RP.consulta_rae = lambda palabra: ""
        RP._cache_busqueda.clear()

    def tearDown(self):
        config.DETECCIONES_TEXTO = self.detecciones_texto
        for nombre, valor in self.originales.items():
            setattr(RP, nombre, valor)
        config.FLUJO, config.PISO, config.K_PASAJES, config.JUEZ, config.GUARDIA_REVISION = self.config

    def conversar(self, doble, mensajes_alumno):
        """Varios turnos como la app: el estado de la sesión pasa de un turno al siguiente."""
        RP.pedir, RP.pedir_flujo, RP.recuperar = doble.pedir, doble.pedir_flujo, doble.recuperar
        RP.generar_revision = doble.generar_revision
        mensajes, prueba, fines = [], {}, []
        for texto in mensajes_alumno:
            mensajes.append({"role": "user", "content": texto})
            fin = list(RP.fluir({"messages": mensajes, "prueba": prueba}))[-1]
            mensajes.append({"role": "assistant", "content": fin["texto"]})
            prueba = fin.get("prueba") or prueba
            fines.append(fin)
        return fines

    # ---------- Verificación ----------

    def test_verificar_guarda_tema_y_descarta_lo_que_no_esta(self):
        cuerpo = TEXTO.split(": ", 1)[1]
        errores = revision.verificar(cuerpo, DETECTADOS + [
            {"tema": "letras", "caso": "b/v", "tipo": "otro", "fragmento": "Ayer fui", "correccion": "Ayer fui", "regla": "x"},
            {"tema": "mayusculas", "caso": "mayúscula", "tipo": "otro", "fragmento": "cine", "correccion": "Cine", "regla": "x"},
        ], por_tema=True)
        fragmentos = [e["fragmento"] for e in errores]
        self.assertEqual(fragmentos, ["mama", "despues", "pelicula", "gusto"])  # «habían muchos» no está en el texto
        self.assertTrue(all(e["tema"] == "acentuacion" and e["caso"] for e in errores))

    def test_visibles_solo_los_temas_elegidos_y_con_respaldo(self):
        estado = {"por_tema": True, "elegidos": [], "errores": [
            {"tema": "acentuacion", "tipo": "tilde", "fragmento": "mama", "correccion": "mamá", "estado": "pendiente"},
            {"tema": "coma", "tipo": "puntuacion", "fragmento": "buena, pero", "correccion": "buena pero", "estado": "pendiente",
             "respaldo": "no"}]}
        self.assertEqual(revision.visibles(estado), [])
        estado["elegidos"] = ["acentuacion", "coma"]
        self.assertEqual([e["fragmento"] for e in revision.visibles(estado)], ["mama"])
        estado["elegidos"] = ["todos"]
        self.assertEqual(len(revision.visibles(estado)), 1)

    # ---------- Flujo ----------

    def test_primero_pregunta_el_tema_sin_pluma_ni_busqueda(self):
        doble = Doble([ficha()])
        fin, = self.conversar(doble, [TEXTO])
        self.assertEqual(fin["politica"], "pedir_tema")
        self.assertIn(flujo.PREGUNTA_LISTA, fin["texto"])
        self.assertNotIn("concordancia", fin["texto"])       # T11: solo temas del manual
        # Sin tema todavía no se revisa: la pregunta sale al instante.
        self.assertEqual((doble.pedidos_pluma, doble.consultas, doble.detecciones), ([], [], 0))
        estado = fin["prueba"]["revision"]
        self.assertTrue(estado["por_tema"])
        self.assertEqual((estado["elegidos"], estado["errores"], estado["detectados"]), ([], [], []))

    def test_tras_dos_preguntas_de_tema_se_revisa_todo(self):
        # T93: S9 del 23/12: sin temas nombrados, EDÜKA repetía la pregunta sin salida.
        doble = Doble([ficha(), ficha("aclarar", sigue=True), ficha("pista", sigue=True)])
        fines = self.conversar(doble, [TEXTO, "no sé", "ni idea"])
        self.assertEqual([f["politica"] for f in fines[:2]], ["pedir_tema", "pedir_tema"])
        self.assertNotEqual(fines[2]["politica"], "pedir_tema")
        self.assertEqual(doble.detecciones, 1)              # se buscan los errores de verdad, una vez
        self.assertEqual(fines[2]["prueba"]["revision"]["elegidos"], ["todos"])
        self.assertIn("revisas todo lo que ya vieron en clase", json.dumps(doble.pedidos_pluma[-1], ensure_ascii=False))

    def test_con_el_tema_una_sola_busqueda_y_pluma_guia_el_error(self):
        doble = Doble([ficha(), ficha("intento", ["acentuacion"], sigue=True, dice="las tildes")])
        primero, segundo = self.conversar(doble, [TEXTO, "las tildes"])
        self.assertEqual(doble.detecciones, 1)  # el texto se revisa una sola vez, ya con el tema
        busca = doble.sistemas[0].split("Revisa el texto entero")[0]
        self.assertIn("acentuacion = Acentuación", busca)
        self.assertNotIn("coma = ", busca)  # solo se busca el tema elegido (T10: la lista completa es para etiquetar)
        # T11: una búsqueda por caso de error distinto (aguda y esdrújula), en todo el manual, y una sola cita.
        self.assertEqual(len(doble.consultas), 2)
        self.assertTrue(all(c.startswith("tilde en palabra") for c in doble.consultas))
        self.assertEqual(len(doble.respaldos), 1)
        self.assertEqual(segundo["politica"], "pista")  # elegir el tema no es un intento
        self.assertEqual(len(doble.pedidos_pluma), 1)
        pedido = json.dumps(doble.pedidos_pluma[0], ensure_ascii=False)
        self.assertIn("Error actual (trabaja solo este): Acentuación (tilde en palabra aguda)", pedido)
        self.assertIn("Regla del manual (p. 12): «texto de la regla de la página 12»", pedido)
        self.assertIn("La palabra es aguda (su sílaba fuerte es la última) y termina en vocal.", pedido)
        self.assertIn("pagina=12", pedido)
        self.assertIn("texto de la regla de la página 12", pedido)   # el texto del pasaje (T11: citable)
        self.assertNotIn("Página 12", pedido)
        self.assertIn("p. 12", segundo["texto"])
        estado = segundo["prueba"]["revision"]
        self.assertEqual(estado["elegidos"], ["acentuacion"])
        self.assertTrue(all(e["respaldo"] == "si" and e["pagina"] == 12 for e in estado["errores"]))

    def test_tema_sin_errores_lo_dice_sin_pluma(self):
        doble = Doble([ficha(), ficha("intento", ["coma"], sigue=True, dice="las comas")])
        _, segundo = self.conversar(doble, [TEXTO, "las comas"])
        self.assertEqual(segundo["texto"].split("\n")[0],
                         "No encontré errores de puntuación: la coma en tu texto. ¿Quieres que revise otro tema?")
        self.assertEqual((doble.pedidos_pluma, doble.consultas), ([], []))

    def test_sin_respaldo_del_manual_el_error_no_se_muestra(self):
        # La búsqueda no trae la teoría de Acentuación: los errores no quedan respaldados (AND) y no se muestran.
        doble = Doble([ficha(), ficha("intento", ["acentuacion"], sigue=True, dice="las tildes")], desde_tema=60)
        _, segundo = self.conversar(doble, [TEXTO, "las tildes"])
        # T11: los vio, pero el manual no trae su regla: lo dice sin explicarlos.
        self.assertTrue(segundo["texto"].startswith("No encontré errores de acentuación que el manual del curso explique. "
                                                    "Vi 4 puntos más que el manual del curso no explica, así que no los marco."))
        self.assertEqual(doble.pedidos_pluma, [])
        self.assertTrue(all(e["respaldo"] == "no" for e in segundo["prueba"]["revision"]["errores"]))

    def test_texto_y_tema_en_el_mismo_mensaje_va_directo(self):
        doble = Doble([ficha("revisar", ["acentuacion"], dice="las tildes")])
        fin, = self.conversar(doble, ["Revísame las tildes: " + TEXTO.split(": ", 1)[1]])
        self.assertEqual(fin["politica"], "pista")
        self.assertEqual(len(doble.consultas), 2)     # T11: una por caso (aguda, esdrújula)
        self.assertEqual(len(doble.pedidos_pluma), 1)

    def test_corregir_todo_felicita_y_guarda_la_revision(self):
        doble = Doble([ficha(), ficha("intento", ["acentuacion"], sigue=True, dice="las tildes"),
                       ficha("intento", sigue=True, corrige=[1, 2, 3, 4])])
        fines = self.conversar(doble, [TEXTO, "las tildes", "mamá, después, película, gustó"])
        ultimo = fines[-1]
        self.assertEqual(ultimo["politica"], "felicitar")
        self.assertIn("Ya no quedan errores de acentuación en tu texto.", ultimo["texto"])
        self.assertIn("revisar otro tema de tu texto", ultimo["texto"])
        self.assertTrue(all(e["estado"] == "resuelto" for e in ultimo["prueba"]["revision"]["errores"]))

    def test_el_tema_adivinado_no_vale(self):
        # El modelo puso un tema que el alumno no nombró: sus «palabras» no están en el mensaje → se pregunta.
        doble = Doble([ficha("revisar", ["acentuacion", "coma"], dice="las tildes")])
        fin, = self.conversar(doble, [TEXTO])
        self.assertEqual(fin["politica"], "pedir_tema")
        doble = Doble([ficha("revisar", ["acentuacion"], dice=None)])
        fin, = self.conversar(doble, [TEXTO])
        self.assertEqual(fin["politica"], "pedir_tema")

    def test_no_habla_de_un_tema_sin_errores_si_otro_si_tiene(self):
        estado = {"por_tema": True, "elegidos": ["coma", "punto-y-coma"], "detectados": ["coma", "punto-y-coma"], "errores": [
            {"tema": "coma", "tipo": "puntuacion", "fragmento": "estudiantes, deben", "correccion": "estudiantes deben",
             "estado": "pendiente", "caso": "coma entre sujeto y verbo", "regla": "x", "clase": "puntuacion"}]}
        nota = revision.nota_revision(estado, ["Los estudiantes, deben estudiar."], "pista", texto_explicito="Los estudiantes, deben estudiar.")
        self.assertNotIn("No encontré errores de puntuación: punto y coma", nota)
        self.assertIn("No nombres la palabra ni el fragmento del error", nota)
        estado["errores"] = []
        nota = revision.nota_revision(estado, [], "pista", texto_explicito="x")
        self.assertIn("No encontré errores de puntuación: la coma en tu texto", nota)

    def test_dato_de_la_tilde_dice_la_letra_final(self):
        self.assertEqual(revision.dato_tilde("aguda", "después"),
                         "La palabra es aguda (su sílaba fuerte es la última) y termina en «s».")
        self.assertIn("termina en vocal", revision.dato_tilde("aguda", "mamá"))
        self.assertIn("termina en «l»", revision.dato_tilde("llana", "árbol"))

    def test_otro_tema_despues_se_busca_una_vez_mas(self):
        doble = Doble([ficha(), ficha("intento", ["acentuacion"], sigue=True, dice="las tildes"),
                       ficha("revisar", ["coma"], dice="las comas"), ficha("revisar", ["acentuacion"], dice="las tildes")])
        self.conversar(doble, [TEXTO, "las tildes", "ahora las comas", "vuelve a las tildes"])
        self.assertEqual(doble.detecciones, 2)  # tildes y comas; volver a las tildes no revisa de nuevo

    def test_caso_de_la_tilde_lo_pone_el_codigo(self):
        errores = revision.verificar("con mi mama", [{"tema": "verbo", "caso": "tilde en palabra llana", "tipo": "tilde",
                                                    "fragmento": "mama", "correccion": "mamá", "regla": "x"}], por_tema=True)
        self.assertEqual((errores[0]["tema"], errores[0]["caso"]), ("acentuacion", "tilde en palabra aguda"))

    def test_el_caso_de_una_diacritica_lo_pone_el_codigo(self):
        # Prueba real del 26/12 (P5): el revisor llamó «aguda» a «mas» y la búsqueda trajo la regla de las agudas.
        errores = revision.verificar("Tiene mas posibilidades de lograrlo.", [{
            "tema": "acentuacion", "caso": "tilde en palabra aguda", "tipo": "tilde", "fragmento": "mas",
            "correccion": "más", "regla": "Más, adverbio de cantidad, lleva tilde."}], por_tema=True)
        self.assertEqual((errores[0]["clase"], errores[0]["caso"]), ("diacrítica", "tilde diacrítica"))
        self.assertEqual(errores[0]["regla"], "Más, adverbio de cantidad, lleva tilde.")   # la del revisor (T69)
        self.assertTrue(respaldo.consulta(errores[0]).startswith("tilde diacrítica"))
        # Si el caso del revisor es coherente con la diacrítica, se conserva (T69) y la búsqueda igual la nombra.
        errores = revision.verificar("Tiene mas posibilidades de lograrlo.", [{
            "tema": "acentuacion", "caso": "más, adverbio de cantidad", "tipo": "tilde", "fragmento": "mas",
            "correccion": "más", "regla": "x"}], por_tema=True)
        self.assertEqual(errores[0]["caso"], "más, adverbio de cantidad")
        self.assertEqual(respaldo.consulta(errores[0]), "tilde diacrítica, más, adverbio de cantidad. x")

    def test_si_pluma_no_halla_la_regla_el_error_no_se_marca(self):
        # PLUMA lee las páginas del tema y no encuentra la regla del error: el manual no lo respalda (Y).
        doble = Doble([ficha(), ficha("intento", ["acentuacion"], sigue=True, dice="las tildes")], pluma="[SIN_SOPORTE]")
        _, segundo = self.conversar(doble, [TEXTO, "las tildes"])
        self.assertTrue(segundo["texto"].startswith("Revisé acentuación en tu texto y encontré un punto que el manual"))
        self.assertNotIn("no está en el material", segundo["texto"])
        errores = segundo["prueba"]["revision"]["errores"]
        self.assertEqual([e.get("respaldo") for e in errores], ["no", "si", "si", "si"])

    def test_tras_corregir_uno_se_guia_el_siguiente(self):
        doble = Doble([ficha(), ficha("intento", ["acentuacion"], sigue=True, dice="las tildes"),
                       ficha("explicar", sigue=True, corrige=[1])])
        fines = self.conversar(doble, [TEXTO, "las tildes", "mamá"])
        self.assertEqual(fines[-1]["politica"], "pista")

    # ---------- T10: cada error con su tema verdadero ----------

    def test_con_tema_elegido_el_error_lleva_su_tema_de_la_lista_completa(self):
        sistema = revision.sistema_por_tema(["verbo"])
        self.assertIn("y solo en ellos: verbo = Verbo. No busques errores de otros temas", sistema)
        self.assertIn("letras = Ortografía de letras", sistema)          # para etiquetar, no para buscar
        self.assertIn("nunca lo cambies a uno de los temas buscados", sistema)
        capturado = {}

        def generar(sistema_, usuario, esquema=None):
            capturado["enum"] = esquema[1]["properties"]["errores"]["items"]["properties"]["tema"]["enum"]
            return json.dumps({"errores": []})
        revision.detectar("Hubieron muchos casos sin recivir respuesta.", generar, por_tema=True, temas=["verbo"])
        self.assertEqual(set(capturado["enum"]), set(temas_manual.temas_detectables()))

    def test_el_error_de_otro_tema_no_entra_al_tema_elegido(self):
        texto = "Hubieron muchos casos de alumnos sin recivir respuesta."
        propuestos = [
            {"tema": "verbo", "caso": "haber impersonal", "tipo": "otro", "fragmento": "Hubieron muchos casos",
             "correccion": "Hubo muchos casos", "regla": "Haber impersonal va en singular."},
            {"tema": "letras", "caso": "uso de b y v", "tipo": "otro", "fragmento": "recivir respuesta",
             "correccion": "recibir respuesta", "regla": "Se escribe con b."},
        ]
        errores = revision.verificar(texto, propuestos, por_tema=True, temas=["verbo"])
        self.assertEqual([(e["tema"], e["fragmento"]) for e in errores], [("verbo", "Hubieron muchos casos")])

    def test_se_guardan_todos_los_temas_que_nombra(self):
        import entender
        mensaje = "Revisa los verbos, los pronombres, las preposiciones, los artículos, los adverbios y las tildes"
        temas = ["verbo", "pronombres", "nexos", "articulo", "adverbio", "acentuacion"]
        ficha_ = entender.validar({**ficha("revisar", temas), "revisar_dice": mensaje[8:]}, mensaje)
        self.assertEqual(ficha_["revisar_temas"], temas)        # antes quedaban 3
        import esquemas
        # El tope del equipo (auditoría 1 de párrafos): 10 temas, más de los que nombra un alumno.
        self.assertEqual(entender.esquema()["properties"]["revisar_temas"]["maxItems"], esquemas.MAX_REVISAR_TEMAS)
        self.assertGreaterEqual(esquemas.MAX_REVISAR_TEMAS, len(temas))

    def test_esquema_de_la_ficha_lista_los_temas(self):
        import entender
        temas = entender.ESQUEMA["properties"]["revisar_temas"]["items"]["enum"]
        self.assertIn("acentuacion", temas)
        self.assertIn("todos", temas)
        self.assertNotIn("repaso", temas)
        self.assertNotIn("estructura", temas_manual.temas_detectables())



# ---------- T9 · Guardia de la pista (documentacion/ia-decide/tareas.md) ----------

INVENTA = "En esa oración hay dos palabras para revisar. ¿Cuál es aguda y termina en vocal? [P1]"


class GuardiaDeLaPista(RevisionPorTema):
    """La guardia de T5 revisa la pista de un texto antes de que salga. El revisor es un doble."""

    def setUp(self):
        super().setUp()
        import agente
        self.agente, self.revela = agente, agente.revela_solucion
        config.GUARDIA_REVISION = True
        self.revisiones = []

        def revisor(tarea, texto, clave, pregunta=""):
            self.revisiones.append({"tarea": tarea, "texto": texto, "clave": clave, "pregunta": pregunta})
            return ("dos palabras" in texto, "dice que hay dos palabras y la lista no lo dice" if "dos palabras" in texto else "")
        agente.revela_solucion = revisor
        import doble_revisor
        self.revisar_real, agente.revisar = agente.revisar, doble_revisor.adaptador(agente)

    def tearDown(self):
        self.agente.revela_solucion = self.revela
        self.agente.revisar = self.revisar_real
        super().tearDown()

    def turnos(self, pluma):
        doble = Doble([ficha(), ficha("intento", ["acentuacion"], sigue=True, dice="las tildes")], pluma=pluma)
        return doble, self.conversar(doble, [TEXTO, "las tildes"])

    def test_la_pista_que_inventa_se_rehace(self):
        doble, (_, segundo) = self.turnos([INVENTA, PLUMA])
        self.assertEqual(len(doble.pedidos_pluma), 2)
        self.assertNotIn("dos palabras", segundo["texto"])
        self.assertIn("¿Qué palabra de la primera oración es aguda", segundo["texto"])
        rehecho = json.dumps(doble.pedidos_pluma[1], ensure_ascii=False)
        self.assertIn("Ese mensaje no puede salir así: dice que hay dos palabras", rehecho)
        self.assertIn(INVENTA, rehecho)                      # el modelo ve lo que escribió
        self.assertEqual(segundo["politica"], "pista")

    def test_la_guardia_recibe_el_texto_y_la_lista_completa(self):
        self.turnos([PLUMA])
        revision_ = self.revisiones[0]
        self.assertIn("Ayer fui al cine con mi mama", revision_["tarea"])
        self.assertIn("son 4 y son todos", revision_["clave"])     # las 4 tildes pendientes del tema elegido
        self.assertIn("mama</entrada_estudiante> → <entrada_estudiante>mamá", revision_["clave"])  # con su corrección
        self.assertNotIn("habían", revision_["clave"])            # el tema no elegido no entra
        self.assertEqual(revision_["pregunta"], "las tildes")
        self.assertIn("EDÜKA sí puede decir el tipo de error, la regla del manual", revision_["tarea"])   # T12
        self.assertIn("Sí la revela nombrar o señalar una palabra", revision_["tarea"])

    def test_si_sigue_inventando_sale_la_pista_de_respaldo(self):
        doble, (_, segundo) = self.turnos([INVENTA, INVENTA, INVENTA])
        self.assertEqual(len(doble.pedidos_pluma), 3)
        self.assertEqual(len(self.revisiones), 3)
        self.assertNotIn("dos palabras", segundo["texto"])
        self.assertIn("En tu caso hay 4 errores de acentuación", segundo["texto"])

    def test_pista_bien_sale_igual_y_apagada_no_revisa(self):
        doble, (_, segundo) = self.turnos([PLUMA])
        self.assertEqual(len(doble.pedidos_pluma), 1)
        self.assertIn("¿Qué palabra de la primera oración es aguda", segundo["texto"])
        config.GUARDIA_REVISION = False
        self.revisiones.clear()
        self.turnos([INVENTA])
        self.assertEqual(self.revisiones, [])

    def test_preguntar_el_tema_no_pasa_por_la_guardia(self):
        doble = Doble([ficha()])
        self.conversar(doble, [TEXTO])
        self.assertEqual(self.revisiones, [])



# ---------- T11 · Se explica solo lo que el manual dice (documentacion/ia-decide/tareas.md) ----------

REGLA_P120 = "El sujeto conjuga el verbo, y concuerda en persona y número con el núcleo del predicado."


def _pasaje(n, texto):
    return {"passage_id": f"m:p{n}:{n:04d}", "page": n, "title": f"Página {n}", "text": texto, "score": 0.6}


class SoloLoQueDiceElManual(unittest.TestCase):
    def error(self, fragmento="ayuda", caso="concordancia sujeto y verbo"):
        return {"tema": "verbo", "caso": caso, "tipo": "concordancia", "fragmento": fragmento, "correccion": fragmento + "n",
                "regla": "El verbo concuerda con el sujeto.", "estado": "pendiente"}

    def citar(self, errores, pasajes, respuesta):
        pedidos = []

        def generar(sistema, usuario, esquema=None):
            pedidos.append(usuario)
            return json.dumps({"reglas": respuesta}, ensure_ascii=False)
        citados = respaldo.citar(errores, lambda consulta: pasajes, generar)
        return citados, pedidos

    def test_la_cita_tiene_que_estar_tal_cual_en_el_pasaje(self):
        pasaje = _pasaje(120, "VOZ ACTIVA – " + REGLA_P120 + " – El sujeto es actuante.")
        self.assertTrue(respaldo.cita_valida(REGLA_P120, pasaje))
        self.assertTrue(respaldo.cita_valida(REGLA_P120.upper().replace(",", ""), pasaje))   # signos y mayúsculas no
        self.assertFalse(respaldo.cita_valida("El verbo concuerda siempre en número con su sujeto.", pasaje))
        self.assertFalse(respaldo.cita_valida("El sujeto conjuga", pasaje))                  # muy corta
        self.assertFalse(respaldo.cita_valida(None, pasaje))

    def test_la_consigna_de_un_ejercicio_no_es_una_regla(self):
        # Prueba real del 26/12 (P2): «berificar» se respaldó con la consigna de la p. 127, mal clasificada como teoría.
        pagina = _pasaje(127, "ORTOGRAFÍA I B/V I. Corrección. Añada b o v a las palabras incompletas de las siguientes oraciones.")
        self.assertEqual(respaldo.motivo_rechazo("Añada b o v a las palabras incompletas de las siguientes oraciones.", pagina),
                         "consigna de ejercicio")
        self.assertEqual(respaldo.motivo_rechazo("I. Corrección. Añada b o v a las palabras incompletas", pagina),
                         "consigna de ejercicio")
        tipos = temas_manual.paginas()
        self.assertEqual({tipos[p]["tipo"] for p in range(127, 131)}, {"ejercicio"})   # el capítulo de letras
        self.assertEqual(tipos[12]["tipo"], "teoria")

    def test_regla_de_un_cuadro_se_cita_con_su_fila(self):
        # Prueba real del 26/12: en la p. 12 la regla de las esdrújulas está en un cuadro («Siempre llevan tilde.»).
        cuadro = _pasaje(12, "Esdrújulas palabras cuya antepenúltima sílaba es acentuada Siempre llevan tilde. "
                             "es|drú|ju|la há|bi|tat Sobresdrújulas palabras cuya sílaba acentuada es anterior")
        self.assertEqual(respaldo.motivo_rechazo("Siempre llevan tilde.", cuadro), "cita corta")
        self.assertEqual(respaldo.motivo_rechazo("Las palabras esdrújulas siempre llevan tilde.", cuadro),
                         "no está tal cual en el pasaje")
        self.assertTrue(respaldo.cita_valida(
            "Esdrújulas palabras cuya antepenúltima sílaba es acentuada Siempre llevan tilde.", cuadro))
        self.assertIn("copia la fila entera", respaldo.SISTEMA)
        self.assertIn("No vale un ejemplo suelto escrito bien", respaldo.SISTEMA)   # la regla tiene que estar escrita
        self.assertIn("un uso con su nombre y su ejemplo", respaldo.SISTEMA)        # T12: «USOS DE LOS DOS PUNTOS» (p. 86)
        # Prueba real (P6): «ayuda» se respaldó con la definición del verbo (p. 51), que no dice la concordancia.
        self.assertIn("No vale una definición o una descripción del tema", respaldo.SISTEMA)
        self.assertIn("alguien que lea SOLO la cita", respaldo.SISTEMA)

    def test_con_cita_comprobada_el_error_queda_con_su_pagina_y_su_regla(self):
        errores = [self.error()]
        citados, pedidos = self.citar(errores, [_pasaje(120, REGLA_P120)], [{"n": 1, "pasaje": "P1", "cita": REGLA_P120}])
        self.assertEqual((errores[0]["respaldo"], errores[0]["pagina"], errores[0]["cita"]), ("si", 120, REGLA_P120))
        self.assertEqual([p["page"] for p in citados], [120])
        self.assertIn("[P1] (p. 120)", pedidos[0])

    def test_una_regla_que_el_modelo_sabe_pero_el_manual_no_dice_no_vale(self):
        errores = [self.error("recivir", "uso de b y v")]
        _, _ = self.citar(errores, [_pasaje(120, REGLA_P120)],
                          [{"n": 1, "pasaje": "P1", "cita": "Los verbos terminados en -bir se escriben con b."}])
        self.assertEqual(errores[0]["respaldo"], "no")
        self.assertNotIn("cita", errores[0])

    def test_null_un_pasaje_que_no_llego_o_un_modelo_que_falla_no_respaldan(self):
        for respuesta in ([{"n": 1, "pasaje": None, "cita": None}], []):
            errores = [self.error()]
            self.citar(errores, [_pasaje(120, REGLA_P120)], respuesta)
            self.assertEqual(errores[0]["respaldo"], "no")
        # Un pasaje que no se le mandó rompe el formato: no se pudo comprobar (tampoco se presenta).
        errores = [self.error()]
        self.citar(errores, [_pasaje(120, REGLA_P120)], [{"n": 1, "pasaje": "P9", "cita": REGLA_P120}])
        self.assertEqual(errores[0]["respaldo"], respaldo.SIN_COMPROBAR)
        errores = [self.error()]   # respuesta ilegible: no se pudo comprobar, que no es lo mismo que «no está»
        respaldo.citar(errores, lambda c: [_pasaje(120, REGLA_P120)], lambda s, u, esquema=None: "no es json")
        self.assertEqual(errores[0]["respaldo"], respaldo.SIN_COMPROBAR)

    def test_solo_paginas_de_teoria_y_la_busqueda_es_en_todo_el_manual(self):
        # p. 16 es ejercicio de acentuación y p. 160 repaso: no son reglas. p. 120 (voz pasiva) sí, aunque el
        # error sea de «verbo»: la regla puede estar en otro capítulo.
        _, pedidos = self.citar([self.error()], [_pasaje(16, "1. Escribe la tilde que falta en estas palabras."),
                                                 _pasaje(160, "Corrija los errores del texto siguiente."),
                                                 _pasaje(120, REGLA_P120)], [])
        self.assertNotIn("(p. 16)", pedidos[0])
        self.assertNotIn("(p. 160)", pedidos[0])
        self.assertIn("(p. 120)", pedidos[0])

    def test_errores_con_las_mismas_paginas_van_en_una_llamada_y_los_grupos_en_paralelo(self):
        # T12: tres tildes comparten las páginas de Acentuación (una llamada); la concordancia va aparte.
        tilde = lambda f: {**self.error(f, "tilde en palabra aguda"), "tema": "acentuacion"}  # noqa: E731
        errores = [tilde("Ademas"), tilde("Tambien"), self.error("ayuda"), tilde("estara")]
        paginas = {"tilde": [_pasaje(12, "Agudas palabras cuya última sílaba es acentuada Llevan tilde cuando terminan en vocal"),
                             _pasaje(13, "texto de la regla de la página trece")],
                   "otro": [_pasaje(120, REGLA_P120)]}
        llamadas = []

        def generar(sistema, usuario, esquema=None):
            llamadas.append(usuario)
            n = len([l for l in usuario.split("<<<ERRORES>>>")[1].splitlines() if l[:1].isdigit()])
            cita = (REGLA_P120 if "(p. 120)" in usuario else
                    "Agudas palabras cuya última sílaba es acentuada Llevan tilde cuando terminan en vocal")
            return json.dumps({"reglas": [{"n": i, "pasaje": "P1", "cita": cita} for i in range(1, n + 1)]})
        respaldo.citar(errores, lambda c: paginas["tilde" if "tilde" in c else "otro"], generar)
        self.assertEqual(len(llamadas), 2)
        self.assertEqual([e["pagina"] for e in errores], [12, 12, 120, 12])   # cada uno con su regla, en su orden
        self.assertTrue(all(e["respaldo"] == "si" for e in errores))

    def test_un_error_por_caso_una_busqueda(self):
        consultas = []
        errores = [self.error("ayuda"), self.error("recomienda")]
        respaldo.citar(errores, lambda c: consultas.append(c) or [], lambda s, u, esquema=None: "{}")
        self.assertEqual(len(consultas), 1)
        self.assertTrue(all(e["respaldo"] == "no" for e in errores))   # sin pasajes no hay cita

    def test_la_nota_de_pluma_usa_la_cita_y_no_trae_cantidades_de_ejemplo(self):
        texto = "El Metropolitano y las líneas del metro ayuda mucho."
        estado = {"por_tema": True, "elegidos": ["verbo"], "errores": [
            {**self.error("líneas del metro ayuda"), "respaldo": "si", "pagina": 120, "cita": REGLA_P120,
             "clase": "concordancia"}]}
        nota = revision.nota_revision(estado, [texto], "pista", texto_explicito=texto)
        self.assertIn(f"Regla del manual (p. 120): «{REGLA_P120}»", nota)
        self.assertNotIn("El verbo concuerda con el sujeto.", nota)            # la frase del detector ya no va
        self.assertNotIn("dos palabras", nota)
        self.assertIn("No agregues reglas", nota)

    def test_la_guardia_recibe_la_cita_y_frena_otra_regla(self):
        import agente
        lista = agente.texto_de_errores([{**self.error(), "respaldo": "si", "pagina": 120, "cita": REGLA_P120}], solucion=True)
        self.assertIn(f"Regla del manual (p. 120): «{REGLA_P120}»", lista)
        self.assertIn("explica ese error con una regla distinta de esa", agente.REVISOR)

    def test_lo_que_no_es_tema_del_manual_no_se_cambia_por_otro(self):
        import entender
        mensaje = "Revisa la cohesión de mi texto"
        base = {**ficha("revisar"), "revisar_dice": None}
        self.assertEqual(entender.validar({**base, "revisar_fuera": "la cohesión"}, mensaje)["revisar_fuera"],
                         "la cohesión")
        self.assertIsNone(entender.validar({**base, "revisar_fuera": "el estilo"}, mensaje)["revisar_fuera"])  # no lo dijo
        self.assertIn("revisar_fuera", entender.esquema()["properties"])
        self.assertEqual(flujo.frase_fuera("la cohesión"),
                         "«la cohesión» no es un tema del manual del curso, así que no puedo revisarlo.")

    def test_la_pregunta_ofrece_solo_temas_del_manual(self):
        # La pregunta sale del calendario del curso (lo ya visto en clase): solo nombres de temas del manual.
        from datetime import date
        pregunta = flujo.pregunta_de_tema(date(2027, 2, 13))
        self.assertTrue(pregunta.startswith(flujo.PREGUNTA_TEMA))
        nombres = {t["tema"].lower() for t in temas_manual._temas()}
        for nombre in revision.nombres_vistos(date(2027, 2, 13)):
            self.assertIn(nombre, nombres)
        self.assertNotIn("concordancia", pregunta)


class EjerciciosYTextosPegados(unittest.TestCase):
    """T11 también en el camino del agente: el caso de un ejercicio y un texto pegado para corregir."""

    def test_el_caso_de_un_ejercicio_se_explica_solo_con_cita_del_manual(self):
        import agente
        import flujo as F
        caso = "Los alumnos estaba cansados y habian muchas tareas."
        propuestos = [
            {"tema": "acentuacion", "caso": "tilde en palabra llana", "tipo": "tilde", "fragmento": "habian",
             "correccion": "habían", "regla": "x"},
            {"tema": "letras", "caso": "uso de b y v", "tipo": "otro", "fragmento": "muchas tareas",
             "correccion": "muchas tarreas", "regla": "Se escribe así."},
        ]
        originales = (revision.detectar, respaldo.citar, F.buscar_una)
        llamadas = []

        def citar(errores, buscar, generar):
            llamadas.append(len(errores))
            for e in errores:   # el manual trae la regla de la tilde; la de letras, no
                e.update({"respaldo": "si", "pagina": 13, "cita": "regla del hiato acentual del manual"}
                         if e["tema"] == "acentuacion" else {"respaldo": "no"})
            return []
        try:
            revision.detectar = lambda texto, generar, por_tema=False, temas=None: [dict(e) for e in propuestos]
            respaldo.citar, F.buscar_una = citar, lambda consulta: []
            errores = agente.errores_del_caso(caso)
        finally:
            revision.detectar, respaldo.citar, F.buscar_una = originales
        self.assertEqual(llamadas, [2])
        self.assertEqual([(e["fragmento"], e["pagina"], e["cita"]) for e in errores],
                         [("habian", 13, "regla del hiato acentual del manual")])
        self.assertIn("Regla del manual (p. 13)", agente.texto_de_errores(errores, solucion=True))

    def test_un_parrafo_pegado_para_corregir_va_a_la_revision_de_textos(self):
        import agente
        parrafo = "Corrige mi párrafo:\n\n" + "El cambio climático es uno de los problemas más graves de nuestro tiempo. " * 4
        self.assertTrue(agente._texto_nuevo(parrafo, {"ejercicio": None}))
        self.assertFalse(agente._texto_nuevo(parrafo, {"ejercicio": {"abre": "x"}}))        # con un ejercicio abierto, no
        self.assertFalse(agente._texto_nuevo("Revisa esta oración: Los libros de Vargas Llosa, son muy buenos.",
                                             {"ejercicio": None}))                          # un caso corto sigue siendo ejercicio
        self.assertFalse(agente._texto_nuevo("¿Cuándo llevan tilde las palabras agudas? " * 6, {"ejercicio": None}))


class TemaFueraDelManualEnLaConversacion(RevisionPorTema):
    """El flujo con dobles: «revisa la cohesión» (no es un tema del manual) no se cambia por otro tema."""

    def test_pide_un_tema_que_no_es_del_manual(self):
        doble = Doble([{**ficha(), "revisar_fuera": "la cohesión"}])
        fin, = self.conversar(doble, ["Revisa la cohesión: " + TEXTO.split(": ", 1)[1]])
        self.assertEqual(fin["politica"], "pedir_tema")
        self.assertTrue(fin["texto"].startswith("«la cohesión» no es un tema del manual del curso"))
        self.assertIn(flujo.PREGUNTA_LISTA, fin["texto"])
        self.assertEqual(doble.detecciones, 0)

    def test_pide_un_tema_del_manual_y_otro_que_no(self):
        doble = Doble([{**ficha("revisar", ["acentuacion"], dice="las tildes"), "revisar_fuera": "la cohesión"}])
        fin, = self.conversar(doble, ["Revisa las tildes y la cohesión: " + TEXTO.split(": ", 1)[1]])
        self.assertEqual(fin["politica"], "pista")
        pedido = json.dumps(doble.pedidos_pluma[0], ensure_ascii=False)
        self.assertIn("que no es un tema del manual del curso: díselo en una frase", pedido)

    def test_se_cuenta_como_pregunta_de_tema(self):
        from datetime import date
        pregunta = flujo.pregunta_de_tema(date(2027, 2, 13)).split("Ya tengo tu texto. ", 1)[-1]
        mensajes = [{"role": "assistant", "content": "«x» no es un tema del manual del curso, así que no puedo revisarlo. "
                     + pregunta}, {"role": "user", "content": "y"}]
        self.assertEqual(flujo.preguntas_de_tema(mensajes), 1)


class NoPoderBuscarNoEsNoEncontrar(RevisionPorTema):
    """Si la búsqueda o la llamada fallan, se intenta otra vez; si sigue fallando, el error queda «sin_comprobar»:
    no se muestra, no se dice que el manual no lo explica y se vuelve a mirar en el mensaje siguiente."""

    def setUp(self):
        super().setUp()
        self.pausa, respaldo.PAUSA_S = respaldo.PAUSA_S, 0

    def tearDown(self):
        respaldo.PAUSA_S = self.pausa
        super().tearDown()

    def error(self):
        return {"tema": "verbo", "caso": "concordancia sujeto y verbo", "tipo": "concordancia", "fragmento": "ayuda",
                "correccion": "ayudan", "regla": "x", "estado": "pendiente"}

    def test_una_falla_pasajera_se_intenta_otra_vez(self):
        llamadas = []

        def generar(sistema, usuario, esquema=None):
            llamadas.append(1)
            if len(llamadas) == 1:
                raise error_proveedor.ErrorProveedor("corte de red", tipo="red")
            return json.dumps({"reglas": [{"n": 1, "pasaje": "P1", "cita": REGLA_P120}]})
        errores = [self.error()]
        respaldo.citar(errores, lambda c: [_pasaje(120, REGLA_P120)], generar)
        self.assertEqual(len(llamadas), 2)
        self.assertEqual((errores[0]["respaldo"], errores[0]["pagina"]), ("si", 120))

    def test_si_vuelve_a_fallar_queda_sin_comprobar_y_no_como_que_el_manual_no_lo_trae(self):
        def generar(sistema, usuario, esquema=None):
            raise error_proveedor.ErrorProveedor("red caída", tipo="red")
        errores = [self.error()]
        respaldo.citar(errores, lambda c: [_pasaje(120, REGLA_P120)], generar)
        self.assertEqual(errores[0]["respaldo"], respaldo.SIN_COMPROBAR)
        self.assertNotIn("cita", errores[0])

    def test_no_se_repite_lo_que_ya_repite_el_proveedor_ni_lo_que_tardo_demasiado(self):
        for tipo in ("limite", "sobrecarga", "plazo", "saldo"):
            llamadas = []

            def generar(sistema, usuario, esquema=None):
                llamadas.append(1)
                raise error_proveedor.ErrorProveedor(tipo, tipo=tipo)
            errores = [self.error()]
            respaldo.citar(errores, lambda c: [_pasaje(120, REGLA_P120)], generar)
            self.assertEqual(len(llamadas), 1, tipo)
            self.assertEqual(errores[0]["respaldo"], respaldo.SIN_COMPROBAR)

    def test_una_busqueda_que_falla_no_es_una_busqueda_sin_teoria(self):
        def buscar(consulta):
            raise error_proveedor.ErrorProveedor("embeddings", tipo="red")
        errores = [self.error()]
        respaldo.citar(errores, buscar, lambda s, u, esquema=None: "{}")
        self.assertEqual(errores[0]["respaldo"], respaldo.SIN_COMPROBAR)
        errores = [self.error()]
        respaldo.citar(errores, lambda c: [], lambda s, u, esquema=None: "{}")   # buscó y no hay teoría: «no»
        self.assertEqual(errores[0]["respaldo"], "no")

    def test_sin_comprobar_no_se_muestra_y_se_vuelve_a_mirar(self):
        estado = {"por_tema": True, "elegidos": ["acentuacion"], "errores": [
            {"tema": "acentuacion", "fragmento": "mama", "estado": "pendiente", "respaldo": "sin_comprobar"},
            {"tema": "acentuacion", "fragmento": "gusto", "estado": "pendiente", "respaldo": "no"}]}
        self.assertEqual(revision.visibles(estado), [])
        self.assertEqual([e["fragmento"] for e in flujo.por_comprobar(estado)], ["mama"])
        self.assertNotIn("manual del curso no explica", flujo.frase_sin_pendientes({**estado, "errores": estado["errores"][:1]}))

    def test_en_la_conversacion_dice_que_no_pudo_y_en_el_siguiente_mensaje_guia(self):
        doble = Doble([ficha(), ficha("intento", ["acentuacion"], sigue=True, dice="las tildes"),
                       ficha("intento", ["acentuacion"], sigue=True, dice="las tildes")])
        generar_bien, caidas = doble.generar_revision, []

        def generar(sistema, usuario, esquema=None):
            if sistema == respaldo.SISTEMA and len(caidas) < respaldo.INTENTOS:   # todo el segundo mensaje falla
                caidas.append(1)
                raise error_proveedor.ErrorProveedor("corte de red", tipo="red")
            return generar_bien(sistema, usuario, esquema)
        doble.generar_revision = generar
        _, segundo, tercero = self.conversar(doble, [TEXTO, "las tildes", "las tildes"])
        self.assertTrue(segundo["texto"].startswith("No pude revisar ahora"), segundo["texto"])
        self.assertNotIn("no explica", segundo["texto"])
        self.assertEqual(len(doble.pedidos_pluma), 1)           # el tercero ya guía con la regla del manual
        self.assertEqual(tercero["politica"], "pista")


class IdentificaOCorrige(RevisionPorTema):
    """Prueba real del 28/12: «¿qué palabra debería llevar tilde?» → «mama». Encontrar el error no es corregirlo:
    se le reconoce y se le pide escribirlo corregido. Si lo corrige («mamá»), se le felicita y se sigue como siempre."""

    def tercer_turno(self, ficha_tercera, mensaje):
        doble = Doble([ficha(), ficha("intento", ["acentuacion"], sigue=True, dice="las tildes"), ficha_tercera])
        fines = self.conversar(doble, [TEXTO, "las tildes", mensaje])
        return doble, fines[-1]

    def test_la_encontro_pero_no_la_corrigio(self):
        doble, fin = self.tercer_turno({**ficha("intento", sigue=True), "respuesta": "correcta",
                                        "motivo": "Es la palabra aguda que termina en vocal."}, "mama")
        pedido = json.dumps(doble.pedidos_pluma[-1], ensure_ascii=False)
        self.assertIn("encontró el error que se está trabajando, pero todavía no lo corrigió", pedido)
        self.assertIn("pídele que escriba esa parte ya corregida", pedido)
        self.assertEqual(fin["politica"], "pista")
        pendientes = [e["fragmento"] for e in fin["prueba"]["revision"]["errores"] if e["estado"] == "pendiente"]
        self.assertIn("mama", pendientes)                      # sigue pendiente hasta que la escriba corregida

    def test_la_corrigio_se_felicita_y_sigue(self):
        doble, fin = self.tercer_turno({**ficha("intento", sigue=True, corrige=[1]), "respuesta": "correcta"}, "mamá")
        pedido = json.dumps(doble.pedidos_pluma[-1], ensure_ascii=False)
        self.assertIn("acaba de corregir bien", pedido)
        self.assertNotIn("todavía no lo corrigió", pedido)
        pendientes = [e["fragmento"] for e in fin["prueba"]["revision"]["errores"] if e["estado"] == "pendiente"]
        self.assertNotIn("mama", pendientes)

    def test_la_guardia_deja_confirmar_lo_que_el_ya_nombro(self):
        import agente
        tareas = []
        revela, real = agente.revela_solucion, agente.revisar
        agente.revela_solucion = lambda tarea, texto, clave, pregunta="": (tareas.append((tarea, pregunta)) and False, "")
        import doble_revisor
        agente.revisar = doble_revisor.adaptador(agente)
        config.GUARDIA_REVISION = True
        try:
            self.tercer_turno({**ficha("intento", sigue=True), "respuesta": "correcta"}, "mama")
        finally:
            agente.revela_solucion, agente.revisar = revela, real
        tarea, pregunta = tareas[-1]
        self.assertIn("confirmarle que es ese", tarea)
        self.assertIn("que él todavía no dijo", tarea)
        self.assertEqual(pregunta, "mama")                     # el revisor ve lo que escribió el estudiante


if __name__ == "__main__":
    unittest.main(verbosity=1)

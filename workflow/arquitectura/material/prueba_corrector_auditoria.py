#!/usr/bin/env python3
"""Fallos del corrector que encontró la auditoría del banco: un caso por regla, con oraciones inventadas.

Cada regla tiene un caso que falla con el corrector anterior; los demás fijan hasta dónde llega.
"""

import json
import unicodedata
import unittest

import ejercicios as e
import quiz_practico as quiz


def item(tema, enunciado, texto, etiquetas, *soluciones, **extra):
    """Cada etiqueta es un campo de texto; con («etiqueta», [opciones]) es un campo cerrado."""
    campos = [{"etiqueta": c} if isinstance(c, str) else {"etiqueta": c[0], "opciones": c[1]} for c in etiquetas]
    preparado = e.preparar({"formato": "texto", "enunciado": enunciado, "texto": texto, "campos": campos,
                            "soluciones": [{str(i): v for i, v in enumerate(s)} for s in soluciones], **extra}, tema)
    assert preparado, enunciado
    return preparado


def nota(ejercicio, *escrito):
    return e.comparar(ejercicio, {str(i): v for i, v in enumerate(escrito)})


class Caso(unittest.TestCase):
    def vale(self, ejercicio, *escrito):
        resultado = nota(ejercicio, *escrito)
        self.assertEqual((resultado["fraccion"], resultado["mal"]), (1, []), escrito)

    def no_vale(self, ejercicio, *escrito, fraccion=0, mal=("0",), revisar=()):
        resultado = nota(ejercicio, *escrito)
        self.assertEqual((resultado["fraccion"], resultado["mal"], resultado["revisar"]),
                         (fraccion, list(mal), list(revisar)), escrito)

    def parcial(self, ejercicio, escrita, fraccion, *vistas):
        """Ni correcto ni en cero, sin consultar al modelo, y dice «escrita → correcta» de cada falta."""
        self.no_vale(ejercicio, escrita, fraccion=fraccion)
        self.assertEqual([(f["escrita"], f["correcta"]) for f in nota(ejercicio, escrita)["faltas"]], list(vistas), escrita)


class OracionSinError(Caso):
    def setUp(self):
        self.item = item("verbo", "Corrija el error. Si no hay error, escriba CORRECTA.", "Mi prima llegó temprano.",
                         ("Error", "Corrección"), ("CORRECTA", "CORRECTA"), formato="normativa")

    def test_correcta_vale_escrita_una_sola_vez(self):
        self.vale(self.item, "CORRECTA", "")
        self.vale(self.item, "", "correcta.")
        self.vale(self.item, "CORRECTA", "CORRECTA")

    def test_cada_oracion_necesita_su_correcta(self):
        dos = item("verbo", "Corrija los errores. Si no hay error, escriba CORRECTA.", "Mi prima llegó. Mi tío salió.",
                   ("Error 1", "Corrección 1", "Error 2", "Corrección 2"), ("CORRECTA",) * 4, formato="normativa")
        self.no_vale(dos, "CORRECTA", "", "", "", fraccion=.5, mal=("2", "3"))
        self.vale(dos, "CORRECTA", "", "", "CORRECTA")

    def test_solo_se_comparte_entre_un_error_y_su_correccion(self):
        sueltas = item("verbo", "Corrija cada oración. Si no hay error, escriba CORRECTA.", "Mi prima llegó. Mi tío salió.",
                       ("Primera oración", "Segunda oración"), ("CORRECTA", "CORRECTA"), formato="normativa")
        self.no_vale(sueltas, "CORRECTA", "", fraccion=.5, mal=("1",))


class Silabas(Caso):
    def setUp(self):
        self.item = item("acentuacion", "Separe en sílabas y ponga la tilde si falta.", "tambor",
                         ("Separación silábica",), ("tam|bor",))
        self.con_tilde = item("acentuacion", "Separe en sílabas y ponga la tilde si falta.", "camion",
                              ("Separación silábica",), ("ca-mión",))

    def test_se_separan_con_guion_espacio_o_barra(self):
        for escrita in ("tam-bor", "tam bor", "tam/bor", "tam|bor", "tam - bor", "tam / bor", "tam.bor", "Tam·bor"):
            self.vale(self.item, escrita)
        for escrita in ("ca|mión", "ca mión", "ca/mión"):
            self.vale(self.con_tilde, escrita)


class OpcionesCerradas(Caso):
    def test_la_opcion_que_solo_cambia_en_la_tilde_esta_mal(self):
        plural = item("sustantivo", "Ponga la forma que falta.", "Pintaron tres ___ del pasillo.",
                      (("Forma", ["balcóns", "balcónes", "balcones"]),), ("balcones",))
        self.vale(plural, "balcones")
        self.no_vale(plural, "balcónes")
        nexo = item("nexos", "Complete la oración.", "Nadie explicó el ___ del retraso.",
                    (("Forma", ["porque", "porqué", "por qué"]),), ("porqué",))
        self.vale(nexo, "porqué")
        self.no_vale(nexo, "porque")


class CopiarConTildes(Caso):
    def oracion(self, tema):
        return item(tema, "Escriba la oración con todas sus tildes.",
                    "¿Tu sabes, Ines, donde dejo Raul mi paraguas?", ("Oración con tildes",),
                    ("¿Tú sabes, Inés, dónde dejó Raúl mi paraguas?",))

    def test_se_califican_las_tildes_y_no_los_demas_signos(self):
        for tema in ("acentuacion", "repaso"):
            for escrita in ("Tú sabes, Inés, dónde dejó Raúl mi paraguas?", "¿Tú sabes Inés dónde dejó Raúl mi paraguas?",
                            "tú sabes, Inés, dónde dejó Raúl mi paraguas"):
                self.vale(self.oracion(tema), escrita)

    def test_en_una_palabra_la_tilde_que_falta_o_sobra_vale_cero(self):
        palabra = item("acentuacion", "Escriba la palabra, con tilde si le falta.", "murcielago", ("Palabra",), ("murciélago",))
        self.vale(palabra, "murciélago")
        for escrita in ("murcielago", "murcíelago", "múrciélágó"):
            self.no_vale(palabra, escrita)

    def test_los_signos_cuentan_si_son_lo_que_se_corrige(self):
        coma = item("nexos", "Corrija la puntuación.", "Nadó mucho pero perdió.", ("Error", "Corrección"),
                    ("mucho pero", "mucho, pero"), formato="normativa")
        self.vale(coma, "mucho pero", "mucho, pero")
        self.no_vale(coma, "mucho pero", "mucho pero", fraccion=.5, mal=("1",))


class TildesPorPartes(Caso):
    """Aporte = tildes bien puestas ÷ (las que había que poner + las de más o mal puestas)."""

    def oracion(self, tema="acentuacion", **extra):
        return item(tema, "Escriba la oración con todas sus tildes.",
                    "Ramon pidio un cafe y salio sin pagar nada a mi compás.", ("Oración con tildes",),
                    ("Ramón pidió un café y salió sin pagar nada a mi compás.",), **extra)

    def test_cada_tilde_suma_y_cada_tilde_de_mas_resta(self):
        for ejercicio in (self.oracion(), self.oracion("repaso"), self.oracion(revision="exacta")):
            self.vale(ejercicio, "Ramón pidió un café y salió sin pagar nada a mi compás.")
            for escrita, fraccion, *vistas in (
                    ("Ramón pidió un café y salio sin pagar nada a mi compás.", .75, ("salio", "salió")),
                    ("Ramón pidió un café y salió sin pagar nada a mí compás.", .8, ("mí", "mi")),
                    ("Ramón pidió un café y salió sin pagar nada a mi compas.", .8, ("compas", "compás")),
                    ("Rámon pidió un café y salió sin pagar nada a mi compás", .6, ("Rámon", "Ramón")),
                    ("Ramòn pidió un café y salió sin pagar nada a mi compás", .6, ("Ramòn", "Ramón")),
                    ("Ramón pidio un cafe y salio, sin pagar nada a mi compás", .25,
                     ("pidio", "pidió"), ("cafe", "café"), ("salio", "salió"))):
                self.parcial(ejercicio, escrita, fraccion, *vistas)
                self.parcial(ejercicio, unicodedata.normalize("NFD", escrita), fraccion, *vistas)

    def test_dejar_el_texto_igual_o_llenarlo_de_tildes_no_conviene(self):
        ejercicio = self.oracion()
        self.no_vale(ejercicio, ejercicio["texto"])
        self.no_vale(ejercicio, "Rámón pídió ún cáfé ý sálió sín págár nádá á mí cómpás.")
        # Las cuatro tildes bien y las otras siete palabras también con tilde: 4 ÷ (4 + 7).
        self.assertEqual(nota(ejercicio, "Ramón pidió ún café ý salió sín pagár náda á mí compás.")["fraccion"], 4 / 11)

    def test_en_una_compuesta_con_guion_cada_parte_es_una_palabra(self):
        palabra = item("acentuacion", "Coloque las tildes.", "fisico-quimico", ("Palabra",), ("físico-químico",))
        self.vale(palabra, "físico-químico")
        self.no_vale(palabra, "fisico-quimico")
        for escrita, fraccion in (("físico-quimico", 1 / 2), ("fisico-químico", 1 / 2), ("físico-químicó", 1 / 3),
                                  ("físico-quimíco", 1 / 3), ("fìsico-químico", 1 / 3)):
            self.parcial(palabra, escrita, fraccion, (escrita, "físico-químico"))
            self.parcial(palabra, unicodedata.normalize("NFD", escrita), fraccion, (escrita, "físico-químico"))
        self.no_vale(palabra, "físico químico")
        # La ñ y la ü no son tildes: no cambian la cuenta.
        otra = item("acentuacion", "Coloque las tildes.", "español-lingüistico-clasico", ("Palabra",),
                    ("español-lingüístico-clásico",))
        self.parcial(otra, "español-lingüístico-clasico", 1 / 2, ("español-lingüístico-clasico", "español-lingüístico-clásico"))

    def test_en_una_oracion_da_igual_que_tilde_falte(self):
        ejercicio = item("acentuacion", "Coloque las tildes.", "El analisis fisico-quimico termino ayer.", ("Oración",),
                         ("El análisis físico-químico terminó ayer.",))
        self.vale(ejercicio, "El análisis físico-químico terminó ayer.")
        for escrita, fraccion, *vistas in (
                ("El análisis físico-quimico terminó ayer.", .75, ("físico-quimico", "físico-químico")),
                ("El análisis físico-químico termino ayer.", .75, ("termino", "terminó")),
                ("El análisis fisico-quimico terminó ayer.", .5, ("fisico-quimico", "físico-químico")),
                ("El analisis físico-químico termino ayer.", .5, ("analisis", "análisis"), ("termino", "terminó")),
                ("El análisis físico-químicó terminó ayer.", .6, ("físico-químicó", "físico-químico"))):
            self.parcial(ejercicio, escrita, fraccion, *vistas)

    def test_con_otras_palabras_sigue_la_regla_anterior(self):
        self.no_vale(self.oracion(), "Ramón pidió un café.", revisar=("0",))

    def test_con_dos_formas_validas_cuenta_la_mas_cercana(self):
        for claves in ("Aún no sé si solo bromea / Aún no sé si sólo bromea", "Aún no sé si sólo bromea / Aún no sé si solo bromea"):
            ejercicio = item("acentuacion", "Coloque las tildes.", "Aun no se si solo bromea", ("Oración",), (claves,))
            self.parcial(ejercicio, "Aún no se si solo bromea", .5, ("se", "sé"))

    def test_quitar_una_tilde_que_sobraba_tambien_cuenta(self):
        ejercicio = item("repaso", "Corrija las tildes.", "Los jóvenes trajéron el mapa ayer y volvieron despues.",
                         ("Oración",), ("Los jóvenes trajeron el mapa ayer y volvieron después.",))
        self.parcial(ejercicio, "Los jóvenes trajeron el mapa ayer y volvieron despues.", .5, ("despues", "después"))

    def test_la_falta_que_ya_bajo_el_aporte_no_se_descuenta_otra_vez(self):
        ejercicio = item("repaso", "Coloque las tildes y dé un sinónimo de «veloz».", "Ramon pidio un cafe y salio.",
                         ("Oración con tildes", "Sinónimo"), ("Ramón pidió un café y salió.", "raudo"))
        def aceptar(_, pedido):
            return json.dumps({"casos": [{"id": c["id"], "correcta": True, "motivo": "."} for c in json.loads(pedido)["casos"]]})
        fila = quiz.corregir([{"titulo": "Repaso", "puntos": 1, "items": [ejercicio]}],
                             {ejercicio["id"]: {"0": "Ramón pidió un café y salio.", "1": "ligero"}}, aceptar, lambda: {})[0]
        self.assertEqual((fila["fraccion"], fila["mal"], len(fila["faltas"])), ((.75 + 1) / 2, ["0"], 1))


class RespuestaEntreComillas(Caso):
    def test_vale_igual_que_sin_comillas(self):
        ejercicio = item("sustantivo", "Escriba el sustantivo de la oración.", "Corre el ornitorrinco.", ("Sustantivo",),
                         ("ornitorrinco",))
        for escrita in ("«ornitorrinco»", '"ornitorrinco"', "'ornitorrinco'", "“ornitorrinco”", "‘ornitorrinco’", "«ornitorrinco»."):
            self.vale(ejercicio, escrita)
        citado = item("sustantivo", "Escriba el sustantivo de la oración.", "Llegó el «ornitorrinco».", ("Sustantivo",),
                      ("ornitorrinco",))
        self.vale(citado, "«ornitorrinco»")
        lista = item("sustantivo", "Identifique los sustantivos.", "El gato vio al perro.",
                     ("Sustantivos (sepáralos con comas)",), ("gato, perro",))
        self.vale(lista, "«gato, perro»")
        self.vale(lista, '"gato", "perro"')
        self.vale(lista, "«perro» y «gato»")
        self.no_vale(lista, "«gato»", fraccion=.5)

    def test_copiar_el_error_entre_comillas_no_da_puntos(self):
        nombre = item("letras", "Corrija el error de la oración.", "Viajaremos a tacna en tren.", ("Error", "Corrección"),
                      ("tacna", "Tacna"), formato="normativa")
        self.vale(nombre, "«tacna»", "«Tacna»")
        self.no_vale(nombre, "«tacna»", "«tacna»", fraccion=.5, mal=("1",))

    def test_las_comillas_cuentan_si_son_lo_evaluado(self):
        sobran = item("repaso", "Corrija el error de la oración.", "El “ornitorrinco” nada bien.", ("Error", "Corrección"),
                      ("“ornitorrinco”", "ornitorrinco"), formato="normativa")
        self.vale(sobran, "“ornitorrinco”", "ornitorrinco")
        self.assertEqual(nota(sobran, "“ornitorrinco”", '"ornitorrinco"')["mal"], ["1"])
        self.assertEqual(nota(sobran, "ornitorrinco", "ornitorrinco")["mal"], ["0"])
        consigna = item("repaso", "Escriba el apodo sin las comillas.", "Llegó Beto, el “tigre”.", ("Apodo",), ("tigre",))
        self.vale(consigna, "tigre")
        self.assertEqual(nota(consigna, "«tigre»")["mal"], ["0"])


class Plurales(Caso):
    def plural(self, singular, *formas):
        return item("sustantivo", "Escriba el plural de esta palabra.", singular, ("Plural",),
                    *[(f,) for f in formas], revision="exacta")

    def test_valen_las_dos_formas_juntas(self):
        colibri = self.plural("colibrí", "colibríes", "colibrís")
        for escrita in ("colibríes", "colibrís", "colibríes, colibrís", "colibrís o colibríes", "colibríes/colibrís"):
            self.vale(colibri, escrita)
        for escrita in ("colibríes, colibríes", "colibríes, colibríses", "colibrís/colibrí", "colibríes, colibrís, colibrises"):
            self.no_vale(colibri, escrita)

    def test_articulo_y_plural_de_un_sustantivo_de_dos_generos(self):
        trapecista = item("articulo", "Escriba los artículos y las formas plurales.", "trapecista",
                        ("Artículo", "Plural"), ("el", "los trapecistas"), ("la", "las trapecistas"))
        self.vale(trapecista, "el/la", "los/las trapecistas")
        self.vale(trapecista, "la", "las trapecistas")
        for articulos, plurales in (
                ("el / la", "los / las trapecistas"), ("la/el", "las/los trapecistas"), ("el y la", "los y las trapecistas"),
                ("el o la", "los o las trapecistas"), ("el, la", "los trapecistas y las trapecistas"),
                ("«el» / «la»", "«los trapecistas» / «las trapecistas»")):
            self.vale(trapecista, articulos, plurales)
        for articulos, plurales in (("el/la", "los trapecistas"), ("la y el", "los y las trapecistas"),
                                    ("el/la", "los, las, unos trapecistas")):
            self.assertLess(nota(trapecista, articulos, plurales)["fraccion"], 1, plurales)
        # Cada mitad falla en un campo distinto: ninguno de los dos campos está bien.
        self.assertEqual(nota(trapecista, "el/lo", "las/los trapecistas")["fraccion"], 0)

    def test_solo_el_plural_admite_dos_respuestas_a_la_vez(self):
        nexo = item("nexos", "Escriba un conector de contraste.", "", ("Conector",), ("pero",), ("sin embargo",))
        self.vale(nexo, "sin embargo")
        self.no_vale(nexo, "pero, sin embargo", revisar=("0",))
        nombre = item("sustantivo", "Escriba el sustantivo de la oración.", "Saltó una trapecista.", ("Sustantivo",),
                      ("trapecista",), revision="exacta")
        self.no_vale(nombre, "unas trapecista")

    def test_el_plural_con_articulo_no_se_descarta(self):
        # El corrector no sabe el género: «los oasis» lo confirma el modelo y «las oasis» no se regala.
        oasis = self.plural("oasis", "oasis")
        self.vale(oasis, "oasis")
        self.no_vale(oasis, "los oasis", revisar=("0",))
        self.no_vale(oasis, "los oásises")

        def generar(_, pedido):
            return json.dumps({"casos": [{"id": c["id"], "correcta": "los oasis" in c["respuesta"], "motivo": "."}
                                         for c in json.loads(pedido)["casos"]]})
        secciones = [{"titulo": "Sustantivo", "puntos": 1, "items": [oasis]}]
        for escrita, puntos in (("los oasis", 1), ("las oasis", 0)):
            fila = quiz.corregir(secciones, {oasis["id"]: {"0": escrita}}, generar, lambda: {})[0]
            self.assertEqual(fila["puntos"], puntos, escrita)

    def test_el_articulo_repetido_no_va_al_modelo(self):
        ejercicio = item("articulo", "Escriba en plural.", "el farol", ("Plural",), ("los faroles",), revision="exacta")
        self.vale(ejercicio, "los faroles")
        for escrita in ("los los faroles", "las los faroles", "unos los faroles"):
            self.no_vale(ejercicio, escrita)

    def test_una_palabra_invariable_debe_verse_en_plural(self):
        oasis = item("sustantivo", "Redacte una oración con «oasis» en plural.", "oasis", ("Tu oración",), ("oasis",),
                     revision="contiene")
        for escrita in ("Los oasis dan sombra.", "Cruzamos tres oasis.", "Vimos los pequeños oasis del sur.",
                        "En el sur hay oasis.", "Numerosos oasis se secaron.", "Ciertos oasis dan sombra.",
                        "Vimos demasiados oasis.", "Cruzamos once oasis.", "Cruzamos dieciséis oasis.",
                        "Cruzamos veintiún oasis.", "Cruzamos treinta y un oasis.", "Hallaron cuarenta oasis.",
                        "Hallaron ciento un oasis.", "Hallaron doscientos oasis.", "Hallaron mil oasis.",
                        "Hallaron dos millones de oasis.", "Hallaron 15 oasis."):
            self.vale(oasis, escrita)
        for escrita in ("El oasis da sombra.", "Hay un oasis en el sur.", "Hallaron 1 oasis.", "Un viajero encuentra oasis."):
            self.no_vale(oasis, escrita, revisar=("0",))


class Listas(Caso):
    def test_los_repetidos_se_escriben_una_vez_y_en_cualquier_orden(self):
        lista = item("sustantivo", "Identifique los sustantivos.", "El gato vio al perro y el perro huyó del gato al patio.",
                     ("Sustantivos (sepáralos con comas)",), ("gato, perro, perro, gato, patio",))
        for escrita in ("gato, perro, perro, gato, patio", "patio, gato, perro", "perro, patio y gato"):
            self.vale(lista, escrita)
        self.assertAlmostEqual(nota(lista, "gato, perro")["fraccion"], 2 / 3)
        self.assertAlmostEqual(nota(lista, "gato, gato, gato")["fraccion"], 1 / 3)
        self.assertAlmostEqual(nota(lista, "gato, perro, patio, huyó")["fraccion"], 2 / 3)


class CopiarElError(Caso):
    def setUp(self):
        self.item = item("estructura", "Corrija la puntuación entre las dos oraciones.",
                         "La feria abrió temprano, después llovió mucho.", ("Error", "Corrección"),
                         ("temprano, después", "temprano. Después"), ("temprano, después", "temprano; después"),
                         formato="normativa")

    def test_repetir_el_error_no_da_puntos_en_la_correccion(self):
        self.vale(self.item, "temprano, después", "temprano. Después")
        self.vale(self.item, "temprano , después", "temprano ; después")
        self.no_vale(self.item, "temprano, después", "temprano, después", fraccion=.5, mal=("1",))
        self.assertEqual(nota(self.item, "temprano, después", "después, temprano")["fraccion"], .5)

    def test_el_error_de_mayuscula_tampoco_se_puede_copiar(self):
        nombre = item("letras", "Corrija el error de la oración.", "Viajaremos a tacna en tren.", ("Error", "Corrección"),
                      ("tacna", "Tacna"), formato="normativa")
        self.vale(nombre, "tacna", "Tacna")
        self.no_vale(nombre, "tacna", "tacna", fraccion=.5, mal=("1",))


class OpcionMultiple(Caso):
    def test_no_se_descarta_en_correo_ni_en_punto_y_coma(self):
        for tema in ("correo", "punto-y-coma"):
            opciones = ["Estimada doctora:", "Hola, doctora"]
            pregunta = item(tema, "Elija la opción adecuada.", "", (("Opción", opciones),), (opciones[0],), formato="eleccion")
            self.vale(pregunta, opciones[0])
            self.no_vale(pregunta, opciones[1])


class MayusculaTrasPunto(Caso):
    def test_se_califica_la_mayuscula_despues_del_punto_que_puso_el_alumno(self):
        parrafo = item("estructura", "Coloque los puntos y las mayúsculas donde corresponda.",
                       "La Dra. Ruiz llegó, todos callaron, nadie se movió.", ("Párrafo",),
                       ("La Dra. Ruiz llegó. Todos callaron. Nadie se movió.",))
        self.vale(parrafo, "La Dra. Ruiz llegó. Todos callaron. Nadie se movió.")
        self.vale(parrafo, "la Dra. ruiz llegó. Todos callaron. Nadie se movió")
        self.parcial(parrafo, "La Dra. Ruiz llegó. todos callaron. Nadie se movió.", .75, ("todos", "Todos"))
        self.parcial(parrafo, "La Dra. Ruiz llegó. todos callaron. nadie se movió.", .5, ("todos", "Todos"), ("nadie", "Nadie"))
        self.no_vale(parrafo, "La Dra. Ruiz llegó, todos callaron, nadie se movió.")

    def test_el_descuento_llega_hasta_la_mitad(self):
        cuatro = item("estructura", "Coloque los puntos y las mayúsculas.", "Llovió, todos corrieron, nadie habló, ella rio.",
                      ("Párrafo",), ("Llovió. Todos corrieron. Nadie habló. Ella rio.",))
        self.parcial(cuatro, "Llovió. todos corrieron. nadie habló. ella rio.", .5,
                     ("todos", "Todos"), ("nadie", "Nadie"), ("ella", "Ella"))

    def test_se_combina_con_las_tildes_sin_bajar_de_cero(self):
        ambos = item("repaso", "Coloque los puntos, las mayúsculas y las tildes.",
                     "Ramon pidio un cafe, el salio, todos callaron.", ("Párrafo",),
                     ("Ramón pidió un café. Él salió. Todos callaron.",))
        self.vale(ambos, "Ramón pidió un café. Él salió. Todos callaron.")
        self.parcial(ambos, "Ramón pidió un café. Él salió. todos callaron.", .75, ("todos", "Todos"))
        self.parcial(ambos, "Ramón pidió un café. Él salio. todos callaron.", .8 - .25, ("salio", "salió"), ("todos", "Todos"))
        # Una palabra con las dos faltas se muestra una vez.
        self.parcial(ambos, "Ramón pidió un café. el salió. Todos callaron.", .8 - .25, ("el", "Él"))
        self.no_vale(ambos, "Ramón pidio un cafe. el salio. todos callaron.")
        self.assertEqual(nota(ambos, "Ramón pidio un cafe. el salio. todos callaron.")["aportes"], {"0": 0})
        # Los puntos también se evalúan: con las comas del texto no hay puntaje por las tildes.
        self.assertEqual(nota(ambos, "Ramón pidió un café, él salió, todos callaron.")["fraccion"], 0)

    def test_se_suma_al_descuento_general_por_una_tilde_que_no_se_evalua(self):
        parrafo = item("estructura", "Coloque los puntos y las mayúsculas.", "Llovió, después salimos.", ("Párrafo",),
                       ("Llovió. Después salimos.",))
        self.no_vale(parrafo, "Llovió. Despues salimos.", fraccion=.75, mal=())
        self.no_vale(parrafo, "Llovió. despues salimos.", fraccion=.5)
        opcional = item("estructura", "Coloque los puntos y las mayúsculas.", "Llovió, después salimos.", ("Párrafo",),
                        ("Llovió. Después salimos / Llovió; después salimos",))
        self.no_vale(opcional, "Llovió; despues salimos", fraccion=.75, mal=())
        self.no_vale(opcional, "Llovió. despues salimos", fraccion=.5)

    def test_solo_cuenta_la_mayuscula_que_pide_el_punto_nuevo(self):
        parrafo = item("estructura", "Coloque los puntos y las mayúsculas.", "Ana esperó aprox dos horas a beto, nadie vino.",
                       ("Párrafo",), ("Ana esperó aprox. dos horas a Beto. Nadie vino.",))
        self.vale(parrafo, "Ana esperó aprox. dos horas a Beto. Nadie vino.")
        self.vale(parrafo, "Ana esperó aprox. dos horas a beto. Nadie vino.")
        self.parcial(parrafo, "Ana esperó aprox. dos horas a Beto. nadie vino.", .75, ("nadie", "Nadie"))


if __name__ == "__main__":
    unittest.main()

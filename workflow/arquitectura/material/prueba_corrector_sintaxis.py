#!/usr/bin/env python3
"""Pruebas de la calificación de sintaxis por grupos de palabras."""

import time
import unittest

import ejercicios as e


def item_sintaxis(tema: str, enunciado: str, texto: str, clave: dict, tramos=None, otros_analisis=None) -> dict:
    crudo = {
        "formato": "sintaxis",
        "enunciado": enunciado,
        "texto": texto,
        "soluciones": [clave],
    }
    if tramos is not None:
        crudo["tramos"] = tramos
    if otros_analisis is not None:
        crudo["otros_analisis"] = otros_analisis
    preparado = e.preparar(crudo, tema)
    assert preparado is not None, f"preparar rechazó: {texto}"
    return preparado


class NotaPorGruposTest(unittest.TestCase):
    def setUp(self):
        # Oración inventada:
        # 0:La 1:niña 2:camina 3:frente 4:a 5:la 6:plaza 7:principal.
        self.enunciado_c = (
            "En la siguiente oración, analice la estructura del sujeto, y reconozca el núcleo, "
            "el objeto directo, el objeto indirecto y las circunstancias del predicado."
        )
        self.item = item_sintaxis(
            "circunstancial",
            self.enunciado_c,
            "La niña camina frente a la plaza principal.",
            {"limite": "2 S/P", "0": "MD", "1": "N", "2": "N", "5": "C"},
            tramos=[
                {"sigla": "MD", "inicio": 0, "fin": 0},
                {"sigla": "N", "inicio": 1, "fin": 1},
                {"sigla": "N", "inicio": 2, "fin": 2},
                {"sigla": "C", "inicio": 3, "fin": 7, "valen": [[3, 6]]},
            ],
        )

    def test_clave_como_grupos_da_uno_y_vacia_da_cero(self):
        clave_grupos = "0-0:MD;1-1:N;2-2:N;3-7:C"
        res = e.comparar(self.item, {"limite": "2 S/P", "grupos": clave_grupos})
        self.assertEqual(res["fraccion"], 1.0)
        self.assertEqual(res["mal"], [])
        self.assertEqual(res["faltas"], [])
        self.assertEqual(res["revisar"], [])
        self.assertEqual(res["clave"], {"limite": "2 S/P", "grupos": clave_grupos})
        self.assertEqual(res["grupos"], [
            {"inicio": 0, "fin": 0, "sigla": "MD", "puntos": 1.0},
            {"inicio": 1, "fin": 1, "sigla": "N", "puntos": 1.0},
            {"inicio": 2, "fin": 2, "sigla": "N", "puntos": 1.0},
            {"inicio": 3, "fin": 7, "sigla": "C", "puntos": 1.0},
        ])

        vacia = e.comparar(self.item, {"grupos": ""})
        self.assertEqual(vacia["fraccion"], 0.0)
        self.assertEqual(vacia["mal"], ["limite"])
        self.assertEqual(vacia["grupos"], [])
        self.assertEqual(vacia["clave"], {"limite": "2 S/P", "grupos": clave_grupos})

    def test_fila_1_corte_alternativo_en_valen_vale_uno(self):
        res = e.comparar(self.item, {"limite": "2 S/P", "grupos": "0-0:MD;1-1:N;2-2:N;3-6:C"})
        self.assertEqual(res["fraccion"], 1.0)
        self.assertEqual(res["mal"], [])
        self.assertEqual(res["grupos"][-1], {"inicio": 3, "fin": 6, "sigla": "C", "puntos": 1.0})

    def test_fila_2_funcion_correcta_mal_cortada_vale_medio_punto(self):
        # 3-4 («frente a») comparte palabras con 3-7:C, pero está mal cortado -> 0,5.
        res = e.comparar(self.item, {"limite": "2 S/P", "grupos": "0-0:MD;1-1:N;2-2:N;3-4:C"})
        self.assertAlmostEqual(res["fraccion"], 4.5 / 5)
        self.assertEqual(res["mal"], ["3-4"])
        self.assertEqual(res["grupos"][-1], {"inicio": 3, "fin": 4, "sigla": "C", "puntos": 0.5})

    def test_fila_3_palabras_correctas_con_otra_funcion_vale_cero_sin_descuento(self):
        # 3-7 son exactamente las palabras de C, marcadas como OD (función pedida): 0, sin -0,5.
        res = e.comparar(self.item, {"limite": "2 S/P", "grupos": "0-0:MD;1-1:N;2-2:N;3-7:OD"})
        self.assertAlmostEqual(res["fraccion"], 4.0 / 5)
        self.assertEqual(res["mal"], ["3-7"])
        self.assertEqual(res["grupos"][-1], {"inicio": 3, "fin": 7, "sigla": "OD", "puntos": 0.0})

    def test_fila_4_otro_trozo_de_la_misma_funcion_en_grupo_puntuado_no_descuenta(self):
        # Parte 3-7:C en dos trozos: 3-4:C puntúa 0,5 y 5-7:C queda en 0 sin restar.
        res = e.comparar(self.item, {"limite": "2 S/P", "grupos": "0-0:MD;1-1:N;2-2:N;3-4:C;5-7:C"})
        self.assertAlmostEqual(res["fraccion"], 4.5 / 5)
        self.assertEqual(res["mal"], ["3-4", "5-7"])
        self.assertEqual(res["grupos"][-2:], [
            {"inicio": 3, "fin": 4, "sigla": "C", "puntos": 0.5},
            {"inicio": 5, "fin": 7, "sigla": "C", "puntos": 0.0},
        ])

    def test_fila_5_grupo_de_mas_de_funcion_pedida_resta_con_tope_de_uno(self):
        # Consigna pide OD, OI y C; agrega 1, 2 y 3 grupos de más en palabras no cubiertas.
        oracion = item_sintaxis(
            "circunstancial",
            self.enunciado_c,
            "Ana duerme tranquila en su casa nueva hoy.",
            {"limite": "1 S/P", "0": "N", "1": "N"},
            tramos=[
                {"sigla": "N", "inicio": 0, "fin": 0},
                {"sigla": "N", "inicio": 1, "fin": 1},
            ],
        )
        # Clave tiene 3 puntos: limite + 2 N.
        uno = e.comparar(oracion, {"limite": "1 S/P", "grupos": "0-0:N;1-1:N;2-2:OD"})
        self.assertAlmostEqual(uno["fraccion"], 2.5 / 3)
        self.assertEqual(uno["mal"], ["2-2"])
        self.assertEqual(uno["grupos"][-1]["puntos"], -0.5)

        dos = e.comparar(oracion, {"limite": "1 S/P", "grupos": "0-0:N;1-1:N;2-2:OD;3-4:OI"})
        self.assertAlmostEqual(dos["fraccion"], 2.0 / 3)

        # Tres extras: tope de -1 por oración (sigue en 2.0 / 3, no baja a 1.5 / 3).
        tres = e.comparar(oracion, {"limite": "1 S/P", "grupos": "0-0:N;1-1:N;2-2:OD;3-4:OI;5-7:C"})
        self.assertAlmostEqual(tres["fraccion"], 2.0 / 3)
        self.assertEqual([g["puntos"] for g in tres["grupos"][2:]], [-0.5, -0.5, -0.5])

    def test_fila_6_grupo_de_mas_de_funcion_no_pedida_vale_cero(self):
        # La consigna no pide PS, PO ni MD en el predicado.
        oracion = item_sintaxis(
            "circunstancial",
            self.enunciado_c,
            "Ana duerme tranquila en su casa.",
            {"limite": "1 S/P", "0": "N", "1": "N"},
            tramos=[
                {"sigla": "N", "inicio": 0, "fin": 0},
                {"sigla": "N", "inicio": 1, "fin": 1},
            ],
        )
        res = e.comparar(oracion, {"limite": "1 S/P", "grupos": "0-0:N;1-1:N;2-2:PS;3-3:PO;4-4:MD"})
        self.assertEqual(res["fraccion"], 1.0)
        self.assertEqual(res["mal"], ["2-2", "3-3", "4-4"])
        self.assertEqual([g["puntos"] for g in res["grupos"][2:]], [0.0, 0.0, 0.0])
        self.assertEqual([g.get("noPedido") for g in res["grupos"]], [None, None, True, True, True])

    def test_solo_lo_que_la_consigna_no_pide_lleva_la_marca(self):
        # 3-7 es C en la clave. Ninguno de estos grupos suma, pero su motivo es otro.
        for grupos in ("3-7:OD", "3-7:PS",  # función equivocada en un grupo que sí se pedía
                       "3-4:C;5-7:C",  # el otro trozo de un grupo ya puntuado
                       "3-3:OD",  # pedida y de más: descuenta
                       "3-3:NS"):  # el núcleo del sujeto se pide, pero no está en el predicado
            res = e.comparar(self.item, {"limite": "2 S/P", "grupos": f"0-0:MD;1-1:N;2-2:N;{grupos}"})
            self.assertLessEqual(res["grupos"][-1]["puntos"], 0, grupos)
            self.assertFalse([g for g in res["grupos"] if "noPedido" in g], grupos)
        # El núcleo del predicado no se pide si la consigna solo pregunta por el sujeto.
        solo_sujeto = item_sintaxis(
            "sujeto", "Separe sujeto y predicado y marque el núcleo del sujeto.", "Los atletas entrenan temprano.",
            {"limite": "2 S/P", "1": "N"}, tramos=[{"sigla": "N", "inicio": 1, "fin": 1}])
        res = e.comparar(solo_sujeto, {"limite": "2 S/P", "grupos": "1-1:N;2-2:NP;3-3:NS"})
        self.assertEqual([g.get("noPedido") for g in res["grupos"]], [None, True, None])

    def test_funcion_general_mal_cortada_no_es_no_pedida(self):
        # 0:Mi 1:prima 2:la 3:doctora 4:canta. «MD» nombra en general a la aposición, pero no la abarca entera.
        item = item_sintaxis(
            "sujeto", "Marque los objetos directos.", "Mi prima, la doctora, canta.",
            {"limite": "4 S/P", "1": "N", "2": "MD (Ap.)"},
            tramos=[{"sigla": "N", "inicio": 1, "fin": 1}, {"sigla": "MD (Ap.)", "inicio": 2, "fin": 3}])
        res = e.comparar(item, {"limite": "4 S/P", "grupos": "1-1:N;3-3:MD;4-4:MD"})
        self.assertEqual([(g["puntos"], g.get("noPedido")) for g in res["grupos"]], [(1.0, None), (0.0, None), (0.0, True)])

    def test_con_el_sujeto_equivocado_lo_pedido_dentro_de_el_no_lleva_la_marca(self):
        enunciado = "Analice la estructura del sujeto."

        def item(texto, limites, *grupos):
            tramos = [{"sigla": sigla, "inicio": i, "fin": f} for i, f, sigla in grupos]
            return item_sintaxis("sujeto", enunciado, texto, {**limites, **{str(i): s for i, _, s in grupos}}, tramos)

        def marcas(item, limites, grupos):
            res = e.comparar(item, {**limites, "grupos": grupos})
            # La marca nunca cambia los puntos: lo que no está en la clave ni descuenta vale 0.
            self.assertTrue(all(g["puntos"] == 0 for g in res["grupos"]), grupos)
            return [g.get("noPedido", False) for g in res["grupos"]]

        # 0:Mi 1:hermana 2:riega 3:las 4:plantas 5:de 6:Rosa.
        normal = item("Mi hermana riega las plantas de Rosa.", {"limite": "2 S/P"}, (0, 0, "MD"), (1, 1, "N"))
        modificadores = "3-3:MD;4-4:N;5-6:MI"
        self.assertEqual(marcas(normal, {"limite": "3 P/S"}, modificadores), [False] * 3)
        self.assertEqual(marcas(normal, {"limite": "3 P/S"}, "3-4:MD (Ap.);5-6:MI (c.c.)"), [False] * 2)
        # Un OD no se pide en ningún lado; un grupo que toca el sujeto marcado sí podía pedirse.
        self.assertEqual(marcas(normal, {"limite": "4 P/S"}, "2-2:OD;3-4:MD"), [True, False])
        # Con el sujeto bien puesto, vacío, tácito o en una unimembre, eso queda en el predicado.
        for limite in ("2 S/P", "", "ST/P", "OU – P"):
            self.assertEqual(marcas(normal, {"limite": limite}, modificadores), [True] * 3, limite)
        # Un límite que no existe en la oración cuenta como no marcado.
        self.assertEqual(marcas(normal, {"limite": "3 P/S", "limite2": "x"}, modificadores), [False] * 3)
        self.assertEqual(marcas(normal, {"limite": "99 S/P"}, modificadores), [True] * 3)
        # Sujeto entre dos partes del predicado: solo 3-4 queda dentro del que marcó.
        self.assertEqual(marcas(normal, {"limite": "3 P/S", "limite2": "5 S/P"}, modificadores), [False, False, True])

        # La clave no tiene sujeto expreso: 0:Regamos/Había 1:las/unas 2:plantas.
        for texto, limite in (("Regamos las plantas.", "ST/P"), ("Había unas plantas.", "OU – P")):
            sin_sujeto = item(texto, {"limite": limite}, (0, 0, "N"))
            self.assertEqual(marcas(sin_sujeto, {"limite": "1 P/S"}, "1-1:MD;2-2:N"), [False] * 2, texto)
            self.assertEqual(marcas(sin_sujeto, {"limite": limite}, "1-1:MD;2-2:N"), [True] * 2, texto)

        # 0:Ayer 1:mi 2:prima 3:compró 4:la 5:torta. La clave tiene el sujeto entre dos partes del predicado.
        partido = item("Ayer mi prima compró la torta.", {"limite": "1 P/S", "limite2": "3 S/P"},
                       (1, 1, "MD"), (2, 2, "N"))
        self.assertEqual(marcas(partido, {"limite": "4 P/S"}, "4-4:MD;5-5:N"), [False] * 2)
        self.assertEqual(marcas(partido, {"limite": "1 P/S", "limite2": "3 S/P"}, "4-4:MD;5-5:N"), [True] * 2)

    def test_fila_7_limite2_sobrante_cuenta_como_un_grupo_de_mas(self):
        # limite2 cuando la clave no lo tiene resta 0,5 y comparte el tope de -1 por oración.
        solo_lim2 = e.comparar(self.item, {
            "limite": "2 S/P", "limite2": "4 S/P", "grupos": "0-0:MD;1-1:N;2-2:N;3-7:C",
        })
        self.assertAlmostEqual(solo_lim2["fraccion"], 4.5 / 5)
        self.assertEqual(solo_lim2["mal"], ["limite2"])

        # limite2 + dos extras de más -> tope -1 (no -1,5).
        oracion = item_sintaxis(
            "circunstancial",
            self.enunciado_c,
            "Ana duerme tranquila hoy.",
            {"limite": "1 S/P", "0": "N", "1": "N"},
            tramos=[{"sigla": "N", "inicio": 0, "fin": 0}, {"sigla": "N", "inicio": 1, "fin": 1}],
        )
        tope = e.comparar(oracion, {
            "limite": "1 S/P", "limite2": "3 S/P", "grupos": "0-0:N;1-1:N;2-2:OD;3-3:C",
        })
        self.assertAlmostEqual(tope["fraccion"], 2.0 / 3)
        self.assertEqual(tope["mal"], ["limite2", "2-2", "3-3"])

    def test_predicado_partido_con_limite2_en_clave(self):
        # 0:Ayer 1:los 2:chicos 3:jugaron 4:fútbol.
        item = item_sintaxis(
            "circunstancial",
            self.enunciado_c,
            "Ayer los chicos jugaron fútbol.",
            {"limite": "1 P/S", "limite2": "3 S/P", "0": "C", "1": "MD", "2": "N", "3": "N", "4": "OD"},
            tramos=[
                {"sigla": "C", "inicio": 0, "fin": 0},
                {"sigla": "MD", "inicio": 1, "fin": 1},
                {"sigla": "N", "inicio": 2, "fin": 2},
                {"sigla": "N", "inicio": 3, "fin": 3},
                {"sigla": "OD", "inicio": 4, "fin": 4},
            ],
        )
        ok = e.comparar(item, {
            "limite": "1 P/S", "limite2": "3 S/P", "grupos": "0-0:C;1-1:MD;2-2:N;3-3:N;4-4:OD",
        })
        self.assertEqual(ok["fraccion"], 1.0)
        self.assertEqual(ok["clave"], {
            "limite": "1 P/S", "limite2": "3 S/P", "grupos": "0-0:C;1-1:MD;2-2:N;3-3:N;4-4:OD",
        })
        sin_lim2 = e.comparar(item, {
            "limite": "1 P/S", "grupos": "0-0:C;1-1:MD;2-2:N;3-3:N;4-4:OD",
        })
        self.assertAlmostEqual(sin_lim2["fraccion"], 6.0 / 7)
        self.assertEqual(sin_lim2["mal"], ["limite2"])

    def test_emparejamiento_exactos_antes_que_mal_cortados(self):
        # Dos C contiguos: uno exacto y otro mal cortado; un grupo exacto nunca lo roba un mal cortado.
        item = item_sintaxis(
            "circunstancial",
            self.enunciado_c,
            "Pedro vino ayer por la tarde en tren.",
            {"limite": "1 S/P", "0": "N", "1": "N", "2": "C", "6": "C"},
            tramos=[
                {"sigla": "N", "inicio": 0, "fin": 0},
                {"sigla": "N", "inicio": 1, "fin": 1},
                {"sigla": "C", "inicio": 2, "fin": 5, "valen": [[2, 2]]},
                {"sigla": "C", "inicio": 6, "fin": 7},
            ],
        )
        # 2-2 es exacto por valen (1), 3-6 comparte palabras con 6-7 (0,5).
        res = e.comparar(item, {"limite": "1 S/P", "grupos": "0-0:N;1-1:N;2-2:C;3-6:C"})
        self.assertAlmostEqual(res["fraccion"], 4.5 / 5)
        self.assertEqual([g["puntos"] for g in res["grupos"]], [1.0, 1.0, 1.0, 0.5])

    def test_alerta_de_tsunami_con_po_en_intranquila_da_menos_que_la_clave(self):
        # 0:La 1:alerta 2:de 3:tsunami 4:inquieta 5:a 6:la 7:gente 8:intranquila 9:de 10:la 11:costa.
        item = item_sintaxis(
            "predicativos",
            "Analice sintácticamente la siguiente oración.",
            "La alerta de tsunami inquieta a la gente intranquila de la costa.",
            {"limite": "4 S/P", "0": "MD", "1": "N", "2": "MI", "4": "N", "7": "OD"},
            tramos=[
                {"sigla": "MD", "inicio": 0, "fin": 0},
                {"sigla": "N", "inicio": 1, "fin": 1},
                {"sigla": "MI", "inicio": 2, "fin": 3},
                {"sigla": "N", "inicio": 4, "fin": 4},
                {"sigla": "OD", "inicio": 5, "fin": 11},
            ],
        )
        clave = e.comparar(item, {"limite": "4 S/P", "grupos": "0-0:MD;1-1:N;2-3:MI;4-4:N;5-11:OD"})
        con_po = e.comparar(item, {"limite": "4 S/P", "grupos": "0-0:MD;1-1:N;2-3:MI;4-4:N;5-7:OD;8-8:PO;9-11:C"})
        solo_po = e.comparar(item, {"limite": "4 S/P", "grupos": "0-0:MD;1-1:N;2-3:MI;4-4:N;5-7:OD;8-8:PO"})
        self.assertEqual(clave["fraccion"], 1.0)
        self.assertLess(con_po["fraccion"], clave["fraccion"])
        self.assertLess(solo_po["fraccion"], clave["fraccion"])
        # «intranquila» como PO descuenta -0,5 además del corte errado del OD.
        self.assertAlmostEqual(solo_po["fraccion"], 5.0 / 6)

    def test_orden_de_grupos_no_cambia_la_nota_y_nada_baja_de_cero(self):
        orden_a = e.comparar(self.item, {"limite": "2 S/P", "grupos": "0-0:MD;1-1:N;2-2:N;3-4:C;5-7:C"})
        orden_b = e.comparar(self.item, {"limite": "2 S/P", "grupos": "5-7:C;2-2:N;3-4:C;1-1:N;0-0:MD"})
        self.assertEqual(orden_a["fraccion"], orden_b["fraccion"])
        self.assertEqual(orden_a["grupos"], orden_b["grupos"])
        self.assertEqual(orden_a["mal"], orden_b["mal"])

        # Todo errado más extras no baja de 0.
        cero = e.comparar(self.item, {
            "limite": "1 S/P", "limite2": "5 S/P", "grupos": "0-0:OD;1-1:OI;2-2:C;3-3:OD;4-4:OI",
        })
        self.assertEqual(cero["fraccion"], 0.0)

    def test_basura_en_grupos_no_rompe_y_solapados_se_ignoran(self):
        for basura in (None, 123, [], {}, "basura", ";;;", "0-99:C", "-1-2:C", "3-1:C", "0-0:ZZZ", "a-b:N", "0:N"):
            res = e.comparar(self.item, {"limite": "2 S/P", "grupos": basura})
            self.assertAlmostEqual(res["fraccion"], 1.0 / 5, msg=repr(basura))
            self.assertEqual(res["grupos"], [], msg=repr(basura))

        # Un trozo que pisa a otro ya leído se ignora; los válidos que rodean basura sí se leen.
        mixto = e.comparar(self.item, {
            "limite": "2 S/P",
            "grupos": "basura;0-0:MD;0-2:OD;1-1:N;99-100:C;2-2:N;3-7:C;5-6:OI;3-3:NOEXISTE",
        })
        self.assertEqual(mixto["fraccion"], 1.0)
        self.assertEqual(len(mixto["grupos"]), 4)

    def test_parsear_grupos_no_falla_ni_tarda_con_entradas_adversas(self):
        # Número de 4500 cifras (superaría el límite de int() de Python sin acotar dígitos ni largo).
        enorme = "9" * 4500 + "-0:N"
        self.assertEqual(e._parsear_grupos(enorme, 8), [])
        self.assertEqual(e._parsear_grupos("9" * 1000 + "-0:N", 8), [])
        self.assertEqual(e.comparar(self.item, {"limite": "2 S/P", "grupos": enorme})["grupos"], [])

        # Textos que disparaban retroceso cúbico en regex y textos de más de 2000 caracteres.
        for lento in (
            "0-0:" + " " * 2400 + "a" + " " * 2400 + "\nb",
            "0-0:" + " " * 900 + "a" + " " * 900 + "\nb",
        ):
            t0 = time.monotonic()
            self.assertEqual(e._parsear_grupos(lento, 8), [])
            self.assertLess(time.monotonic() - t0, 1.0)

        # Si supera 2000 caracteres se ignora entero, incluso con prefijo válido.
        self.assertEqual(e._parsear_grupos("0-0:MD;" + "x" * 2000, 8), [])

        # Valores que no son texto y espacios pegados a la sigla.
        for no_texto in (None, 42, [], {}, object()):
            self.assertEqual(e._parsear_grupos(no_texto, 8), [])
        self.assertEqual(e._parsear_grupos("0-0: MD;1-1:N ", 8), [(1, 1, "N")])

    def test_preguntas_sin_tramos_y_sin_funciones(self):
        # Sin funciones en la clave (sujeto tácito): solo cuentan los límites.
        sin_func = item_sintaxis(
            "sujeto",
            "Reconozca el sujeto de la siguiente oración, y señale su núcleo y sus respectivos modificadores. "
            "Indique cuando el sujeto sea tácito o la oración sea unimembre.",
            "Llegaron temprano ayer.",
            {"limite": "ST/P"},
        )
        self.assertEqual(e.comparar(sin_func, {"limite": "ST/P", "grupos": ""})["fraccion"], 1.0)
        self.assertEqual(e.comparar(sin_func, {"limite": "ST/P", "grupos": ""})["clave"],
                         {"limite": "ST/P", "grupos": ""})
        self.assertEqual(e.comparar(sin_func, {"limite": "1 S/P", "grupos": ""})["fraccion"], 0.0)
        # Marcar N en el predicado no descuenta porque esa consigna solo pide funciones del sujeto.
        con_n_pred = e.comparar(sin_func, {"limite": "ST/P", "grupos": "0-0:N"})
        self.assertEqual(con_n_pred["fraccion"], 1.0)
        self.assertEqual(con_n_pred["grupos"][0]["puntos"], 0.0)

        # Con siglas en palabras y sin tramos: vale 1 cualquier grupo con esa función que contenga la palabra
        # y no cruce un límite; si cruza un límite, vale 0,5.
        sin_tramos = item_sintaxis(
            "circunstancial",
            self.enunciado_c,
            "La niña camina frente a la plaza.",
            {"limite": "2 S/P", "0": "MD", "1": "N", "2": "N", "5": "C"},
        )
        clave_ok = e.comparar(sin_tramos, {"limite": "2 S/P", "grupos": "0-0:MD;1-1:N;2-2:N;5-5:C"})
        self.assertEqual(clave_ok["fraccion"], 1.0)
        self.assertEqual(clave_ok["clave"], {"limite": "2 S/P", "grupos": "0-0:MD;1-1:N;2-2:N;5-5:C"})

        ampliado = e.comparar(sin_tramos, {"limite": "2 S/P", "grupos": "0-0:MD;1-1:N;2-2:N;3-6:C"})
        self.assertEqual(ampliado["fraccion"], 1.0)

        cruza_limite = e.comparar(sin_tramos, {"limite": "2 S/P", "grupos": "0-0:MD;1-2:N;3-6:C"})
        # 1-2:N cruza el corte 2 -> 0,5 en uno de los dos N; el otro N falta -> (1 + 1 + 0,5 + 1) / 5.
        self.assertAlmostEqual(cruza_limite["fraccion"], 3.5 / 5)

        otra_funcion = e.comparar(sin_tramos, {"limite": "2 S/P", "grupos": "0-0:MD;1-1:N;2-2:N;3-6:OD"})
        self.assertAlmostEqual(otra_funcion["fraccion"], 4.0 / 5)
        self.assertEqual(otra_funcion["grupos"][-1]["puntos"], 0.0)

        # Partir un grupo en dos trozos pegados del mismo lado del límite y con la misma función no descuenta.
        partido_izq = e.comparar(sin_tramos, {"limite": "2 S/P", "grupos": "0-0:MD;1-1:N;2-2:N;3-4:C;5-6:C"})
        self.assertEqual(partido_izq["fraccion"], 1.0)
        self.assertEqual(partido_izq["grupos"][-2:], [
            {"inicio": 3, "fin": 4, "sigla": "C", "puntos": 0.0},
            {"inicio": 5, "fin": 6, "sigla": "C", "puntos": 1.0},
        ])
        partido_der = e.comparar(sin_tramos, {"limite": "2 S/P", "grupos": "0-0:MD;1-1:N;2-2:N;3-5:C;6-6:C"})
        self.assertEqual(partido_der["fraccion"], 1.0)
        self.assertEqual(partido_der["grupos"][-1]["puntos"], 0.0)

        # Si no está pegado, o si es de otra función, sí descuenta.
        separado = e.comparar(sin_tramos, {"limite": "2 S/P", "grupos": "0-0:MD;1-1:N;2-2:N;3-3:C;5-6:C"})
        self.assertAlmostEqual(separado["fraccion"], 4.5 / 5)
        self.assertEqual(separado["grupos"][3]["puntos"], -0.5)

        distinta_func = e.comparar(sin_tramos, {"limite": "2 S/P", "grupos": "0-0:MD;1-1:N;2-2:N;3-4:OD;5-6:C"})
        self.assertAlmostEqual(distinta_func["fraccion"], 4.5 / 5)
        self.assertEqual(distinta_func["grupos"][3]["puntos"], -0.5)

        # Pegado al grupo que puntuó pero al otro lado del límite sí descuenta.
        otro_lado = item_sintaxis(
            "circunstancial",
            self.enunciado_c,
            "La niña camina frente a la plaza.",
            {"limite": "2 S/P", "0": "MD", "2": "N"},
        )
        cruzado = e.comparar(otro_lado, {"limite": "2 S/P", "grupos": "0-0:MD;1-1:N;2-2:N"})
        self.assertAlmostEqual(cruzado["fraccion"], 2.5 / 3)
        self.assertEqual(cruzado["grupos"][1]["puntos"], -0.5)

    def test_consigna_no_entendida_no_descuenta_extras(self):
        item = item_sintaxis(
            "sujeto",
            "Resuelva la oración propuesta.",
            "Los atletas corren rápido.",
            {"limite": "2 S/P", "1": "N"},
            tramos=[{"sigla": "N", "inicio": 1, "fin": 1}],
        )
        res = e.comparar(item, {"limite": "2 S/P", "grupos": "1-1:N;2-2:OD;3-3:C"})
        self.assertEqual(res["fraccion"], 1.0)
        self.assertEqual([g["puntos"] for g in res["grupos"]], [1.0, 0.0, 0.0])
        # Si no se sabe qué pide, tampoco se dice que algo no se pedía.
        self.assertFalse([g for g in res["grupos"] if "noPedido" in g])

    def test_sujeto_solo_descuenta_modificadores_dentro_del_sujeto(self):
        item = item_sintaxis(
            "sujeto",
            "Reconozca el sujeto de la siguiente oración, y señale su núcleo y sus respectivos modificadores. "
            "Indique cuando el sujeto sea tácito o la oración sea unimembre.",
            "El viejo roble dio buena sombra.",
            {"limite": "3 S/P", "0": "MD", "2": "N"},
            tramos=[
                {"sigla": "MD", "inicio": 0, "fin": 0},
                {"sigla": "N", "inicio": 2, "fin": 2},
            ],
        )
        # N y MD en el predicado no descuentan; un MD de más dentro del sujeto (en palabra 1) sí descuenta -0,5.
        en_predicado = e.comparar(item, {"limite": "3 S/P", "grupos": "0-0:MD;2-2:N;3-3:N;4-4:MD"})
        self.assertEqual(en_predicado["fraccion"], 1.0)
        en_sujeto = e.comparar(item, {"limite": "3 S/P", "grupos": "0-0:MD;1-1:MI;2-2:N"})
        self.assertAlmostEqual(en_sujeto["fraccion"], 2.5 / 3)
        self.assertEqual(en_sujeto["grupos"][1]["puntos"], -0.5)

    def test_sujeto_con_predicado_primero_y_con_limite2(self):
        consigna = (
            "Reconozca el sujeto de la siguiente oración, y señale su núcleo y sus respectivos modificadores. "
            "Indique cuando el sujeto sea tácito o la oración sea unimembre."
        )
        # P/S sin limite2 · 0:Corrieron 1:muy 2:rápido 3:los 4:perros 5:y 6:gatos.
        ps = item_sintaxis(
            "sujeto",
            consigna,
            "Corrieron muy rápido los perros y gatos.",
            {"limite": "3 P/S", "3": "MD", "4": "N", "6": "N"},
            tramos=[
                {"sigla": "MD", "inicio": 3, "fin": 3},
                {"sigla": "N", "inicio": 4, "fin": 4},
                {"sigla": "N", "inicio": 6, "fin": 6},
            ],
        )
        # N y MD de más en el predicado (0..2) no descuentan; MD de más en el sujeto (5) sí descuenta.
        ps_pred = e.comparar(ps, {"limite": "3 P/S", "grupos": "0-0:N;1-1:MD;3-3:MD;4-4:N;6-6:N"})
        self.assertEqual(ps_pred["fraccion"], 1.0)
        self.assertEqual([g["puntos"] for g in ps_pred["grupos"][:2]], [0.0, 0.0])
        ps_suj = e.comparar(ps, {"limite": "3 P/S", "grupos": "3-3:MD;4-4:N;5-5:MD;6-6:N"})
        self.assertAlmostEqual(ps_suj["fraccion"], 3.5 / 4)
        self.assertEqual(ps_suj["grupos"][2]["puntos"], -0.5)

        # P/S con limite2 · 0:Ayer 1:corrieron 2:los 3:perros 4:y 5:gatos 6:por 7:el 8:parque.
        ps_lim2 = item_sintaxis(
            "sujeto",
            consigna,
            "Ayer corrieron los perros y gatos por el parque.",
            {"limite": "2 P/S", "limite2": "6 S/P", "2": "MD", "3": "N", "5": "N"},
            tramos=[
                {"sigla": "MD", "inicio": 2, "fin": 2},
                {"sigla": "N", "inicio": 3, "fin": 3},
                {"sigla": "N", "inicio": 5, "fin": 5},
            ],
        )
        cortes = {"limite": "2 P/S", "limite2": "6 S/P"}
        # N y MD de más en el primer tramo del predicado (0..1) y tras limite2 (6..8) no descuentan.
        antes = e.comparar(ps_lim2, {**cortes, "grupos": "0-0:MD;1-1:N;2-2:MD;3-3:N;5-5:N"})
        self.assertEqual(antes["fraccion"], 1.0)
        despues = e.comparar(ps_lim2, {**cortes, "grupos": "2-2:MD;3-3:N;5-5:N;6-6:N;7-7:MD"})
        self.assertEqual(despues["fraccion"], 1.0)
        self.assertEqual([g["puntos"] for g in despues["grupos"][-2:]], [0.0, 0.0])
        # MD de más dentro del sujeto (2..5) sí descuenta.
        en_suj = e.comparar(ps_lim2, {**cortes, "grupos": "2-2:MD;3-3:N;4-4:MD;5-5:N"})
        self.assertAlmostEqual(en_suj["fraccion"], 4.5 / 5)
        self.assertEqual(en_suj["grupos"][2]["puntos"], -0.5)

    def test_nucleo_del_sujeto_solo_descuenta_n_dentro_del_sujeto(self):
        consigna = "Separe sujeto y predicado y marque el núcleo del sujeto."
        self.assertEqual(e.funciones_pedidas(consigna), (frozenset({"N"}), frozenset()))
        item = item_sintaxis(
            "sujeto",
            consigna,
            "Los atletas entrenan temprano.",
            {"limite": "2 S/P", "1": "N"},
            tramos=[{"sigla": "N", "inicio": 1, "fin": 1}],
        )
        # MD de más en el sujeto y N de más en el predicado no descuentan.
        sin_descuento = e.comparar(item, {"limite": "2 S/P", "grupos": "0-0:MD;1-1:N;2-2:N"})
        self.assertEqual(sin_descuento["fraccion"], 1.0)
        self.assertEqual([g["puntos"] for g in sin_descuento["grupos"]], [0.0, 1.0, 0.0])
        # N de más dentro del sujeto sí descuenta -0,5.
        con_descuento = e.comparar(item, {"limite": "2 S/P", "grupos": "0-0:N;1-1:N"})
        self.assertAlmostEqual(con_descuento["fraccion"], 1.5 / 2)
        self.assertEqual(con_descuento["grupos"][0]["puntos"], -0.5)

    def test_valen_validacion_en_preparar_y_oculto_en_publico(self):
        base = {
            "formato": "sintaxis",
            "enunciado": self.enunciado_c,
            "texto": "La niña camina frente a la plaza.",
            "soluciones": [{"limite": "2 S/P", "0": "MD", "1": "N", "2": "N", "5": "C"}],
            "tramos": [
                {"sigla": "MD", "inicio": 0, "fin": 0},
                {"sigla": "N", "inicio": 1, "fin": 1},
                {"sigla": "N", "inicio": 2, "fin": 2},
                {"sigla": "C", "inicio": 3, "fin": 6, "valen": [[3, 5]]},
            ],
        }
        valido = e.preparar(base, "circunstancial")
        self.assertIsNotNone(valido)
        vista = e.publico(valido)
        self.assertNotIn("tramos", vista)
        self.assertNotIn("valen", vista)
        self.assertNotIn("sintaxis", e.FUERA_DEL_SIMULACRO)

        malos_valen = [
            None,
            [],
            "3-5",
            [[3]],
            [[3, 4, 5]],
            [[True, 5]],
            [[3.0, 5]],
            [["3", "5"]],
            [[-1, 3]],
            [[5, 3]],
            [[3, 7]],     # fuera de la oración (longitud 7 -> máx 6)
            [[1, 4]],     # cruza el límite 2
            [[2, 2]],     # no comparte ninguna palabra con [3, 6]
        ]
        for malo in malos_valen:
            crudo = {
                **base,
                "tramos": [*base["tramos"][:-1], {"sigla": "C", "inicio": 3, "fin": 6, "valen": malo}],
            }
            self.assertIsNone(e.preparar(crudo, "circunstancial"), msg=repr(malo))

    def test_respuesta_sin_grupos_conserva_resultado_campo_por_campo(self):
        item_tramos = item_sintaxis(
            "sujeto",
            "Analiza el sujeto.",
            "El grupo de la tarde volvió.",
            {"limite": "5 S/P", "0": "MD", "1": "N", "4": "MI"},
            tramos=[
                {"sigla": "MD", "inicio": 0, "fin": 0},
                {"sigla": "N", "inicio": 1, "fin": 1},
                {"sigla": "MI", "inicio": 2, "fin": 4},
            ],
        )
        res_ok = e.comparar(item_tramos, {"limite": "5 S/P", "0": "MD", "1": "N", "2": "MI"})
        self.assertEqual(res_ok, {
            "fraccion": 1.0,
            "mal": [],
            "faltas": [],
            "clave": {"limite": "5 S/P", "0": "MD", "1": "N", "2": "MI"},
            "explicacion": "",
            "revisar": [],
            "aportes": {"limite": 1.0, "0": 1.0, "1": 1.0, "2": 1.0},
            "extras": 0,
        })
        self.assertNotIn("grupos", res_ok)

        res_mal = e.comparar(item_tramos, {"limite": "5 S/P", "limite2": "2 S/P", "0": "MD", "1": "N"})
        self.assertEqual(res_mal, {
            "fraccion": 0.5,
            "mal": ["4", "limite2"],
            "faltas": [],
            "clave": {"limite": "5 S/P", "0": "MD", "1": "N", "4": "MI"},
            "explicacion": "",
            "revisar": [],
            "aportes": {"limite": 1.0, "0": 1.0, "1": 1.0, "4": 0.0},
            "extras": 1,
        })

        item_simple = item_sintaxis(
            "sujeto",
            "Separa sujeto y predicado y marca el núcleo del sujeto.",
            "Los atletas llegaron temprano.",
            {"limite": "2 S/P", "1": "N"},
        )
        res_simple = e.comparar(item_simple, {"limite": "2 P/S", "1": "N", "2": "N"})
        self.assertEqual(res_simple, {
            "fraccion": 0.5,
            "mal": ["limite"],
            "faltas": [],
            "clave": {"limite": "2 S/P", "1": "N"},
            "explicacion": "",
            "revisar": [],
            "aportes": {"limite": 0.0, "1": 1.0},
            "extras": 0,
        })

    def test_otros_analisis_califica_por_separado_sin_mezclar_y_desempata_con_principal(self):
        # Oración inventada:
        # 0:Se 1:escuchó 2:a 3:varios 4:músicos 5:cansados 6:y 7:distraídos.
        base_args = (
            "predicativos",
            "Analice sintácticamente la siguiente oración.",
            "Se escuchó a varios músicos cansados y distraídos.",
            {"limite": "OU – P", "0": "M.Imp.", "1": "N", "4": "OD"},
        )
        tramos_principal = [
            {"sigla": "M.Imp.", "inicio": 0, "fin": 0},
            {"sigla": "N", "inicio": 1, "fin": 1},
            {"sigla": "OD", "inicio": 2, "fin": 7},
        ]
        otro = {
            "limite": "OU – P",
            "tramos": [
                {"sigla": "M.Imp.", "inicio": 0, "fin": 0},
                {"sigla": "N", "inicio": 1, "fin": 1},
                {"sigla": "OD", "inicio": 2, "fin": 4},
                {"sigla": "PO", "inicio": 5, "fin": 7, "valen": [[5, 5]]},
            ],
        }
        sin_otros = item_sintaxis(*base_args, tramos=tramos_principal)
        con_otros = item_sintaxis(*base_args, tramos=tramos_principal, otros_analisis=[otro])

        # No sale en publico y no cambia el id.
        self.assertEqual(con_otros["id"], sin_otros["id"])
        self.assertNotIn("otros_analisis", e.publico(con_otros))

        # Cada análisis completo da 1, con su clave, mal y grupos.
        res_1 = e.comparar(con_otros, {"limite": "OU – P", "grupos": "0-0:M.Imp.;1-1:N;2-7:OD"})
        self.assertEqual(res_1["fraccion"], 1.0)
        self.assertEqual(res_1["mal"], [])
        self.assertEqual(res_1["clave"], {"limite": "OU – P", "grupos": "0-0:M.Imp.;1-1:N;2-7:OD"})
        self.assertEqual(len(res_1["grupos"]), 3)

        res_2 = e.comparar(con_otros, {"limite": "OU – P", "grupos": "0-0:M.Imp.;1-1:N;2-4:OD;5-7:PO"})
        self.assertEqual(res_2["fraccion"], 1.0)
        self.assertEqual(res_2["mal"], [])
        self.assertEqual(res_2["clave"], {"limite": "OU – P", "grupos": "0-0:M.Imp.;1-1:N;2-4:OD;5-7:PO"})
        self.assertEqual(len(res_2["grupos"]), 4)
        self.assertTrue(all(g["puntos"] == 1.0 for g in res_2["grupos"]))

        # También funciona valen dentro de otros_analisis.
        res_2_valen = e.comparar(con_otros, {"limite": "OU – P", "grupos": "0-0:M.Imp.;1-1:N;2-4:OD;5-5:PO"})
        self.assertEqual(res_2_valen["fraccion"], 1.0)
        self.assertEqual(res_2_valen["clave"], res_2["clave"])

        # Mezclar grupos de los dos análisis da menos de 1.
        mezcla = e.comparar(con_otros, {"limite": "OU – P", "grupos": "0-0:M.Imp.;1-1:N;2-4:OD"})
        self.assertLess(mezcla["fraccion"], 1.0)
        self.assertAlmostEqual(mezcla["fraccion"], 3.5 / 4)

        # Empate en 0 (respuesta vacía): manda la clave principal.
        vacia = e.comparar(con_otros, {"grupos": ""})
        self.assertEqual(vacia["fraccion"], 0.0)
        self.assertEqual(vacia["clave"], res_1["clave"])

        # Sin «grupos», otros_analisis no se usa: todo sigue como hoy.
        legacy = {"limite": "OU – P", "0": "M.Imp.", "1": "N", "4": "OD", "5": "PO"}
        self.assertEqual(e.comparar(con_otros, legacy), e.comparar(sin_otros, legacy))

    def test_otros_analisis_con_limite2_mezcla_y_empate_con_distinto_mal(self):
        # Oración inventada:
        # 0:Comieron 1:pizza 2:los 3:invitados 4:contentos.
        item = item_sintaxis(
            "predicativos",
            "Analice sintácticamente la siguiente oración.",
            "Comieron pizza los invitados contentos.",
            {"limite": "2 P/S", "0": "N", "1": "OD", "2": "MD", "3": "N", "4": "MD"},
            tramos=[
                {"sigla": "N", "inicio": 0, "fin": 0},
                {"sigla": "OD", "inicio": 1, "fin": 1},
                {"sigla": "MD", "inicio": 2, "fin": 2},
                {"sigla": "N", "inicio": 3, "fin": 3},
                {"sigla": "MD", "inicio": 4, "fin": 4},
            ],
            otros_analisis=[{
                "limite": "2 P/S",
                "limite2": "4 S/P",
                "tramos": [
                    {"sigla": "N", "inicio": 0, "fin": 0},
                    {"sigla": "OD", "inicio": 1, "fin": 1},
                    {"sigla": "MD", "inicio": 2, "fin": 2},
                    {"sigla": "N", "inicio": 3, "fin": 3},
                    {"sigla": "PS", "inicio": 4, "fin": 4},
                ],
            }],
        )
        ok_alt = e.comparar(item, {
            "limite": "2 P/S", "limite2": "4 S/P",
            "grupos": "0-0:N;1-1:OD;2-2:MD;3-3:N;4-4:PS",
        })
        self.assertEqual(ok_alt["fraccion"], 1.0)
        self.assertEqual(ok_alt["clave"], {
            "limite": "2 P/S", "limite2": "4 S/P",
            "grupos": "0-0:N;1-1:OD;2-2:MD;3-3:N;4-4:PS",
        })

        # Mezclar límite de la principal (sin limite2) con PS de la alternativa da menos de 1.
        mezcla_a = e.comparar(item, {"limite": "2 P/S", "grupos": "0-0:N;1-1:OD;2-2:MD;3-3:N;4-4:PS"})
        self.assertLess(mezcla_a["fraccion"], 1.0)
        self.assertEqual(mezcla_a["clave"]["limite2"], "4 S/P")
        self.assertEqual(mezcla_a["mal"], ["limite2"])

        # Mezclar limite2 de la alternativa con MD de la principal da menos de 1.
        mezcla_b = e.comparar(item, {
            "limite": "2 P/S", "limite2": "4 S/P",
            "grupos": "0-0:N;1-1:OD;2-2:MD;3-3:N;4-4:MD",
        })
        self.assertLess(mezcla_b["fraccion"], 1.0)
        self.assertNotIn("limite2", mezcla_b["clave"])

        # Empate de fracción donde la alternativa tiene menos entradas en mal: igual manda la clave principal.
        # Consigna solo pide C -> N de más no descuenta; principal 1/2 (2 mal), otro 2/4 (1 mal).
        empate = item_sintaxis(
            "circunstancial",
            "Reconozca las circunstancias de la oración.",
            "Ana canta rápido hoy.",
            {"limite": "2 S/P", "2": "C"},
            tramos=[{"sigla": "C", "inicio": 2, "fin": 3}],
            otros_analisis=[{
                "limite": "1 S/P",
                "tramos": [
                    {"sigla": "N", "inicio": 0, "fin": 0},
                    {"sigla": "N", "inicio": 1, "fin": 1},
                    {"sigla": "C", "inicio": 2, "fin": 3},
                ],
            }],
        )
        res_empate = e.comparar(empate, {"limite": "2 S/P", "grupos": "0-0:N;1-1:N"})
        self.assertEqual(res_empate["fraccion"], 0.5)
        self.assertEqual(res_empate["clave"], {"limite": "2 S/P", "grupos": "2-3:C"})

    def test_otros_analisis_validacion_en_preparar(self):
        # 0:Ayer 1:los 2:chicos 3:jugaron 4:fútbol.
        base = {
            "formato": "sintaxis",
            "enunciado": "Analice sintácticamente la siguiente oración.",
            "texto": "Ayer los chicos jugaron fútbol.",
            "soluciones": [{"limite": "1 P/S", "limite2": "3 S/P", "0": "C", "1": "MD", "2": "N", "3": "N", "4": "OD"}],
            "tramos": [
                {"sigla": "C", "inicio": 0, "fin": 0},
                {"sigla": "MD", "inicio": 1, "fin": 1},
                {"sigla": "N", "inicio": 2, "fin": 2},
                {"sigla": "N", "inicio": 3, "fin": 3},
                {"sigla": "OD", "inicio": 4, "fin": 4},
            ],
        }
        valido = {
            "limite": "3 S/P",
            "tramos": [
                {"sigla": "C", "inicio": 0, "fin": 0},
                {"sigla": "MD", "inicio": 1, "fin": 1},
                {"sigla": "N", "inicio": 2, "fin": 2},
                {"sigla": "N", "inicio": 3, "fin": 3},
                {"sigla": "OD", "inicio": 4, "fin": 4},
            ],
        }
        # Hasta 4 análisis válidos (incluido tramos vacío para OU – P) se aceptan.
        con_cuatro = e.preparar({**base, "otros_analisis": [valido, valido, valido, {"limite": "OU – P", "tramos": []}]}, "circunstancial")
        self.assertIsNotNone(con_cuatro)

        malos = [
            None,
            [],
            "mal",
            {},
            [valido] * 5,                                                      # más de 4 análisis
            ["no-es-dict"],
            [{"limite": "3 S/P"}],                                             # falta tramos
            [{"tramos": []}],                                                  # falta limite
            [{**valido, "extra": 1}],                                          # clave desconocida
            [{**valido, "limite": "0 S/P"}],                                   # límite fuera de rango
            [{**valido, "limite": "5 S/P"}],                                   # límite fuera de rango
            [{**valido, "limite": "2 X/Y"}],                                   # límite inválido
            [{**valido, "limite": "3 S/P", "limite2": "4 S/P"}],               # limite2 sin P/S
            [{**valido, "limite": "3 P/S", "limite2": "3 S/P"}],               # limite2 <= limite
            [{**valido, "limite": "3 P/S", "limite2": "2 S/P"}],               # limite2 < limite
            [{**valido, "limite": "1 P/S", "limite2": "3 P/S"}],               # limite2 no es S/P
            [{**valido, "limite": "1 P/S", "limite2": None}],                  # limite2 no es str
            [{"limite": "3 S/P", "tramos": "0-0:C"}],                          # tramos no es lista
            [{"limite": "3 S/P", "tramos": [{"sigla": "ZZZ", "inicio": 0, "fin": 0}]}],       # sigla fuera de SIGLAS
            [{"limite": "3 S/P", "tramos": [{"sigla": "C", "inicio": 0, "fin": 0, "x": 1}]}], # clave extra en tramo
            [{"limite": "3 S/P", "tramos": [{"sigla": "C", "inicio": True, "fin": 1}]}],      # bool no es int
            [{"limite": "3 S/P", "tramos": [{"sigla": "C", "inicio": 2, "fin": 1}]}],         # inicio > fin
            [{"limite": "3 S/P", "tramos": [{"sigla": "C", "inicio": 0, "fin": 5}]}],         # fin fuera de rango
            [{"limite": "3 S/P", "tramos": [                                                  # fuera de orden
                {"sigla": "N", "inicio": 2, "fin": 2},
                {"sigla": "C", "inicio": 0, "fin": 0},
            ]}],
            [{"limite": "3 S/P", "tramos": [                                                  # grupos que se pisan
                {"sigla": "C", "inicio": 0, "fin": 1},
                {"sigla": "N", "inicio": 1, "fin": 2},
            ]}],
            [{"limite": "3 S/P", "tramos": [{"sigla": "C", "inicio": 2, "fin": 3}]}],         # cruza el límite 3
            [{"limite": "3 S/P", "tramos": [{"sigla": "C", "inicio": 0, "fin": 1, "valen": []}]}],
            [{"limite": "3 S/P", "tramos": [{"sigla": "C", "inicio": 0, "fin": 2, "valen": [[2, 3]]}]}],  # valen cruza límite
            [{"limite": "3 S/P", "tramos": [{"sigla": "C", "inicio": 0, "fin": 1, "valen": [[2, 2]]}]}],  # valen sin solapar
        ]
        for malo in malos:
            self.assertIsNone(e.preparar({**base, "otros_analisis": malo}, "circunstancial"), msg=repr(malo))


class SiglasEquivalentesTest(unittest.TestCase):
    ANALICE = "Analice sintácticamente la siguiente oración."

    def pregunta(self, enunciado=ANALICE):
        # Oración inventada: 0:Mi 1:primo 2:Hugo 3:pinta 4:cuadros 5:como 6:un 7:maestro.
        return item_sintaxis(
            "circunstancial", enunciado, "Mi primo Hugo pinta cuadros como un maestro.",
            {"limite": "3 S/P", "0": "MD", "1": "N", "2": "MD (Ap.)", "3": "N", "4": "OD", "7": "C"},
            tramos=[
                {"sigla": "MD", "inicio": 0, "fin": 0},
                {"sigla": "N", "inicio": 1, "fin": 1},
                {"sigla": "MD (Ap.)", "inicio": 2, "fin": 2},
                {"sigla": "N", "inicio": 3, "fin": 3},
                {"sigla": "OD", "inicio": 4, "fin": 4},
                {"sigla": "C", "inicio": 5, "fin": 7},
            ],
        )

    def por_grupos(self, item, n_suj, ap, n_pred, md="MD"):
        return e.comparar(item, {"limite": "3 S/P", "grupos":
                                 f"0-0:{md};1-1:{n_suj};2-2:{ap};3-3:{n_pred};4-4:OD;5-7:C"})

    def por_palabra(self, item, n_suj, ap, n_pred, md="MD"):
        return e.comparar(item, {"limite": "3 S/P", "0": md, "1": n_suj, "2": ap, "3": n_pred, "4": "OD", "7": "C"})

    def test_siglas_del_menu_valen_en_las_dos_notas(self):
        item = self.pregunta()
        for siglas in (("N", "MD (Ap.)", "N"), ("NS", "Ap.", "NP"), ("N", "MD", "NP")):
            grupos, palabra = self.por_grupos(item, *siglas), self.por_palabra(item, *siglas)
            self.assertEqual((grupos["fraccion"], grupos["mal"]), (1.0, []), siglas)
            self.assertEqual((palabra["fraccion"], palabra["mal"]), (1.0, []), siglas)
            # Al alumno se le devuelve la sigla que marcó.
            self.assertEqual(tuple(grupos["grupos"][i]["sigla"] for i in (1, 2, 3)), siglas)
            self.assertEqual(tuple(palabra["clave"][i] for i in "123"), siglas)

    def test_nucleo_del_otro_lado_y_precision_falsa_estan_mal(self):
        item = self.pregunta()
        for siglas, malas in ((("NP", "Ap.", "NS"), ["1", "3"]), (("OD", "MI", "N"), ["1", "2"])):
            grupos, palabra = self.por_grupos(item, *siglas), self.por_palabra(item, *siglas)
            self.assertAlmostEqual(grupos["fraccion"], 5 / 7)
            self.assertEqual(grupos["mal"], [f"{i}-{i}" for i in malas])
            self.assertAlmostEqual(palabra["fraccion"], 5 / 7)
            self.assertEqual(palabra["mal"], malas)
        # «Mi» es modificador directo, pero no aposición.
        self.assertEqual(self.por_grupos(item, "N", "Ap.", "N", md="Ap.")["mal"], ["0-0"])
        self.assertEqual(self.por_palabra(item, "N", "Ap.", "N", md="MD (Ap.)")["mal"], ["0"])

    def test_si_la_consigna_pide_la_aposicion_el_md_no_basta(self):
        item = self.pregunta("Analice sintácticamente la siguiente oración y señale la aposición.")
        self.assertEqual(self.por_grupos(item, "N", "MD", "N")["mal"], ["2-2"])
        self.assertEqual(self.por_palabra(item, "N", "MD", "N")["mal"], ["2"])
        self.assertEqual(self.por_grupos(item, "N", "Ap.", "N")["fraccion"], 1.0)
        self.assertEqual(self.por_palabra(item, "N", "Ap.", "N")["fraccion"], 1.0)

    def test_equivalencias_en_los_dos_sentidos(self):
        casos = [
            # marcada, esperada, en el sujeto, vale
            ("NS", "N", True, True), ("N", "NS", True, True), ("NS", "N", False, False), ("NP", "N", True, False),
            ("NP", "N", False, True), ("N", "NP", False, True), ("NS", "NP", True, False),
            ("Ap.", "MD (Ap.)", True, True), ("MD (Ap.)", "Ap.", True, True), ("MD", "Ap.", True, True),
            ("MD (Ap.)", "MD", True, False), ("Ap.", "MD", True, False),
            ("MI", "MI (c.c.)", True, True), ("MI (c.c.)", "MI", True, False), ("MD", "MI (c.c.)", True, False),
            ("", "N", True, False),
        ]
        for marcada, esperada, en_sujeto, vale in casos:
            self.assertEqual(e.misma_funcion(marcada, esperada, en_sujeto), vale, (marcada, esperada, en_sujeto))
        self.assertFalse(e.misma_funcion("MI", "MI (c.c.)", True, "Señale la construcción comparativa."))
        self.assertTrue(e.misma_funcion("MI", "MI (c.c.)", True, "Señale la aposición."))

    def test_clave_escrita_con_las_siglas_del_menu(self):
        clave = {"limite": "2 S/P", "0": "NS", "1": "Ap.", "2": "NP"}
        for tramos in (None, [{"sigla": clave[str(i)], "inicio": i, "fin": i} for i in range(3)]):
            item = item_sintaxis("sujeto", self.ANALICE, "Lima, capital, crece.", clave, tramos=tramos)
            for n_suj, ap, n_pred in (("N", "MD (Ap.)", "N"), ("NS", "Ap.", "NP")):
                self.assertEqual(e.comparar(item, {
                    "limite": "2 S/P", "grupos": f"0-0:{n_suj};1-1:{ap};2-2:{n_pred}"})["fraccion"], 1.0)
                self.assertEqual(e.comparar(item, {"limite": "2 S/P", "0": n_suj, "1": ap, "2": n_pred})["fraccion"], 1.0)

    def test_unimembre_tacito_y_sujeto_al_medio(self):
        for limite in ("OU – P", "ST/P"):
            item = item_sintaxis("sujeto", self.ANALICE, "Llovió ayer.", {"limite": limite, "0": "N"},
                                 tramos=[{"sigla": "N", "inicio": 0, "fin": 0}])
            for sigla, nota in (("NP", 1.0), ("NS", 0.5)):
                self.assertEqual(e.comparar(item, {"limite": limite, "grupos": f"0-0:{sigla}"})["fraccion"], nota)
                self.assertEqual(e.comparar(item, {"limite": limite, "0": sigla})["fraccion"], nota)
        # 0:Ayer 1:Eva 2:cantó.
        cortes = {"limite": "1 P/S", "limite2": "2 S/P"}
        item = item_sintaxis("sujeto", self.ANALICE, "Ayer Eva cantó.", {**cortes, "0": "C", "1": "N", "2": "N"})
        self.assertEqual(e.comparar(item, {**cortes, "grupos": "0-0:C;1-1:NS;2-2:NP"})["fraccion"], 1.0)
        self.assertEqual(e.comparar(item, {**cortes, "0": "C", "1": "NS", "2": "NP"})["fraccion"], 1.0)

    def test_grupo_de_mas_descuenta_igual_con_la_sigla_equivalente(self):
        item = item_sintaxis(
            "sujeto", "Reconozca el sujeto, y señale su núcleo y sus respectivos modificadores.",
            "El viejo roble cayó.", {"limite": "3 S/P", "0": "MD", "2": "N"},
            tramos=[{"sigla": "MD", "inicio": 0, "fin": 0}, {"sigla": "N", "inicio": 2, "fin": 2}],
        )
        for larga, corta in (("N", "NS"), ("MD (Ap.)", "Ap.")):
            notas = [e.comparar(item, {"limite": "3 S/P", "grupos": f"0-0:MD;1-1:{s};2-2:N"})["grupos"][1]["puntos"]
                     for s in (larga, corta)]
            self.assertEqual(notas, [-0.5, -0.5])

    def test_palabra_prefiere_la_sigla_identica(self):
        # Sin `tramos`: el MD suelto no le quita su lugar a la aposición marcada después.
        item = item_sintaxis("sujeto", self.ANALICE, "Ana, mi buena amiga limeña, baila.",
                             {"limite": "5 S/P", "0": "N", "2": "MD (Ap.)", "4": "MD"})
        res = e.comparar(item, {"limite": "5 S/P", "0": "N", "1": "MD", "3": "Ap."})
        self.assertAlmostEqual(res["fraccion"], 3 / 4)
        res = e.comparar(item, {"limite": "5 S/P", "0": "N", "1": "MD", "3": "MD (Ap.)", "4": "MD"})
        self.assertEqual(res["fraccion"], 1.0)
        self.assertEqual(res["clave"]["3"], "MD (Ap.)")

    def aposicion(self, tramos=True, valen=None, enunciado=ANALICE):
        # Oración inventada: 0:Nora, 1:la 2:jefa 3:de 4:la 5:imprenta, 6:cantaba 7:bien.
        t = [{"sigla": "N", "inicio": 0, "fin": 0}, {"sigla": "MD (Ap.)", "inicio": 1, "fin": 5},
             {"sigla": "N", "inicio": 6, "fin": 6}, {"sigla": "C", "inicio": 7, "fin": 7}]
        if valen:
            t[1]["valen"] = valen
        return item_sintaxis("sujeto", enunciado, "Nora, la jefa de la imprenta, cantaba bien.",
                             {"limite": "6 S/P", "0": "N", "2": "MD (Ap.)", "6": "N", "7": "C"},
                             tramos=t if tramos else None)

    def test_md_por_palabra_no_vale_si_el_tramo_se_analizo_por_dentro(self):
        fijas = {"limite": "6 S/P", "0": "N", "6": "N", "7": "C"}
        for tramos in (True, False):
            item = self.aposicion(tramos)
            for marcas in ({"1": "MD", "2": "N", "3": "MI"}, {"1": "MD", "2": "NS"}, {"2": "MD", "3": "MI"},
                           {"1": "MD", "2": "MD"}, {"1": "MD"}, {"4": "MD"}, {"2": "MI"}, {"2": "N"}):
                res = e.comparar(item, {**fijas, **marcas})
                self.assertEqual((res["fraccion"], res["mal"]), (4 / 5, ["2"]), (tramos, marcas))
            self.assertEqual(e.comparar(item, {**fijas, "2": "MD"})["fraccion"], 1.0)
            # La sigla exacta vale aunque además analice por dentro.
            for ap in ("Ap.", "MD (Ap.)"):
                res = e.comparar(item, {**fijas, "1": "MD", "3": ap, "5": "N"})
                self.assertEqual(res["fraccion"], 1.0)
                self.assertEqual(res["clave"]["3"], ap)
        # Con `tramos` se sabe que «imprenta» es del grupo; sin ellos, solo se conoce la palabra clave.
        self.assertEqual(e.comparar(self.aposicion(), {**fijas, "5": "MD"})["fraccion"], 1.0)
        self.assertEqual(e.comparar(self.aposicion(False), {**fijas, "5": "MD"})["fraccion"], 4 / 5)

    def test_md_por_grupos_solo_vale_con_el_grupo_entero(self):
        def puntos(item, grupos):
            res = e.comparar(item, {"limite": "6 S/P", "grupos": f"0-0:N;{grupos};6-6:N;7-7:C"})
            return res["fraccion"], [g["puntos"] for g in res["grupos"][1:-2]]

        con, sin = self.aposicion(), self.aposicion(False)
        for item in (con, sin):
            self.assertEqual(puntos(item, "1-5:MD"), (1.0, [1.0]))
            self.assertEqual(puntos(item, "1-1:MD;2-2:N;3-5:MI"),
                             (0.6 if item is con else 0.7, [0.0, -0.5 if item is con else 0.0, -0.5]))
            # Casi acierta: no gana, pero tampoco queda por debajo de quien no marcó el grupo (0,8).
            for casi in ("1-1:MD", "3-5:MD", "1-1:MD;3-5:MD"):
                self.assertEqual(puntos(item, casi), (0.8, [0.0] * len(casi.split(";"))), casi)
            self.assertEqual(puntos(item, "1-1:MD;2-5:Ap.")[1], [0.0, 0.5 if item is con else 1.0])
            # Otra función sobre las mismas palabras sigue siendo un grupo de más.
            self.assertEqual(puntos(item, "3-5:MI"), (0.7, [-0.5]))
        self.assertEqual(puntos(con, "2-5:MD"), (0.8, [0.0]))
        self.assertEqual(puntos(self.aposicion(valen=[[2, 5]]), "2-5:MD"), (1.0, [1.0]))
        self.assertEqual(puntos(sin, "1-1:MD;2-5:MD")[1], [0.0, 0.0])
        # La sigla exacta conserva el medio punto y sus trozos.
        self.assertEqual(puntos(con, "1-2:Ap.;3-5:MD (Ap.)")[1], [0.5, 0.0])
        pide = self.aposicion(enunciado="Analice sintácticamente la oración y señale la aposición.")
        for grupo in ("1-5:MD", "2-5:MD"):
            self.assertEqual(puntos(pide, grupo), (0.8, [0.0]), grupo)

    def test_md_fuera_de_la_aposicion_descuenta(self):
        # Oración inventada: 0:Nora 1:Paz, 2:jefa 3:limeña, 4:cantaba.
        clave = {"limite": "4 S/P", "0": "N", "2": "MD (Ap.)", "4": "N"}
        tramos = [{"sigla": s, "inicio": a, "fin": b} for s, a, b in (("N", 0, 1), ("MD (Ap.)", 2, 3), ("N", 4, 4))]
        item = item_sintaxis("sujeto", self.ANALICE, "Nora Paz, jefa limeña, cantaba.", clave, tramos=tramos)
        for grupo, pts in (("1-1:MD", -0.5), ("3-3:MD", 0.0)):
            res = e.comparar(item, {"limite": "4 S/P", "grupos": f"{grupo};4-4:N"})
            self.assertEqual(res["grupos"][0]["puntos"], pts, grupo)

    def test_comparativa_con_mi_mal_cortado_no_descuenta(self):
        # Oración inventada: 0:Un 1:barco 2:como 3:una 4:montaña 5:zarpó.
        clave = {"limite": "5 S/P", "0": "MD", "1": "N", "4": "MI (c.c.)", "5": "N"}
        tramos = [{"sigla": s, "inicio": a, "fin": b}
                  for s, a, b in (("MD", 0, 0), ("N", 1, 1), ("MI (c.c.)", 2, 4), ("N", 5, 5))]
        for t in (tramos, None):
            item = item_sintaxis("sujeto", self.ANALICE, "Un barco como una montaña zarpó.", clave, tramos=t)
            nota = lambda g: e.comparar(item, {"limite": "5 S/P", "grupos": f"0-0:MD;1-1:N;5-5:N{g}"})["fraccion"]  # noqa: E731
            self.assertEqual([nota(g) for g in ("", ";2-3:MI", ";2-3:MD", ";2-4:MI")], [0.8, 0.8, 0.7, 1.0])

    def test_un_determinante_solo_no_nombra_la_aposicion(self):
        fijas = {"limite": "4 S/P", "0": "N", "4": "N"}
        for palabra, nota in (("mi", 3 / 4), ("esa", 3 / 4), ("cada", 3 / 4), ("algún", 3 / 4), ("ninguna", 3 / 4),
                              ("otros", 3 / 4), ("cuyas", 3 / 4), ("gran", 1.0)):
            item = item_sintaxis("sujeto", self.ANALICE, f"Nora, {palabra} jefa limeña, cantaba.",
                                 {**fijas, "2": "MD (Ap.)"},
                                 tramos=[{"sigla": "N", "inicio": 0, "fin": 0}, {"sigla": "MD (Ap.)", "inicio": 1, "fin": 3},
                                         {"sigla": "N", "inicio": 4, "fin": 4}])
            self.assertEqual(e.comparar(item, {**fijas, "1": "MD"})["fraccion"], nota, palabra)

    def test_pregunta_sin_tocar_da_el_resultado_por_grupos(self):
        for item in (self.aposicion(), self.aposicion(False)):
            vacia = e.comparar(item, {"limite": "", "grupos": ""})
            self.assertEqual((vacia["fraccion"], vacia["grupos"]), (0.0, []))
            for sin_tocar in ({}, {"limite": "", "limite2": "", "0": "", "1": " "}):
                self.assertEqual(e.comparar(item, sin_tocar), vacia)
            # Quien empezó en la pantalla por palabra conserva su resultado.
            self.assertNotIn("grupos", e.comparar(item, {"0": "N"}))

    def test_sin_tramos_la_general_no_choca_con_las_funciones_vecinas(self):
        # Oración inventada: 0:Nora, 1:jefa 2:nuestra, 3:como 4:pocas, 5:cantaba.
        clave = {"limite": "5 S/P", "0": "N", "1": "MD (Ap.)", "4": "MI (c.c.)", "5": "N"}
        item = item_sintaxis("sujeto", self.ANALICE, "Nora, jefa nuestra, como pocas, cantaba.", clave)
        self.assertEqual(e.comparar(item, {**clave, "1": "MD", "4": "MI"})["fraccion"], 1.0)
        nota = lambda g: e.comparar(item, {"limite": "5 S/P", "grupos": g})["fraccion"]  # noqa: E731
        self.assertEqual(nota("0-0:N;1-2:MD;3-4:MI;5-5:N"), 1.0)
        # Un MD que se traga la función vecina no nombra a la aposición.
        self.assertEqual(nota("0-0:N;1-4:MD;5-5:N"), 3 / 5)


class ValenAmbiguoYSinTramosTest(unittest.TestCase):
    def test_preparar_rechaza_valen_que_choca_con_otro_tramo_de_la_misma_funcion(self):
        # Oración inventada: 0:Eva 1:corre 2:temprano 3:por 4:el 5:parque.
        def preparar(primero, segundo, sigla="C"):
            tramos = [{"sigla": "N", "inicio": 0, "fin": 0}, {"sigla": "N", "inicio": 1, "fin": 1}]
            for s, (inicio, fin, valen) in (("C", primero), (sigla, segundo)):
                tramos.append({"sigla": s, "inicio": inicio, "fin": fin, **({"valen": valen} if valen else {})})
            clave = {"limite": "1 S/P", **{str(t["inicio"]): t["sigla"] for t in tramos}}
            base = {"formato": "sintaxis", "enunciado": "Analice sintácticamente la oración.",
                    "texto": "Eva corre temprano por el parque."}
            otro = {"limite": "1 S/P", "tramos": tramos}
            simple = {**base, "soluciones": [{"limite": "1 S/P", "0": "N"}]}
            directa = e.preparar({**base, "soluciones": [clave], "tramos": tramos}, "circunstancial")
            alterna = e.preparar({**simple, "otros_analisis": [otro]}, "circunstancial")
            self.assertEqual(directa is None, alterna is None)
            return directa

        self.assertIsNone(preparar((2, 4, [[4, 5]]), (5, 5, [[4, 5]])))
        self.assertIsNone(preparar((2, 4, [[2, 5]]), (5, 5, None)))
        self.assertIsNone(preparar((2, 3, [[2, 5]]), (4, 5, None)))
        self.assertIsNone(preparar((2, 3, None), (4, 5, [[2, 5]])))
        self.assertIsNone(preparar((2, 3, [[3, 4]]), (4, 5, [[3, 4]])))
        # La frontera movible sigue valiendo, y otra función no choca.
        self.assertIsNotNone(preparar((2, 4, [[2, 3]]), (5, 5, [[4, 5]])))
        self.assertIsNotNone(preparar((2, 4, [[2, 5]]), (5, 5, None), sigla="OD"))

    def test_sin_tramos_los_trozos_en_cadena_no_descuentan(self):
        # 0:Eva 1:corre 2:temprano 3:por 4:el 5:parque 6:grande.
        item = item_sintaxis("circunstancial", "Analice sintácticamente la oración.",
                             "Eva corre temprano por el parque grande.", {"limite": "1 S/P", "0": "N", "1": "N", "6": "C"})
        nota = lambda c: e.comparar(item, {"limite": "1 S/P", "grupos": f"0-0:NS;1-1:NP;{c}"})  # noqa: E731
        for cadena in ("3-6:C", "3-4:C;5-5:C;6-6:C", "2-2:C;3-3:C;4-4:C;5-5:C;6-6:C"):
            self.assertEqual(nota(cadena)["fraccion"], 1.0, cadena)
        # Un hueco u otra función cortan la cadena.
        self.assertAlmostEqual(nota("2-2:C;4-5:C;6-6:C")["fraccion"], 3.5 / 4)
        self.assertAlmostEqual(nota("2-3:C;4-5:OD;6-6:C")["fraccion"], 3 / 4)

    def test_sin_tramos_el_nucleo_es_una_palabra(self):
        item = item_sintaxis("sujeto", "Analice sintácticamente la oración.", "El viejo roble cayó ayer.",
                             {"limite": "3 S/P", "2": "N", "3": "N"})
        for sigla in ("N", "NS"):
            res = e.comparar(item, {"limite": "3 S/P", "grupos": f"0-2:{sigla};3-3:N"})
            self.assertAlmostEqual(res["fraccion"], 2.5 / 3)
            self.assertEqual(res["mal"], ["0-2"])
            # Partir el núcleo no rinde más que marcarlo entero.
            partido = e.comparar(item, {"limite": "3 S/P", "grupos": f"0-0:{sigla};1-1:{sigla};2-2:{sigla};3-3:N"})
            self.assertEqual([g["puntos"] for g in partido["grupos"]], [-0.5, -0.5, 1.0, 1.0])
            self.assertLess(partido["fraccion"], res["fraccion"])
        # Con `tramos`, un núcleo de varias palabras vale entero.
        largo = item_sintaxis("sujeto", "Analice sintácticamente la oración.", "Ana Paz llegó.",
                              {"limite": "2 S/P", "0": "N", "2": "N"},
                              tramos=[{"sigla": "N", "inicio": 0, "fin": 1}, {"sigla": "N", "inicio": 2, "fin": 2}])
        self.assertEqual(e.comparar(largo, {"limite": "2 S/P", "grupos": "0-1:NS;2-2:NP"})["fraccion"], 1.0)


class ConsignasBancoTest(unittest.TestCase):
    def test_veinte_consignas_del_banco(self):
        todas = frozenset(e.SIGLAS)
        suj = frozenset({"MD", "MD (Ap.)", "MI", "MI (c.c.)", "N"})
        casos = [
            ("Analice sintácticamente la siguiente oración activa.", todas, todas),
            ("Analice sintácticamente la siguiente oración.", todas, todas),
            (
                "Analice sintácticamente la siguiente oración. Distinga si está en la segunda forma "
                "de la voz pasiva (MP) o si es unimembre (M.Imp.).",
                todas, todas,
            ),
            (
                "Analice sintácticamente la siguiente oración. Preste particular atención a la función "
                "sintáctica de se (voz pasiva, impersonal, objeto directo, objeto indirecto, parte del verbo).",
                todas, todas,
            ),
            (
                "Analice sintácticamente la siguiente oración: separe el sujeto del predicado y señale "
                "las funciones del primer nivel, incluidos el agente y el valor de «se».",
                todas, todas,
            ),
            (
                "Analice sintácticamente la siguiente oración: separe el sujeto del predicado y señale "
                "las funciones del primer nivel.",
                todas, todas,
            ),
            (
                "Analice sintácticamente la siguiente oración: separe el sujeto del predicado y señale "
                "las funciones del primer nivel. Si hay agente o «se», indique su función.",
                todas, todas,
            ),
            ("Ejercicio de repaso de sintaxis. Analice sintácticamente la siguiente oración.", todas, todas),
            (
                "Reconozca el sujeto y el predicado en la siguiente oración, y analice su estructura "
                "(solo en el primer nivel).",
                todas, todas,
            ),
            (
                "Reconozca el sujeto de la siguiente oración, y señale su núcleo y sus respectivos "
                "modificadores. Indique cuando el sujeto sea tácito o la oración sea unimembre.",
                suj, frozenset(),
            ),
            (
                "Separe el sujeto del predicado, analice la estructura del sujeto y señale el núcleo "
                "del predicado. Indique si el sujeto es tácito o si la oración es unimembre.",
                suj, frozenset({"N"}),
            ),
            (
                "En la siguiente oración, analice la estructura del sujeto, y reconozca el núcleo y el "
                "objeto directo del predicado.",
                suj | {"OD"}, frozenset({"N", "OD"}),
            ),
            (
                "En la siguiente oración, analice la estructura del sujeto, y reconozca el núcleo, el "
                "objeto directo y el objeto indirecto del predicado.",
                suj | {"OD", "OI"}, frozenset({"N", "OD", "OI"}),
            ),
            (
                "En la siguiente oración, analice la estructura del sujeto, y reconozca el núcleo, el "
                "objeto directo y el objeto indirecto del predicado. Preste especial atención a los "
                "pronombres personales objetivos (me, nos, te, se, os).",
                suj | {"OD", "OI"}, frozenset({"N", "OD", "OI"}),
            ),
            (
                "En la siguiente oración, analice la estructura del sujeto, y reconozca el núcleo, el "
                "objeto directo, el objeto indirecto y las circunstancias del predicado.",
                suj | {"OD", "OI", "C"}, frozenset({"N", "OD", "OI", "C"}),
            ),
            (
                "En la siguiente oración, analice la estructura del sujeto, y reconozca el núcleo, el "
                "objeto directo, el objeto indirecto, las circunstancias y el predicativo subjetivo del predicado.",
                suj | {"OD", "OI", "C", "PS"}, frozenset({"N", "OD", "OI", "C", "PS"}),
            ),
            (
                "En la siguiente oración, analice la estructura del sujeto, y reconozca el núcleo, el "
                "objeto directo, el objeto indirecto, las circunstancias, el predicativo subjetivo y el "
                "predicativo objetivo del predicado.",
                suj | {"OD", "OI", "C", "PS", "PO"}, frozenset({"N", "OD", "OI", "C", "PS", "PO"}),
            ),
            (
                "Separe el sujeto del predicado, analice la estructura del sujeto y señale el núcleo, "
                "el objeto directo y el objeto indirecto del predicado.",
                suj | {"OD", "OI"}, frozenset({"N", "OD", "OI"}),
            ),
            (
                "Separe el sujeto del predicado, analice la estructura del sujeto y señale el núcleo, "
                "el objeto directo, el objeto indirecto y las circunstancias del predicado.",
                suj | {"OD", "OI", "C"}, frozenset({"N", "OD", "OI", "C"}),
            ),
            (
                "Separe el sujeto del predicado, analice la estructura del sujeto y señale el núcleo, "
                "los objetos, las circunstancias y los predicativos del predicado.",
                suj | {"OD", "OI", "C", "PS", "PO"}, frozenset({"N", "OD", "OI", "C", "PS", "PO"}),
            ),
        ]
        self.assertEqual(len(casos), 20)
        for consigna, esp_suj, esp_pred in casos:
            self.assertEqual(e.funciones_pedidas(consigna), (esp_suj, esp_pred), consigna)
        self.assertEqual(e.funciones_pedidas("Consigna desconocida."), (frozenset(), frozenset()))


if __name__ == "__main__":
    unittest.main()

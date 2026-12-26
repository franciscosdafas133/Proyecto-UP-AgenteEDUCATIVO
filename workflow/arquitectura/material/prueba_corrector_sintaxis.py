#!/usr/bin/env python3
"""Pruebas de la calificación de sintaxis por grupos de palabras."""

import unittest

import ejercicios as e


def item_sintaxis(tema: str, enunciado: str, texto: str, clave: dict, tramos=None) -> dict:
    crudo = {
        "formato": "sintaxis",
        "enunciado": enunciado,
        "texto": texto,
        "soluciones": [clave],
    }
    if tramos is not None:
        crudo["tramos"] = tramos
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
        self.assertIn("sintaxis", e.FUERA_DEL_SIMULACRO)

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

"""Pruebas locales del banco y de la corrección de claves."""

import json
import unittest

import ejercicios as e
import foto
import quiz_practico as quiz


class EjerciciosTest(unittest.TestCase):
    def test_sintaxis_califica_solo_las_siglas_solicitadas(self):
        item = e.preparar({
            "formato": "sintaxis", "enunciado": "Separa sujeto y predicado y marca el núcleo del sujeto.",
            "texto": "Los atletas llegaron temprano.",
            "soluciones": [{"limite": "2 S/P", "1": "N"}],
        }, "sujeto")
        self.assertNotIn("soluciones", e.publico(item))
        self.assertEqual(e.comparar(item, {"limite": "2 S/P", "1": "N", "2": "N"})["fraccion"], 1)
        self.assertEqual(e.comparar(item, {"limite": "2 P/S", "1": "N"})["fraccion"], .5)

    def test_predicado_en_dos_tramos(self):
        item = e.preparar({
            "formato": "sintaxis", "enunciado": "Distingue el sujeto y el predicado, y señala el núcleo del sujeto.",
            "texto": "Entraron varios vecinos por la puerta lateral.",
            "soluciones": [{"limite": "1 P/S", "limite2": "3 S/P", "2": "N"}],
        }, "sujeto")
        self.assertEqual(e.comparar(item, {"limite": "1 P/S", "limite2": "3 S/P", "2": "N"})["fraccion"], 1)
        self.assertLess(e.comparar(item, {"limite": "1 P/S", "2": "N"})["fraccion"], 1)

    def test_sigla_en_cualquier_palabra_del_tramo_documentado(self):
        clave = {"limite": "5 S/P", "0": "MD", "1": "N", "4": "MI"}
        crudo = {
            "formato": "sintaxis", "enunciado": "Analiza el sujeto.",
            "texto": "El grupo de la tarde volvió.", "soluciones": [clave],
            "tramos": [{"sigla": "MD", "inicio": 0, "fin": 0}, {"sigla": "N", "inicio": 1, "fin": 1},
                       {"sigla": "MI", "inicio": 2, "fin": 4}],
        }
        item = e.preparar(crudo, "sujeto")
        self.assertNotIn("tramos", e.publico(item))
        for palabra in ("2", "3", "4", "5"):
            respuesta = {"limite": "5 S/P", "0": "MD", "1": "N", palabra: "MI"}
            resultado = e.comparar(item, respuesta)
            self.assertEqual(resultado["fraccion"], .75 if palabra == "5" else 1)
            if palabra != "5":
                self.assertEqual(resultado["clave"], respuesta)
                self.assertEqual(resultado["mal"], [])
        self.assertEqual(item["soluciones"], [clave])
        crudo["tramos"][-1]["fin"] = 5
        self.assertIsNone(e.preparar(crudo, "sujeto"))

    def test_sin_tramos_una_marca_cuenta_una_vez_y_respeta_ambos_cortes(self):
        item = e.preparar({
            "formato": "sintaxis", "enunciado": "Marca los modificadores.",
            "texto": "Volvieron ayer los tres pequeños gatos del refugio juntos.",
            "soluciones": [{"limite": "2 P/S", "limite2": "8 S/P", "2": "MD", "4": "MD"}],
        }, "sujeto")
        cortes = {"limite": "2 P/S", "limite2": "8 S/P"}
        self.assertEqual(e.comparar(item, {**cortes, "3": "MD"})["fraccion"], .75)
        self.assertEqual(e.comparar(item, {**cortes, "3": "MD", "5": "MD"})["fraccion"], 1)
        self.assertEqual(e.comparar(item, {**cortes, "1": "MD", "8": "MD"})["fraccion"], .5)

    def test_puntuacion_acepta_signo_opcional_y_detecta_extras(self):
        item = e.preparar({
            "formato": "puntuacion", "enunciado": "Coloca las comas.",
            "texto": "Ahora Lucía puedes participar.",
            "soluciones": [{"2": ","}, {"1": ",", "2": ","}],
        }, "coma")
        self.assertEqual(e.comparar(item, {"2": ","})["fraccion"], 1)
        self.assertEqual(e.comparar(item, {"1": ",", "2": ","})["fraccion"], 1)
        self.assertLess(e.comparar(item, {"2": ",", "3": ","})["fraccion"], 1)

    def test_penaliza_solo_tildes_verificadas(self):
        item = e.preparar({
            "formato": "texto", "enunciado": "Escribe el plural de la palabra.",
            "texto": "Rindió dos ___ el lunes (examen).",
            "campos": [{"etiqueta": "Plural"}],
            "soluciones": [{"0": "exámenes"}],
        }, "sustantivo")
        resultado = e.comparar(item, {"0": "examenes"})
        self.assertEqual(resultado["fraccion"], .75)
        self.assertEqual(resultado["faltas"], [{"escrita": "examenes", "correcta": "exámenes"}])

    def test_en_acentuacion_la_tilde_es_la_respuesta(self):
        item = e.preparar({
            "formato": "texto", "enunciado": "Escribe la palabra con la tilde que le corresponde.",
            "texto": "arbol", "campos": [{"etiqueta": "Palabra"}], "soluciones": [{"0": "árbol"}],
        }, "acentuacion")
        self.assertEqual(e.comparar(item, {"0": "árbol"})["fraccion"], 1)
        resultado = e.comparar(item, {"0": "arbol"})
        self.assertEqual(resultado["fraccion"], 0)
        self.assertEqual(resultado["mal"], ["0"])
        self.assertEqual(resultado["faltas"], [])

    def test_repetir_el_error_del_texto_no_cuenta_como_correccion(self):
        item = e.preparar({
            "formato": "normativa", "enunciado": "Localiza el error y escribe la corrección.",
            "texto": "Los estudiantes resolvieron el problema agilmente.",
            "campos": [{"etiqueta": "Error"}, {"etiqueta": "Corrección"}],
            "soluciones": [{"0": "agilmente", "1": "ágilmente"}],
        }, "repaso")
        self.assertEqual(e.comparar(item, {"0": "agilmente", "1": "ágilmente"})["fraccion"], 1)
        resultado = e.comparar(item, {"0": "agilmente", "1": "agilmente"})
        self.assertEqual(resultado["fraccion"], .5)
        self.assertEqual(resultado["mal"], ["1"])

    def test_verificacion_independiente_no_envia_clave(self):
        item = e.preparar({
            "formato": "conjunciones", "enunciado": "Completa con una conjunción adversativa.",
            "texto": "Tiene prisa, ___ esperará en la fila.",
            "campos": [{"etiqueta": "Conjunción"}], "soluciones": [{"0": "pero"}],
        }, "nexos")
        def generar(sistema, pedido):
            self.assertNotIn("soluciones", json.loads(pedido)["ejercicio"])
            return '{"soluciones":[{"0":"y"}]}'
        self.assertFalse(e.verificado(item, [], generar))

    def test_temarios_cubren_las_ocho_secciones_con_temas_validos(self):
        for secciones in e.TEMARIOS.values():
            self.assertEqual(set(secciones), {s[0] for s in e.SECCIONES})
            for formato, temas in secciones.items():
                self.assertTrue(all(formato in e.FORMATOS[tema] for tema in temas))
        self.assertEqual(e.opciones_tema("Quiz de punto y coma, voz pasiva y acentuación"),
                         ["punto-y-coma", "voz-pasiva", "acentuacion"])
        self.assertEqual(e.opciones_tema("Para mi práctica calificada número 2"), e.PRACTICAS_CALIFICADAS["2"])
        self.assertEqual(e.opciones_tema("PC1"), e.PRACTICAS_CALIFICADAS["1"])

    def test_selecciona_siete_items_sin_repetir_el_intento_anterior(self):
        banco = [e.preparar({
            "formato": "texto", "enunciado": f"Escribe la palabra {i} con la tilde correspondiente.",
            "campos": [{"etiqueta": "Palabra"}], "soluciones": [{"0": "árbol"}],
        }, "acentuacion") for i in range(15)]
        anteriores = [i["id"] for i in banco[:7]]
        def no_llamar(*_):
            self.fail("El banco aprobado es suficiente para el segundo intento")
        armado = quiz.armar("temas", ["acentuacion"], anteriores, no_llamar, no_llamar, lambda _: banco)
        self.assertTrue(armado["ok"])
        self.assertEqual(len(armado["vistas"]), 7)
        self.assertTrue(set(anteriores).isdisjoint(i["id"] for i in armado["vistas"]))
        self.assertEqual(quiz.tiempos("temas", 8, 0), [15, 25, 40])
        self.assertEqual(quiz.tiempos("temas", 6, 0), [15, 20, 30])
        self.assertEqual(sum(s["puntos"] for s in quiz.planificar("final", [])), 20)

    def test_entrega_lo_comprobado_desde_la_mitad(self):
        banco = [e.preparar({
            "formato": "texto", "enunciado": f"Escribe la palabra {i} con la tilde correspondiente.",
            "campos": [{"etiqueta": "Palabra"}], "soluciones": [{"0": "árbol"}],
        }, "acentuacion") for i in range(4)]
        # Sin pasajes, la generación en vivo no aporta nada: quedan los 4 ítems del banco de 7 pedidos.
        armado = quiz.armar("temas", ["acentuacion"], [], None, lambda: {}, lambda _: banco)
        self.assertTrue(armado["ok"])
        self.assertEqual(len(armado["vistas"]), 4)
        self.assertEqual(armado["secciones"][0]["puntos"], 4)
        self.assertIn("4 de 7", armado["aviso"])
        corto = quiz.armar("temas", ["acentuacion"], [], None, lambda: {}, lambda _: banco[:3])
        self.assertFalse(corto["ok"])

    def test_banco_remoto_si_no_hay_carpeta_local(self):
        import os
        import tempfile
        crudo = {"formato": "texto", "enunciado": "Escribe la palabra con tilde.", "texto": "arbol",
                 "campos": [{"etiqueta": "Palabra"}], "soluciones": [{"0": "árbol"}]}
        anterior = (os.environ.get("PLUMA_BANCO_QUIZ"), quiz._descargar_banco, dict(quiz._remoto))
        try:
            os.environ["PLUMA_BANCO_QUIZ"] = tempfile.mkdtemp()
            quiz._remoto.update(banco=None, intento=-1e9)
            quiz._descargar_banco = lambda: {"acentuacion": {"estado": "aprobado", "tema": "acentuacion",
                                                             "ejercicios": [crudo]}}
            self.assertEqual(len(quiz.banco_aprobado("acentuacion")), 1)
            self.assertEqual(quiz.banco_aprobado("coma"), [])
            # Si la descarga falla, no hay banco (generación en vivo) y no se reintenta en cada pedido.
            quiz._remoto.update(banco=None, intento=-1e9)
            llamadas = []
            quiz._descargar_banco = lambda: llamadas.append(1)
            self.assertEqual(quiz.banco_aprobado("acentuacion"), [])
            self.assertEqual(quiz.banco_aprobado("acentuacion"), [])
            self.assertEqual(len(llamadas), 1)
        finally:
            if anterior[0] is None:
                os.environ.pop("PLUMA_BANCO_QUIZ", None)
            else:
                os.environ["PLUMA_BANCO_QUIZ"] = anterior[0]
            quiz._descargar_banco = anterior[1]
            quiz._remoto.clear()
            quiz._remoto.update(anterior[2])

    def test_marcar_palabras_resta_las_marcadas_de_mas(self):
        item = e.preparar({"formato": "marcar", "enunciado": "Marque los adjetivos de la oración.",
                           "texto": "Las terribles palabras de la mente criminal.",
                           "soluciones": [{"1": "x", "6": "x"}]}, "adjetivo")
        self.assertEqual(e.publico(item)["campos"][1], {"id": "1", "etiqueta": "terribles", "opciones": ["x"]})
        self.assertEqual(e.comparar(item, {"1": "x", "6": "x"})["fraccion"], 1)
        self.assertEqual(e.comparar(item, {"1": "x"})["fraccion"], .5)
        self.assertEqual(e.comparar(item, {"1": "x", "6": "x", "2": "x"})["fraccion"], .5)
        self.assertEqual(e.comparar(item, {"1": "x", "6": "x"})["revisar"], [])

    def test_plural_dentro_de_la_oracion_sin_modelo(self):
        item = e.preparar({"formato": "texto", "revision": "contiene", "enunciado": "Redacte una oración con el plural de «bisturí».",
                           "texto": "bisturí", "campos": [{"etiqueta": "Tu oración"}],
                           "soluciones": [{"0": "bisturíes"}, {"0": "bisturís"}]}, "sustantivo")
        self.assertEqual(e.comparar(item, {"0": "El cirujano limpió los bisturís con cuidado."})["fraccion"], 1)
        self.assertEqual(e.comparar(item, {"0": "Los Bisturíes estaban listos."})["fraccion"], 1)
        mal = e.comparar(item, {"0": "Los bisturiés estaban listos."})
        self.assertEqual(mal["fraccion"], 0)
        self.assertEqual(mal["revisar"], [])  # lo evaluado es la forma: no se consulta al modelo

    def test_lista_en_otro_orden_sin_modelo(self):
        item = e.preparar({"formato": "texto", "enunciado": "Escriba los sustantivos que solo se usan en plural.",
                           "texto": "Compraron víveres para las nupcias.", "campos": [{"etiqueta": "Sustantivos"}],
                           "soluciones": [{"0": "víveres, nupcias"}]}, "sustantivo")
        self.assertEqual(e.comparar(item, {"0": "nupcias y víveres"})["fraccion"], 1)

    def test_respuesta_abierta_va_al_modelo_una_sola_vez(self):
        item = e.preparar({"formato": "texto", "enunciado": "Clasifique la locución.", "texto": "no obstante",
                           "campos": [{"etiqueta": "Clasificación"}], "soluciones": [{"0": "conjuntiva"}]}, "oracion")
        otro = e.preparar({"formato": "texto", "enunciado": "Clasifique la locución.", "texto": "a ciegas",
                           "campos": [{"etiqueta": "Clasificación"}], "soluciones": [{"0": "adverbial"}]}, "oracion")
        self.assertEqual(e.comparar(item, {"0": "locución conjuntiva"})["revisar"], ["0"])
        llamadas = []
        def generar(sistema, pedido):
            casos = json.loads(pedido)["casos"]
            llamadas.append(len(casos))
            return json.dumps({"casos": [{"id": c["id"], "correcta": c["respuesta"].endswith("conjuntiva"),
                                          "motivo": "Es la misma clase."} for c in casos]})
        secciones = [{"titulo": "Oración", "puntos": 2, "items": [item, otro]}]
        resultados = quiz.corregir(secciones, {item["id"]: {"0": "locución conjuntiva"},
                                               otro["id"]: {"0": "sustantiva"}}, generar, lambda: {})
        self.assertEqual(llamadas, [2])
        self.assertEqual([r["puntos"] for r in resultados], [1, 0])
        self.assertIn("también es válida", resultados[0]["explicacion"])
        self.assertNotIn("revisar", resultados[0])
        # Si el modelo falla, queda la corrección por clave.
        fallida = quiz.corregir(secciones, {item["id"]: {"0": "locución conjuntiva"}}, lambda *a: 1 / 0, lambda: {})
        self.assertEqual(fallida[0]["puntos"], 0)

    def test_ortografia_evaluada_no_va_al_modelo(self):
        item = e.preparar({"formato": "texto", "enunciado": "Complete con b o v.", "texto": "a___undante",
                           "campos": [{"etiqueta": "Palabra"}], "soluciones": [{"0": "abundante"}]}, "letras")
        self.assertEqual(e.comparar(item, {"0": "avundante"})["revisar"], [])
        self.assertEqual(e.comparar(item, {"0": "copioso"})["revisar"], ["0"])

    def test_el_quiz_no_genera_ejercicios(self):
        def no_llamar(*_):
            self.fail("El quiz no debe generar ejercicios")
        vacio = quiz.armar("temas", ["correo"], [], no_llamar, no_llamar, lambda _: [])
        self.assertFalse(vacio["ok"])
        self.assertIn("banco del curso", vacio["error"])

    def test_lectura_conserva_las_faltas(self):
        import base64
        original = "El arbol crece cerca del rio.\nUn fragmento [ilegible]."
        jpeg = base64.b64encode(b"\xff\xd8\xff\xd9").decode()
        def gemini(cuerpo):
            self.assertEqual(cuerpo["contents"][0]["parts"][0]["inlineData"]["mimeType"], "image/jpeg")
            return {"candidates": [{"finishReason": "STOP", "content": {"parts": [
                {"text": json.dumps({"legible": True, "texto": original})},
            ]}}]}
        self.assertEqual(foto.transcribir(jpeg, gemini)["texto"], original)
        self.assertFalse(foto.transcribir("JPEG inválido", gemini)["ok"])


    def test_alternativa_recalcula_la_fraccion_sin_sumar_sobre_cero(self):
        item = e.preparar({
            "formato": "texto",
            "enunciado": "Completa los tres datos.",
            "texto": "El ejemplo nombra un árbol rápido.",
            "campos": [{"etiqueta": "Descripción"}, {"etiqueta": "Clase"}, {"etiqueta": "Número"}],
            "soluciones": [{"0": "árbol rápido", "1": "adjetivo", "2": "singular"}],
            "explicacion": "La descripción es árbol rápido.",
        }, "sustantivo")
        def generar(_sistema, pedido):
            casos = json.loads(pedido)["casos"]
            return json.dumps({"casos": [
                {"id": c["id"], "correcta": c["respuesta"] == "calificativo", "motivo": "Es un sinónimo."}
                for c in casos
            ]})
        seccion = {"titulo": "Sustantivo", "puntos": 1, "items": [item]}
        resultado = quiz.corregir([seccion], {
            item["id"]: {"0": "arbol rapido", "1": "calificativo", "2": "plural"},
        }, generar, lambda: {})[0]
        self.assertAlmostEqual(resultado["fraccion"], 1 / 6)
        self.assertNotEqual(round(resultado["fraccion"], 5), round(1 / 3, 5))

    def test_systemexit_no_borra_la_correccion_por_clave(self):
        clave = e.preparar({
            "formato": "texto", "enunciado": "Escribe el plural.", "texto": "examen",
            "campos": [{"etiqueta": "Plural"}], "soluciones": [{"0": "exámenes"}],
        }, "sustantivo")
        redaccion = e.preparar({
            "formato": "redaccion", "enunciado": "Escribe un párrafo sobre el curso.", "texto": "",
        }, "correo")
        def salir(*_args):
            raise SystemExit("HTTP 500")
        secciones = [{"titulo": "Mixto", "puntos": 2, "items": [clave, redaccion]}]
        respuestas = {clave["id"]: {"0": "exámenes"}, redaccion["id"]: {"respuesta": "El curso trabaja la tilde."}}
        primera = quiz.corregir(secciones, respuestas, salir, lambda: {})
        self.assertEqual(primera[0]["fraccion"], 1)
        self.assertNotIn("pendiente", primera[0])
        self.assertEqual(primera[1]["pendiente"], "redaccion")
        abierta = e.preparar({
            "formato": "texto", "enunciado": "Clasifique la locución.", "texto": "no obstante",
            "campos": [{"etiqueta": "Clasificación"}], "soluciones": [{"0": "conjuntiva"}],
        }, "oracion")
        dudosa = quiz.corregir(
            [{"titulo": "Oración", "puntos": 1, "items": [abierta]}],
            {abierta["id"]: {"0": "locución conjuntiva"}}, salir, lambda: {},
        )[0]
        self.assertEqual(dudosa["puntos"], 0)
        self.assertEqual(dudosa["pendiente"], "alternativas")

        def generar_ok(sistema, _pedido):
            if "Califica" in sistema:
                return json.dumps({"criterios": [
                    {"puntaje": 1, "observacion": "cumple"},
                    {"puntaje": 1, "observacion": "cumple"},
                    {"puntaje": 0.5, "observacion": "casi"},
                ]})
            return json.dumps({"errores": []})
        segunda = quiz.corregir(secciones, respuestas, generar_ok, lambda: {}, finalizados=[primera[0]])
        self.assertEqual(segunda[0]["fraccion"], 1)
        self.assertEqual(segunda[0]["puntos"], primera[0]["puntos"])
        self.assertNotIn("pendiente", segunda[1])
        self.assertAlmostEqual(segunda[1]["fraccion"], 5 / 6)

    def test_timeout_no_borra_la_correccion_por_clave(self):
        clave = e.preparar({
            "formato": "texto", "enunciado": "Escribe el plural.", "texto": "examen",
            "campos": [{"etiqueta": "Plural"}], "soluciones": [{"0": "exámenes"}],
        }, "sustantivo")
        redaccion = e.preparar({
            "formato": "redaccion", "enunciado": "Escribe un párrafo sobre el curso.", "texto": "",
        }, "correo")

        def plazo(*_args):
            raise TimeoutError("timed out")

        secciones = [{"titulo": "Mixto", "puntos": 2, "items": [clave, redaccion]}]
        respuestas = {clave["id"]: {"0": "exámenes"}, redaccion["id"]: {"respuesta": "El curso trabaja la tilde."}}
        primera = quiz.corregir(secciones, respuestas, plazo, lambda: {})
        self.assertEqual(primera[0]["fraccion"], 1)
        self.assertNotIn("pendiente", primera[0])
        self.assertEqual(primera[1]["pendiente"], "redaccion")


if __name__ == "__main__":
    unittest.main()

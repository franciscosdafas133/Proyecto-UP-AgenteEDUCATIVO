"""Pruebas locales del banco y de la corrección de claves."""

import json
import unittest

import ejercicios as e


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
            "formato": "texto", "enunciado": "Escribe el nombre común con la tilde que le corresponde.",
            "texto": "El ___ aparece en la oración.",
            "campos": [{"etiqueta": "Palabra"}],
            "soluciones": [{"0": "árbol"}],
        }, "acentuacion")
        self.assertEqual(e.comparar(item, {"0": "arbol"})["fraccion"], .75)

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


if __name__ == "__main__":
    unittest.main()

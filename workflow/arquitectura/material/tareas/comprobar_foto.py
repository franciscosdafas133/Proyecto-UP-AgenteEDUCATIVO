"""Comprueba la consulta de revisión y los límites de la transcripción de fotos."""

import base64
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import foto


IMAGEN = base64.b64encode(b"\xff\xd8\xff\x00").decode()


def transcribir(texto, motivo="STOP"):
    def pedir(_):
        return {"candidates": [{"finishReason": motivo, "content": {
            "parts": [{"text": json.dumps({"legible": True, "texto": texto})}],
        }}]}

    return foto.transcribir(IMAGEN, pedir)


class FotoTest(unittest.TestCase):
    def test_consulta_como_dato_del_alumno(self):
        texto = "Los árboles mejoran el aire de la ciudad."
        consulta = "¿Mi párrafo es analizante?"
        pedidos = []

        def generar(sistema, pedido):
            self.assertNotIn(consulta, sistema)
            datos = json.loads(pedido)
            pedidos.append(datos)
            if "manual" in datos:
                return '{"cumple": true, "observaciones": []}'
            if "temas" in datos:
                return '{"temas": ["estructura"]}'
            return '{"errores": []}'

        resultado = foto.revisar(texto, "", generar, {}, consulta)
        self.assertEqual(resultado, {"ok": True, "cumple": True,
                                     "comentario": foto.revision_manual.comentario(True, texto, consulta),
                                     "errores": []})
        # Al modelo, la consulta y el texto van entre etiquetas del estudiante.
        self.assertEqual(pedidos[0]["consulta"], foto.saneo.marcar(consulta))
        self.assertEqual(pedidos[1]["pregunta_del_alumno"], foto.saneo.marcar(consulta))
        for pedido in pedidos[:2]:
            self.assertEqual(pedido["texto"], foto.saneo.marcar(texto))

    def test_marca_transcripcion_truncada(self):
        lectura = transcribir("a" * 5003)
        self.assertTrue(lectura["incompleta"])
        self.assertEqual(lectura["texto"], "a" * 5000)
        self.assertFalse(transcribir("a" * 5000)["incompleta"])

    def test_limite_de_unicode_sin_partir_caracteres(self):
        lectura = transcribir("a" * 4999 + "📘")
        self.assertTrue(lectura["incompleta"])
        self.assertEqual(lectura["texto"], "a" * 4999)

    def test_marca_el_limite_de_salida_del_modelo(self):
        self.assertTrue(transcribir("parcial", motivo="MAX_TOKENS")["incompleta"])


if __name__ == "__main__":
    unittest.main()

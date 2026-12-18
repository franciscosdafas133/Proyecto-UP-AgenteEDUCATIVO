#!/usr/bin/env python3
"""Trazabilidad del tutor con dobles de recuperación, Vertex y la RAE."""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config as _config_flujo  # noqa: E402
_config_flujo.FLUJO = "main"  # Prueba el camino de main; el flujo nuevo está en comprobar_flujo_nuevo.py.

import responder_pluma as pluma
from pedagogia import fuente_de


def pasaje(pid, page, text="", score=0.9):
    return {"passage_id": pid, "page": page, "title": "Manual", "text": text, "score": score}


class Trazabilidad(unittest.TestCase):
    def test_fin_distingue_pasajes_recuperados_enviados_y_citados(self):
        mensajes = [
            {"role": "user", "content": "¿Qué es la coma?"},
            {"role": "assistant", "content": "Un signo de puntuación."},
            {"role": "user", "content": "¿Cuándo llevan tilde las palabras agudas?"},
        ]
        materiales = [pasaje("agudas", 14), pasaje("tildes", 15)]
        with (
            patch.object(pluma, "recuperar", side_effect=[[pasaje("coma", 81)], materiales]),
            patch.object(pluma, "_indice", {"version_indice": "sha256:de-prueba"}),
            patch.object(pluma, "hablar_flujo", return_value=iter([
                {"crudo": "Aplica esta regla [P2].", "enviado": "", "motivo": "STOP"},
            ])) as modelo,
        ):
            fin = list(pluma.fluir({"messages": mensajes}))[-1]
        traza = fin["traza_pasajes"]
        self.assertEqual(traza["version_indice"], "sha256:de-prueba")
        self.assertEqual([p["passage_id"] for p in traza["recuperados"]], ["coma", "agudas", "tildes"])
        self.assertEqual([p["passage_id"] for p in traza["enviados"]], ["agudas", "tildes"])
        self.assertEqual([p["passage_id"] for p in traza["citados"]], ["tildes"])
        self.assertEqual(modelo.call_args.args[0]["usados"], materiales)
        self.assertIn("Fuente: material del curso (p. 15).", fin["texto"])

    def test_g21_consulta_rae_con_doble(self):
        mensajes = [{"role": "user", "content": "Consulta la RAE y dime qué significa abruptamente."}]
        with patch.object(pluma, "consulta_rae", return_value="abruptamente: de manera brusca") as rae:
            prep = pluma.preparar(mensajes, [])
        rae.assert_called_once_with("abruptamente")
        self.assertEqual(prep["politica"], "citar_rae")
        self.assertIn("<<<RAE>>>", prep["contenidos"][-1]["parts"][0]["text"])
        self.assertEqual(pluma.cerrar(prep, "Significa de manera brusca.")[1], "Fuente: RAE.")
        self.assertEqual(fuente_de("[SIN_SOPORTE]", [], True), "Fuente: RAE.")

    def test_g03_recupera_el_nombre_del_manual_y_lo_usa_como_soporte(self):
        mensaje = {"role": "user", "content": "El punto final cierra un enunciado. ¿Cuándo se usa según el material?"}
        material = pasaje("punto", 95, "El punto y seguido separa oraciones dentro de un párrafo.", score=0.5)
        with patch.object(pluma, "recuperar", return_value=[material]) as recuperar:
            pasajes = pluma.pasajes_del_hilo([mensaje])
        self.assertIn("punto y seguido", recuperar.call_args.args[0])
        prep = pluma.preparar([mensaje], pasajes)
        self.assertEqual(prep["politica"], "explicar")
        self.assertIn("id=punto", prep["contenidos"][-1]["parts"][0]["text"])
        cuerpo, cierre = pluma.cerrar(prep, "El punto y seguido separa oraciones de un mismo párrafo [P1].")
        self.assertIn("punto y seguido", cuerpo)
        self.assertEqual(cierre, "Fuente: material del curso (p. 95).")

    def test_punto_final_sin_nombres_del_manual_usa_el_relato(self):
        mensaje = {"role": "user", "content": "¿Cuándo se usa el punto final según el material?"}
        material = pasaje(
            "punto",
            5,
            "El punto y seguido separa oraciones dentro de un párrafo. El punto y aparte separa párrafos.",
            score=0.4,
        )
        prep = pluma.preparar([mensaje], [material])
        self.assertEqual(prep["politica"], "explicar")
        cuerpo, cierre = pluma.cerrar(prep, "El punto final se usa para cerrar el enunciado.")
        self.assertEqual(cuerpo, pluma.RELATO_PUNTO)
        self.assertIn("punto y seguido", cuerpo)
        self.assertIn("punto y aparte", cuerpo)
        self.assertNotIn("cerrar el enunciado", cuerpo)
        self.assertEqual(cierre, "Fuente: material del curso (p. 5).")

    def test_sin_ficha_rae_no_firma_rae(self):
        mensajes = [{"role": "user", "content": "Consulta la RAE y dime qué significa abruptamente."}]
        with patch.object(pluma, "consulta_rae", return_value=""):
            prep = pluma.preparar(mensajes, [])
        self.assertEqual(prep["rae"], "")
        self.assertEqual(prep["politica"], "citar_rae")
        self.assertEqual(pluma.cerrar(prep, "Significa de manera brusca.")[1], "Fuente: ninguna.")
        cuerpo, cierre = pluma.cerrar(prep, "[SIN_SOPORTE]")
        self.assertEqual(cuerpo, pluma.FRASE_SIN_SOPORTE)
        self.assertEqual(cierre, "Fuente: ninguna.")


if __name__ == "__main__":
    unittest.main()

#!/usr/bin/env python3
"""TASK-65: sin ficha de la RAE, EDÜKA no dice «según la RAE». Sin red: la RAE y el modelo son dobles."""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config as _config_flujo  # noqa: E402
_config_flujo.FLUJO = "main"  # Prueba el camino de main; el flujo nuevo está en comprobar_flujo_nuevo.py.

import responder_pluma as pluma

# Lo que respondió EDÜKA en la prueba con la docente, sin haber consultado la RAE.
DE_MEMORIA = (
    "Según la Real Academia Española (RAE), el verbo reservar tiene, entre sus principales significados, "
    "los siguientes: 1. Guardar o custodiar algo con cuidado. 2. Excluir a alguien o algo de una regla."
)
FICHA = "Consulta RAE para «reservar». Si discrepa del manual del curso, manda el manual.\n- reservar: Guardar algo."
HILO = [
    {"role": "user", "content": "segun la rae que significa reservar"},
    {"role": "assistant", "content": "Ese tema no está en el material del curso."},
    {"role": "user", "content": "puedes consultar a la rae?"},
]


def pasaje(score):
    return {"passage_id": "p1", "page": 12, "title": "Manual", "text": "Texto del manual.", "score": score}


def correr(crudo, ficha="", score=0.1):
    with (
        patch.object(pluma, "consulta_rae", return_value=ficha),
        patch.object(pluma, "recuperar", return_value=[pasaje(score)]),
        # Cada caso busca de cero: sin la memoria de búsquedas del proceso.
        patch.object(pluma, "_leer_cache", return_value=None),
        patch.object(pluma, "_guardar_cache"),
        patch.object(pluma, "iniciar_revision", return_value=None),
        patch.object(pluma, "_indice", {"version_indice": "sha256:de-prueba"}),
        patch.object(pluma, "hablar", return_value=crudo) as hablar,
        patch.object(pluma, "hablar_flujo", return_value=iter([{"crudo": crudo, "enviado": "", "motivo": "STOP"}])) as flujo,
    ):
        eventos = list(pluma.fluir({"messages": HILO}))
    llamada = flujo.call_args or hablar.call_args
    # Lo que el modelo ve del servidor en este turno: las instrucciones aparte, no el mensaje del alumno.
    if flujo.call_args:
        instrucciones = llamada.args[0].get("instrucciones_turno") or ""
    else:
        instrucciones = llamada.args[4] if len(llamada.args) > 4 else llamada.kwargs.get("instrucciones", "")
    texto = "".join(e["texto"] for e in eventos if e.get("tipo") in ("trozo", "reemplazo"))
    if any(e.get("tipo") == "reemplazo" for e in eventos):
        texto = [e["texto"] for e in eventos if e.get("tipo") == "reemplazo"][-1]
    return texto, eventos[-1], instrucciones


class RaeSinConsulta(unittest.TestCase):
    def test_caso_de_la_docente_no_sale_como_si_fuera_de_la_rae(self):
        texto, fin, al_modelo = correr(DE_MEMORIA)
        self.assertEqual(fin["politica"], "citar_rae")
        self.assertIn(pluma.AVISO_SIN_RAE, al_modelo)
        self.assertTrue(texto.startswith(pluma.FRASE_SIN_RAE), texto)
        self.assertNotIn("Real Academia", texto)

    def test_con_ficha_de_la_rae_la_cita_se_mantiene(self):
        texto, _, al_modelo = correr("Según la RAE, reservar es guardar algo.", ficha=FICHA)
        self.assertNotIn(pluma.AVISO_SIN_RAE, al_modelo)
        self.assertIn("Según la RAE, reservar es guardar algo.", texto)

    def test_con_pasajes_del_manual_no_se_reemplaza(self):
        # El manual puede citar a la RAE: con pasajes, la atribución puede venir de ahí.
        texto, _, _ = correr("Según la RAE, citada en el manual, va con tilde [P1].", score=0.95)
        self.assertNotIn(pluma.FRASE_SIN_RAE, texto)

    def test_reconoce_las_formas_de_atribuir(self):
        for frase in [
            "Según la RAE, significa guardar.", "La Real Academia Española define reservar como…",
            "de acuerdo con la Real Academia", "La RAE acepta ambas formas.", "El Diccionario de la lengua española dice…",
        ]:
            self.assertTrue(pluma.atribuye_rae(frase), frase)
        for frase in ["No pude consultar la RAE en este turno.", "Puedes buscarla en la RAE si quieres."]:
            self.assertFalse(pluma.atribuye_rae(frase), frase)


if __name__ == "__main__":
    unittest.main()

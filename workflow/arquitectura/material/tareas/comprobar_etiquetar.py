import io
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import etiquetar as e


class EtiquetarTest(unittest.TestCase):
    def test_pagina_en_base_con_desempate_por_id(self):
        fecha = "2026-12-06T10:00:00+00:00"
        filas = [{"id": id_, "creado": fecha} for id_ in ("a", "b", "c")]
        with patch.object(e, "TAMANO_PAGINA", 2), patch.object(e, "rest", side_effect=[filas[:2], filas[2:]]) as rest:
            obtenidas = list(e.turnos_paginados(e.FILTRO_PENDIENTES, 3))
        self.assertEqual(obtenidas, filas)
        caminos = [parse_qs(urlsplit(args[1]).query) for args, _ in rest.call_args_list]
        self.assertEqual([c["limit"] for c in caminos], [["2"], ["1"]])
        self.assertTrue(all(c["order"] == ["creado.asc,id.asc"] and c["etiquetas"] == ["is.null"] for c in caminos))
        self.assertNotIn("or", caminos[0])
        self.assertEqual(caminos[1]["or"], [f"(creado.gt.{fecha},and(creado.eq.{fecha},id.gt.b))"])

    def test_simula_con_un_conteo_y_sin_modelo(self):
        salida = io.StringIO()
        with patch.object(e, "rest", return_value=37) as rest, patch.object(e, "vertex") as vertex, redirect_stdout(salida):
            self.assertEqual(e.main(["--simular"]), 0)
        rest.assert_called_once_with("HEAD", f"turnos?select=id,etiquetas()&{e.FILTRO_PENDIENTES}")
        vertex.assert_not_called()
        self.assertIn("0 procesados, 0 fallidos, 37 pendientes", salida.getvalue())

    def test_un_fallo_de_guardado_no_abandona_los_turnos_siguientes(self):
        turnos = [{"id": id_, "texto_anonimizado": "Hola"} for id_ in ("a", "b")]
        salida = io.StringIO()
        with patch.object(e, "turnos_paginados", return_value=iter(turnos)) as consultar, \
                patch.object(e, "rest", side_effect=[OSError(), None, 51]) as rest, \
                redirect_stdout(salida), redirect_stderr(io.StringIO()):
            self.assertEqual(e.main([]), 1)
        self.assertIn("select=id,sesion_id,creado,texto_anonimizado,etiquetas()", consultar.call_args.args[0])
        self.assertEqual([c.args[0] for c in rest.call_args_list], ["POST", "POST", "HEAD"])
        self.assertEqual([c.args[2]["turno_id"] for c in rest.call_args_list[:2]], ["a", "b"])
        self.assertIn("1 procesados, 1 fallidos, 51 pendientes", salida.getvalue())

    def test_una_consulta_sin_vector_queda_pendiente(self):
        turnos = [{"id": "a", "sesion_id": "s", "texto_anonimizado": "¿Cuándo se usa la coma?"}]
        with patch.object(e, "contexto", return_value={}), patch.object(e, "vectores", return_value=[]), \
                patch.object(e, "rest") as rest, redirect_stderr(io.StringIO()):
            self.assertEqual(e.etiquetar_turnos(turnos), (0, 1))
        rest.assert_not_called()


if __name__ == "__main__":
    unittest.main()

import io
import unittest
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

import cuentas_demo as demo


class CuentasDemoTest(unittest.TestCase):
    def test_simulacion_sin_red_ni_archivo_ni_contrasenas_impresas(self):
        generar = demo.contrasenas_nuevas
        with TemporaryDirectory() as directorio:
            ruta = Path(directorio) / "cuentas.csv"
            for modo in ([], ["--simular"]):
                with self.subTest(modo=modo):
                    generadas = []

                    def registrar(cuentas):
                        claves = generar(cuentas)
                        generadas.extend(claves.values())
                        return claves

                    with patch.object(demo, "Supabase") as servicio, patch.object(
                        demo, "contrasenas_nuevas", side_effect=registrar
                    ), redirect_stdout(io.StringIO()) as salida, redirect_stderr(io.StringIO()) as errores:
                        demo.main([*modo, "--salida", str(ruta)])
                    servicio.assert_not_called()
                    self.assertFalse(ruta.exists())
                    self.assertEqual(len(generadas), 91)
                    self.assertEqual(len(set(generadas)), 91)
                    self.assertTrue(all(len(clave) >= 14 for clave in generadas))
                    self.assertEqual(salida.getvalue().strip(), "Simulación: 91 cuentas, 3 secciones, 90 matrículas.")
                    self.assertEqual(errores.getvalue(), "")
                    self.assertFalse(any(clave in salida.getvalue() for clave in generadas))

    def test_lista_de_demo(self):
        cuentas = demo.leer_lista(demo.LISTA)
        self.assertTrue(all(cuenta.es_demo for cuenta in cuentas))
        self.assertEqual([c.correo for c in cuentas if not c.seccion], ["pluma.docente@up.edu.pe"])
        self.assertEqual(Counter(c.seccion for c in cuentas if c.seccion), {"A": 30, "B": 30, "C": 30})
        self.assertEqual({c.correo for c in cuentas if c.seccion}, {
            f"pluma.{seccion}{i:02d}@alum.up.edu.pe" for seccion in "abc" for i in range(1, 31)
        })

    def test_carga_se_puede_reintentar_con_las_mismas_contrasenas(self):
        cuentas = demo.leer_lista(demo.LISTA)
        with TemporaryDirectory() as directorio:
            ruta = Path(directorio) / "cuentas.csv"
            claves = demo.contrasenas_nuevas(cuentas)
            self.assertEqual(demo.guardar_o_recuperar(ruta, cuentas, claves), claves)
            self.assertEqual(demo.guardar_o_recuperar(ruta, cuentas, demo.contrasenas_nuevas(cuentas)), claves)
        servicio = Mock()
        servicio.cuenta.side_effect = lambda cuenta, _, existente: existente or cuenta.correo
        servicio.seccion.side_effect = lambda _, nombre, __: nombre
        demo.aplicar(servicio, cuentas, claves, "curso", {cuentas[0].correo: "docente-existente"})
        self.assertEqual(servicio.cuenta.call_count, 91)
        self.assertEqual(servicio.seccion.call_count, 3)
        self.assertEqual(len(servicio.matricular.call_args.args[0]), 90)
        self.assertEqual(servicio.seccion.call_args.args[2], "docente-existente")


if __name__ == "__main__":
    unittest.main()

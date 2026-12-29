#!/usr/bin/env python3
"""Pruebas sin red de la ficha parrafos-union: las seis filas del 28/12."""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

os.environ["PLUMA_SIN_RED"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import flujo  # noqa: E402


def _err(fragmento: str, correccion: str, tipo: str = "otro", tema: str = "nexos", **extra) -> dict:
    return {"fragmento": fragmento, "correccion": correccion, "tipo": tipo, "tema": tema,
            "estado": "pendiente", "respaldo": "si", "caso": "regla", "pagina": 72, **extra}


class Fila1CorreccionEnSuSitio(unittest.TestCase):
    """Fila 1: la palabra nueva solo cuenta si está en su sitio o sola en una respuesta corta."""

    def test_en_suelta_en_otra_oracion_no_corrige_insistio_de_que(self):
        err = _err("insistió de que guardaran", "insistió en que guardaran", tipo="nexo")
        msg = "En el antiguo museo de la ciudad, los alumnos llegaron temprano a la charla. ¿Está bien?"
        self.assertFalse(flujo.correccion_escrita(err, msg))
        self.assertFalse(flujo.correccion_escrita(err, "Falta tilde en exposición."))

    def test_en_su_sitio_o_respuesta_corta_si_vale(self):
        err = _err("insistió de que guardaran", "insistió en que guardaran", tipo="nexo")
        for ok in ("en que", "insistió en", "El guía insistió en que guardaran silencio.", "en", "es en"):
            self.assertTrue(flujo.correccion_escrita(err, ok), ok)

    def test_palabras_solas_borrados_y_dos_correcciones_siguen_valiendo(self):
        self.assertTrue(flujo.correccion_escrita(_err("todavia", "todavía", tipo="tilde", tema="acentuacion"), "todavía"))
        self.assertTrue(flujo.correccion_escrita(_err("arbol", "árbol", tipo="tilde", tema="acentuacion"), "ya entendí, es árbol no?"))
        self.assertTrue(flujo.correccion_escrita(
            _err("Me contaron de que", "Me contaron que", tipo="otro", tema="nexos"),
            "Con «algo/eso»: «Me contaron que su barrio es tranquilo».",
        ))
        self.assertTrue(flujo.correccion_escrita(
            _err("quedó media cansada", "quedó medio cansada", tipo="otro", tema="adverbio"),
            "La palabra «media»; debe ser «medio».",
        ))
        self.assertTrue(flujo.correccion_escrita(
            _err("voy a recivir", "voy a recibir", tipo="otro", tema="letras"),
            "Cambiaría “recivir” por “recibir”.",
        ))
        dos = "creo que son lápiz y también"
        self.assertTrue(flujo.correccion_escrita(_err("lapiz", "lápiz", tipo="tilde", tema="acentuacion"), dos))
        self.assertTrue(flujo.correccion_escrita(_err("tambien", "también", tipo="tilde", tema="acentuacion"), dos))


if __name__ == "__main__":
    unittest.main(verbosity=1)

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

import config  # noqa: E402
import flujo  # noqa: E402
import revision  # noqa: E402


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


class Fila2PuntuacionSinExigirTildes(unittest.TestCase):
    """Fila 2: en un error de puntuación las tildes y mayúsculas no cuentan; los signos sí."""

    def test_tilde_agregada_en_la_correccion_de_coma_si_cierra(self):
        err = _err("Mi tio, trabaja", "Mi tio trabaja", tipo="puntuacion", tema="coma")
        self.assertTrue(flujo.correccion_escrita(err, "Mi tío trabaja en una panadería"))
        self.assertTrue(flujo.correccion_escrita(err, "MI TÍO trabaja en una panadería"))
        self.assertFalse(flujo.correccion_escrita(err, "Mi tío, trabaja en una panadería"))

    def test_error_de_coma_sin_tipo_puntuacion_explicito_tambien_ignora_tildes(self):
        err = _err("tio, trabaja", "tio trabaja", tipo="otro", tema="coma")
        self.assertTrue(flujo.correccion_escrita(err, "Mi tío trabaja en una panadería del centro."))
        self.assertFalse(flujo.correccion_escrita(err, "Mi tío, trabaja en una panadería del centro."))

    def test_error_de_tilde_si_sigue_exigiendo_tilde(self):
        err = _err("tio", "tío", tipo="tilde", tema="acentuacion")
        self.assertFalse(flujo.correccion_escrita(err, "Mi tio trabaja en una panadería"))
        self.assertTrue(flujo.correccion_escrita(err, "Mi tío trabaja en una panadería"))


class Fila3UnionDeLecturas(unittest.TestCase):
    """Fila 3: dos propuestas que cambian el mismo sitio son un error; dos errores distintos siguen siendo dos."""

    def test_entre_pasadas_une_mismo_sitio_con_recortes_distintos(self):
        casos = [
            ("Los alumnos, llegaron temprano al museo.",
             [{"tema": "coma", "tipo": "puntuacion", "fragmento": "Los alumnos, llegaron", "correccion": "Los alumnos llegaron"}],
             [{"tema": "coma", "tipo": "puntuacion", "fragmento": "alumnos, llegaron temprano", "correccion": "alumnos llegaron temprano"}]),
            ("Una vecina se sienta detrás mío en la misa.",
             [{"tema": "adverbio", "tipo": "otro", "fragmento": "detrás mío en", "correccion": "detrás de mí en"}],
             [{"tema": "adverbio", "tipo": "otro", "fragmento": "detrás mío", "correccion": "detrás de mí"}]),
            ("Mi abuela piensa de que el campo es más sano.",
             [{"tema": "nexos", "tipo": "otro", "fragmento": "piensa de que el campo", "correccion": "piensa que el campo"}],
             [{"tema": "nexos", "tipo": "otro", "fragmento": "piensa de que el", "correccion": "piensa que el"}]),
        ]
        antes, orig = config.DETECCIONES_TEXTO, revision.detectar
        config.DETECCIONES_TEXTO = 2
        try:
            for texto, p1, p2 in casos:
                resp = [list(p1), list(p2)]
                revision.detectar = lambda *a, **k: resp.pop(0)
                union = revision.detectar_varias(texto, None, por_tema=True, temas=["todos"])
                self.assertEqual(len(union), 1, texto)
        finally:
            config.DETECCIONES_TEXTO, revision.detectar = antes, orig

    def test_dos_errores_distintos_en_la_misma_oracion_siguen_siendo_dos(self):
        texto = "Mi tio, trabaja en una panadería."
        p1 = [{"tema": "acentuacion", "tipo": "tilde", "fragmento": "tio", "correccion": "tío", "caso": "hiato", "regla": "x"}]
        p2 = [{"tema": "coma", "tipo": "puntuacion", "fragmento": "tio, trabaja", "correccion": "tio trabaja", "caso": "coma", "regla": "x"}]
        antes, orig = config.DETECCIONES_TEXTO, revision.detectar
        config.DETECCIONES_TEXTO = 2
        try:
            resp = [p1, p2]
            revision.detectar = lambda *a, **k: resp.pop(0)
            union = revision.detectar_varias(texto, None, por_tema=True, temas=["todos"])
            self.assertEqual(len(union), 2, union)
        finally:
            config.DETECCIONES_TEXTO, revision.detectar = antes, orig
        verificados = revision.verificar(texto, p1 + p2, por_tema=True)
        self.assertEqual(len(verificados), 2, verificados)

    def test_dentro_de_una_pasada_y_con_lo_ya_guardado(self):
        texto = "Los alumnos, llegaron temprano al museo. Mi abuela piensa de que el campo es más sano."
        duplicados = [
            {"tema": "coma", "tipo": "puntuacion", "fragmento": "Los alumnos, llegaron", "correccion": "Los alumnos llegaron",
             "caso": "coma", "regla": "x"},
            {"tema": "coma", "tipo": "puntuacion", "fragmento": "alumnos, llegaron temprano", "correccion": "alumnos llegaron temprano",
             "caso": "coma", "regla": "x"},
        ]
        self.assertEqual(len(revision.verificar(texto, duplicados, por_tema=True)), 1)
        previo = {"huella": revision.huella(texto), "por_tema": True, "elegidos": ["coma"], "detectados": ["coma"],
                  "errores": [revision.verificar(texto, duplicados[:1], por_tema=True)[0]]}
        import json as _json
        antes = config.DETECCIONES_TEXTO
        config.DETECCIONES_TEXTO = 1
        try:
            otro_tema = {**duplicados[1], "tema": "sujeto"}
            def falso(sistema, usuario, esquema=None):
                return _json.dumps({"errores": [otro_tema]})
            estado = revision.revisar_hilo([f"Revisa mi párrafo: {texto}"], {**previo, "texto": texto}, falso,
                                           por_tema=True, temas=["sujeto"])
            # Aunque otro tema proponga un recorte distinto del mismo sitio ya guardado, no se duplica.
            self.assertEqual(len(estado["errores"]), 1)
        finally:
            config.DETECCIONES_TEXTO = antes


if __name__ == "__main__":
    unittest.main(verbosity=1)

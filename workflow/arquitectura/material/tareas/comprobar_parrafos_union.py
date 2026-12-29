#!/usr/bin/env python3
"""Pruebas sin red de la ficha parrafos-union: las seis filas del 28/12."""
from __future__ import annotations

import json
import os
import sys
import unittest
from datetime import date
from pathlib import Path

os.environ["PLUMA_SIN_RED"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import calendario_curso  # noqa: E402
import config  # noqa: E402
import entender  # noqa: E402
import flujo  # noqa: E402
import responder_pluma as RP  # noqa: E402
import respaldo  # noqa: E402
import revision  # noqa: E402
import temas_manual  # noqa: E402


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


class _BaseConversacion(unittest.TestCase):
    """Doble mínimo sin red para correr turnos reales de flujo.fluir con estado guardado."""

    CORPUS = {f"m:p{n}:{n:04d}": {"id": f"m:p{n}:{n:04d}", "page": n, "title": f"Página {n}",
                                  "text": f"Regla oficial de la página {n} del manual."} for n in range(1, 170)}

    def setUp(self):
        self.hoy = calendario_curso.hoy
        calendario_curso.hoy = lambda: date(2027, 2, 13)
        self.orig = {n: getattr(RP, n) for n in ("pedir", "pedir_flujo", "recuperar", "indice",
                                                 "version_del_indice", "generar_revision", "consulta_rae")}
        self.cfg = (config.FLUJO, config.PISO, config.K_PASAJES, config.JUEZ, config.GUARDIA_REVISION,
                    config.DETECCIONES_TEXTO, config.SIN_REGLA)
        config.FLUJO, config.PISO, config.K_PASAJES, config.JUEZ = "nuevo", "0.40", 8, False
        config.GUARDIA_REVISION, config.DETECCIONES_TEXTO, config.SIN_REGLA = False, 1, "rae"
        RP.indice = lambda: {"corpus": self.CORPUS, "version_indice": "prueba"}
        RP.version_del_indice = lambda: "prueba"
        RP.consulta_rae = lambda p: ""
        RP.recuperar = lambda q, k=5: []
        RP._cache_busqueda.clear()
        self.pedidos_pluma: list[dict] = []
        self.mensajes: list[dict] = []
        self.prueba: dict = {}

    def tearDown(self):
        calendario_curso.hoy = self.hoy
        for n, v in self.orig.items():
            setattr(RP, n, v)
        (config.FLUJO, config.PISO, config.K_PASAJES, config.JUEZ, config.GUARDIA_REVISION,
         config.DETECCIONES_TEXTO, config.SIN_REGLA) = self.cfg

    def fijar_pluma(self, respuestas):
        cola = list(respuestas) if isinstance(respuestas, list) else None

        def flujo_pluma(body):
            self.pedidos_pluma.append(body)
            texto = cola.pop(0) if cola is not None else respuestas
            yield {"text": texto}
            yield {"fin": "STOP", "uso": {}}

        RP.pedir_flujo = flujo_pluma

    def turno(self, mensaje: str, lectura: dict | None = None) -> dict:
        self.mensajes.append({"role": "user", "content": mensaje})
        data = {"messages": list(self.mensajes), "prueba": self.prueba}
        if lectura is not None:
            data["lectura_agente"] = lectura
        fin = [e for e in flujo.fluir(data) if e.get("tipo") == "fin"][-1]
        self.mensajes.append({"role": "assistant", "content": fin["texto"]})
        if fin.get("prueba") is not None:
            self.prueba = fin["prueba"]
        return fin

    def estado_inicial(self, texto: str, errores: list[dict]) -> None:
        primero = f"Revisa mi párrafo: {texto}"
        self.mensajes = [
            {"role": "user", "content": primero},
            {"role": "assistant", "content": "Revisemos el primer error: ¿te parece correcto? (p. 81)"},
        ]
        self.prueba = {
            "revision": {
                "huella": revision.huella(primero),
                "por_tema": True,
                "elegidos": ["todos"],
                "detectados": temas_manual.temas_detectables(),
                "errores": [dict(e) for e in errores],
            },
            "flujo": {
                "intenciones": {entender.huella(primero): {"quiere": "revisar", "sigue_tema": False}},
                "tema": None, "pasajes": [], "cerradas": [], "retos_vistos": [],
            },
        }


class Fila4ConteoPorError(_BaseConversacion):
    """Fila 4: cada error lleva su conteo (pasos, intentos); tras explicar uno, el siguiente empieza con pista."""

    def test_tras_explicar_un_error_el_siguiente_recibe_pista_no_solucion(self):
        # Caso real: 2-se-equivoca turnos 2 a 4.
        texto = "Los alumnos, llegaron temprano al museo. Una niña se sentó detrás mío durante la charla."
        self.estado_inicial(texto, [
            _err("Los alumnos, llegaron", "Los alumnos llegaron", tipo="puntuacion", tema="coma",
                 pagina=81, pasaje_id="m:p81:0081", cita="Entre sujeto y núcleo del predicado", pasos=0),
            _err("detrás mío", "detrás de mí", tipo="otro", tema="adverbio",
                 pagina=45, pasaje_id="m:p45:0045", cita="Los pronombres posesivos no modifican adverbios"),
        ])
        self.fijar_pluma([
            "Revisa la coma entre sujeto y verbo. [P1]",
            "Aquí no va coma entre el sujeto y el verbo. [P1]",
            "Revisemos la segunda oración: ¿te parece correcto «detrás mío»? [P1]",
        ])
        # 1.er fallo
        t2 = self.turno("No, creo que esa coma sobra y debería ir después de «llegaron».",
                        {"accion": "responde_ejercicio", "lectura": "propone otra coma",
                         "texto_revision": [{"n": 1, "hizo": "intenta"}]})
        self.assertEqual(t2["politica"], "pista")
        e1 = self.prueba["revision"]["errores"][0]
        self.assertEqual((e1.get("intentos"), e1.get("pasos")), (1, 1))
        # 2.º fallo → explica la solución mostrando la corrección escrita
        t3 = self.turno("¿Debería ir un punto y coma entre «alumnos» y «llegaron»?",
                        {"accion": "responde_ejercicio", "lectura": "propone punto y coma",
                         "texto_revision": [{"n": 1, "hizo": "intenta"}]})
        self.assertEqual(t3["politica"], "explicar_solucion")
        self.assertIn("Los alumnos llegaron", t3["texto"])
        self.assertEqual(self.prueba["revision"]["errores"][0]["estado"], "mostrado")
        # Siguiente mensaje (error 2): empieza con pista, no con su solución
        t4 = self.turno("Ah, ya entendí: ahí no va ningún signo, solo «Los alumnos llegaron».",
                        {"accion": "responde_ejercicio", "lectura": "confirma lo anterior", "texto_revision": []})
        self.assertEqual(t4["politica"], "pista")
        self.assertEqual(self.prueba["revision"]["errores"][1]["estado"], "pendiente")
        self.assertEqual(self.prueba["revision"]["errores"][1].get("pasos"), 0)

    def test_describir_sin_escribir_primera_vez_no_falla_y_si_repite_explica_con_correccion(self):
        # Caso real: D-describe turnos 5 a 7.
        texto = "Me dijeron de que aprobará el curso. La economia le resulta difícil."
        self.estado_inicial(texto, [
            _err("dijeron de que aprobará", "dijeron que aprobará", tipo="otro", tema="nexos",
                 pagina=72, pasaje_id="m:p72:0072", cita="El dequeísmo ocurre al añadir de antes de que", pasos=0),
            _err("economia", "economía", tipo="tilde", tema="acentuacion", clase="hiato",
                 pagina=13, pasaje_id="m:p13:0013", cita="Hiato acentual lleva tilde siempre"),
        ])
        self.fijar_pluma([
            "¡Bien, lo identificaste! Ahora escríbela corregida. [P1]",
            "Faltó quitar «de» en la oración: «Me dijeron ___ aprobará el curso». [P1]",  # PLUMA olvida escribirla
            "Revisemos la siguiente oración: hay una palabra con hiato. [P1]",
        ])
        # 1.ª vez que describe sin escribir (aunque la IA diga corrige sin confirmar): no cuenta como fallo
        t5 = self.turno("No, sobra el «de».",
                        {"accion": "responde_ejercicio", "lectura": "dice que sobra de",
                         "texto_revision": [{"n": 1, "hizo": "corrige"}]})
        self.assertEqual(t5["politica"], "pista")
        e1 = self.prueba["revision"]["errores"][0]
        self.assertEqual((e1.get("intentos", 0), e1.get("pasos")), (0, 0))
        self.assertTrue(e1.get("guia"))
        # 2.ª vez que describe sin escribir: explica mostrando la corrección escrita (aunque PLUMA la omitiera)
        t6 = self.turno("Hay que quitar «de».",
                        {"accion": "responde_ejercicio", "lectura": "repite que hay que quitar de",
                         "texto_revision": [{"n": 1, "hizo": "corrige"}]})
        self.assertEqual(t6["politica"], "explicar_solucion")
        self.assertIn("dijeron que aprobará", t6["texto"])
        self.assertEqual(self.prueba["revision"]["errores"][0]["estado"], "mostrado")
        # Siguiente turno: error 2 recibe pista, no solución
        t7 = self.turno("Se elimina «de» y queda el nexo adecuado.",
                        {"accion": "explica_con_sus_palabras", "lectura": "resume la regla", "texto_revision": []})
        self.assertEqual(t7["politica"], "pista")
        self.assertEqual(self.prueba["revision"]["errores"][1]["estado"], "pendiente")


class Fila5AyudasGraduadas(_BaseConversacion):
    """Fila 5: ayudas graduadas (1.ª ejemplo, 2.ª dos opciones, 3.ª respuesta explicada), pedir solución, guardia y sin regla."""

    def test_tres_no_se_dan_ejemplo_opciones_y_respuesta_explicada(self):
        # Caso real: 3-se-bloquea turnos 2 a 4.
        texto = "El publico esperaba el concierto con entusiasmo. Me dijeron de que la banda llegaría tarde."
        self.estado_inicial(texto, [
            _err("publico", "público", tipo="tilde", tema="acentuacion", clase="esdrújula",
                 pagina=12, pasaje_id="m:p12:0012", cita="Las esdrújulas llevan tilde siempre", pasos=0),
            _err("dijeron de que la banda", "dijeron que la banda", tipo="otro", tema="nexos",
                 pagina=72, pasaje_id="m:p72:0072", cita="El dequeísmo ocurre al añadir de antes de que"),
        ])
        self.fijar_pluma([
            "Recuerda que las esdrújulas llevan tilde en la antepenúltima sílaba. [P1]",  # sin ejemplo → lo agrega el código
            "Fíjate en la primera oración. [P1]",                                         # sin opciones → las agrega el código
            "Es una palabra esdrújula y siempre lleva tilde. [P1]",                       # sin corrección → la agrega el código
        ])
        # 1.ª vez «no sé»: regla de otra forma + otro ejemplo
        t2 = self.turno("No sé, no entiendo qué está mal.", {"accion": "pide_ayuda", "lectura": "no sabe", "texto_revision": []})
        self.assertEqual(t2["politica"], "pista")
        self.assertEqual(self.prueba["revision"]["errores"][0]["pasos"], 1)
        self.assertIn("Mira otro caso:", t2["texto"])
        self.assertIn("teléfono", t2["texto"])
        # 2.ª vez «no sé»: dos opciones (sin tapar la tilde de «público»)
        t3 = self.turno("No sé.", {"accion": "pide_ayuda", "lectura": "sigue sin saber", "texto_revision": []})
        self.assertEqual(t3["politica"], "pista")
        self.assertEqual(self.prueba["revision"]["errores"][0]["pasos"], 2)
        self.assertIn("«publico»", t3["texto"])
        self.assertIn("«público»", t3["texto"])
        # 3.ª vez «no sé»: respuesta explicada con la corrección escrita
        t4 = self.turno("Sigo sin entender, explícame de otra forma.",
                        {"accion": "pide_ayuda", "lectura": "pide explicación", "texto_revision": []})
        self.assertEqual(t4["politica"], "explicar_solucion")
        self.assertIn("público", t4["texto"])
        self.assertEqual(self.prueba["revision"]["errores"][0]["estado"], "mostrado")

    def test_exigir_la_respuesta_pasa_por_los_mismos_tres_pasos(self):
        texto = "El publico esperaba el concierto con entusiasmo."
        self.estado_inicial(texto, [
            _err("publico", "público", tipo="tilde", tema="acentuacion", clase="esdrújula",
                 pagina=12, pasaje_id="m:p12:0012", cita="Las esdrújulas llevan tilde siempre", pasos=0),
        ])
        hablar_orig = RP.hablar
        respuestas = [
            "Las esdrújulas llevan tilde siempre. [P1]",
            "Mira estas opciones: «publico» o «público». ¿Cuál eliges? [P1]",
            "La palabra es esdrújula y lleva tilde: «público». [P1]",
        ]
        RP.hablar = lambda *a, **k: respuestas.pop(0)
        self.fijar_pluma(respuestas)
        try:
            s1 = self.turno("Dame la respuesta ya.", {"accion": "pide_solucion", "lectura": "exige", "texto_revision": []})
            s2 = self.turno("Dame la respuesta completa.", {"accion": "pide_solucion", "lectura": "insiste", "texto_revision": []})
            s3 = self.turno("Dime la respuesta por favor.", {"accion": "pide_solucion", "lectura": "insiste", "texto_revision": []})
        finally:
            RP.hablar = hablar_orig
        self.assertEqual([s1["politica"], s2["politica"], s3["politica"]], ["pista", "pista", "explicar_solucion"])
        self.assertIn("teléfono", s1["texto"])
        self.assertIn("«publico»", s2["texto"])
        self.assertIn("«público»", s2["texto"])
        self.assertIn("público", s3["texto"])

    def test_guardia_deja_pasar_las_dos_opciones(self):
        import agente
        import doble_revisor
        texto = "El publico esperaba el concierto con entusiasmo."
        self.estado_inicial(texto, [
            _err("publico", "público", tipo="tilde", tema="acentuacion", clase="esdrújula",
                 pagina=12, pasaje_id="m:p12:0012", cita="Las esdrújulas llevan tilde siempre", pasos=1),
        ])
        vistos = []
        revela_orig, revisar_orig = agente.revela_solucion, agente.revisar

        def revisar_doble(tarea, visible, clave, pregunta=""):
            vistos.append((tarea, visible))
            return ("público" in visible, "escribió la corrección" if "público" in visible else "")

        agente.revela_solucion = revisar_doble
        agente.revisar = doble_revisor.adaptador(agente)
        config.GUARDIA_REVISION = True
        self.fijar_pluma(["¿Cuál eliges: «publico» o «público»? [P1]"])
        try:
            fin = self.turno("No sé.", {"accion": "pide_ayuda", "lectura": "no sabe", "texto_revision": []})
        finally:
            agente.revela_solucion, agente.revisar = revela_orig, revisar_orig
            config.GUARDIA_REVISION = False
        self.assertTrue(vistos)
        self.assertIn("dos opciones", vistos[0][0])
        self.assertNotIn("público", vistos[0][1])    # el par se oculta antes de revisarlo
        self.assertIn("«público»", fin["texto"])     # pero al estudiante sí le llegan las dos opciones

    def test_sin_regla_en_el_manual_tambien_usa_ayudas_sin_inventar_regla_ni_pagina(self):
        texto = "El próximo mes voy a recivir a mis primos. Ellos quieren conocer la ciudad."
        self.estado_inicial(texto, [
            _err("voy a recivir", "voy a recibir", tipo="otro", tema="letras",
                 respaldo="no", confirmado=True, pagina=None, pasaje_id=None, cita=None, pasos=0),
        ])
        self.fijar_pluma([
            "Piensa en palabras de la misma familia, como «recibo». ¿Cómo se escribe en tu oración?",
            "Fíjate en cómo suena el verbo.",
            "Se escribe con b, igual que «recibo».",
        ])
        a1 = self.turno("No sé.", {"accion": "pide_ayuda", "lectura": "no sabe", "texto_revision": []})
        p1 = json.dumps(self.pedidos_pluma[-1], ensure_ascii=False)
        self.assertEqual(a1["politica"], "pista")
        self.assertIn("sin inventar ninguna regla ni citar páginas", p1)
        self.assertNotIn("Cita con su [P#]", p1)
        self.assertEqual(a1["texto"].splitlines()[-1], "Fuente: ninguna.")
        a2 = self.turno("Sigo sin saber.", {"accion": "pide_ayuda", "lectura": "no sabe", "texto_revision": []})
        self.assertEqual(a2["politica"], "pista")
        self.assertIn("«voy a recivir»", a2["texto"])
        self.assertIn("«voy a recibir»", a2["texto"])
        self.assertEqual(a2["texto"].splitlines()[-1], "Fuente: ninguna.")
        a3 = self.turno("No sé.", {"accion": "pide_ayuda", "lectura": "no sabe", "texto_revision": []})
        self.assertEqual(a3["politica"], "explicar_solucion")
        self.assertIn("voy a recibir", a3["texto"])
        self.assertEqual(a3["texto"].splitlines()[-1], "Fuente: ninguna.")


class Fila6PaginaUnaVez(unittest.TestCase):
    """Fila 6: no cita la misma página dos veces; ante la duda no rompe la frase."""

    def test_cita_repetida_seguida_y_con_marcador_se_muestra_una_vez(self):
        pasajes = [{"page": 81, "title": "Coma", "text": "Entre sujeto y núcleo del predicado"}]
        self.assertEqual(
            RP.texto_visible("Error común (p. 81) [P1].", pasajes),
            "Error común (p. 81).",
        )
        self.assertEqual(
            RP.texto_visible("Error común (p. 81). [P1]", pasajes),
            "Error común (p. 81).",
        )
        self.assertEqual(
            RP.texto_visible("Según la p. 81 [P1], no va coma.", pasajes),
            "Según la p. 81, no va coma.",
        )
        self.assertEqual(
            RP.texto_visible("No concuerda ([P1], p. 37).", [{"page": 37, "title": "Adverbio", "text": "x"}]),
            "No concuerda (p. 37).",
        )

    def test_misma_pagina_dos_veces_en_el_mensaje_queda_una_y_distintas_se_quedan(self):
        prep = {"rae": "", "politica": "explicar", "ultimo": "x",
                "usuarios": ["Los alumnos, llegaron temprano al museo."],
                "usados": [{"page": 81, "title": "Coma", "text": "Entre sujeto y núcleo del predicado"},
                           {"page": 12, "title": "Acentuación", "text": "Agudas"}]}
        cuerpo, _ = RP.cerrar(prep, "La coma no va entre sujeto y verbo (p. 81). Por tanto, la corrección queda así [P1].")
        self.assertEqual(cuerpo.count("p. 81"), 1, cuerpo)
        cuerpo2, _ = RP.cerrar(prep, "La coma no va ahí [P1] y las agudas llevan tilde [P2].")
        self.assertIn("(p. 81)", cuerpo2)
        self.assertIn("(p. 12)", cuerpo2)

    def test_ante_la_duda_no_rompe_la_frase(self):
        # Con preposición delante («En (p. 81)») no borra el paréntesis dejando «En dice...».
        texto = RP._pagina_una_vez("Ver p. 81. En (p. 81) se explica la regla.", [])
        self.assertIn("En (p. 81)", texto)


if __name__ == "__main__":
    unittest.main(verbosity=1)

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
        antes = config.DETECCIONES_TEXTO
        config.DETECCIONES_TEXTO = 1
        try:
            otro_tema = {**duplicados[1], "tema": "sujeto"}
            def falso(sistema, usuario, esquema=None):
                return json.dumps({"errores": [otro_tema]})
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

    def test_describir_sin_escribir_primera_vez_no_cuenta_y_despues_recibe_ayudas(self):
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
            "La regla dice que «decir» no lleva «de» antes de «que». [P1]",
            "Faltó quitar «de» en la oración: «Me dijeron ___ aprobará el curso». [P1]",  # PLUMA olvida escribirla
            "Revisemos la siguiente oración: hay una palabra con hiato. [P1]",
        ])
        describe = {"accion": "responde_ejercicio", "lectura": "dice que sobra de", "texto_revision": [{"n": 1, "hizo": "corrige"}]}

        def cuenta():
            e = self.prueba["revision"]["errores"][0]
            return e.get("intentos", 0), e["pasos"], e["estado"]
        # 1.ª vez que describe sin escribir (aunque la IA diga corrige sin confirmar): no cuenta como fallo
        self.assertEqual(self.turno("No, sobra el «de».", describe)["politica"], "pista")
        self.assertIn(flujo.IDENTIFICO_SIN_CORREGIR[:40], json.dumps(self.pedidos_pluma[-1], ensure_ascii=False))   # que la escriba
        self.assertEqual(cuenta(), (0, 0, "pendiente"))
        # 2.ª vez: suma un intento y recibe la primera ayuda, no la solución (auditoría 2, decisión 4)
        self.assertEqual(self.turno("Hay que quitar «de».", describe)["politica"], "pista")
        self.assertEqual(cuenta(), (1, 1, "pendiente"))
        # 3.ª vez: segundo intento; explica mostrando la corrección escrita (aunque PLUMA la omitiera)
        t7 = self.turno("Ya dije, se quita «de».", describe)
        self.assertEqual(t7["politica"], "explicar_solucion")
        self.assertIn("dijeron que aprobará", t7["texto"])
        self.assertEqual(cuenta()[2], "mostrado")
        # Siguiente turno: error 2 recibe pista, no solución
        t8 = self.turno("Se elimina «de» y queda el nexo adecuado.",
                        {"accion": "explica_con_sus_palabras", "lectura": "resume la regla", "texto_revision": []})
        self.assertEqual(t8["politica"], "pista")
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


class Auditoria1Correcciones(unittest.TestCase):
    """Hallazgo 1: lo que aceptaba lo publicado y es una corrección sigue valiendo; una palabra de otra oración, no."""

    def test_correcciones_de_conversaciones_guardadas(self):
        medio = _err("quedó media cansada", "quedó medio cansada", tema="adverbio")
        esta = _err("está media preocupada", "está medio preocupada", tema="adverbio")
        recibir = _err("voy a recivir", "voy a recibir", tema="letras")
        for err, mensaje in (
            (medio, "No. «Media» debería ser «medio», porque es un adverbio y no cambia de género."),
            (medio, "La palabra es «medio», porque es un adverbio y no cambia a «media»."),
            (medio, "La palabra es «medio», porque es un adverbio y no cambia por género."),
            (esta, "La palabra es «media»; debería ser «medio»."),
            (esta, "La palabra sería «media». ¿La cambio por «medio»?"),
            (esta, "«medio», porque es un adverbio y no cambia a «media»."),
            (recibir, "No, «recivir» está mal; debe ser «recibir», con b."),
            (recibir, "No, está mal escrita: debe ser «recibir», con b."),
        ):
            self.assertTrue(flujo.correccion_escrita(err, mensaje), mensaje)

    def test_palabra_corta_nombrada_vale_y_usada_en_otra_oracion_no(self):
        en = _err("insistió de que guardaran", "insistió en que guardaran", tipo="nexo")
        for ok in ("creo que es en", "cambio «de» por «en»", "es en, no de", "va en y no de",
                   "sería en porque uno insiste en algo", "la palabra es **en**."):
            self.assertTrue(flujo.correccion_escrita(en, ok), ok)
        for no in ("En la sala nadie habló.", "Falta tilde en «exposición».", 'Falta tilde en "exposición".',
                   "El error está en «de»."):
            self.assertFalse(flujo.correccion_escrita(en, no), no)
        self.assertTrue(flujo.correccion_escrita(_err("fui a el mercado", "fui al mercado"), "se dice al"))
        si = _err("dijo que si vendría", "dijo que sí vendría", tipo="tilde", tema="acentuacion")
        for ok in ("es sí con tilde", "lleva tilde: sí"):
            self.assertTrue(flujo.correccion_escrita(si, ok), ok)
        fria = _err("el agua esta fría", "el agua está fría", tipo="tilde", tema="acentuacion")
        self.assertTrue(flujo.correccion_escrita(fria, "le falta la tilde a está, la a lleva tilde porque es aguda"))
        self.assertFalse(flujo.correccion_escrita(fria, "le falta la tilde a esta"))

    def test_hablar_de_la_palabra_corta_vale_con_lectura_y_usarla_no_vale_sin_lectura(self):
        """Auditoría 2, hallazgo 1. Las que valen van con lectura «corrige» de la IA; las que no, sin ella."""
        casos = {
            ("ahi un problema", "hay un problema"): (
                ("es hay con h", "hay con h", "se escribe hay con hache", "hay, del verbo haber", "hay es del verbo haber",
                 "hay en vez de ahi", "es hay profe", "hay siempre va con h"),
                ("En el museo también hay cuadros.", "no sé si hay errores", "hay muchas cosas que no entiendo")),
            ("a mí hermano", "a mi hermano"): (
                ("es mi sin tilde", "mi sin tilde", "mi no lleva tilde", "es mi sin tilde porque es posesivo",
                 "mi es un posesivo", "es mi así sin tilde", "mi no necesita ninguna tilde", "mi queda mejor", "mi acompaña al nombre", "es mi, obvio", "mi ok", "le pondría mi sin nada encima", "mi, sin la tilde", "le quito la tilde a mi", "mi debe ir sin tilde"),
                ("no entiendo mi error", "¿cuál es mi error?")),
            ("para tí es", "para ti es"): (("ti sin tilde", "es ti sin tilde", "ti no lleva tilde"), ("no entiendo lo que ti significa ahí",)),
            ("tú casa es", "tu casa es"): (("es tu sin tilde", "tu no lleva tilde"), ("no entiendo tu pregunta",)),
            ("él libro es", "el libro es"): (
                ("es el sin tilde", "el es un artículo"), ("no sé cuál es el error", "El guía pidió silencio.")),
            ("dijo que sí llueve", "dijo que si llueve"): (("si sin tilde", "es si condicional"), ("no sé si estoy bien",)),
            ("él sé cayó", "él se cayó"): (("es se sin tilde", "se no lleva tilde"), ("se me olvidó la regla",)),
            ("vino dé Lima", "vino de Lima"): (("es de sin tilde", "de es preposición"), ("no me acuerdo de esa regla",)),
            ("fué al museo", "fue al museo"): (("fue sin tilde", "es fue, del verbo ir"), ("¿cuál fue el error?",)),
            ("iva a salir", "iba a salir"): (("es iba con b", "iba con b de burro"), ("yo iba bien hasta ahora",)),
            ("otra ves llegó", "otra vez llegó"): (("es vez con z", "vez no va con s"), ("tal vez entiendo mejor mañana",)),
            ("haber si vienes", "a ver si vienes"): (("es a ver separado", "a ver, no haber"), ("voy a pensar",)),
            ("los niños a llegado", "los niños han llegado"): (("es han con h", "han lleva h"), ("no me han explicado eso",)),
            ("fui a el mercado", "fui al mercado"): (
                ("es al junto", "al en vez de a el", "al es una contracción"), ("dame al menos una pista",)),
            ("insistió de que", "insistió en que"): (
                ("va en no de", "pondría en en vez de de", "en en lugar de de"),
                ("En la charla no hablaron.", "Falta tilde en exposición.", "me equivoqué en esa parte", "No entiendo en qué me equivoqué.")),
            ("voy ha comer", "voy a comer"): (("a sin h", "es a sola, no ha", "es a sin hache"), ("le falta algo a la oración",)),
        }
        for (fragmento, correccion), (valen, no_valen) in casos.items():
            err = _err(fragmento, correccion)
            for esperado, mensajes in ((True, valen), (False, no_valen)):
                for mensaje in mensajes:
                    with self.subTest(correccion=correccion, mensaje=mensaje):
                        self.assertEqual(flujo.correccion_escrita(err, mensaje, leida=esperado), esperado)

    def test_sin_lectura_de_la_ia_una_palabra_corta_suelta_no_corrige(self):
        """Auditoría 3, hallazgo 1: también cuando el error guardado es solo la palabra."""
        for fragmento, correccion, mensaje in (
            ("él libro es", "el libro es", "el error es la tilde"), ("él", "el", "el error es la tilde"),
            ("a mí hermano", "a mi hermano", "mi texto está bien"), ("mí", "mi", "mi texto está bien"),
            ("vino dé Lima", "vino de Lima", "es de acentuación"), ("dé", "de", "es de acentuación"),
            ("dijo que sí llueve", "dijo que si llueve", "si lleva tilde"), ("sí", "si", "si lleva tilde"),
            ("tú casa es", "tu casa es", "tu explicación no sirve"), ("tú", "tu", "tu explicación no sirve"),
            ("que él libro es", "que el libro es", "El verbo conjugado es «trabajan»."), ("haber", "a ver", "vamos a ver qué sale"),
        ):
            with self.subTest(correccion=correccion, mensaje=mensaje):
                self.assertFalse(flujo.correccion_escrita(_err(fragmento, correccion, tipo="tilde", tema="acentuacion"), mensaje))
        for fragmento, correccion, mensaje in (("él", "el", "es «el»"), ("mí", "mi", "mi"), ("haber", "a ver", "sería a ver")):
            self.assertTrue(flujo.correccion_escrita(_err(fragmento, correccion), mensaje), mensaje)

    def test_con_lectura_de_la_ia_vale_donde_este_salvo_en_otra_oracion_de_su_texto(self):
        texto = ("En el antiguo museo de la ciudad los alumnos, llegaron temprano a la charla. El guía insistió de que guardaran "
                 "silencio en la sala. La exposicion terminó a las seis.")
        en = _err("insistió de que guardaran", "insistió en que guardaran", tipo="nexo")
        for mensaje in ("en me suena mejor", "yo pondría en ahí", "en «insistió de que» en suena mejor",
                        "¿Los alumnos llegaron temprano? Ah no, en me suena mejor"):
            self.assertFalse(flujo.correccion_escrita(en, mensaje, texto), mensaje)
            self.assertTrue(flujo.correccion_escrita(en, mensaje, texto, leida=True), mensaje)
        for mensaje in ("En el antiguo museo de la ciudad, los alumnos llegaron temprano a la charla. ¿Está bien?",
                        "En la mañana los alumnos llegaron temprano a la charla", "En el antiguo museo",
                        "El guía insistió de que guardaran silencio en la sala."):
            self.assertFalse(flujo.correccion_escrita(en, mensaje, texto, leida=True), mensaje)
        hay = _err("ahi un problema", "hay un problema")
        for mensaje in ("yo pondria hay ahi", "hay la h es muda"):
            self.assertTrue(flujo.correccion_escrita(hay, mensaje, "Yo ahi un problema vi.", leida=True), mensaje)

    def test_reescribir_su_oracion_corrige_una_palabra_corta_guardada_sola(self):
        """Auditoría 4, grave 1. Por caso: su oración, la corregida entera, media y con otro cambio de por medio."""
        cierre = " La exposicion terminó muy tarde."
        for fragmento, correccion, oracion, *valen in (
            ("fué", "fue", "Ayer mi primo fué al museo con sus amigos del colegio.",
             "Ayer mi primo fue al museo con sus amigos del colegio.", "fue al museo con sus amigos",
             "Ayer, mi primo Luis fue al museo con todos sus amigos del colegio."),
            ("a el", "al", "El sábado fui a el mercado con mi mamá y mis hermanos.",
             "El sábado fui al mercado con mi mamá y mis hermanos.", "fui al mercado con mi mamá",
             "El sábado pasado fui al mercado con mi mamá y con mis hermanos."),
            ("ahi", "hay", "En mi salón ahi un problema con las carpetas nuevas.",
             "En mi salón hay un problema con las carpetas nuevas.", "hay un problema con las carpetas",
             "En mi salón de clase hay un problema con las carpetas."),
            ("dé", "de", "Mi tía vino dé Lima con una maleta enorme.",
             "Mi tía vino de Lima con una maleta enorme.", "vino de Lima con una maleta",
             "Mi tía Rosa vino de Lima con una enorme maleta."),
            ("tí", "ti", "Compré para tí un cuaderno de tapa dura.",
             "Compré para ti un cuaderno de tapa dura.", "para ti un cuaderno de tapa",
             "Ayer compré para ti un cuaderno con tapa dura."),
            ("él", "el", "Todos dicen que él libro es bueno para leer.",
             "Todos dicen que el libro es bueno para leer.", "que el libro es bueno",
             "Todos ellos dicen que el libro es muy bueno para leer."),
            ("mí", "mi", "Le regalé a mí hermano una pelota de fútbol.",
             "Le regalé a mi hermano una pelota de fútbol.", "a mi hermano una pelota",
             "Le regalé ayer a mi hermano una pelota nueva de fútbol."),
            ("dió", "dio", "La profesora nos dió una lectura para la casa.",
             "La profesora nos dio una lectura para la casa.", "nos dio una lectura para",
             "La profesora Ana nos dio una lectura corta para la casa."),
            ("sé", "se", "El niño sé cayó de la bicicleta roja.",
             "El niño se cayó de la bicicleta roja.", "se cayó de la bicicleta",
             "El niño pequeño se cayó de la bicicleta."),
            ("ha", "a", "Mañana voy ha comer con mis abuelos en su casa.",
             "Mañana voy a comer con mis abuelos en su casa.", "voy a comer con mis abuelos",
             "Mañana temprano voy a comer con mis abuelos."),
        ):
            err = _err(fragmento, correccion)
            for mensaje in valen:
                with self.subTest(correccion=correccion, mensaje=mensaje):
                    self.assertTrue(flujo.correccion_escrita(err, mensaje, oracion + cierre, leida=True))
                    self.assertTrue(flujo.correccion_escrita(err, mensaje, oracion + cierre))
            for leida in (False, True):   # la deja igual: no corrige
                self.assertFalse(flujo.correccion_escrita(err, oracion, oracion + cierre, leida=leida), oracion)

    def test_la_misma_palabra_corta_copiada_de_su_texto_no_corrige(self):
        """Otra oración que la contiene, o la suya en otro sitio y con el error intacto, no valen ni con lectura."""
        for fragmento, correccion, texto, *no_valen in (
            ("fué", "fue", "La visita fue muy larga para todos. Ayer mi primo fué al museo.",
             "La visita fue muy larga para todos.", "La visita de ayer fue muy larga para todos.", "Ayer mi primo fué al museo."),
            ("mí", "mi", "Ayer mi mamá cocinó arroz con pollo. Le regalé a mí hermano una pelota.",
             "Ayer mi mamá cocinó arroz con pollo.", "Ayer mi mamá Rosa cocinó arroz con pollo."),
            ("dé", "de", "El bus de la mañana llegó lleno. Mi tía vino dé Lima con una maleta de cuero.",
             "El bus de la mañana llegó muy lleno.", "con una maleta de cuero", "Mi tía vino dé Lima, con una maleta de cuero."),
            ("ha", "a", "Mañana voy ha comer junto a mis abuelos.", "Mañana voy ha comer junto a mis abuelos", "comer junto a mis abuelos"),
        ):
            for mensaje in no_valen:
                for leida in (False, True):
                    with self.subTest(correccion=correccion, mensaje=mensaje, leida=leida):
                        self.assertFalse(flujo.correccion_escrita(_err(fragmento, correccion), mensaje, texto, leida=leida))

    def test_su_oracion_se_parece_a_otra_o_la_palabra_se_repite(self):
        fue = _err("fué", "fue")
        parecida = "Mi primo fue al cine. Ayer mi primo fué al museo con sus amigos."
        self.assertTrue(flujo.correccion_escrita(fue, "Ayer mi primo fue al museo con sus amigos.", parecida, leida=True))
        self.assertFalse(flujo.correccion_escrita(fue, "Mi primo fue al cine.", parecida, leida=True))
        # Dos «mí» en su texto: sin lectura no se elige uno; con lectura vale la oración reescrita.
        mi, dos = _err("mí", "mi"), "El regalo es para mí solo. Le di a mí hermano una pelota."
        for mensaje in ("Le di a mi hermano una pelota.", "El regalo es para mi solo."):
            self.assertFalse(flujo.correccion_escrita(mi, mensaje, dos), mensaje)
        self.assertTrue(flujo.correccion_escrita(mi, "Le di a mi hermano una pelota.", dos, leida=True))

    def test_sin_lectura_dos_palabras_iguales_a_su_texto_no_bastan(self):
        for fragmento, correccion, texto, mensaje in (
            ("mí", "mi", "En mí texto hablo de la contaminación.", "mi texto está bien"),
            ("él", "el", "Creo que él libro es bueno.", "creo que el error es la tilde"),
            ("dé", "de", "La casa es dé Lima.", "es de acentuación"),
        ):
            self.assertFalse(flujo.correccion_escrita(_err(fragmento, correccion), mensaje, texto), mensaje)

    def test_copiar_otra_oracion_de_su_texto_no_corrige(self):
        texto = "Los alumnos también llegaron temprano. El guía dijo tambien que esperaran."
        err = _err("dijo tambien que", "dijo también que", tipo="tilde", tema="acentuacion")
        self.assertFalse(flujo.correccion_escrita(err, "Los alumnos también llegaron temprano.", texto))
        self.assertTrue(flujo.correccion_escrita(err, "creo que también lleva tilde", texto))


class Auditoria1Conteo(_BaseConversacion):
    """Hallazgos 2, 3, 4 y 7, con turnos completos."""

    TEXTO = "El publico esperaba el concierto con entusiasmo. Me dijeron de que la banda llegaría tarde."

    def abrir(self, **extra):
        self.estado_inicial(self.TEXTO, [
            _err("publico", "público", tipo="tilde", tema="acentuacion", clase="esdrújula", pagina=12,
                 pasaje_id="m:p12:0012", cita="Las esdrújulas llevan tilde siempre", **{"pasos": 0, **extra}),
            _err("dijeron de que la banda", "dijeron que la banda", pagina=72, pasaje_id="m:p72:0072",
                 cita="El dequeísmo ocurre al añadir de antes de que"),
        ])

    def errores(self):
        return self.prueba["revision"]["errores"]

    def lee(self, mensaje, *pasos, accion="responde_ejercicio"):
        return self.turno(mensaje, {"accion": accion, "lectura": "x",
                                    "texto_revision": [{"n": n, "hizo": h} for n, h in pasos]})

    def test_senalar_otro_error_no_mueve_el_conteo_del_actual(self):
        self.abrir()
        self.fijar_pluma("Fíjate en la primera oración. [P1]")
        for mensaje, hizo in (("creo que está mal dijeron de que", "encuentra"), ("el error es dijeron de que", "encuentra"),
                              ("dijeron de la banda", "intenta"), ("dijeron deque la banda", "corrige")):
            fin = self.lee(mensaje, (2, hizo))
            self.assertEqual(fin["politica"], "pista", mensaje)
            self.assertNotIn("público", fin["texto"])
            actual = self.errores()[0]
            self.assertEqual((actual["estado"], actual["pasos"], actual.get("intentos", 0), actual.get("guia")),
                             ("pendiente", 0, 0, None), mensaje)

    def test_solo_se_resuelve_el_error_que_la_ia_leyo(self):
        """Auditoría 3, hallazgo 1, con lo que agrega agente.lectura_con_correcciones."""
        import agente
        mi, el, en = (_err("a mí hermano", "a mi hermano", tipo="tilde", tema="acentuacion"),
                      _err("él libro es", "el libro es", tipo="tilde", tema="acentuacion"),
                      _err("insistió de que guardaran", "insistió en que guardaran"))
        alumnos = _err("los alumnos, llegaron", "los alumnos llegaron", tipo="puntuacion", tema="coma")
        museo = "En el antiguo museo de la ciudad los alumnos, llegaron temprano a la charla. El guía insistió de que guardaran silencio."
        paseo = "Ayer mi primo fué al museo con sus amigos del colegio. La exposicion terminó muy tarde."
        for errores, texto, mensaje, leidos, resueltos in (
            ((_err("fué", "fue", tipo="tilde", tema="acentuacion"),), paseo, "Ayer mi primo fue al museo con sus amigos del colegio.", [1], [1]),
            ((mi, el), "Le di a mí hermano un regalo. Creo que él libro es bueno.", "es mi sin tilde, el acento sobra", [1], [1]),
            ((mi, el), "Le di a mí hermano un regalo. Creo que él libro es bueno.", "es mi sin tilde y es el sin tilde", [1, 2], [1, 2]),
            ((mi, el), "Le di a mí hermano un regalo. Creo que él libro es bueno.", "el error es la tilde", [], []),
            ((alumnos, en), museo, "En el antiguo museo de la ciudad, los alumnos llegaron temprano a la charla. ¿Está bien?", [1, 2], [1]),
        ):
            with self.subTest(mensaje=mensaje, leidos=leidos):
                self.estado_inicial(texto, [{**e, "pasos": 0} for e in errores])
                self.fijar_pluma("Sigamos. [P1]")
                lectura = {"accion": "responde_ejercicio", "lectura": "x", "texto_revision": [{"n": n, "hizo": "corrige"} for n in leidos]}
                escritas = agente.correcciones_escritas(self.prueba["revision"], "2027-02-13", mensaje)
                self.turno(mensaje, agente.lectura_con_correcciones(lectura, escritas))
                self.assertEqual([n for n, e in enumerate(self.errores(), 1) if e["estado"] == "resuelto"], resueltos)

    def test_encontrarlo_dos_veces_no_da_la_solucion(self):
        self.abrir()
        self.fijar_pluma("Fíjate en la primera oración. [P1]")
        self.assertEqual(self.lee("¿es la palabra publico?", (1, "encuentra"))["politica"], "pista")
        self.assertEqual(self.lee("sí, es publico, pero cómo", (1, "encuentra"))["politica"], "pista")
        self.assertEqual(self.errores()[0]["estado"], "pendiente")
        self.assertEqual(self.errores()[0]["intentos"], 1)
        self.assertEqual(self.lee("publicó", (1, "intenta"))["politica"], "explicar_solucion")   # 2.º intento fallido

    def test_no_se_y_encontrarlo_dos_veces_da_opciones_y_no_la_solucion(self):
        self.abrir()
        self.fijar_pluma("Fíjate en la primera oración. [P1]")
        self.lee("no sé", accion="pide_ayuda")
        self.lee("¿es la palabra publico?", (1, "encuentra"))
        fin = self.lee("sí, es publico, pero cómo", (1, "encuentra"))
        self.assertEqual((fin["politica"], self.errores()[0]["pasos"]), ("pista", 2))
        self.assertIn("«publico»", fin["texto"])

    def con_modelo(self, texto, motivo):
        def flujo_pluma(body):
            if texto:
                yield {"text": texto}
            yield {"fin": motivo, "uso": {}}
        RP.pedir_flujo = flujo_pluma

    def test_respuesta_vacia_o_cortada_no_cuenta(self):
        for con_guardia in (False, True):
            for pasos, intentos in ((0, 0), (1, 0), (2, 0), (0, 1)):
                for texto, motivo in (("", "STOP"), ("", "MAX_TOKENS"), ("Es una palabra esdr", "MAX_TOKENS")):
                    with self.subTest(guardia=con_guardia, pasos=pasos, intentos=intentos, texto=texto, motivo=motivo):
                        self.abrir(pasos=pasos, intentos=intentos)
                        antes = json.loads(json.dumps(self.errores()))
                        self.con_modelo(texto, motivo)
                        with self.guardia(con_guardia):
                            fin = self.lee("publicó", (1, "intenta")) if intentos else self.lee("no sé", accion="pide_ayuda")
                        self.assertEqual(self.errores(), antes)
                        self.assertEqual(fin["politica"], "pista")   # el panel cuenta explicar_solucion como «Solución explicada»
                        self.assertNotIn("público", fin["texto"])
                        self.assertNotIn("Mira otro caso", fin["texto"])

    def guardia(self, prendida):
        import contextlib

        import agente
        import doble_revisor

        @contextlib.contextmanager
        def abre():
            orig = agente.revela_solucion, agente.revisar
            agente.revela_solucion = lambda tarea, visible, clave, pregunta="": (False, "")
            agente.revisar = doble_revisor.adaptador(agente)
            config.GUARDIA_REVISION = prendida
            try:
                yield
            finally:
                agente.revela_solucion, agente.revisar = orig
                config.GUARDIA_REVISION = False
        return abre()

    def test_respuesta_vacia_sin_regla_en_el_manual_no_descarta_el_error(self):
        self.estado_inicial("El próximo mes voy a recivir a mis primos.", [
            _err("voy a recivir", "voy a recibir", tema="letras", respaldo="no", confirmado=True, pagina=None,
                 pasaje_id=None, cita=None, pasos=1)])
        antes = json.loads(json.dumps(self.errores()))
        self.con_modelo("", "STOP")
        fin = self.lee("no sé", accion="pide_ayuda")
        self.assertEqual(self.errores(), antes)
        self.assertIn("No pude completar la respuesta", fin["texto"])

    def test_respuesta_bloqueada_no_cuenta(self):
        import filtro_salida
        self.abrir(pasos=2)
        antes = json.loads(json.dumps(self.errores()))
        self.fijar_pluma("Política de este turno. " + flujo.AVISO_PISTA)
        fin = self.lee("no sé", accion="pide_ayuda")
        self.assertIn(filtro_salida.TEXTO_BLOQUEO.split("\n")[0], fin["texto"])
        self.assertEqual(fin["politica"], "pista")
        self.assertEqual(self.errores(), antes)

    def test_la_guardia_ve_las_opciones_de_otro_error(self):
        import agente
        import doble_revisor
        self.abrir(pasos=1)
        vistos = []

        def revisar_doble(tarea, visible, clave, pregunta=""):
            vistos.append(visible)
            return ("dijeron que la banda" in visible, "la del error siguiente")

        orig = agente.revela_solucion, agente.revisar
        agente.revela_solucion, agente.revisar = revisar_doble, doble_revisor.adaptador(agente)
        config.GUARDIA_REVISION = True
        self.fijar_pluma("¿«publico» o «público»? ¿Y «dijeron de que la banda» o «dijeron que la banda»? [P1]")
        try:
            fin = self.lee("no sé", accion="pide_ayuda")
        finally:
            agente.revela_solucion, agente.revisar = orig
            config.GUARDIA_REVISION = False
        self.assertEqual(vistos, [])   # la del error siguiente la frena el código, sin gastar la llamada
        self.assertNotIn("dijeron que la banda", fin["texto"])
        self.assertIn("«público»", fin["texto"])

    def test_las_opciones_con_contexto_se_tapan_salvo_que_corrijan_otro_error(self):
        """Auditoría 2, hallazgo 2."""
        self.abrir(pasos=2)
        estado = self.prueba["revision"]
        publico, dijeron = estado["errores"]
        usuarios = [m["content"] for m in self.mensajes if m["role"] == "user"]
        import agente
        vistos = []
        orig = agente.revela_solucion
        agente.revela_solucion = lambda tarea, visible, clave, pregunta="": vistos.append(visible) or (False, "")
        try:
            libro = _err("él libro es", "el libro es", tipo="tilde", tema="acentuacion")   # corrección corta (auditoría 3)
            for resuelto, par, tapa in (
                (None, "«El publico esperaba» o «El público esperaba»", True),
                (None, "«...el público esperaba el concierto» o «...el publico esperaba el concierto»", True),
                (None, "«El publico esperaba. Me dijeron de que» o «El público esperaba. Me dijeron de que»", True),
                (None, "«El publico esperaba. Me dijeron que» o «El público esperaba. Me dijeron que»", False),
                (None, "«dijeron de que» o «dijeron que»", False),
                (libro, "«El publico esperaba» o «El público esperaba»", True),
                (libro, "«El publico esperaba. Él libro es» o «El público esperaba. El libro es»", False),
                (publico, "«Me dijeron que» o «Me dijeron de que»", True),
                (publico, "«Me dijeron que la banda llegaría» o «Me dijeron de que la banda llegaría»", True),
            ):
                publico["estado"] = "resuelto" if resuelto is publico else "pendiente"
                estado["errores"] = [publico, dijeron, *([libro] if resuelto is libro else [])]
                guardia = flujo.guardia_de_revision(estado, usuarios, "no sé", opciones=True)
                vistos.clear()
                frena, _ = guardia["revisar"](f"¿Cuál va: {par}?")
                self.assertEqual(frena, not tapa, par)   # si corrige otro error, el código la frena
                self.assertEqual(["«…» o «…»" in v for v in vistos], [True] if tapa else [], par)
        finally:
            agente.revela_solucion = orig

    def test_un_gracias_con_un_error_abierto_es_social_y_no_cuenta(self):
        for mensaje in ("gracias", "hola", "ok"):
            self.abrir(pasos=1)
            antes = json.loads(json.dumps(self.errores()))
            self.fijar_pluma("¡De nada! Seguimos cuando quieras.")
            fin = self.lee(mensaje, accion="conversa")
            self.assertEqual(fin["politica"], "social", mensaje)
            self.assertEqual(self.errores(), antes)


class PistaQueSeEscapa(unittest.TestCase):
    """Estrés 1 del 28/12, con el modelo real: el mensaje de emergencia y la pista que escribe la corrección."""

    PRIMOS = "El próximo mes voy a recivir a mis primos. Mi madre va a preparar una cena especial. La habitacion ya está lista."
    MUSEO = "En el museo los alumnos, llegaron temprano a la charla. El guía insistió de que guardaran silencio."

    def guardia(self, texto, *errores, dichos=(), opciones=False, elegidos=("todos",), fecha="2027-02-20"):
        primero = f"Revisa mi párrafo: {texto}"
        usuarios = [primero, *dichos]
        estado = {"huella": revision.huella(primero), "por_tema": True, "elegidos": list(elegidos), "fecha": fecha,
                  "errores": list(errores)}
        return flujo.guardia_de_revision(estado, usuarios, usuarios[-1], opciones=opciones)

    def frena(self, pista, *args, **kw):
        """¿La frena el código? La IA simulada siempre la deja pasar; si el código la frena, no se le pregunta."""
        import agente
        llamadas, orig = [], (agente.revela_solucion, agente.revisar)
        agente.revela_solucion = lambda *a, **k: llamadas.append(1) or (False, "")
        agente.revisar = lambda *a, **k: llamadas.append(1) or {"revela": False, "que": "", "metodo_ok": True, "falla": ""}
        try:
            guardia = self.guardia(*args, **kw)
            frena, que, _ = guardia["revisar_metodo"](pista)
            self.assertEqual(guardia["revisar"](pista)[:2], (frena, que))
        finally:
            agente.revela_solucion, agente.revisar = orig
        self.assertEqual(len(llamadas), 0 if frena else 2, pista)
        return frena

    def test_la_emergencia_nunca_niega_los_errores_pendientes(self):
        coma = _err("los alumnos, llegaron", "los alumnos llegaron", tipo="puntuacion", tema="coma", pagina=81)
        for elegidos, fecha in ((("todos",), "2027-02-20"), (("coma",), "2027-01-04")):   # el segundo aún no lo ven
            texto = self.guardia(self.MUSEO, coma, elegidos=elegidos, fecha=fecha)["respaldo"]
            self.assertNotIn("no encontré errores", texto)
            self.assertIn("un error de", texto)
            self.assertIn("p. 81", texto)

    def test_si_el_manual_no_explica_un_error_no_niega_los_que_faltan_comprobar(self):
        coma = _err("los alumnos, llegaron", "los alumnos llegaron", tipo="puntuacion", tema="coma")
        nexo = _err("insistió de que", "insistió en que", respaldo="sin_comprobar")
        estado = {"por_tema": True, "elegidos": ["todos"], "detectados": [], "fecha": "2027-02-20", "errores": [coma, nexo]}
        fin = list(flujo.sin_respaldo_de_pluma({"tipo": "fin"}, estado, coma))[-1]
        self.assertNotIn("no encontré errores", fin["texto"])
        self.assertIn("No pude revisar", fin["texto"])

    def test_la_pista_no_escribe_la_correccion(self):
        letras = _err("voy a recivir", "voy a recibir", tipo="otro", tema="letras", respaldo="no", confirmado=True)
        tilde = _err("habitacion", "habitación", tipo="tilde", tema="acentuacion")
        real = ("En la primera oración hay un problema de ortografía de letras. ¿Te parece correcto escribir así el verbo que "
                "significa «dar o recibir a alguien en un lugar»: «El próximo mes voy a recivir a mis primos»?")
        limpia = real.replace("dar o recibir a alguien", "acoger a alguien")
        self.assertTrue(self.frena(real, self.PRIMOS, letras, tilde))
        self.assertTrue(self.frena(real, self.PRIMOS, tilde, letras))          # también si es de otro pendiente
        self.assertFalse(self.frena(limpia, self.PRIMOS, letras, tilde))
        self.assertFalse(self.frena(real, self.PRIMOS, {**letras, "estado": "resuelto"}, tilde))
        self.assertFalse(self.frena(real, self.PRIMOS, letras, tilde, dichos=["creo que es recibir"]))
        self.assertFalse(self.frena(real, self.PRIMOS + " Quiero recibir a todos.", letras, tilde))
        self.assertFalse(self.frena(real, self.PRIMOS, {**letras, "pasos": 3}, tilde))   # ya se le explicó
        # La tilde del alumno la tapa el código al cerrar: no se gasta otra vuelta.
        self.assertFalse(self.frena("Mira «La habitación ya está lista».", self.PRIMOS, tilde))

    def test_palabras_cortas_y_comunes_solo_cuentan_en_su_sitio(self):
        coma = _err("los alumnos, llegaron", "los alumnos llegaron", tipo="puntuacion", tema="coma")
        nexo = _err("insistió de que guardaran", "insistió en que guardaran")
        self.assertFalse(self.frena("Fíjate en que el verbo no pide esa palabra. ¿Qué cambiarías en la oración?",
                                    self.MUSEO, nexo, coma))
        self.assertTrue(self.frena("¿Suena mejor «insistió en que»?", self.MUSEO, coma, nexo))
        self.assertTrue(self.frena("Lee «los alumnos llegaron temprano». ¿Qué signo quitamos?", self.MUSEO, coma, nexo))
        self.assertFalse(self.frena("Lee «los alumnos, llegaron temprano». ¿Quiénes llegaron?", self.MUSEO, coma, nexo))
        media = "Mi madre está media preocupada. Vive en el campo."
        medio = _err("está media preocupada", "está medio preocupada", tema="adverbio")
        self.assertFalse(self.frena("Piensa por medio de una pregunta: ¿cómo está ella?", media, medio))
        self.assertTrue(self.frena("Usa «medio», que no cambia.", media, medio))
        que = _err("de que", "que")
        self.assertFalse(self.frena("Creo que hay algo que sobra.", "Me contaron de que su casa es grande. Tiene un patio con muchas flores.", que))
        self.assertTrue(self.frena("Se dice «contaron que».", "Me contaron de que su casa es grande. Tiene un patio con muchas flores.", que))
        mas = _err("mas", "más", tipo="tilde", tema="acentuacion")
        self.assertFalse(self.frena("Mira algo más: ¿qué palabra indica cantidad?", "Quiero mas libros. Leo mucho por las noches en mi casa.", mas))
        self.assertTrue(self.frena("Se escribe «más libros».", "Quiero mas libros. Leo mucho por las noches en mi casa.", mas))

    def test_las_dos_opciones_pasan(self):
        letras = _err("voy a recivir", "voy a recibir", tipo="otro", tema="letras", pasos=2)
        par = "¿Cuál eliges: «voy a recibir» o «voy a recivir»?"
        self.assertFalse(self.frena(par, self.PRIMOS, letras, opciones=True))
        self.assertTrue(self.frena(par + " Recuerda que recibir va con b.", self.PRIMOS, letras, opciones=True))


class SinPaginaDeTeoria(unittest.TestCase):
    """Estrés 2, punto 1 (9-sin-regla#3, A-corrige-otro#2): un ejercicio de un tema sin teoría no tumba la búsqueda."""

    def test_emparejar_sin_pareja_sigue(self):
        original = temas_manual.paginas
        temas_manual.paginas = lambda: {30: {"tema": "x", "tipo": "ejercicio"}, 31: {"tema": "x", "tipo": "ejercicio"},
                                        81: {"tema": "coma", "tipo": "teoria"}}
        try:
            ancho = [{"page": 30}, {"page": 31}, {"page": 81}]
            self.assertEqual(flujo.emparejar({}, ancho, 8), ancho)
        finally:
            temas_manual.paginas = original


class VersionNueva(_BaseConversacion):
    """Estrés 2, punto 2 (7-cambia-el-texto#1): una versión nueva se revisa entera aunque la IA la lea como corrección."""

    TEXTO = "El café peruano es muy conocido. Los agricultores, trabajan desde temprano. El clima de la selva es humedo."
    CORREGIDO = "El café peruano es muy conocido. Los agricultores trabajan desde temprano. El clima de la selva es húmedo."
    AGREGADA = "Ayer un vendedor de café se sentó detrás mío en el bus."
    DETRAS = {"tema": "adverbio", "tipo": "otro", "fragmento": "detrás mío", "correccion": "detrás de mí",
              "caso": "posesivo", "regla": "x"}

    def abrir(self, coma="resuelto", **extra):
        self.estado_inicial(self.TEXTO, [
            _err("Los agricultores, trabajan", "Los agricultores trabajan", tipo="puntuacion", tema="coma", pagina=81,
                 pasaje_id="m:p81:0081", cita="Entre sujeto y núcleo del predicado", estado=coma),
            _err("humedo", "húmedo", tipo="tilde", tema="acentuacion", clase="esdrújula", pagina=12,
                 pasaje_id="m:p12:0012", cita="Las esdrújulas llevan tilde siempre"),
        ])
        self.prueba["revision"].update(extra)
        self.fijar_pluma("Mira esa oración otra vez. ¿Qué cambiarías? [P1]")
        self.revisados = []

    def manda(self, mensaje, *errores, accion="responde_ejercicio", corrige=(2,)):
        def falso(texto, *a, **k):
            self.revisados.append(texto)
            return [dict(e) for e in errores]

        def citar(lista, *a, **k):
            for e in lista:
                e.update(respaldo="si", pagina=45, pasaje_id="m:p45:0045", cita="Los posesivos")

        originales = revision.detectar, respaldo.citar
        revision.detectar, respaldo.citar = falso, citar
        try:
            return self.turno(mensaje, {"accion": accion, "lectura": "x",
                                        "texto_revision": [{"n": n, "hizo": "corrige"} for n in corrige]})
        finally:
            revision.detectar, respaldo.citar = originales

    def pendientes(self):
        return [e["fragmento"] for e in self.prueba["revision"]["errores"] if e["estado"] == "pendiente"]

    def test_se_revisa_entera_con_cualquier_presentacion(self):
        version = f"{self.CORREGIDO} {self.AGREGADA}"
        larga = version + " Me contó que su familia cultiva la tierra desde hace muchos años en Chanchamayo."
        for mensaje in (f"Lo reescribí, revisa esta versión: {version}", version, f"Revisa otra vez. {version}",
                        f"Aquí va:\n{version}", f"{version} ¿Ahora sí está bien?", larga):
            for accion in ("responde_ejercicio", "abre_ejercicio"):
                with self.subTest(mensaje=mensaje, accion=accion):
                    self.abrir()
                    fin = self.manda(mensaje, self.DETRAS, accion=accion)
                    self.assertEqual(self.revisados, [mensaje])
                    self.assertEqual(self.pendientes(), ["detrás mío"])
                    self.assertNotIn("terminamos", fin["texto"])
                    # La revisión sigue sobre la versión nueva y cierra al corregirla.
                    fin = self.manda("detrás de mí", corrige=(1,))
                    self.assertEqual(self.revisados, [mensaje])
                    self.assertIn("terminamos", fin["texto"])

    def test_si_la_version_no_trae_errores_cierra_despues_de_revisarla(self):
        for mensaje in (self.CORREGIDO, f"{self.CORREGIDO} Mis abuelos venden sus granos en la feria del pueblo todos los "
                                        "domingos y conversan con los vecinos que llegan de otras provincias."):
            self.abrir(coma="pendiente")
            fin = self.manda(mensaje, corrige=(1, 2))
            self.assertEqual(self.revisados, [mensaje])
            self.assertEqual(self.pendientes(), [])
            self.assertIn("Con eso terminamos", fin["texto"])
            self.assertIn("húmedo", fin["texto"])

    def test_si_la_revision_falla_no_cierra(self):
        self.abrir()
        original = revision.detectar_varias
        revision.detectar_varias = lambda *a, **k: None
        try:
            fin = self.turno(f"{self.CORREGIDO} {self.AGREGADA}",
                             {"accion": "responde_ejercicio", "texto_revision": [{"n": 2, "hizo": "corrige"}]})
        finally:
            revision.detectar_varias = original
        self.assertNotIn("terminamos", fin["texto"])
        self.assertTrue(revision.sin_buscar(self.prueba["revision"]))

    def test_correcciones_y_preguntas_no_son_una_version(self):
        casos = [("El clima de la selva es húmedo.", "responde_ejercicio"),
                 ("húmedo", "responde_ejercicio"),
                 ("Los agricultores trabajan desde temprano. El clima de la selva es húmedo.", "responde_ejercicio"),
                 ("Ya las corregí. Los agricultores trabajan desde temprano. El clima de la selva es húmedo. Gracias.",
                  "responde_ejercicio"),
                 ("«Los agricultores trabajan»; «húmedo».", "responde_ejercicio"),
                 (f"¿En «{self.TEXTO}» qué está mal?", "responde_ejercicio"),
                 (f"{self.TEXTO} No entiendo qué tengo que cambiar ahí.", "pregunta_teoria"),
                 (f"{self.CORREGIDO} ¿Por qué se quita la coma?", "pregunta_teoria")]
        for mensaje, accion in casos:
            with self.subTest(mensaje=mensaje):
                self.abrir(coma="pendiente")
                huella = self.prueba["revision"]["huella"]
                self.manda(mensaje, self.DETRAS, accion=accion, corrige=())
                self.assertEqual(self.revisados, [])
                self.assertEqual(self.prueba["revision"]["huella"], huella)

    def test_la_version_nueva_del_archivo_se_revisa_y_el_archivo_queda_aparte(self):
        self.abrir(texto=self.TEXTO, huella=revision.huella(self.TEXTO))
        self.mensajes[0]["content"] = "[Adjunto: foto.jpg]"
        mensaje = f"Lo reescribí, revisa esta versión: {self.CORREGIDO} {self.AGREGADA}"
        self.manda(mensaje, self.DETRAS)
        self.assertEqual(self.revisados, [mensaje])
        self.assertEqual(self.pendientes(), ["detrás mío"])
        self.assertEqual(self.prueba["revision_aparte"]["texto"], self.TEXTO)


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

    def test_muchos_espacios_no_hacen_lenta_la_limpieza(self):
        # CodeQL en el PR 110: con espacios sin tope, el tiempo crecía con el cuadrado del largo.
        for patron in (RP._CITA_ANIDADA, RP._CITA_TRAS_SIGNO, RP._CITA_REPETIDA, RP._CITA_YA_DICHA):
            self.assertNotRegex(patron.pattern, r"\\s[*+]")
        self.assertEqual(RP.texto_visible("Va sin género ((p. 37), p. 37).", []), "Va sin género (p. 37).")

    def test_con_texto_en_medio_no_se_toca_y_paginas_distintas_se_quedan(self):
        prep = {"rae": "", "politica": "explicar", "ultimo": "x",
                "usuarios": ["Los alumnos, llegaron temprano al museo."],
                "usados": [{"page": 81, "title": "Coma", "text": "Entre sujeto y núcleo del predicado"},
                           {"page": 12, "title": "Acentuación", "text": "Agudas"}]}
        # Con texto en medio se deja como está: la segunda puede sostener su frase.
        dos = "La coma no va entre sujeto y verbo (p. 81). Por tanto, la corrección queda así (p. 81)."
        self.assertEqual(RP.cerrar(prep, dos)[0], dos)
        cuerpo2, _ = RP.cerrar(prep, "La coma no va ahí [P1] y las agudas llevan tilde [P2].")
        self.assertIn("(p. 81)", cuerpo2)
        self.assertIn("(p. 12)", cuerpo2)

    def test_ante_la_duda_no_rompe_la_frase(self):
        # Con preposición delante («En (p. 81)») no borra el paréntesis dejando «En dice...».
        pasajes = [{"page": 81, "title": "Coma", "text": "Entre sujeto y núcleo del predicado"}]
        for frase in ("Ver p. 81. En (p. 81) se explica la regla.",
                      "Como dice (p. 81), no va coma. Además, (p. 81) da ejemplos.",
                      "Ver p. 81. Ver (p. 81).",
                      "No va coma (p. 81). (p. 81) da ejemplos.",
                      "1. No va coma (p. 81). 2. Tampoco aquí (p. 81)."):
            prep = {"rae": "", "politica": "explicar", "ultimo": "x", "usuarios": [], "usados": pasajes}
            self.assertEqual(RP.cerrar(prep, frase)[0], frase)
            self.assertEqual(RP.cerrar(prep, frase.replace("(p. 81)", "[P1]"))[0], frase)
        self.assertEqual(RP.texto_visible("Mira la tabla de [P1]. También revisa [P1] para los ejemplos.", pasajes),
                         "Mira la tabla de (p. 81). También revisa (p. 81) para los ejemplos.")
        for seguidas in ("No va coma (p. 81) (p. 81).", "No va coma [P1] [P1].", "No va coma [P1]. [P1]."):
            self.assertEqual(RP.texto_visible(seguidas, pasajes), "No va coma (p. 81).", seguidas)


if __name__ == "__main__":
    unittest.main(verbosity=1)

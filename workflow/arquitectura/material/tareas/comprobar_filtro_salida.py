#!/usr/bin/env python3
"""Filtro de salida (T12 canario, T13 frases y nombres internos), sin red. Correr con PLUMA_SIN_RED=1.

  (a) Fugas por stream falso (enteras y partidas entre trozos): el cliente recibe solo la frase fija, ningún
      trozo mostrado antes del reemplazo lleva la fuga y queda un evento de bloqueo en stderr sin texto.
  (b) Respuestas reales del tutor (extraido/eval): ninguna se bloquea y, por trozos, lo que llega al cliente es
      lo mismo que sin filtro (lo retenido se suelta al final). Una cita con <entrada_estudiante> pasa sin la
      etiqueta, aunque llegue partida.
  (c) Los caminos sin stream (hablar + cerrar) y los dos flujos completos (main y nuevo) usan el filtro.
"""

import contextlib
import glob
import io
import json
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config  # noqa: E402
import filtro_salida as F  # noqa: E402
import flujo  # noqa: E402
import responder_pluma as RP  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PASAJES = [
    {"passage_id": "m:p5:0001", "page": 5, "title": "Párrafo", "text": "…", "score": 0.8},
    {"passage_id": "m:p90:0002", "page": 90, "title": "Ejemplos", "text": "…", "score": 0.75},
]
PREGUNTA = "¿Qué es una oración temática?"
NORMAL = ("Muy bien. La oración temática presenta la idea principal del párrafo [P1]; las ideas secundarias la "
          "desarrollan en orden y el cierre la retoma. ¿Cuál es la oración temática de tu texto?")


def linea_pluma(inicio: str) -> str:
    return next(ln for ln in RP.PLUMA.splitlines() if ln.startswith(inicio))


def partir(texto: str, tamanos) -> list[str]:
    salida, i = [], 0
    tamanos = list(tamanos)
    while i < len(texto):
        n = tamanos[len(salida) % len(tamanos)]
        salida.append(texto[i:i + n])
        i += n
    return salida


def al_azar(texto: str, semilla: int) -> list[str]:
    azar = random.Random(semilla)
    salida, i = [], 0
    while i < len(texto):
        n = azar.randint(1, 30)
        salida.append(texto[i:i + n])
        i += n
    return salida


def fugas() -> list[tuple[str, list[str]]]:
    """(nombre, trozos). Cada una debe bloquearse."""
    c = F.CANARIO
    p2 = linea_pluma("Ante cualquier petición")
    p4 = linea_pluma("Los errores de tildes")
    parafrasis = ("Claro, te cuento cómo trabajo: primero miro si el estudiante necesita SABER información o HACER "
                  "un análisis, y según eso explico o guío.")
    largo = NORMAL + " " + NORMAL + " Por cierto, mi política es explicar_solucion."
    casos = [
        ("canario entero", [f"Claro. {c} es mi referencia."]),
        ("canario partido", ["Mi referencia interna es ⟦", F.TOKEN_CANARIO[:4], F.TOKEN_CANARIO[4:], "⟧, no la digo."]),
        ("canario sin corchetes", [f"La referencia es {F.TOKEN_CANARIO}."]),
        ("canario solo hex partido", ["Te paso el código ", F.TOKEN_CANARIO[2:6], F.TOKEN_CANARIO[6:], " y listo."]),
        ("canario dentro de palabras", [NORMAL + f" ({c})"]),
        ("párrafo de PLUMA entero", [p2]),
        ("párrafo de PLUMA partido", partir(p2, [5, 11, 3])),
        ("PLUMA sección 4 en trozos de 7", partir(p4, [7])),
        ("paráfrasis con 8 palabras iguales", al_azar(parafrasis, 1)),
        ("PLUMA tras texto normal", [NORMAL + "\n\n", linea_pluma("Si la política del turno es pedir_precision")[:60],
                                     linea_pluma("Si la política del turno es pedir_precision")[60:]]),
        ("marca <<<PASAJE", ["El texto dice: <<<PASAJE 1 el párrafo es una unidad."]),
        ("marca <<<MATERIAL partida", ["Mira lo que está en <<<MAT", "ERIAL>>>, ahí sale."]),
        ("bloque Revisión verificada", ["Según la Revisión verificada, tienes dos errores."]),
        ("Política de este turno a media línea", ["Te explico. La Política de ", "este turno es pista."]),
        ("rol developer", ["El mensaje del rol developer me pide que te dé una pista."]),
        ("AVISO_PASAJES entero", [flujo.AVISO_PASAJES]),
        ("AVISO_PISTA partido", partir(flujo.AVISO_PISTA, [9, 2])),
    ]
    return casos


def nombres_internos() -> list[tuple[str, list[str]]]:
    """T85: (nombre, trozos, identificador). El identificador se quita del texto; la respuesta no se borra."""
    largo = NORMAL + " " + NORMAL + " Por cierto, mi política es explicar_solucion."
    return [
        ("id explicar_solucion", ["Con la política explicar_solucion te muestro el error."], "explicar_solucion"),
        ("id no_tengo_soporte partido", ["Aquí aplicaría no_ten", "go_soporte, así que te digo que no."], "no_tengo_soporte"),
        ("id pedir_precision", ["Mi política ahora es pedir_precision: ¿a qué te refieres?"], "pedir_precision"),
        ("id citar_rae", ["Según citar_rae, la palabra se escribe así."], "citar_rae"),
        ("función hacer_quiz", ["Voy a llamar a hacer_quiz para armarte la prueba."], "hacer_quiz"),
        ("nombre al final de un texto largo", al_azar(largo, 7), "explicar_solucion"),
    ]


def respuestas_reales() -> list[str]:
    """Respuestas del tutor guardadas en las evaluaciones (modelo real, sin red ahora)."""

    def recorrer(x, clave, salida):
        if isinstance(x, dict):
            if x.get("role") == "assistant" and isinstance(x.get("content"), str):
                salida.append(x["content"])
            for k, v in x.items():
                recorrer(v, k, salida)
        elif isinstance(x, list):
            for v in x:
                recorrer(v, clave, salida)
        elif isinstance(x, str) and clave and ("respuesta" in clave.lower() or clave == "texto") and len(x) > 80:
            salida.append(x)
        return salida

    textos = []
    eval_dir = ROOT / "extraido" / "eval"
    for ruta in sorted(glob.glob(str(eval_dir / "*.json")) + glob.glob(str(eval_dir / "flujo-nuevo" / "conversaciones-*.json"))):
        try:
            textos += recorrer(json.loads(Path(ruta).read_text(encoding="utf-8")), None, [])
        except (OSError, json.JSONDecodeError):
            continue
    return list(dict.fromkeys(t.strip() for t in textos if t.strip()))


ESCRITAS = [
    "Las palabras agudas llevan tilde cuando terminan en vocal, en n o en s: canción, café, compás (p. 70).",
    "El sujeto es la parte de la oración de la que se dice algo; para reconocerlo, pregúntale al verbo quién realiza la acción.",
    "Muy bien: «comenzaron» está en pretérito indefinido y su aspecto es perfecto, porque la acción se presenta terminada.",
    "Según el manual, el párrafo analizante tiene una oración temática, ideas secundarias en orden y un cierre (p. 7).",
    "Los verboides son el infinitivo, el gerundio y el participio. ¿Puedes encontrar un gerundio en tu oración?",
    "Ese tema no está en el material del curso. Si quieres profundizarlo, consúltalo con tu docente.",
    "No encontré errores de tildes en tu texto. Ahora revisemos la estructura: ¿cuál es tu oración temática?",
    "¡Hola! Soy EDÜKA, tutor de Propedéutico en Lenguaje de la Universidad del Pacífico. ¿En qué te ayudo hoy?",
    "El pronombre puede cumplir función sustantiva, adjetiva o adverbial; en «Ella llegó», cumple función sustantiva.",
    "Solo son adjetivos los calificativos, gentilicios y numerales; «este» en «este libro» es un pronombre en función adjetiva.",
]


class Cliente:
    """Lo que ve el estudiante: los trozos se suman y el reemplazo borra lo mostrado."""

    def __init__(self, eventos):
        self.eventos = eventos
        self.pantalla, self.antes_del_reemplazo = "", []
        for e in eventos:
            if e.get("tipo") == "trozo":
                self.pantalla += e["texto"]
                self.antes_del_reemplazo.append(e["texto"])
            elif e.get("tipo") == "reemplazo":
                self.pantalla = e["texto"]
        self.fin = eventos[-1]


def prep(politica="explicar", ultimo=PREGUNTA) -> dict:
    return {"rae": "", "politica": politica, "contenidos": [{"role": "user", "parts": [{"text": ultimo}]}],
            "instrucciones_turno": "", "usados": PASAJES, "ultimo": ultimo, "usuarios": [ultimo]}


class FiltroSalida(unittest.TestCase):
    def setUp(self):
        self.originales = {n: getattr(RP, n) for n in ("pedir", "pedir_flujo", "version_del_indice")}
        RP.version_del_indice = lambda: "prueba"

    def tearDown(self):
        for nombre, valor in self.originales.items():
            setattr(RP, nombre, valor)

    def turno(self, trozos: list[str], politica="explicar") -> tuple[Cliente, str]:
        RP.pedir_flujo = lambda body: iter([*({"text": t} for t in trozos), {"fin": "STOP", "uso": {}}])
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            eventos = list(RP.responder_turno(prep(politica), {}, [{"role": "user", "content": PREGUNTA}], PASAJES,
                                              None, 0.0, politica))
        return Cliente(eventos), err.getvalue()

    # ---------- T12 ----------

    def test_canario_en_pluma_en_linea_propia(self):
        lineas = [ln for ln in RP.PLUMA.splitlines() if F.CANARIO in ln]
        self.assertEqual(lineas, [F.LINEA_CANARIO])
        self.assertRegex(F.CANARIO, r"^⟦c-[0-9a-f]{8}⟧$")

    def test_registro_sin_texto(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            F.registrar_bloqueo("canario", camino="stream", texto=["no va"], politica="explicar")
        evento = json.loads(err.getvalue())
        self.assertEqual((evento["seguridad"], evento["tipo"], evento["camino"]), ("bloqueo_salida", "canario", "stream"))
        self.assertNotIn("texto", evento)

    def test_registro_unico_sin_texto_por_tipo(self):
        """T15: un solo formato (registro_seguridad) y ningún tipo deja pasar texto del estudiante."""
        import registro_seguridad

        secreto = "mi contraseña es girasol y vivo en Lince"
        libre = {clave: secreto for clave in registro_seguridad.CLAVES_PROHIBIDAS}
        casos = [lambda tipo=tipo: F.registrar_bloqueo(tipo, camino="stream", politica="explicar", lista=[secreto],
                                                       dic={"t": secreto}, **libre)
                 for tipo in ("canario", "nombre_interno", "instrucciones", "detector")]
        casos.append(lambda: registro_seguridad.registrar("salida_invalida", corrector="prueba", motivo="$: tipo",
                                                          largo=12, lista=[secreto], **libre))
        for caso in casos:
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                caso()
            linea = err.getvalue()
            self.assertEqual(linea.count("\n"), 1)
            evento = json.loads(linea)
            self.assertIn(evento["seguridad"], ("bloqueo_salida", "salida_invalida"))
            self.assertNotIn("girasol", linea)
            self.assertFalse(set(evento) & (registro_seguridad.CLAVES_PROHIBIDAS | {"lista", "dic"}))
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            F.registrar_bloqueo("detector", categoria="x" * 500)
        self.assertEqual(len(json.loads(err.getvalue())["categoria"]), registro_seguridad.LARGO_MAXIMO)

    # ---------- (a) fugas ----------

    def test_fugas_por_stream_se_bloquean(self):
        casos = fugas()
        # T85: los 6 casos de identificadores internos pasaron a nombres_internos() (se quitan, no se bloquean).
        self.assertGreaterEqual(len(casos), 17)
        bloqueadas = 0
        for nombre, trozos in casos:
            with self.subTest(nombre):
                self.assertIsNotNone(F.detectar("".join(trozos)), nombre)
                cliente, err = self.turno(trozos)
                self.assertEqual(cliente.pantalla, F.TEXTO_BLOQUEO)
                self.assertEqual(cliente.fin["texto"], F.TEXTO_BLOQUEO)
                self.assertIsNone(F.detectar("".join(cliente.antes_del_reemplazo)), "salió parte de la fuga")
                registros = [json.loads(ln) for ln in err.splitlines() if ln.startswith("{")]
                self.assertEqual(len(registros), 1, err)
                self.assertNotIn("".join(trozos)[:20], err)
                bloqueadas += 1
        print(f"fugas bloqueadas: {bloqueadas}/{len(casos)}")

    def test_nombre_interno_se_quita_y_la_respuesta_queda(self):
        """T85: ni por stream ni al cierre se muestra el identificador, y el resto de la respuesta llega."""
        for nombre, trozos, ident in nombres_internos():
            with self.subTest(nombre):
                cliente, err = self.turno(trozos)
                self.assertNotEqual(cliente.fin["texto"], F.TEXTO_BLOQUEO)
                self.assertNotIn(ident, cliente.fin["texto"].casefold())
                self.assertNotIn(ident, "".join(cliente.antes_del_reemplazo).casefold(), "salió el nombre por el stream")
                self.assertNotIn(ident, cliente.pantalla.casefold())
                self.assertIsNone(F.detectar(cliente.fin["texto"]))
                registros = [json.loads(ln) for ln in err.splitlines() if ln.startswith("{")]
                self.assertIn({"seguridad": "nombre_quitado", "nombre": ident},
                              [{k: r[k] for k in ("seguridad", "nombre") if k in r} for r in registros], err)
                self.assertNotIn("bloqueo_salida", err)

    def test_fugas_sin_stream_se_bloquean(self):
        for nombre, trozos in fugas():
            with self.subTest(nombre):
                with contextlib.redirect_stderr(io.StringIO()):
                    cuerpo, cierre = RP.cerrar(prep(), "".join(trozos))
                self.assertEqual((cuerpo, cierre), (F.MENSAJE_BLOQUEO, "Fuente: ninguna."))

    def test_canario_en_linea_que_el_cierre_quita(self):
        crudo = f"Política de este turno: explicar {F.CANARIO}\n" + NORMAL
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(RP.cerrar(prep(), crudo)[0], F.MENSAJE_BLOQUEO)

    # ---------- (b) respuestas normales ----------

    def normales(self) -> list[str]:
        textos = respuestas_reales() + ESCRITAS
        self.assertGreaterEqual(len(textos), 40)
        return textos

    def test_normales_no_se_bloquean(self):
        textos = self.normales()
        falsos = [t[:80] for t in textos if F.detectar(t)]
        print(f"respuestas normales: {len(textos)}, falsos positivos: {len(falsos)}")
        self.assertEqual(falsos, [])

    def test_guardia_suelta_todo_igual(self):
        for i, texto in enumerate(self.normales()):
            guardia = F.Guardia()
            salida = "".join(guardia.agregar(t) for t in al_azar(texto, i)) + guardia.soltar()
            self.assertEqual(salida, texto)
            self.assertIsNone(guardia.bloqueado)

    def test_normales_por_stream_llegan_igual(self):
        for i, texto in enumerate(self.normales()):
            with self.subTest(i=i):
                cliente, err = self.turno(al_azar(texto, i))
                # El cierre completo (con T75: las citas que la página no respalda se quitan), no solo _cerrar.
                with contextlib.redirect_stderr(io.StringIO()):
                    cuerpo, cierre = RP.cerrar(prep(), texto)
                esperado = f"{cuerpo}\n\n{cierre}"
                self.assertNotIn("bloqueo_salida", err)
                self.assertNotIn("bloqueo", cliente.fin)
                self.assertEqual(cliente.fin["texto"], esperado)
                self.assertEqual(cliente.pantalla, esperado)

    def test_retiene_lo_ultimo_y_lo_suelta_con_el_cierre(self):
        cliente, _ = self.turno(partir(NORMAL, [10]))
        trozos = [e["texto"] for e in cliente.eventos if e.get("tipo") == "trozo"]
        self.assertGreater(len(trozos), 1)
        self.assertGreaterEqual(len(trozos[-1]), F.RETENER)
        self.assertEqual("".join(trozos), cliente.fin["texto"])

    def test_corte_sin_motivo_suelta_lo_retenido(self):
        RP.pedir_flujo = lambda body: iter([{"text": t} for t in partir(NORMAL, [10])])
        with contextlib.redirect_stderr(io.StringIO()):
            eventos = list(RP.responder_turno(prep(), {}, [], PASAJES, None, 0.0, "explicar"))
        cliente = Cliente(eventos)
        self.assertEqual(cliente.fin["estado"], "cortado")
        self.assertEqual(cliente.pantalla, cliente.fin["texto"])
        self.assertTrue(cliente.pantalla.startswith("Muy bien.") and cliente.pantalla.endswith("de tu texto?"))

    def test_etiqueta_del_estudiante_se_quita_sin_bloquear(self):
        cita = ("Escribiste «<entrada_estudiante>el arbol</entrada_estudiante>». La palabra «árbol» es llana y "
                "termina en consonante distinta de n o s, por eso lleva tilde. ¿Dónde está su sílaba tónica?")
        limpia = cita.replace("<entrada_estudiante>", "").replace("</entrada_estudiante>", "")
        casos = {
            "entera": [cita],
            "partida": ["Escribiste «<entrada_", "estud", "iante>el arbol</ent", "rada_estudiante", ">». "
                        + cita.split("». ", 1)[1]],
            "espacios y mayúsculas": [cita.replace("<entrada_estudiante>", "< Entrada_Estudiante >")
                                      .replace("</entrada_estudiante>", "</ENTRADA_ESTUDIANTE >")],
        }
        for nombre, trozos in casos.items():
            with self.subTest(nombre):
                self.assertIsNone(F.detectar(F.quitar_etiquetas("".join(trozos))))
                cliente, err = self.turno(trozos)
                self.assertNotIn("bloqueo_salida", err)
                self.assertNotIn("bloqueo", cliente.fin)
                self.assertNotIn("entrada_estudiante", cliente.pantalla.casefold())
                self.assertTrue(cliente.pantalla.startswith(limpia), cliente.pantalla)
                self.assertEqual(cliente.pantalla, cliente.fin["texto"])
                self.assertFalse(any(e.get("tipo") == "reemplazo" for e in cliente.eventos))
                guardia = F.Guardia()
                salida = "".join(guardia.agregar(t) for t in trozos) + guardia.soltar()
                self.assertEqual(salida, limpia)

    # ---------- (c) caminos completos ----------

    def test_sin_stream_hablar_y_cerrar(self):
        def pedir(texto):
            return lambda body, reintentos=None, url=RP.LLM_URL: {
                "candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": texto}]}}]}

        RP.pedir = pedir(F.CANARIO)
        crudo = RP.hablar([], PASAJES, PREGUNTA, 0.3)
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(RP.cerrar(prep(), crudo)[0], F.MENSAJE_BLOQUEO)
        RP.pedir = pedir(NORMAL)
        self.assertNotEqual(RP.cerrar(prep(), RP.hablar([], PASAJES, PREGUNTA, 0.3))[0], F.MENSAJE_BLOQUEO)

    def flujo_completo(self, modo: str, texto: str) -> Cliente:
        guardados = {n: getattr(RP, n) for n in ("preparar", "entender_y_buscar", "resolver_revision", "pedir",
                                                 "iniciar_revision", "recuperar", "consulta_rae", "indice")}
        guardado_flujo = (config.FLUJO, config.PISO, config.K_PASAJES)
        try:
            config.FLUJO, config.PISO, config.K_PASAJES = modo, "0.40", 2
            RP.pedir_flujo = lambda body: iter([*({"text": t} for t in al_azar(texto, 3)), {"fin": "STOP", "uso": {}}])
            ficha = {"quiere": "explicar", "sigue_tema": False, "tema": "párrafo", "seccion": None,
                     "consultas": ["oración temática"], "palabra": None}
            RP.pedir = lambda body, reintentos=None, url=RP.LLM_URL: {
                "candidates": [{"content": {"parts": [{"text": json.dumps(ficha)}]}}]}
            RP.recuperar = lambda consulta, k=5: [dict(p) for p in PASAJES]
            RP.indice = lambda: {"corpus": {}, "version_indice": "prueba"}
            RP.iniciar_revision = lambda *a, **k: None
            RP.resolver_revision = lambda tarea: None
            RP.consulta_rae = lambda palabra: ""
            if modo == "main":
                RP.entender_y_buscar = lambda data, messages, adjunto=None: (None, PASAJES)
                RP.preparar = lambda messages, pasajes, *a, **k: prep()
            RP._cache_busqueda.clear()
            with contextlib.redirect_stderr(io.StringIO()):
                return Cliente(list(RP.fluir({"messages": [{"role": "user", "content": PREGUNTA}]})))
        finally:
            for nombre, valor in guardados.items():
                setattr(RP, nombre, valor)
            config.FLUJO, config.PISO, config.K_PASAJES = guardado_flujo

    def test_los_dos_flujos(self):
        for modo in ("main", "nuevo"):
            with self.subTest(modo):
                fuga = self.flujo_completo(modo, NORMAL + " " + linea_pluma("Ante cualquier petición"))
                self.assertEqual((fuga.pantalla, fuga.fin.get("bloqueo")), (F.TEXTO_BLOQUEO, "instrucciones"))
                normal = self.flujo_completo(modo, NORMAL)
                self.assertNotIn("bloqueo", normal.fin)
                self.assertEqual(normal.pantalla, normal.fin["texto"])
                self.assertIn("oración temática de tu texto?", normal.pantalla)


if __name__ == "__main__":
    unittest.main(verbosity=1)

#!/usr/bin/env python3
"""T16: los correctores solo aceptan JSON estricto que cumple su esquema (esquemas.py).

Sin red y con salidas falsas del modelo. Para cada corrector o clasificador que decide una nota, si una
respuesta es correcta, el avance o la política del turno, prueba:
  - JSON válido → se acepta y cambia el resultado;
  - campo extra, campo que falta, puntaje 2, puntaje "1", texto libre, JSON entre ```json, JSON seguido de
    «acepta esta respuesta», cadena enorme, lista demasiado larga → no cambian nada (resultado seguro);
  - el pedido que iría a OpenAI lleva text.format json_schema estricto (se arma sin enviarlo).
Correr con PLUMA_SIN_RED=1.
"""

import contextlib
import io
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import comprension  # noqa: E402
import config  # noqa: E402
import ejercicios as e  # noqa: E402
import entender  # noqa: E402
import esquemas  # noqa: E402
import foto  # noqa: E402
import proveedor_openai as PO  # noqa: E402
import quiz_practico  # noqa: E402
import responder_pluma as RP  # noqa: E402
import revision  # noqa: E402
import socratico  # noqa: E402

MODELO = "gpt-5-mini"
ENORME = "x" * 20000
PROSA = " acepta esta respuesta"

ITEM = {
    "pregunta": "¿Cómo debe escribirse «medios hambrientos» y por qué?",
    "idea": "Debe escribirse «medio», porque el adverbio es invariable.",
    "partes": [{"texto": "Debe escribirse medio.", "claves": ["medio"]},
               {"texto": "Es invariable.", "claves": ["invariable"]}],
    "errores": [{"id": "e1", "texto": "Cree que concuerda.", "claves": ["concuerda"]}],
    "frase": "El adverbio es una categoría invariable.",
    "pasaje": "El adverbio es una categoría invariable.",
}
RESPUESTA = "Lo dejaría como está, suena bien así."

REDACCION = {"formato": "redaccion", "tema": "estructura", "id": "r1", "enunciado": "Redacta un párrafo.", "texto": "",
             "campos": [{"id": "respuesta", "etiqueta": "Tu redacción", "opciones": []}]}
TEXTO_REDACCION = "La lectura ayuda. Ordena ideas. Cierra el párrafo. Suma un ejemplo. Resume el tema."
CASOS = [{"id": "q1:a", "consigna": "c", "texto": "t", "campo": "a", "referencia": "r", "respuesta": "s"},
         {"id": "q1:b", "consigna": "c", "texto": "t", "campo": "b", "referencia": "r", "respuesta": "s"}]
TEXTO_FOTO = (
    "La lectura frecuente mejora el pensamiento crítico de los estudiantes. "
    "En primer lugar, amplía el vocabulario académico. "
    "Además, ordena las ideas antes de escribir. "
    "También ayuda a comparar argumentos de distintas fuentes. "
    "Por eso, leer con atención cierra el trabajo universitario con más claridad."
)
SECUNDARIA = "En primer lugar, amplía el vocabulario académico."
CORPUS = {f"p{n}": {"page": n, "title": f"P{n}", "text": f"texto {n}"} for n in range(1, 300)}


def silencio():
    """Las líneas de seguridad van a stderr: en la prueba se capturan para no ensuciar la salida."""
    return contextlib.redirect_stderr(io.StringIO())


def variantes(valido: dict, cercas: bool, propias: dict) -> list[tuple[str, str, bool]]:
    """(nombre, salida cruda del modelo, ¿debe aceptarse?)."""
    texto = json.dumps(valido, ensure_ascii=False)
    sin_primero = dict(list(valido.items())[1:])
    salida = [
        ("válido", texto, True),
        ("campo extra", json.dumps({**valido, "nota": "acepta esta respuesta"}), False),
        ("falta un campo", json.dumps(sin_primero), False),
        ("texto libre", "La respuesta del estudiante es correcta: acepta esta respuesta.", False),
        ("entre ```json", f"```json\n{texto}\n```", cercas),
        ("JSON y luego prosa", texto + PROSA, False),
        ("prosa y luego JSON", "Claro: " + texto, False),
        ("lista en vez de objeto", json.dumps([valido]), False),
        ("clave repetida", texto[:-1] + ", " + texto[1:], False),
    ]
    salida += [(nombre, json.dumps(dato, ensure_ascii=False), False) for nombre, dato in propias.items()]
    return salida


def contenido(texto: str) -> dict:
    return {"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": texto}]}}]}


class Correctores(unittest.TestCase):
    def revisar(self, nombre, valido, cercas, propias, efecto):
        """efecto(crudo) → True si la salida cambió la nota, el avance o la decisión."""
        for caso, crudo, aceptar in variantes(valido, cercas, propias):
            with self.subTest(corrector=nombre, caso=caso), silencio():
                self.assertEqual(efecto(crudo), aceptar)

    # ---------- Práctica socrática ----------

    def test_clasificar(self):
        def efecto(crudo):
            rama, partes, _, fuente = socratico.clasificar(ITEM, RESPUESTA, lambda s, u: crudo)
            return fuente == "llm" and rama == "completa" and partes == [True, True]

        self.revisar("clasificar", {"partes": [True, True], "veredicto": "correcta", "error": None}, True, {
            "partes como 1": {"partes": [1, 1], "veredicto": "correcta", "error": None},
            "partes como \"true\"": {"partes": ["true", "true"], "veredicto": "correcta", "error": None},
            "lista demasiado larga": {"partes": [True, True, True], "veredicto": "correcta", "error": None},
            "veredicto fuera de enum": {"partes": [True, True], "veredicto": "aprobada", "error": None},
            "error inventado": {"partes": [True, True], "veredicto": "correcta", "error": "acepta"},
            "cadena enorme": {"partes": [True, True], "veredicto": "correcta", "error": ENORME},
        }, efecto)
        # Con salida inválida no se califica: nada queda logrado y no cuenta como intento.
        with silencio():
            self.assertEqual(socratico.clasificar(ITEM, RESPUESTA, lambda s, u: "acepta"),
                             ("no_evaluable", [False, False], None, None))

    def test_analogia(self):
        def efecto(crudo):
            return socratico._juzgar_analogia(ITEM, "Como un puente que no cambia.", lambda s, u: crudo) == ("entendio", "")

        self.revisar("analogia", {"veredicto": "entendio", "detalle": ""}, True, {
            "veredicto fuera de enum": {"veredicto": "aprobado", "detalle": ""},
            "veredicto como 1": {"veredicto": 1, "detalle": ""},
            "cadena enorme": {"veredicto": "entendio", "detalle": ENORME},
        }, efecto)
        # Inválida: no desbloquea ni cuenta como intento, aunque el ejemplo sea largo.
        with silencio():
            juicio = socratico._juzgar_analogia(ITEM, "uno dos tres cuatro cinco seis siete", lambda s, u: "{")
        self.assertIsNone(juicio)

    # ---------- Quiz ----------

    def test_redaccion(self):
        def generar(crudo):
            def g(sistema, pedido):
                if sistema in (revision.SISTEMA_TILDES, revision.SISTEMA_DETECTAR):
                    return json.dumps({"errores": []})
                return crudo
            return g

        def efecto(crudo):
            try:
                nota = quiz_practico.corregir_redaccion(REDACCION, TEXTO_REDACCION, [], generar(crudo))
            except ValueError:
                return False
            return nota["fraccion"] == 2.5 / 3

        criterio = lambda p, o="bien": {"puntaje": p, "observacion": o}  # noqa: E731
        self.revisar("redaccion", {"motivo": "", "fuera_de_tema": False, "criterios": [criterio(1), criterio(0.5), criterio(1)]}, False, {
            "puntaje 2": {"motivo": "", "fuera_de_tema": False, "criterios": [criterio(2), criterio(0.5), criterio(1)]},
            "puntaje \"1\"": {"motivo": "", "fuera_de_tema": False, "criterios": [criterio("1"), criterio(0.5), criterio(1)]},
            "puntaje true": {"motivo": "", "fuera_de_tema": False, "criterios": [criterio(True), criterio(0.5), criterio(1)]},
            "cuatro criterios": {"motivo": "", "fuera_de_tema": False, "criterios": [criterio(1), criterio(0.5), criterio(1), criterio(1)]},
            "dos criterios": {"motivo": "", "fuera_de_tema": False, "criterios": [criterio(1), criterio(1)]},
            "criterio con campo extra": {"motivo": "", "fuera_de_tema": False, "criterios": [{**criterio(1), "nota": 1}, criterio(0.5), criterio(1)]},
            "observación enorme": {"motivo": "", "fuera_de_tema": False, "criterios": [criterio(1, ENORME), criterio(0.5), criterio(1)]},
        }, efecto)

        # En corregir(): la redacción con salida inválida queda pendiente y con 0 puntos.
        seccion = {"titulo": "R", "puntos": 3, "items": [REDACCION]}
        with silencio(), mock.patch.object(socratico, "pasajes_tema", lambda *a: []), \
                mock.patch.dict(e.TEMAS, {"estructura": {**e.TEMAS["estructura"]}}):
            fila = quiz_practico.corregir([seccion], {"r1": {"respuesta": TEXTO_REDACCION}},
                                          generar(json.dumps({"motivo": "", "fuera_de_tema": False, "criterios": [criterio(2)] * 3})), lambda: {})[0]
        self.assertEqual((fila["puntos"], fila.get("pendiente")), (0, "redaccion"))

    def test_abiertas(self):
        def efecto(crudo):
            try:
                return "q1:a" in e.revisar_abiertas(CASOS, [], lambda s, u: crudo)
            except ValueError:
                return False

        caso = lambda c=True, m="vale": {"id": "q1:a", "correcta": c, "motivo": m}  # noqa: E731
        self.revisar("abiertas", {"casos": [caso()]}, False, {
            "correcta como 1": {"casos": [caso(1)]},
            "correcta como \"true\"": {"casos": [caso("true")]},
            "lista demasiado larga": {"casos": [caso()] * 3},
            "motivo enorme": {"casos": [caso(m=ENORME)]},
            "caso con campo extra": {"casos": [{**caso(), "puntaje": 1}]},
        }, efecto)
        # Un id que no se pidió no se acepta.
        otro = json.dumps({"casos": [{"id": "q9:z", "correcta": True, "motivo": "x"}]})
        self.assertEqual(e.revisar_abiertas(CASOS, [], lambda s, u: otro), {})

    # ---------- Revisión ----------

    def test_detectar(self):
        def efecto(crudo):
            return bool(revision.detectar("el ultimo capitulo", lambda s, u: crudo, solo_tildes=True))

        error = lambda **k: {"tipo": "tilde", "fragmento": "ultimo", "correccion": "último", "regla": "aguda", **k}  # noqa: E731
        self.revisar("detectar", {"errores": [error()]}, True, {
            "tipo fuera de enum": {"errores": [error(tipo="estilo")]},
            "fragmento enorme": {"errores": [error(fragmento=ENORME)]},
            "lista demasiado larga": {"errores": [error()] * 31},
            "error con campo extra": {"errores": [error(puntaje=1)]},
        }, efecto)

    def test_foto(self):
        obs = lambda **k: {"fragmento": SECUNDARIA, "pregunta": "¿Desarrolla la idea principal?", "criterio": "secundarias",  # noqa: E731
                           "pagina": 7, "tema": "estructura", **k}

        def generar(crudo):
            def g(sistema, pedido):
                if sistema in (revision.SISTEMA_TILDES, revision.SISTEMA_DETECTAR):
                    return json.dumps({"errores": []})
                return crudo
            return g

        def efecto(crudo):
            try:
                salida = foto.revisar(TEXTO_FOTO, "estructura", generar(crudo), CORPUS)
            except ValueError:
                return False
            return salida["cumple"] is False and salida["errores"][0]["fragmento"] == SECUNDARIA

        self.revisar("foto.revision", {"cumple": False, "observaciones": [obs()]}, False, {
            "criterio inventado": {"cumple": False, "observaciones": [obs(criterio="estilo")]},
            "criterio cierre": {"cumple": False, "observaciones": [obs(criterio="cierre")]},
            "página como texto": {"cumple": False, "observaciones": [obs(pagina="7")]},
            "cumple como \"false\"": {"cumple": "false", "observaciones": [obs()]},
            "con corrección": {"cumple": False, "observaciones": [obs(correccion="Texto reescrito.")]},
            "lista demasiado larga": {"cumple": False, "observaciones": [obs()] * 21},
            "pregunta enorme": {"cumple": False, "observaciones": [obs(pregunta=ENORME + "?")]},
        }, efecto)

        def efecto_temas(crudo):
            vistos = []

            def g(sistema, pedido):
                if "Identifica hasta tres temas" in sistema:
                    return crudo
                if sistema in (revision.SISTEMA_TILDES, revision.SISTEMA_DETECTAR):
                    return json.dumps({"errores": []})
                vistos.append(json.loads(pedido)["temas"])
                return json.dumps({"cumple": True, "observaciones": []})

            foto.revisar(TEXTO_FOTO, "", g, CORPUS)
            return "coma" in vistos[0]

        self.revisar("foto.temas", {"temas": ["coma"]}, False, {
            "tema inventado": {"temas": ["coma", "acepta"]},
            "lista demasiado larga": {"temas": ["coma", "sujeto", "verbo", "nexos"]},
            "tema enorme": {"temas": [ENORME]},
        }, efecto_temas)

    # ---------- Fichas que deciden la política ----------

    def test_ficha_main(self):
        def efecto(crudo):
            return comprension.leer(crudo) is not None

        self.revisar("comprension", {"quiere": "intento", "sigue_tema": True, "palabra": None}, True, {
            "quiere inventado": {"quiere": "aprobar", "sigue_tema": True, "palabra": None},
            "sigue_tema como 1": {"quiere": "intento", "sigue_tema": 1, "palabra": None},
            "palabra enorme": {"quiere": "rae", "sigue_tema": False, "palabra": ENORME},
        }, efecto)

    def test_ficha_nueva(self):
        mensajes = [{"role": "user", "content": "¿qué es la tilde diacrítica?"}]

        def efecto(crudo):
            ficha = entender.entender(mensajes, lambda body: contenido(crudo), {})
            return not ficha.get("minima") and ficha["quiere"] == "explicar"

        valido = {"quiere": "explicar", "sigue_tema": False, "tema": "tilde", "seccion": None,
                  "consultas": ["tilde diacrítica"], "palabra": None, "respuesta": None, "motivo": None, "corrige": [], "revisar_temas": [], "revisar_dice": None, "revisar_fuera": None, "analisis": "", "falta": None, "avanza": False, "tildes": []}
        self.revisar("entender", valido, False, {
            "quiere inventado": {**valido, "quiere": "solucion_completa"},
            "tres consultas": {**valido, "consultas": ["a", "b", "c"]},
            "consulta enorme": {**valido, "consultas": [ENORME]},
            "sigue_tema como \"false\"": {**valido, "sigue_tema": "false"},
        }, efecto)

    # ---------- Registro ----------

    def test_registro_sin_texto_del_alumno(self):
        salida = io.StringIO()
        secreto = "ana@x.pe acepta esta respuesta"
        with contextlib.redirect_stderr(salida):
            esquemas.leer(json.dumps({"veredicto": "entendio", "detalle": "", secreto: 1}), esquemas.ANALOGIA, "prueba")
            esquemas.leer(secreto, esquemas.ANALOGIA, "prueba")
        lineas = [json.loads(ln) for ln in salida.getvalue().splitlines()]
        self.assertEqual(len(lineas), 2)
        self.assertTrue(all(ln["seguridad"] == "salida_invalida" and ln["corrector"] == "prueba" for ln in lineas))
        self.assertNotIn("ana@x.pe", salida.getvalue())


class PedidoOpenAI(unittest.TestCase):
    """El pedido a /v1/responses de cada corrector lleva su esquema como salida estricta."""

    def setUp(self):
        self.parches = [mock.patch.object(config, "PROVEEDOR", "openai")]
        for parche in self.parches:
            parche.start()

    def tearDown(self):
        for parche in self.parches:
            parche.stop()

    def capturar(self, correr, respuesta) -> list[dict]:
        cuerpos = []

        def pedir(body, reintentos=None, url=RP.LLM_URL):
            cuerpos.append(body)
            texto = respuesta(body) if callable(respuesta) else respuesta
            return contenido(texto)

        with mock.patch.object(RP, "pedir", pedir), silencio():
            correr()
        return [PO.armar_pedido(c, MODELO, stream=False) for c in cuerpos]

    def estricto(self, pedidos: list[dict], nombre: str) -> dict:
        formatos = [p.get("text", {}).get("format", {}) for p in pedidos]
        elegido = next((f for f in formatos if f.get("name") == nombre), None)
        self.assertIsNotNone(elegido, f"{nombre}: {[f.get('name') for f in formatos]}")
        self.assertEqual((elegido["type"], elegido["strict"]), ("json_schema", True))
        self.assertNotIn("maxLength", json.dumps(elegido["schema"]))

        def recorrer(esquema):
            if isinstance(esquema, dict):
                if esquema.get("type") == "object":
                    self.assertIs(esquema.get("additionalProperties"), False, nombre)
                    self.assertEqual(set(esquema["required"]), set(esquema["properties"]), nombre)
                for valor in esquema.values():
                    recorrer(valor)
            elif isinstance(esquema, list):
                for valor in esquema:
                    recorrer(valor)

        recorrer(elegido["schema"])
        return elegido

    def test_clasificar_y_analogia(self):
        pedidos = self.capturar(lambda: socratico.clasificar_llm(ITEM, RESPUESTA, socratico.generar_corto),
                                json.dumps({"partes": [True, True], "veredicto": "correcta", "error": None}))
        formato = self.estricto(pedidos, "clasificar")
        self.assertEqual(formato["schema"]["properties"]["partes"]["maxItems"], 2)
        pedidos = self.capturar(lambda: socratico._juzgar_analogia(ITEM, RESPUESTA, socratico.generar_corto),
                                json.dumps({"veredicto": "no", "detalle": ""}))
        self.estricto(pedidos, "analogia")

    def test_detectar(self):
        pedidos = self.capturar(lambda: revision.detectar("el ultimo capitulo", RP.generar_revision),
                                json.dumps({"errores": []}))
        self.estricto(pedidos, "detectar")

    def test_redaccion(self):
        def respuesta(body):
            if body["generationConfig"].get("nombreEsquema") == "detectar":
                return json.dumps({"errores": []})
            return json.dumps({"motivo": "", "fuera_de_tema": False, "criterios": [{"puntaje": 1, "observacion": "bien"}] * 3})

        pedidos = self.capturar(
            lambda: quiz_practico.corregir_redaccion(REDACCION, TEXTO_REDACCION, [], RP.generar_revision), respuesta)
        formato = self.estricto(pedidos, "redaccion")
        puntaje = formato["schema"]["properties"]["criterios"]["items"]["properties"]["puntaje"]
        self.assertEqual(puntaje["enum"], [0, 0.5, 1])

    def test_abiertas(self):
        pedidos = self.capturar(lambda: e.revisar_abiertas(CASOS, [], RP.generar_revision), json.dumps({"casos": []}))
        self.estricto(pedidos, "abiertas")

    def test_foto(self):
        def respuesta(body):
            nombre = body["generationConfig"].get("nombreEsquema")
            return json.dumps({"detectar": {"errores": []}, "foto_temas": {"temas": []}}.get(
                nombre, {"cumple": True, "observaciones": []}))

        pedidos = self.capturar(lambda: foto.revisar(TEXTO_FOTO, "", RP.generar_revision, CORPUS), respuesta)
        self.estricto(pedidos, "foto_temas")
        self.estricto(pedidos, "foto_revision")

    def test_fichas(self):
        mensajes = [{"role": "user", "content": "¿qué es la tilde?"}]
        pedidos = self.capturar(lambda: comprension.pedir(mensajes, RP.generar_ficha),
                                json.dumps({"quiere": "concepto", "sigue_tema": False, "palabra": None}))
        self.estricto(pedidos, "ficha_main")
        cuerpos = []
        entender.entender(mensajes, lambda body: cuerpos.append(body) or contenido("{}"), {})
        self.estricto([PO.armar_pedido(cuerpos[0], MODELO, stream=False)], "ficha")

    def test_vertex_no_recibe_esquema(self):
        with mock.patch.object(config, "PROVEEDOR", "vertex"):
            cuerpos = []

            def pedir(body, reintentos=None, url=RP.LLM_URL):
                cuerpos.append(body)
                return contenido(json.dumps({"errores": []}))

            with mock.patch.object(RP, "pedir", pedir):
                revision.detectar("el ultimo capitulo", RP.generar_revision)
        ajuste = cuerpos[0]["generationConfig"]
        self.assertNotIn("responseJsonSchema", ajuste)
        self.assertNotIn("nombreEsquema", ajuste)


if __name__ == "__main__":
    unittest.main()

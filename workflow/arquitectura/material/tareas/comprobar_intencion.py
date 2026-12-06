#!/usr/bin/env python3
"""Intención en cascada sin red: ejemplos → modelo → reglas, y su efecto en la política y la revisión.

Usa un embedding falso (bolsa de palabras) y un modelo falso: no gasta créditos.
"""

import hashlib
import json
import math
import os
import re
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import intencion as it
import pedagogia as pg
import responder_pluma as rp
import revision as rv

PARRAFO_CORTO = "La tecnologia a cambiado la educacion porque los alumnos pueden investigar mas rapido."


def embed_falso(textos: list[str]) -> list[list[float]]:
    """Bolsa de palabras con hash a 4096 dimensiones: textos con las mismas palabras se parecen."""
    salida = []
    for texto in textos:
        vec = [0.0] * 4096
        for palabra in re.findall(r"\w+", texto.casefold()):
            vec[int(hashlib.md5(palabra.encode()).hexdigest(), 16) % 4096] += 1.0
        salida.append(vec)
    return salida


def modelo_falso(respuesta: str, llamadas: list):
    def generar_json(sistema: str, usuario: str) -> str:
        llamadas.append(usuario)
        return respuesta

    return generar_json


class Vectores:
    """Apunta intencion.VECTORES a un archivo temporal y deja la tabla lista con el embedding falso."""

    def __enter__(self):
        self.dir = tempfile.TemporaryDirectory()
        self.original = it.VECTORES
        it.VECTORES = Path(self.dir.name) / "vectores.json"
        it.reiniciar_vectores()
        it.calcular_vectores(embed_falso, "falso")
        it.reiniciar_vectores()
        return self

    def __exit__(self, *exc):
        it.VECTORES = self.original
        it.reiniciar_vectores()
        self.dir.cleanup()


def prueba_ejemplos_sin_modelo() -> None:
    """Un mensaje igual a un ejemplo se resuelve en el paso 1: no se llama al modelo."""
    llamadas: list = []
    with Vectores():
        for texto, esperado in [("no capto", "ayuda"), ("¿Puedes checar mi texto?", "revision"), ("buenas profe", "social")]:
            r = it.clasificar(texto, embed=embed_falso, generar_json=modelo_falso('{"intencion": "otro"}', llamadas), modelo_embed="falso")
            assert r["intencion"] == esperado and r["fuente"] == "ejemplos", (texto, r)
    assert llamadas == [], llamadas


def prueba_dudoso_va_al_modelo() -> None:
    """Sin un parecido claro, decide el modelo, con el mensaje anterior de Pluma como contexto."""
    llamadas: list = []
    with Vectores():
        r = it.clasificar("zzz qqq", "¿Cuál es la forma correcta?", embed=embed_falso,
                          generar_json=modelo_falso('{"intencion": "intento"}', llamadas), modelo_embed="falso")
    assert r == {"intencion": "intento", "fuente": "modelo", "margen": r["margen"]}, r
    assert len(llamadas) == 1 and "¿Cuál es la forma correcta?" in llamadas[0] and "zzz qqq" in llamadas[0]


def prueba_fallas_bajan_a_reglas() -> None:
    """Modelo caído, lento, con etiqueta inventada o JSON roto: deciden las reglas (None). Nunca lanza."""

    def caido(sistema, usuario):
        raise SystemExit("HTTP 503")

    def lento(sistema, usuario):
        time.sleep(1.0)
        return '{"intencion": "ayuda"}'

    plazo = it.PLAZO_MODELO_S
    it.PLAZO_MODELO_S = 0.2
    try:
        for generar in (caido, lento, lambda s, u: '{"intencion": "pregunta"}', lambda s, u: "no es json"):
            r = it.clasificar("zzz qqq", embed=None, generar_json=generar)
            assert r["intencion"] is None and r["fuente"] == "reglas", r
    finally:
        it.PLAZO_MODELO_S = plazo
    # Sin vectores ni modelo: reglas.
    assert it.clasificar("no capto")["fuente"] == "reglas"


def prueba_vectores_en_segundo_plano() -> None:
    """Sin archivo, la tabla se calcula en segundo plano; mientras tanto la cascada sigue (None)."""
    with tempfile.TemporaryDirectory() as tmp:
        original = it.VECTORES
        it.VECTORES = Path(tmp) / "vectores.json"
        it.reiniciar_vectores()
        evento = threading.Event()

        def embed_lento(textos):
            evento.wait(2)
            return embed_falso(textos)

        try:
            assert it.vectores(embed_lento, "falso") is None
            evento.set()
            for _ in range(50):
                if it.vectores(embed_lento, "falso") is not None:
                    break
                time.sleep(0.05)
            tabla = it.vectores(embed_lento, "falso")
            assert tabla is not None and it.VECTORES.is_file()
            assert set(tabla["tabla"]) == set(it.ejemplos())
            # Otro modelo de embedding: la huella no coincide y no se usa el archivo viejo.
            it.reiniciar_vectores()
            assert it.vectores(None, "otro-modelo") is None
        finally:
            it.VECTORES = original
            it.reiniciar_vectores()


def prueba_memoria_de_la_sesion() -> None:
    """Un mensaje se clasifica una vez; los turnos siguientes leen la intención guardada."""
    llamadas: list = []
    it.abrir({it.huella("no las veo"): "ayuda", "basura": "no-es-intencion"})
    try:
        assert it.de("no las veo") == "ayuda" and it.de("otra cosa") is None
        mensajes = [{"role": "assistant", "content": "¿Qué opinas?"}, {"role": "user", "content": "zzz qqq"}]
        r = it.clasificar_turno(mensajes, generar_json=modelo_falso('{"intencion": "intento"}', llamadas))
        assert r["fuente"] == "modelo" and it.de("zzz qqq") == "intento"
        r = it.clasificar_turno(mensajes, generar_json=modelo_falso('{"intencion": "otro"}', llamadas))
        assert r["fuente"] == "sesion" and len(llamadas) == 1
        for i in range(60):
            it.anotar(f"mensaje {i}", "intento", "modelo")
        assert len(it.guardadas()) == it.MAX_GUARDADAS and it.huella("mensaje 59") in it.guardadas()
        # La revisión corre en otro hilo: se lleva una copia de la memoria.
        visto = []
        hilo = threading.Thread(target=it.con_memoria(lambda: visto.append(it.de("no las veo"))))
        hilo.start()
        hilo.join()
        assert visto == ["ayuda"]
    finally:
        it.cerrar()
    assert it.de("no las veo") is None


def _con_intenciones(pares: list[tuple[str, str]]) -> list[dict]:
    it.abrir({it.huella(t): i for t, i in pares if i})
    mensajes = []
    for texto, _ in pares:
        mensajes.append({"role": "user", "content": texto})
        mensajes.append({"role": "assistant", "content": "…"})
    return mensajes[:-1]


def prueba_politica_con_frases_nuevas() -> None:
    """Frases que las reglas no conocían: la revisión se reconoce y pedir ayuda no cuenta como intento."""
    largo = "La experimentación en los animales es un acto que se considera cruel. " * 4
    try:
        mensajes = _con_intenciones([
            ("¿Me ayudas a mejorar mi párrafo?", "revision"),
            (largo, "texto"),
            ("tildes y puntuación", "temas"),
            ("no capto", "ayuda"),
            ("sigo sin verlo", "ayuda"),
        ])
        assert pg.decidir_conducta(mensajes, True) == "pista"
        mensajes = _con_intenciones([
            ("¿Me ayudas a mejorar mi párrafo?", "revision"),
            (largo, "texto"),
            ("es «tecnología»", "intento"),
            ("creo que «número»", "intento"),
        ])
        assert pg.decidir_conducta(mensajes, True) == "explicar_solucion"
        mensajes = _con_intenciones([("oye gracias crack", "social")])
        assert pg.decidir_conducta(mensajes, False) == "social"
        mensajes = _con_intenciones([("¿Qué es un adverbio?", "concepto")])
        assert pg.decidir_conducta(mensajes, True) == "explicar"
    finally:
        it.cerrar()
    # Sin intenciones, las reglas de siempre: «no capto» cuenta como intento, como antes.
    assert not pg.es_pedido_ayuda("no capto")
    assert pg.es_ejercicio("Revisa mi párrafo") and not pg.es_ejercicio("¿Me ayudas a mejorar mi párrafo?")


def prueba_revision_texto_corto() -> None:
    """Con la intención conocida, un texto corto se revisa y un pedido sin texto no se toma por el texto."""
    try:
        _con_intenciones([("¿Puedes checar mi texto?", "revision"), (PARRAFO_CORTO, "texto")])
        assert rv.texto_en_revision(["¿Puedes checar mi texto?", PARRAFO_CORTO]) == PARRAFO_CORTO
        pedido = "¿Me ayudas a mejorar este párrafo que escribí para mi clase de mañana?"
        _con_intenciones([(pedido, "revision")])
        assert rv.texto_en_revision([pedido]) is None
        junto = f"Corrige mi texto: {PARRAFO_CORTO}"
        _con_intenciones([(junto, "revision")])
        assert rv.texto_en_revision([junto]) == junto
        pregunta = "¿Qué diferencia hay entre las palabras agudas, llanas y esdrújulas, y por qué algunas llevan tilde y otras no aunque terminen igual, como «camión» y «examen»? Quiero entenderlo bien para el examen."
        _con_intenciones([("Revisa mi párrafo", "revision"), (pregunta, "concepto")])
        assert rv.texto_en_revision(["Revisa mi párrafo", pregunta]) is None
        _con_intenciones([("tildes nomás", "temas")])
        assert rv.dijo_temas(["tildes nomás"])
    finally:
        it.cerrar()
    # Sin intenciones: como antes (el texto corto no se revisa).
    assert rv.texto_en_revision(["Corrige mi texto", PARRAFO_CORTO]) is None


def prueba_puntuacion_solo_signos() -> None:
    """Una corrección de puntuación solo mueve signos; si inventa signos dobles o cambia palabras, se descarta."""
    texto = "La experimentación en los animales es cruel. Pero trae beneficios. Juan mi hermano llegó."
    propuestos = [
        {"tipo": "puntuacion", "fragmento": "es cruel. Pero", "correccion": "es cruel, pero", "regla": "coma ante pero"},
        {"tipo": "puntuacion", "fragmento": "Juan mi hermano", "correccion": "Juan, mi hermano,", "regla": "aposición"},
        {"tipo": "puntuacion", "fragmento": "trae beneficios.", "correccion": "trae beneficios..", "regla": "inventado"},
        {"tipo": "puntuacion", "fragmento": "trae beneficios.", "correccion": "trae muchos beneficios.", "regla": "redacción"},
        {"tipo": "puntuacion", "fragmento": "llegó.", "correccion": "llegó.", "regla": "igual"},
    ]
    pasan = [e["correccion"] for e in rv.verificar(texto, propuestos, lex={})]
    assert pasan == ["es cruel, pero", "Juan, mi hermano,"], pasan
    assert rv.solo_puntuacion("dijo... y", "dijo... y,") and not rv.solo_puntuacion("dijo y", "dijo,, y")


def prueba_flujo_guarda_intenciones() -> None:
    """fluir clasifica el último mensaje, lo usa en la política y guarda la intención en la sesión."""
    guardados = {n: getattr(rp, n) for n in ("buscar", "pedir_flujo", "hablar", "generar_intencion", "embeber_intencion")}
    vistos = []
    try:
        rp.buscar = lambda q: [{"passage_id": "p1", "page": 16, "title": "Acentuación", "text": "x", "score": 0.8}]

        def flujo(body):
            vistos.append(body["contents"][-1]["parts"][0]["text"])
            return iter([{"text": "Te doy una pista: mira la segunda oración y fíjate en las palabras agudas."}, {"fin": "STOP"}])

        rp.pedir_flujo = flujo
        rp.hablar = lambda *a, **k: "x"
        rp.embeber_intencion = None  # sin embeddings: decide el modelo falso
        respuestas = iter(['{"intencion": "ejercicio"}', '{"intencion": "ayuda"}'])
        rp.generar_intencion = lambda s, u: next(respuestas)
        mensajes = [{"role": "user", "content": "¿Cuál es el sujeto de «Llegaron temprano»?"}]
        fin = [e for e in rp.fluir({"messages": mensajes, "prueba": None}) if e["tipo"] == "fin"][0]
        prueba = fin["prueba"]
        assert fin["politica"] == "pista" and prueba["intenciones"] == {it.huella(mensajes[0]["content"]): "ejercicio"}, fin
        mensajes += [{"role": "assistant", "content": fin["texto"]}, {"role": "user", "content": "no cacho"}]
        fin = [e for e in rp.fluir({"messages": mensajes, "prueba": prueba}) if e["tipo"] == "fin"][0]
        assert fin["politica"] == "pista" and len(fin["prueba"]["intenciones"]) == 2, fin
        assert "Política de este turno: pista" in vistos[-1]
        # Apagada con PLUMA_INTENCION=0: no se clasifica nada y no se guarda la clave.
        os.environ["PLUMA_INTENCION"] = "0"
        rp.generar_intencion = lambda s, u: (_ for _ in ()).throw(AssertionError("no debía llamarse"))
        fin = [e for e in rp.fluir({"messages": mensajes[:1], "prueba": None}) if e["tipo"] == "fin"][0]
        assert not (isinstance(fin.get("prueba"), dict) and fin["prueba"].get("intenciones")), fin
    finally:
        os.environ.pop("PLUMA_INTENCION", None)
        for nombre, valor in guardados.items():
            setattr(rp, nombre, valor)


PRUEBAS = [
    prueba_ejemplos_sin_modelo,
    prueba_dudoso_va_al_modelo,
    prueba_fallas_bajan_a_reglas,
    prueba_vectores_en_segundo_plano,
    prueba_memoria_de_la_sesion,
    prueba_politica_con_frases_nuevas,
    prueba_revision_texto_corto,
    prueba_puntuacion_solo_signos,
    prueba_flujo_guarda_intenciones,
]


def main() -> None:
    for prueba in PRUEBAS:
        prueba()
    print(f"intencion: {len(PRUEBAS)} pruebas · cascada ejemplos → modelo → reglas · frases nuevas · texto corto · puntuación")


if __name__ == "__main__":
    main()

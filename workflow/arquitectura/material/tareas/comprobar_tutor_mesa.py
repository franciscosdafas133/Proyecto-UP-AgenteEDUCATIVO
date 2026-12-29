#!/usr/bin/env python3
"""Tarea 04 de la versión nueva (tutor): la mesa de trabajo, sin red.

Comprueba que una mesa vacía, vieja o rota se abre vacía, que un trabajo nuevo manda el anterior a pausa, que la pausa
guarda tres, que la vista de Luna no trae la corrección ni el subtipo de un punto pendiente, que deshacer retrocede un
solo paso, que un texto largo se guarda entero y que mil mesas al azar se abren y se guardan sin error.
"""
import json
import os
import random
import sys
from pathlib import Path

os.environ.setdefault("PLUMA_SIN_RED", "1")
MATERIAL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(MATERIAL))

from tutor import mesa  # noqa: E402


def trabajo(id_: str, texto: str = "Tengo dos casa.", puntos=None, clase: str = "texto") -> dict:
    return {"id": id_, "clase": clase, "texto": texto, "pregunta": "", "tema": "", "puntos": puntos or [],
            "dudosos": 0, "reto_id": ""}


def punto(n: int = 1, estado: str = "pendiente", **cambios) -> dict:
    base = {"n": n, "tipo": "concordancia", "tema": "plural", "inicio": 10, "fin": 14, "fragmento": "casa",
            "correccion": "casas", "cita": "El sustantivo concuerda en número.", "pagina": 21,
            "por_que": "dos pide plural", "estado": estado, "ayudas": 1, "fallos": 0}
    return {**base, **cambios}


def prueba_vacia_rota_o_vieja() -> None:
    for crudo in (None, {}, {"abierto": 5}, "x", [], 7, {"version": 0}, {"version": 1, "abierto": 5}):
        abierta = mesa.abrir(crudo)
        assert abierta == mesa.vacia(), (crudo, abierta)
        assert mesa.guardar(abierta) == mesa.vacia()


def prueba_vacia_no_se_comparte() -> None:
    una = mesa.vacia()
    una["pausa"].append("x")
    assert mesa.vacia()["pausa"] == []


def prueba_trabajo_nuevo_pausa_el_anterior() -> None:
    m = mesa.abrir_trabajo(mesa.vacia(), trabajo("a"))
    m = mesa.abrir_trabajo(m, trabajo("b"))
    assert m["abierto"]["id"] == "b"
    assert [t["id"] for t in m["pausa"]] == ["a"]


def prueba_cuarto_en_pausa_sale_el_mas_viejo() -> None:
    m = mesa.vacia()
    for id_ in "abcde":
        m = mesa.abrir_trabajo(m, trabajo(id_))
    assert m["abierto"]["id"] == "e"
    assert [t["id"] for t in m["pausa"]] == ["b", "c", "d"], m["pausa"]


def prueba_retomar() -> None:
    m = mesa.vacia()
    for id_ in "abc":
        m = mesa.abrir_trabajo(m, trabajo(id_))
    m = mesa.retomar(m, "a")
    assert m["abierto"]["id"] == "a"
    assert [t["id"] for t in m["pausa"]] == ["b", "c"]
    m = mesa.retomar(m)
    assert m["abierto"]["id"] == "c" and [t["id"] for t in m["pausa"]] == ["b", "a"]
    assert mesa.retomar(m, "no-existe") == m


def prueba_pausar() -> None:
    m = mesa.pausar(mesa.abrir_trabajo(mesa.vacia(), trabajo("a")))
    assert m["abierto"] is None and [t["id"] for t in m["pausa"]] == ["a"]
    assert mesa.pausar(mesa.vacia()) == mesa.vacia()


def prueba_punto_actual() -> None:
    puntos = [punto(1, "resuelto"), punto(2, "pendiente"), punto(3, "pendiente")]
    m = mesa.abrir_trabajo(mesa.vacia(), trabajo("a", puntos=puntos))
    assert mesa.punto_actual(m)["n"] == 2
    assert mesa.punto_actual(mesa.vacia()) is None
    hecho = mesa.abrir_trabajo(mesa.vacia(), trabajo("a", puntos=[punto(1, "resuelto")]))
    assert mesa.punto_actual(hecho) is None


def prueba_vista_no_revela() -> None:
    texto = "Tengo dos casa. Mañana vuelvo."
    puntos = [punto(1, "resuelto", tipo="tilde", tema="aguda", correccion="Mañana"), punto(2, "pendiente", fallos=1)]
    m = mesa.abrir_trabajo(mesa.vacia(), trabajo("a", texto=texto, puntos=puntos))
    v = mesa.vista(m)
    assert isinstance(v, str) and texto in v
    for prohibido in ("casas", "plural", "dos pide plural", "El sustantivo concuerda", "correccion", "por_que"):
        assert prohibido not in v, (prohibido, v)
    assert "concordancia" in v, "el tipo general sí se ve"
    assert "Tengo dos casa." in v and "fallos: 1" in v and "ayudas dadas: 1" in v, v


def prueba_vista_encontrado_tampoco_revela() -> None:
    m = mesa.abrir_trabajo(mesa.vacia(), trabajo("a", puntos=[punto(1, "encontrado")]))
    v = mesa.vista(m)
    assert "casas" not in v and "plural" not in v, v


def prueba_vista_con_pausa_y_vacia() -> None:
    m = mesa.abrir_trabajo(mesa.vacia(), trabajo("a", puntos=[punto(1)]))
    m = mesa.abrir_trabajo(m, trabajo("b", texto="Otra cosa."))
    v = mesa.vista(m)
    assert "Otra cosa." in v and "pausa" in v.lower()
    assert "casas" not in v and "plural" not in v, v
    assert isinstance(mesa.vista(mesa.vacia()), str)
    assert isinstance(mesa.vista(None), str)


def prueba_deshacer_un_solo_paso() -> None:
    m = mesa.abrir_trabajo(mesa.vacia(), trabajo("a"))
    m = mesa.abrir_trabajo(m, trabajo("b"))
    una = mesa.deshacer(m)
    assert una["abierto"]["id"] == "a" and una["pausa"] == []
    dos = mesa.deshacer(una)
    assert dos["abierto"]["id"] == "a" and dos["pausa"] == [], "el segundo deshacer no retrocede más"
    assert mesa.deshacer(mesa.vacia()) == mesa.vacia()


def prueba_recordar_antes() -> None:
    m = mesa.abrir_trabajo(mesa.vacia(), trabajo("a", puntos=[punto(1)]))
    m = mesa.recordar_antes(m)
    m["abierto"]["puntos"][0]["estado"] = "resuelto"
    atras = mesa.deshacer(m)
    assert atras["abierto"]["puntos"][0]["estado"] == "pendiente"


def prueba_no_cambia_la_mesa_recibida() -> None:
    m = mesa.abrir_trabajo(mesa.vacia(), trabajo("a"))
    copia = json.loads(json.dumps(m))
    mesa.abrir_trabajo(m, trabajo("b"))
    mesa.pausar(m)
    mesa.deshacer(m)
    assert m == copia


def prueba_texto_largo_entero() -> None:
    largo = ("Había una vez un pueblo. " * 300)[:6000]
    assert len(largo) == 6000
    m = mesa.abrir_trabajo(mesa.vacia(), trabajo("a", texto=largo))
    vuelta = mesa.abrir(json.loads(json.dumps(mesa.guardar(m))))
    assert vuelta["abierto"]["texto"] == largo


def prueba_topes() -> None:
    crudo = {**mesa.vacia(),
             "explicado": [{"duda": f"d{i}", "paginas": [i]} for i in range(10)],
             "retos_vistos": [f"r{i}" for i in range(40)],
             "pausa": [trabajo(str(i)) for i in range(5)]}
    m = mesa.abrir(crudo)
    assert [e["duda"] for e in m["explicado"]] == [f"d{i}" for i in range(4, 10)]
    assert m["retos_vistos"] == [f"r{i}" for i in range(10, 40)]
    assert [t["id"] for t in m["pausa"]] == ["2", "3", "4"]


def prueba_descarta_lo_que_no_entiende() -> None:
    raro = {**punto(1), "tipo": "otra-cosa"}
    crudo = {**mesa.vacia(), "abierto": {**trabajo("a", puntos=[raro, punto(2), "x"]), "clave": "secreta"},
             "pausa": [trabajo("b"), {"id": "c", "clase": "nada"}, 3],
             "explicado": [{"duda": "tilde", "paginas": [3, "x"]}, {"paginas": [1]}],
             "retos_vistos": ["r1", 5], "otra": 1}
    m = mesa.abrir(crudo)
    assert [p["n"] for p in m["abierto"]["puntos"]] == [2]
    assert "clave" not in m["abierto"] and "otra" not in m
    assert [t["id"] for t in m["pausa"]] == ["b"]
    assert m["explicado"] == [{"duda": "tilde", "paginas": [3]}]
    assert m["retos_vistos"] == ["r1"]


def prueba_vista_sin_subtipo_si_queda_pendiente() -> None:
    texto = "El baul estaba en el rio. Leia mucho."
    puntos = [punto(1, "resuelto", tipo="tilde", tema="hiato", inicio=3, fin=7),
              punto(2, "pendiente", tipo="tilde", tema="hiato", inicio=21, fin=24)]
    v = mesa.vista(mesa.abrir_trabajo(mesa.vacia(), trabajo("a", texto=texto, puntos=puntos)))
    assert "hiato" not in v, v
    assert "tilde" in v


def prueba_antes_roto_se_descarta() -> None:
    m = mesa.abrir_trabajo(mesa.vacia(), trabajo("a"))
    for roto in ({"basura": 1}, {"abierto": 5, "pausa": []}, {"abierto": None, "pausa": "x"}, "x"):
        abierta = mesa.abrir({**mesa.guardar(m), "antes": roto})
        assert abierta["antes"] is None, (roto, abierta["antes"])
        assert mesa.deshacer(abierta)["abierto"]["id"] == "a", roto


def prueba_sin_duplicados() -> None:
    m = mesa.abrir({**mesa.vacia(), "retos_vistos": ["r1", "r2", "r1"],
                    "pausa": [trabajo("a", texto="viejo"), trabajo("b"), trabajo("a", texto="nuevo")]})
    assert m["retos_vistos"] == ["r2", "r1"]
    assert [(t["id"], t["texto"]) for t in m["pausa"]] == [("b", "Tengo dos casa."), ("a", "nuevo")]
    m = mesa.abrir_trabajo(mesa.vacia(), trabajo("a", texto="viejo"))
    m = mesa.abrir_trabajo(m, trabajo("b"))
    m = mesa.abrir_trabajo(m, trabajo("a", texto="nuevo"))
    assert m["abierto"]["texto"] == "nuevo" and [t["id"] for t in m["pausa"]] == ["b"], m
    m = mesa.retomar(mesa.pausar(m), "b")
    assert [t["id"] for t in m["pausa"]] == ["a"]


def prueba_vista_sin_lineas_de_mas() -> None:
    reto = {**trabajo("r", clase="reto", puntos=[punto(1), punto(2)]), "tema": "hiato"}
    v = mesa.vista(mesa.abrir_trabajo(mesa.vacia(), reto))
    # «Quedan N errores confirmados» volvió el 29/12 (banco ronda 4): sin la cuenta, Luna inventaba otros errores.
    assert "Tema del ejercicio" not in v and "hiato" not in v, v


def _azar(r: random.Random, hondo: int = 0):
    hojas = [None, True, 0, -3, 7, 2.5, "", "texto", "tilde", "pendiente", "resuelto", "texto", "reto", [], {}]
    if hondo > 3 or r.random() < 0.35:
        return r.choice(hojas)
    claves = list(mesa.vacia()) + list(trabajo("x")) + list(punto()) + ["duda", "paginas", "otra"]
    if r.random() < 0.4:
        return [_azar(r, hondo + 1) for _ in range(r.randint(0, 6))]
    return {r.choice(claves): _azar(r, hondo + 1) for _ in range(r.randint(0, 8))}


def _mesa_al_azar(r: random.Random):
    if r.random() < 0.5:
        return _azar(r)
    m = mesa.vacia()
    for _ in range(r.randint(0, 6)):
        puntos = [punto(i, r.choice(["pendiente", "encontrado", "resuelto", "explicado", "x"]),
                        ayudas=r.randint(-1, 5), fallos=r.choice([0, 1, 2, 9, "x"])) for i in range(r.randint(0, 4))]
        m = r.choice([mesa.abrir_trabajo, mesa.abrir_trabajo, lambda a, _: mesa.pausar(a),
                      lambda a, _: mesa.retomar(a), lambda a, _: mesa.deshacer(a)])(m, trabajo(str(r.random()), puntos=puntos))
    m["version"] = r.choice([1, 1, 1, 0, "1"])
    m["pausa"] = m["pausa"] + [_azar(r) for _ in range(r.randint(0, 2))]
    return m


def prueba_mil_mesas_al_azar() -> None:
    r = random.Random(4)
    for _ in range(1000):
        crudo = _mesa_al_azar(r)
        abierta = mesa.abrir(crudo)
        guardada = mesa.guardar(abierta)
        assert json.loads(json.dumps(guardada)) == guardada
        assert mesa.abrir(guardada) == guardada, "abrir lo guardado no cambia nada"
        assert len(guardada["pausa"]) <= 3 and len(guardada["explicado"]) <= 6
        assert len(guardada["retos_vistos"]) <= 30
        mesa.vista(abierta)
        mesa.punto_actual(abierta)
        mesa.deshacer(mesa.pausar(abierta))


def prueba_vista_dice_cuantos_errores_confirmados_quedan() -> None:
    """29/12, banco ronda 4: sin saber cuántos errores había, Luna inventó un segundo («los dos verbos»)."""
    puntos = [{"n": 1, "tipo": "tilde", "tema": "acentuacion", "inicio": 0, "fin": 5, "fragmento": "grito",
               "correccion": "gritó", "estado": "pendiente"},
              {"n": 2, "tipo": "signo", "tema": "coma", "inicio": 6, "fin": 9, "fragmento": "Ana mi",
               "correccion": "Ana, mi", "estado": "pendiente"}]
    m = mesa.abrir_trabajo(mesa.vacia(), {"id": "c", "clase": "texto", "texto": "grito Ana mi prima.", "puntos": puntos})
    v = mesa.vista(m)
    assert "2 errores confirmados" in v and "únicos" in v, v
    assert "gritó" not in v and "Ana, mi" not in v and "acentuacion" not in v, v


if __name__ == "__main__":
    pruebas = [v for k, v in sorted(globals().items()) if k.startswith("prueba_")]
    for prueba in pruebas:
        prueba()
        print("ok", prueba.__name__)
    print(f"{len(pruebas)} pruebas de la tarea 04")

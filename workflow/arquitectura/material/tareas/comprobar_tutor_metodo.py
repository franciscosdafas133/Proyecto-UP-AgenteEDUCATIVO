#!/usr/bin/env python3
"""Tarea 11 de la versión nueva (tutor): la escalera de ayudas, sin red.

Comprueba la tabla «El método»: abrir da la ayuda 1; trabarse sube un nivel y a la tercera da la solución; dos fallos
dan la solución; pedir la respuesta avanza sin contar un fallo; encontrar no cuenta nada; resolver abre el punto
siguiente con su cuenta en cero, o termina. Y que en 2.000 secuencias al azar ninguna ayuda del 1 al 3 lleva la
corrección ni el subtipo.
"""
import json
import os
import random
import re
import sys
from pathlib import Path

os.environ.setdefault("PLUMA_SIN_RED", "1")
MATERIAL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(MATERIAL))

from tutor import metodo  # noqa: E402

TEXTO = "Tengo dos casa. El baul estaba en el rio. Leia mucho."


def punto(n: int = 1, estado: str = "pendiente", **cambios) -> dict:
    base = {"n": n, "tipo": "concordancia", "tema": "plural", "inicio": 10, "fin": 14, "fragmento": "casa",
            "correccion": "casas", "cita": "El sustantivo concuerda en número: dos casas, tres libros.",
            "pagina": 21, "por_que": "dos pide plural", "estado": estado, "ayudas": 0, "fallos": 0}
    return {**base, **cambios}


def trabajo(puntos=None, texto: str = TEXTO) -> dict:
    return {"id": "a", "clase": "texto", "texto": texto, "pregunta": "", "tema": "", "dudosos": 0, "reto_id": "",
            "puntos": puntos if puntos is not None else [punto(1)]}


def tres_puntos() -> list:
    return [punto(1),
            punto(2, tipo="tilde", tema="hiato", inicio=19, fin=23, fragmento="baul", correccion="baúl",
                  cita="Se tilda la vocal cerrada tónica junto a una abierta: baúl, país.", pagina=8,
                  por_que="u tónica junto a a"),
            punto(3, tipo="tilde", tema="hiato", inicio=42, fin=46, fragmento="Leia", correccion="Leía",
                  cita="La cerrada tónica lleva tilde: leía, oír.", pagina=8, por_que="í tónica junto a a")]


ORACIONES = ["Tengo dos casa.", "El baul estaba en el rio.", "Leia mucho.", "El baul y el arbol.",
             "Leia, dijo, que el camion vino."]


def oracion_de(p: dict) -> str:
    """En la tutoría la oración la arma quien llama (con `revisar.oraciones`); aquí, una lista fija."""
    return next(o for o in ORACIONES if p["fragmento"] in o)


def avanzar(t: dict, suceso: str, n=None):
    return metodo.avanzar(t, suceso, n, oracion_de=oracion_de)


def seguir(t: dict, *sucesos: str):
    ayudas = []
    for suceso in sucesos:
        t, ayuda = avanzar(t, suceso)
        ayudas.append(ayuda)
    return t, ayudas


def prueba_abre_da_ayuda_1() -> None:
    t, ayuda = avanzar(trabajo(), "abre")
    assert ayuda == {"nivel": 1, "tipo": "concordancia", "oracion": "Tengo dos casa."}, ayuda
    assert t["puntos"][0]["ayudas"] == 1 and t["puntos"][0]["fallos"] == 0


def prueba_se_traba_tres_veces() -> None:
    t, ayudas = seguir(trabajo(), "abre", "se_trabo", "se_trabo", "se_trabo")
    assert [a["nivel"] for a in ayudas] == [1, 2, 3, "solucion"], ayudas
    dos, tres, sol = ayudas[1:]
    assert set(dos) == {"nivel", "tipo", "oracion", "regla"}, dos
    assert set(tres) == {"nivel", "tipo", "oracion", "regla", "lugar"}, tres
    assert tres["lugar"] == "casa"
    assert sol["correccion"] == "casas" and sol["pagina"] == 21 and sol["por_que"] == "dos pide plural"
    assert sol["regla"] == "El sustantivo concuerda en número: dos casas, tres libros.", "la solución trae la regla entera"
    assert t["puntos"][0]["estado"] == "explicado" and t["puntos"][0]["fallos"] == 0


def prueba_falla_falla() -> None:
    t, ayudas = seguir(trabajo(), "abre", "fallo", "fallo")
    assert [a["nivel"] for a in ayudas] == [1, 2, "solucion"], ayudas
    assert t["puntos"][0]["fallos"] == 2 and t["puntos"][0]["estado"] == "explicado"


def prueba_pide_respuesta() -> None:
    assert metodo.PEDIR_RESPUESTA_AVANZA is True
    t, ayudas = seguir(trabajo(), "abre", "pide_respuesta")
    assert ayudas[1]["nivel"] == 2 and t["puntos"][0]["fallos"] == 0 and t["puntos"][0]["ayudas"] == 2


def prueba_pide_respuesta_sin_avanzar() -> None:
    antes = metodo.PEDIR_RESPUESTA_AVANZA
    metodo.PEDIR_RESPUESTA_AVANZA = False
    try:
        t, ayudas = seguir(trabajo(), "abre", "pide_respuesta")
        assert ayudas[1]["nivel"] == 1 and t["puntos"][0]["ayudas"] == 1 and t["puntos"][0]["fallos"] == 0
    finally:
        metodo.PEDIR_RESPUESTA_AVANZA = antes


def prueba_encuentra_no_cuenta() -> None:
    t, ayudas = seguir(trabajo(), "abre", "fallo", "encuentra")
    p = t["puntos"][0]
    assert p["ayudas"] == 2 and p["fallos"] == 1 and p["estado"] == "encontrado", p
    assert ayudas[2]["nivel"] == 2, "repite la ayuda en la que estaba"
    t, ayudas = seguir(t, "fallo")
    assert ayudas[0]["nivel"] == "solucion", "encontrar no borra los fallos"


def prueba_parcial_no_cuenta() -> None:
    t, ayudas = seguir(trabajo(), "abre", "fallo", "parcial")
    p = t["puntos"][0]
    assert p["ayudas"] == 2 and p["fallos"] == 1 and p["estado"] == "pendiente", p
    assert ayudas[2]["nivel"] == 2, "repite la ayuda en la que estaba"
    t, ayudas = seguir(t, "parcial", "parcial", "se_trabo")
    assert [a["nivel"] for a in ayudas] == [2, 2, 3], ayudas
    t, ayudas = seguir(t, "encuentra", "parcial")
    assert t["puntos"][0]["estado"] == "encontrado", "parcial no borra que ya lo encontró"


def prueba_ayuda_para_recibe_la_oracion() -> None:
    ayuda = metodo.ayuda_para(punto(1), 1, "Tengo dos casa.")
    assert ayuda == {"nivel": 1, "tipo": "concordancia", "oracion": "Tengo dos casa."}, ayuda
    _, ayuda = metodo.avanzar(trabajo(), "abre")
    assert ayuda["oracion"] == TEXTO, "sin quien arme la oración, va el texto entero: metodo no corta oraciones"
    assert not hasattr(metodo, "_oracion")


def prueba_resuelve_1_de_3() -> None:
    t, ayudas = seguir(trabajo(tres_puntos()), "abre", "fallo", "corrige")
    assert [p["estado"] for p in t["puntos"]] == ["resuelto", "pendiente", "pendiente"]
    assert ayudas[2] == {"nivel": 1, "tipo": "tilde", "oracion": "El baul estaba en el rio."}, ayudas[2]
    assert t["puntos"][1]["ayudas"] == 1 and t["puntos"][1]["fallos"] == 0


def prueba_resuelve_todo_termina() -> None:
    t, ayudas = seguir(trabajo(tres_puntos()), "abre", "corrige", "corrige", "corrige")
    assert ayudas[-1] == "terminado", ayudas[-1]
    assert [p["estado"] for p in t["puntos"]] == ["resuelto"] * 3
    t, ayuda = avanzar(t, "se_trabo")
    assert ayuda == "terminado"


def prueba_cuenta_en_cero_aunque_venga_sucia() -> None:
    puntos = tres_puntos()
    puntos[1].update(ayudas=0, fallos=1)
    t, ayudas = seguir(trabajo(puntos), "abre", "corrige")
    assert t["puntos"][1]["fallos"] == 0 and t["puntos"][1]["ayudas"] == 1 and ayudas[1]["nivel"] == 1


def prueba_corrige_otro_punto() -> None:
    t, _ = seguir(trabajo(tres_puntos()), "abre", "se_trabo")
    t, ayuda = avanzar(t, "corrige", n=3)
    assert [p["estado"] for p in t["puntos"]] == ["pendiente", "pendiente", "resuelto"]
    assert ayuda["nivel"] == 2 and t["puntos"][0]["ayudas"] == 2, "el punto actual sigue donde estaba"


def prueba_solucion_y_luego_corrige() -> None:
    t, _ = seguir(trabajo(tres_puntos()), "abre", "fallo", "fallo")
    assert t["puntos"][0]["estado"] == "explicado"
    t, ayuda = avanzar(t, "abre")
    assert ayuda["nivel"] == 1 and ayuda["tipo"] == "tilde", "abre el punto siguiente"
    t, ayuda = avanzar(t, "corrige", n=1)
    assert t["puntos"][0]["estado"] == "resuelto" and ayuda["nivel"] == 1 and t["puntos"][1]["ayudas"] == 1


def prueba_abre_dos_veces_no_cuenta() -> None:
    t, ayudas = seguir(trabajo(), "abre", "se_trabo", "abre")
    assert ayudas[2]["nivel"] == 2 and t["puntos"][0]["ayudas"] == 2


def prueba_tapa_la_palabra_corregida() -> None:
    p = punto(1, fragmento="dos casa", correccion="dos casas", cita="Concuerdan en número: Casas grandes, dos casas.")
    _, ayudas = seguir(trabajo([p]), "abre", "se_trabo", "se_trabo")
    for ayuda in ayudas[1:]:
        assert "casas" not in ayuda["regla"].lower(), ayuda
        assert "Concuerdan en número" in ayuda["regla"], ayuda


def prueba_no_cambia_lo_recibido() -> None:
    t = trabajo(tres_puntos())
    copia = json.loads(json.dumps(t))
    for suceso in metodo.SUCESOS:
        if suceso != "parcial":
            avanzar(t, suceso)
    assert t == copia


def prueba_suceso_desconocido() -> None:
    try:
        avanzar(trabajo(), "saluda")
    except ValueError:
        return
    raise AssertionError("un suceso que no existe no puede pasar callado")


# --- 2.000 secuencias al azar ---------------------------------------------------------------------------------

PALABRAS = [("casa", "casas", "plural", "concordancia"), ("baul", "baúl", "hiato", "tilde"),
            ("arbol", "árbol", "grave", "tilde"), ("dijo, que", "dijo que", "coma", "signo"),
            ("camion", "camión", "aguda", "tilde"), ("Leia", "Leía", "hiato", "tilde")]
CITAS = ["Se escribe {c} con tilde.", "{C} es la forma correcta en plural.", "Regla general de número.",
         "Ejemplos: {c}, otro."]


def _punto_al_azar(r: random.Random, n: int, texto: str) -> dict:
    fragmento, correccion, tema, tipo = r.choice(PALABRAS)
    cita = r.choice(CITAS).format(c=correccion, C=correccion.capitalize())
    inicio = texto.find(fragmento)
    return punto(n, tipo=tipo, tema=tema, fragmento=fragmento, correccion=correccion, cita=cita,
                 inicio=max(inicio, 0), fin=max(inicio, 0) + len(fragmento), por_que=f"porque {tema}")


def _textos(ayuda: dict) -> str:
    return " ".join(str(v) for v in ayuda.values()).lower()


def _tiene(texto: str, palabra: str) -> bool:
    return re.search(rf"(?<!\w){re.escape(palabra.lower())}(?!\w)", texto) is not None


def prueba_2000_secuencias_no_revelan() -> None:
    r = random.Random(11)
    sucesos = list(metodo.SUCESOS)
    vistas = 0
    for _ in range(2000):
        texto = "Tengo dos casa. El baul y el arbol. Leia, dijo, que el camion vino."
        t = trabajo([_punto_al_azar(r, i, texto) for i in range(1, r.randint(1, 4))], texto=texto)
        for suceso in ["abre"] + [r.choice(sucesos) for _ in range(r.randint(1, 10))]:
            actual = next((p for p in t["puntos"] if p["estado"] in ("pendiente", "encontrado")), None)
            t, ayuda = avanzar(t, suceso)
            if ayuda == "terminado" or ayuda["nivel"] == "solucion":
                continue
            p = next(p for p in t["puntos"] if p["estado"] in ("pendiente", "encontrado"))
            assert actual is None or p["n"] >= actual["n"]
            todo = _textos(ayuda)
            assert not _tiene(todo, p["correccion"]), (suceso, ayuda, p)
            assert "tema" not in ayuda and "correccion" not in ayuda and "por_que" not in ayuda, ayuda
            assert p["tema"] not in _textos({k: v for k, v in ayuda.items() if k != "regla"}), (ayuda, p)
            assert 0 <= p["ayudas"] <= 3 and 0 <= p["fallos"] <= 2, p
            vistas += 1
    assert vistas > 4000, vistas


if __name__ == "__main__":
    pruebas = [v for k, v in sorted(globals().items()) if k.startswith("prueba_")]
    for prueba in pruebas:
        prueba()
        print("ok", prueba.__name__)
    print(f"{len(pruebas)} pruebas de la tarea 11")

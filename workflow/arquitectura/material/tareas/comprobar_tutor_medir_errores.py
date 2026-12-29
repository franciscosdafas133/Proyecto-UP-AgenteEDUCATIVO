#!/usr/bin/env python3
"""Tarea 10 de la versión nueva (tutor): la herramienta que mide el detector, sin red.

`revisar` es un doble y las oraciones son inventadas aquí (las de la medición real viven fuera del repositorio).
Comprueba: un doble que acierta todo da 100 % y 0 inventados; uno que inventa aparece en los fallos; en un mensaje
con saludo solo cuenta su texto; la otra corrección que permite la nota vale; los dudosos y los «no se pudo» se
cuentan; el modelo se pone por variable y se devuelve; el tope corta; el informe no se escribe dentro del repositorio.
"""
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("PLUMA_SIN_RED", "1")
MATERIAL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(MATERIAL))

import proveedor_openai as PO  # noqa: E402
from tutor import medir_errores as M  # noqa: E402

DATOS = [
    {"id": "A1", "grupo": "tildes", "texto": "El raton comio queso.",
     "errores": [{"fragmento": "raton", "correccion": "ratón"}, {"fragmento": "comio", "correccion": "comió"}]},
    {"id": "A2", "grupo": "tildes", "texto": "El gato duerme mucho.", "errores": [], "nota": "Está bien escrita"},
    {"id": "B1", "grupo": "signos", "texto": "Ana mi prima canta.",
     "errores": [{"fragmento": "Ana mi", "correccion": "Ana, mi"}, {"fragmento": "prima canta", "correccion": "prima, canta"}]},
    {"id": "C1", "grupo": "concordancia", "texto": "Los perro ladró.",
     "errores": [{"fragmento": "Los perro", "correccion": "El perro"}], "nota": "También vale «Los perros ladraron»"},
    {"id": "D1", "grupo": "parrafo", "texto": "hola profe, mira esto: El arbol crecio. gracias!!",
     "errores": [{"fragmento": "arbol", "correccion": "árbol"}, {"fragmento": "crecio", "correccion": "creció"}],
     "nota": "El saludo, el pedido y «gracias» no se revisan"},
]
TIPO = {"tildes": "tilde", "signos": "signo", "concordancia": "concordancia", "parrafo": "tilde"}


def punto(texto: str, fragmento: str, correccion: str, tipo: str = "tilde", n: int = 1) -> dict:
    inicio = texto.index(fragmento)
    return {"n": n, "tipo": tipo, "tema": "x", "inicio": inicio, "fin": inicio + len(fragmento),
            "fragmento": fragmento, "correccion": correccion, "cita": "", "pagina": 1, "por_que": ""}


def perfecto(texto: str, fecha) -> dict:
    dato = next(d for d in DATOS if d["texto"] == texto)
    puntos = [punto(texto, e["fragmento"], e["correccion"], TIPO[dato["grupo"]], i + 1)
              for i, e in enumerate(dato["errores"])]
    return {"hay_que_trabajar": True, "puntos": puntos, "dudosos": 0} if puntos else {"bien_escrito": True, "temas": []}


def medir(revisar, **opciones):
    return M.medir(DATOS, revisar, **{"modelos": ["luna"], "veces": 2, "tope": 1.0, **opciones})


def grupo(resultado, nombre: str, modelo: str = "luna") -> dict:
    return resultado["modelos"][modelo]["grupos"][nombre]


def prueba_doble_que_acierta_todo() -> None:
    r = medir(perfecto)
    for nombre in ("tildes", "signos", "concordancia", "parrafo"):
        g = grupo(r, nombre)
        assert g["encontrados"] == g["esperados"] > 0 and g["inventados"] == 0, (nombre, g)
    assert grupo(r, "tildes")["esperados"] == 4, grupo(r, "tildes")      # 2 errores × 2 veces
    assert r["modelos"]["luna"]["fallos"] == [], r["modelos"]["luna"]["fallos"]
    assert "100 %" in M.informe(r)


def prueba_doble_que_inventa_aparece_en_los_fallos() -> None:
    def inventa(texto, fecha):
        if texto == "El gato duerme mucho.":
            return {"hay_que_trabajar": True, "puntos": [punto(texto, "duerme", "duérme")], "dudosos": 0}
        return perfecto(texto, fecha)
    r = medir(inventa)
    assert grupo(r, "tildes")["inventados"] == 2, grupo(r, "tildes")    # una por vuelta
    fallos = r["modelos"]["luna"]["fallos"]
    assert any(f["clase"] == "inventado" and f["id"] == "A2" and f["vuelta"] == 2 and "duérme" in f["detalle"]
               for f in fallos), fallos
    assert "duérme" in M.informe(r)
    assert "no cumple" in M.veredicto(r).lower(), M.veredicto(r)


def prueba_lo_omitido_aparece_en_los_fallos() -> None:
    def omite(texto, fecha):
        dato = perfecto(texto, fecha)
        if texto == "El raton comio queso.":
            dato["puntos"] = dato["puntos"][:1]
        return dato
    g = grupo(medir(omite), "tildes")
    assert (g["encontrados"], g["esperados"]) == (2, 4), g
    assert any(f["clase"] == "omitido" and "comio" in f["detalle"] for f in medir(omite)["modelos"]["luna"]["fallos"])


def prueba_saludo_dentro_del_mensaje_solo_cuenta_su_texto() -> None:
    def con_saludo(texto, fecha):
        dato = perfecto(texto, fecha)
        if texto.startswith("hola"):
            dato["puntos"].insert(0, punto(texto, "hola", "Hola"))
        return dato
    g = grupo(medir(perfecto), "parrafo")
    assert (g["encontrados"], g["esperados"], g["inventados"]) == (4, 4, 0), g
    g = grupo(medir(con_saludo), "parrafo")
    assert (g["encontrados"], g["inventados"]) == (4, 2), g


def prueba_la_otra_correccion_de_la_nota_vale() -> None:
    def otra(texto, fecha):
        if texto == "Los perro ladró.":
            return {"hay_que_trabajar": True, "dudosos": 0,
                    "puntos": [punto(texto, "Los perro ladró", "Los perros ladraron", "concordancia")]}
        return perfecto(texto, fecha)
    g = grupo(medir(otra), "concordancia")
    assert (g["encontrados"], g["inventados"]) == (2, 0), g


def prueba_correccion_partida_en_dos_puntos_es_un_acierto() -> None:
    """Medición del 29/12: «está abierta» → «están abiertas» llegó como dos puntos («está»→«están» y «abierta»→
    «abiertas»). Juntos dejan la corrección esperada en su lugar: es un acierto, no dos inventados."""
    texto = "La puerta y la ventana está abierta."
    dato = {"id": "P1", "grupo": "concordancia", "texto": texto,
            "errores": [{"fragmento": "está abierta", "correccion": "están abiertas"}]}
    partido = {"hay_que_trabajar": True, "dudosos": 0,
               "puntos": [punto(texto, "está", "están", "concordancia", 1),
                          punto(texto, "abierta", "abiertas", "concordancia", 2)]}
    cuenta = M.puntuar(dato, partido)
    assert len(cuenta["hallados"]) == 1 and cuenta["inventados"] == [] and cuenta["omitidos"] == [], cuenta
    solo_uno = {**partido, "puntos": partido["puntos"][:1]}
    cuenta = M.puntuar(dato, solo_uno)
    assert cuenta["hallados"] == [] and len(cuenta["inventados"]) == 1, "la mitad no es acierto"


def prueba_mismo_lugar_otro_cambio_no_es_acierto() -> None:
    def distinto(texto, fecha):
        if texto == "El raton comio queso.":
            return {"hay_que_trabajar": True, "dudosos": 0,
                    "puntos": [punto(texto, "raton", "ratón"), punto(texto, "comio", "cómio", n=2)]}
        return perfecto(texto, fecha)
    g = grupo(medir(distinto), "tildes")
    assert (g["encontrados"], g["inventados"]) == (2, 2), g


def prueba_dudosos_y_no_se_pudo_se_cuentan() -> None:
    def flojo(texto, fecha):
        if texto == "Ana mi prima canta.":
            return {"sin_errores_seguros": True, "motivo": "duda", "dudosos": 2}
        if texto == "El raton comio queso.":
            return {"no_se_pudo": True, "motivo": "caída"}
        if texto == "Los perro ladró.":
            raise RuntimeError("se cayó")
        return perfecto(texto, fecha)
    r = medir(flojo)
    s, t, c = grupo(r, "signos"), grupo(r, "tildes"), grupo(r, "concordancia")
    assert (s["dudosos"], s["encontrados"], s["inventados"]) == (4, 0, 0), s
    assert (t["no_se_pudo"], t["encontrados"]) == (2, 0), t
    assert c["no_se_pudo"] == 2, c
    texto = M.informe(r)
    assert "dudosos" in texto.lower() and "no se pudo" in texto.lower()


def prueba_modelo_y_razonamiento_por_variable_y_se_devuelven() -> None:
    os.environ["TUTOR_MODELO_REVISAR"] = "antes"
    os.environ.pop("TUTOR_PENSAMIENTO_REVISAR", None)
    vistos = []

    def mira(texto, fecha):
        vistos.append((os.environ.get("TUTOR_MODELO_REVISAR"), os.environ.get("TUTOR_PENSAMIENTO_REVISAR"),
                       str(fecha)))
        return perfecto(texto, fecha)
    r = medir(mira, modelos=["gpt-6-luna", "gpt-6.1-terra"], veces=1)
    assert {v[0] for v in vistos} == {"gpt-6-luna", "gpt-6.1-terra"}, vistos
    assert {v[1] for v in vistos} == {"high"} and {v[2] for v in vistos} == {"2027-02-13"}, vistos
    assert os.environ["TUTOR_MODELO_REVISAR"] == "antes" and "TUTOR_PENSAMIENTO_REVISAR" not in os.environ
    assert set(r["modelos"]) == {"gpt-6-luna", "gpt-6.1-terra"}


def prueba_costo_tope_y_eleccion_del_mas_barato() -> None:
    def cobra(texto, fecha):
        modelo = os.environ["TUTOR_MODELO_REVISAR"]
        PO.USO.append({"modelo": modelo, "entrada": 1_000_000, "cache": 0, "salida": 0})
        return perfecto(texto, fecha)
    r = medir(cobra, modelos=["gpt-6.1-terra", "gpt-6-luna"], veces=1, tope=100.0)
    assert abs(r["modelos"]["gpt-6-luna"]["costo"] - 0.5) < 1e-9, r["modelos"]["gpt-6-luna"]["costo"]   # 5 × 0,10
    assert r["elegido"] == "gpt-6-luna", r["elegido"]
    assert "gpt-6-luna" in M.veredicto(r)
    r = medir(cobra, modelos=["gpt-6.1-terra", "gpt-6-luna"], veces=1, tope=1.5)
    assert r["cortado"] and r["elegido"] is None, r
    assert "gpt-6-luna" not in r["modelos"] or r["modelos"]["gpt-6-luna"]["completo"] is False
    assert "tope" in M.veredicto(r).lower()


def prueba_ninguno_cumple_lo_dice_claro() -> None:
    r = medir(lambda texto, fecha: {"bien_escrito": True, "temas": []})
    assert r["elegido"] is None
    assert "ninguno cumple" in M.veredicto(r).lower(), M.veredicto(r)


def prueba_informe_nunca_dentro_del_repositorio() -> None:
    raiz = Path(__file__).resolve().parents[4]
    try:
        M.guardar("x", raiz / "informe.md")
        raise AssertionError("escribió dentro del repositorio")
    except ValueError:
        pass
    assert not (raiz / "informe.md").exists()
    fuera = Path(tempfile.mkdtemp(prefix="medir-")) / "sub" / "informe.md"
    M.guardar("hola", fuera)
    assert fuera.read_text(encoding="utf-8") == "hola"


def prueba_lee_el_archivo_y_las_opciones() -> None:
    import json
    archivo = Path(tempfile.mkdtemp(prefix="medir-")) / "datos.json"
    archivo.write_text(json.dumps(DATOS, ensure_ascii=False), encoding="utf-8")
    opciones = M.opciones([str(archivo), "--veces", "1", "--modelos", "a,b", "--tope", "0.5"])
    assert (opciones.veces, opciones.modelos, opciones.tope) == (1, ["a", "b"], 0.5)
    assert M.cargar(opciones.datos) == DATOS
    assert M.opciones([str(archivo)]).veces == 3


if __name__ == "__main__":
    pruebas = [v for k, v in sorted(globals().items()) if k.startswith("prueba_")]
    for prueba in pruebas:
        prueba()
        print("ok", prueba.__name__)
    print(f"{len(pruebas)} pruebas de la tarea 10")

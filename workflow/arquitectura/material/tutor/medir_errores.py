"""Cuánto acierta el detector (tarea 10): errores encontrados e inventados por grupo, tiempo y costo.

Desde workflow/arquitectura/material (las oraciones viven fuera del repositorio y el informe también, porque trae
las soluciones):

    python3 -m tutor.medir_errores RUTA/oraciones.json [--veces 3] [--modelos gpt-6-luna,gpt-6.1-terra]
                                   [--tope 1.0] [--salida RUTA/informe.md]

Un acierto es el mismo lugar (se tocan los tramos o es el mismo fragmento) con el mismo resultado: al aplicar el
cambio del punto, la corrección esperada (o la que permite la nota con «También vale «…»») queda donde cambió.
Los puntos que no aciertan nada son inventados; en un mensaje con saludo, uno en el saludo también lo es.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
import time
from datetime import date
from pathlib import Path

import proveedor_openai as PO
from tutor import traza

FECHA = date(2027, 2, 13)
MODELOS = ["gpt-6-luna", "gpt-6.1-terra"]
UMBRAL = {"tildes": (0, 0.90), "signos": (1, 0.70), "concordancia": (1, 0.70)}   # (máximo inventados, mínimo hallado)
RAIZ = Path(__file__).resolve().parents[4]
SALIDA = Path(tempfile.gettempdir()) / "eduka-tarea10" / "informe.md"
_VALE = re.compile(r"vale «([^»]+)»")


def _lugar(texto: str, punto: dict) -> tuple[int, int] | None:
    fragmento, inicio, fin = str(punto.get("fragmento") or ""), punto.get("inicio"), punto.get("fin")
    if isinstance(inicio, int) and isinstance(fin, int) and 0 <= inicio <= fin and texto[inicio:fin] == fragmento:
        return inicio, fin
    donde = texto.find(fragmento) if fragmento else -1
    return (donde, donde + len(fragmento)) if donde >= 0 else None


def _acierta(texto: str, punto: dict, error: dict, otras: list[str]) -> bool:
    lugar, esperado = _lugar(texto, punto), texto.find(error["fragmento"])
    if lugar is None or esperado < 0:
        return False
    mismo = punto.get("fragmento") == error["fragmento"]
    if not (mismo or (lugar[0] < esperado + len(error["fragmento"]) and esperado < lugar[1])):
        return False
    cambio = str(punto.get("correccion") or "")
    queda = texto[:lugar[0]] + cambio + texto[lugar[1]:]
    desde, hasta = lugar[0], max(lugar[0] + len(cambio), lugar[0] + 1)
    for buscado in [error["correccion"], *otras]:
        k = queda.find(buscado)
        while k >= 0:
            if k < hasta and k + len(buscado) > desde:
                return True
            k = queda.find(buscado, k + 1)
    return False


def _juntos(texto: str, puntos: list[dict], libres: list[int], error: dict, otras: list[str]) -> list[int]:
    """Los puntos libres que tocan el tramo esperado y que, aplicados juntos, dejan la corrección esperada en su lugar
    (una concordancia puede llegar partida en una palabra por punto). [] si no alcanzan."""
    esperado = texto.find(error["fragmento"])
    if esperado < 0:
        return []
    fin_esperado = esperado + len(error["fragmento"])
    tocan = [i for i in libres if (l := _lugar(texto, puntos[i])) and l[0] < fin_esperado and esperado < l[1]]
    if len(tocan) < 2:
        return []
    queda, desde, hasta = texto, esperado, fin_esperado
    for i in sorted(tocan, key=lambda i: _lugar(texto, puntos[i])[0], reverse=True):
        a, b = _lugar(texto, puntos[i])
        cambio = str(puntos[i].get("correccion") or "")
        queda, hasta = queda[:a] + cambio + queda[b:], hasta + len(cambio) - (b - a)
    tramo = queda[min(desde, hasta):max(desde, hasta)]
    return tocan if any(buscado and buscado in tramo for buscado in [error["correccion"], *otras]) else []


def puntuar(dato: dict, resultado: dict) -> dict:
    """Una vuelta de una oración: qué errores esperados halló, qué puntos sobran, dudosos y si no se pudo."""
    errores = dato.get("errores") or []
    if not isinstance(resultado, dict) or resultado.get("no_se_pudo"):
        motivo = resultado.get("motivo", "") if isinstance(resultado, dict) else repr(resultado)
        return {"hallados": [], "omitidos": errores, "inventados": [], "dudosos": 0, "no_se_pudo": str(motivo)}
    puntos = [p for p in resultado.get("puntos") or [] if isinstance(p, dict)] if resultado.get("hay_que_trabajar") \
        else []
    otras, usados, hallados, omitidos = _VALE.findall(dato.get("nota") or ""), set(), [], []
    for error in errores:
        cual = next((i for i, p in enumerate(puntos)
                     if i not in usados and _acierta(dato["texto"], p, error, otras)), None)
        grupo = [cual] if cual is not None else _juntos(dato["texto"], puntos,
                                                        [i for i in range(len(puntos)) if i not in usados], error, otras)
        (hallados if grupo else omitidos).append(error)
        usados.update(grupo)
    return {"hallados": hallados, "omitidos": omitidos, "dudosos": int(resultado.get("dudosos") or 0),
            "inventados": [p for i, p in enumerate(puntos) if i not in usados], "no_se_pudo": None}


def _vuelta(dato: dict, revisar, precios: dict) -> tuple[dict, float, float | None]:
    antes, inicio = len(PO.USO), time.perf_counter()
    try:
        resultado = revisar(dato["texto"], FECHA)
    except Exception as error:   # noqa: BLE001 — una caída cuenta como «no se pudo» y la medición sigue
        resultado = {"no_se_pudo": True, "motivo": f"{type(error).__name__}: {error}"}
    return resultado, time.perf_counter() - inicio, traza.costo(PO.USO[antes:], precios)


def _grupo_vacio() -> dict:
    return {"esperados": 0, "encontrados": 0, "inventados": 0, "dudosos": 0, "no_se_pudo": 0, "segundos": [],
            "costo": 0.0, "sin_precio": 0}


def _anotar(g: dict, fallos: list, dato: dict, vuelta: int, cuenta: dict, segundos: float, gasto) -> None:
    g["esperados"] += len(dato.get("errores") or [])
    g["encontrados"] += len(cuenta["hallados"])
    g["inventados"] += len(cuenta["inventados"])
    g["dudosos"] += cuenta["dudosos"]
    g["no_se_pudo"] += cuenta["no_se_pudo"] is not None
    g["segundos"].append(segundos)
    g["costo"] += gasto or 0.0
    g["sin_precio"] += gasto is None
    base = {"id": dato["id"], "grupo": dato["grupo"], "vuelta": vuelta, "texto": dato["texto"]}
    if cuenta["no_se_pudo"] is not None:
        fallos.append({**base, "clase": "no se pudo", "detalle": cuenta["no_se_pudo"]})
    for e in cuenta["omitidos"]:
        fallos.append({**base, "clase": "omitido", "detalle": f"«{e['fragmento']}» → «{e['correccion']}»"})
    for p in cuenta["inventados"]:
        fallos.append({**base, "clase": "inventado",
                       "detalle": f"«{p.get('fragmento')}» → «{p.get('correccion')}» ({p.get('tipo')}, "
                                  f"{p.get('inicio')}–{p.get('fin')})"})


def _con_modelo(modelo: str, hacer):
    """Corre `hacer()` con el modelo de revisar puesto por variable, en razonamiento alto, y deja todo como estaba."""
    nombres = ("TUTOR_MODELO_REVISAR", "TUTOR_PENSAMIENTO_REVISAR")
    antes = {n: os.environ.get(n) for n in nombres}
    os.environ.update({nombres[0]: modelo, nombres[1]: "high"})
    try:
        return hacer()
    finally:
        for nombre, valor in antes.items():
            if valor is None:
                os.environ.pop(nombre, None)
            else:
                os.environ[nombre] = valor


def _correr(datos: list[dict], revisar, veces: int, tope: float, gastado: float, precios: dict) -> dict:
    grupos, fallos = {}, []
    for dato in datos:
        for vuelta in range(1, veces + 1):
            resultado, segundos, gasto = _vuelta(dato, revisar, precios)
            g = grupos.setdefault(dato["grupo"], _grupo_vacio())
            _anotar(g, fallos, dato, vuelta, puntuar(dato, resultado), segundos, gasto)
            gastado += gasto or 0.0
            if gastado > tope:
                return {"grupos": grupos, "fallos": fallos, "completo": False, "costo": _suma(grupos)}
    return {"grupos": grupos, "fallos": fallos, "completo": True, "costo": _suma(grupos)}


def _suma(grupos: dict) -> float:
    return sum(g["costo"] for g in grupos.values())


def _faltas(medida: dict) -> list[str]:
    """Por qué un modelo no cumple los umbrales de la tarea (vacío si cumple)."""
    faltas = [] if medida["completo"] else ["medición incompleta (tope)"]
    for nombre, (maximo, minimo) in UMBRAL.items():
        g = medida["grupos"].get(nombre)
        if g is None:
            faltas.append(f"{nombre}: sin oraciones")
            continue
        hallado = g["encontrados"] / g["esperados"] if g["esperados"] else 1.0
        if g["inventados"] > maximo:
            faltas.append(f"{nombre}: {g['inventados']} inventados (máximo {maximo})")
        if hallado < minimo:
            faltas.append(f"{nombre}: {hallado:.0%} encontrados (mínimo {minimo:.0%})".replace("%", " %"))
    return faltas


def medir(datos: list[dict], revisar, modelos=MODELOS, veces: int = 3, tope: float = 1.0) -> dict:
    precios, gastado, medidas, cortado = traza._precios(), 0.0, {}, False
    for modelo in modelos:
        medida = _con_modelo(modelo, lambda: _correr(datos, revisar, veces, tope, gastado, precios))
        medida["faltas"] = _faltas(medida)
        medidas[modelo], gastado = medida, gastado + medida["costo"]
        if not medida["completo"]:
            cortado = True
            break
    buenos = [m for m in medidas if not medidas[m]["faltas"]]
    elegido = min(buenos, key=lambda m: medidas[m]["costo"]) if buenos else None
    return {"modelos": medidas, "cortado": cortado, "elegido": elegido, "veces": veces, "tope": tope,
            "fecha": FECHA.isoformat()}


from tutor.medir_informe import guardar, informe, veredicto  # noqa: E402,F401  (el informe usa lo de arriba)


def cargar(ruta) -> list[dict]:
    datos = json.loads(Path(ruta).read_text(encoding="utf-8"))
    if not isinstance(datos, list) or not all(isinstance(d, dict) and {"id", "texto", "grupo"} <= set(d)
                                              for d in datos):
        raise ValueError("oraciones.json debe ser una lista de {id, texto, grupo, errores, nota?}")
    return datos


def opciones(argv: list[str]) -> argparse.Namespace:
    lector = argparse.ArgumentParser(prog="python3 -m tutor.medir_errores", description=__doc__.splitlines()[0])
    lector.add_argument("datos", help="ruta a oraciones.json (fuera del repositorio)")
    lector.add_argument("--veces", type=int, default=3)
    lector.add_argument("--modelos", type=lambda s: [m.strip() for m in s.split(",") if m.strip()], default=MODELOS)
    lector.add_argument("--tope", type=float, default=1.0, help="USD; se corta al pasarlo")
    lector.add_argument("--salida", default=str(SALIDA), help="informe en Markdown (fuera del repositorio)")
    return lector.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    elegidas = opciones(sys.argv[1:] if argv is None else argv)
    from tutor.revisar import revisar   # perezoso: las pruebas usan un doble
    resultado = medir(cargar(elegidas.datos), revisar, elegidas.modelos, elegidas.veces, elegidas.tope)
    texto = informe(resultado)
    ruta = guardar(texto, elegidas.salida)
    print(texto.split("\n## Fallos")[0])
    print(f"\nInforme completo (con fallos): {ruta}")


if __name__ == "__main__":
    main()

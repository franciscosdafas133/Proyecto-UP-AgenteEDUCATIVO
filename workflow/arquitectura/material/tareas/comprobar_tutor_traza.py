#!/usr/bin/env python3
"""Tarea 03 de la versión nueva (tutor): traza local de cada turno, sin red.

Comprueba que con TUTOR_TRAZA=1 se ve la duda buscada y las páginas, que sin la variable no se crea nada, que una
carpeta sin permiso no le quita la respuesta al alumno, que guarda solo los últimos 200 turnos y que --todo muestra
la conversación entera.
"""
import io
import os
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path

os.environ.setdefault("PLUMA_SIN_RED", "1")
MATERIAL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(MATERIAL))

import config  # noqa: E402
import proveedor_openai as PO  # noqa: E402
from tutor import modelo, traza, turno  # noqa: E402

RESPUESTA = "¡Hola! ¿En qué te ayudo?"
modelo.vuelta = lambda *args, **opciones: modelo.Respuesta(texto=RESPUESTA)   # Luna es un doble

CARPETA = Path(tempfile.mkdtemp(prefix="traza-prueba-"))


def con_archivo(nombre: str, activa: bool = True) -> Path:
    traza.ARCHIVO = CARPETA / nombre
    if activa:
        os.environ["TUTOR_TRAZA"] = "1"
    else:
        os.environ.pop("TUTOR_TRAZA", None)
    return traza.ARCHIVO


def vista(*args) -> str:
    salida = io.StringIO()
    with redirect_stdout(salida):
        traza.main(list(args))
    return salida.getvalue()


def prueba_turno_con_busqueda() -> None:
    con_archivo("busqueda.jsonl")
    t = traza.Turno([{"role": "user", "content": "qué es un hiato"}])
    t.paso("buscar_manual", {"duda": "qué es un hiato"}, [{"pagina": 13, "titulo": "Hiato", "texto": "…"}])
    PO.USO.append({"modelo": "gpt-6-luna", "entrada": 1000, "cache": 0, "salida": 100})
    t.cerrar("Un hiato es…")
    texto = vista()
    assert "qué es un hiato" in texto and "buscar_manual" in texto and "13" in texto, texto
    assert "Un hiato es…" in texto and " s" in texto and "USD" in texto, texto
    assert "0.00015" in texto, "1000 de entrada y 100 de salida en gpt-6-luna cuestan 0.00015 USD"


def prueba_sin_variable_no_crea_nada() -> None:
    archivo = con_archivo("apagada.jsonl", activa=False)
    config.FLUJO = "tutor"
    list(turno.fluir({"messages": [{"role": "user", "content": "hola"}], "prueba": {}}))
    assert not archivo.exists()


def prueba_carpeta_sin_permiso() -> None:
    cerrada = CARPETA / "cerrada"
    cerrada.mkdir()
    cerrada.chmod(0o500)
    try:
        con_archivo("cerrada/turnos.jsonl")
        config.FLUJO = "tutor"
        eventos = list(turno.fluir({"messages": [{"role": "user", "content": "hola"}], "prueba": {}}))
        assert eventos[-1]["estado"] == "ok" and RESPUESTA in eventos[-1]["texto"]
    finally:
        cerrada.chmod(0o700)


def prueba_turno_real_queda_anotado() -> None:
    archivo = con_archivo("turno.jsonl")
    config.FLUJO = "tutor"
    list(turno.fluir({"messages": [{"role": "user", "content": "hola"}], "prueba": {}}))
    assert archivo.exists() and "hola" in vista() and RESPUESTA in vista()


def prueba_conserva_200_y_muestra_la_conversacion() -> None:
    con_archivo("muchos.jsonl")
    for i in range(205):
        traza.Turno([{"role": "user", "content": f"otra {i}"}]).cerrar(f"r{i}")
    assert len(traza.ARCHIVO.read_text(encoding="utf-8").splitlines()) == 200
    charla = [{"role": "user", "content": "hola"}]
    traza.Turno(charla).cerrar("¡Hola!")
    charla += [{"role": "assistant", "content": "¡Hola!"}, {"role": "user", "content": "qué es un hiato"}]
    traza.Turno(charla).cerrar("Un hiato es…")
    todo, ultimo = vista("--todo"), vista()
    assert "¡Hola!" in todo and "Un hiato es…" in todo and "otra 204" not in todo, todo
    assert "Un hiato es…" in ultimo and "¡Hola!" not in ultimo


def prueba_no_guarda_claves() -> None:
    con_archivo("claves.jsonl")
    traza.Turno([{"role": "user", "content": "mi clave sk-abcdefghijklmnop123"}]).cerrar("ok")
    assert "sk-abcdefghijklmnop123" not in traza.ARCHIVO.read_text(encoding="utf-8")


def prueba_dos_charlas_que_empiezan_igual() -> None:
    con_archivo("iguales.jsonl")
    a = [{"role": "user", "content": "hola"}]
    traza.Turno(a).cerrar("A1")
    b = [{"role": "user", "content": "hola"}]
    traza.Turno(b).cerrar("B1")
    traza.Turno(b + [{"role": "assistant", "content": "B1"}, {"role": "user", "content": "sigo"}]).cerrar("B2")
    todo = vista("--todo")
    assert "B1" in todo and "B2" in todo and "A1" not in todo, todo


def prueba_linea_cortada_no_rompe_la_vista() -> None:
    archivo = con_archivo("cortada.jsonl")
    traza.Turno([{"role": "user", "content": "hola"}]).cerrar("bien")
    with archivo.open("a", encoding="utf-8") as f:
        f.write('{"conversacion": "x", "mens\n')
    assert "bien" in vista()


def prueba_solo_la_lee_su_dueno() -> None:
    archivo = con_archivo("permisos.jsonl")
    traza.Turno([{"role": "user", "content": "hola"}]).cerrar("ok")
    assert archivo.stat().st_mode & 0o077 == 0, oct(archivo.stat().st_mode)


def prueba_mensaje_raro_no_rompe_el_turno() -> None:
    con_archivo("raro.jsonl")
    config.FLUJO = "tutor"
    for messages in (["hola"], [None, {"role": "user", "content": "hola"}], "hola"):
        assert list(turno.fluir({"messages": messages, "prueba": {}}))[-1]["estado"] == "ok", messages


if __name__ == "__main__":
    pruebas = [v for k, v in sorted(globals().items()) if k.startswith("prueba_")]
    for prueba in pruebas:
        prueba()
        print("ok", prueba.__name__)
    print(f"{len(pruebas)} pruebas de la tarea 03")

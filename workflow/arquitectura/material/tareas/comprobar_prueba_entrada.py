#!/usr/bin/env python3
"""Carga de la prueba de entrada (9.5), con preguntas inventadas, sin red y sin base.

Que las claves no lleguen al SQL de las preguntas y sí, enteras, al suyo; que un archivo mal hecho no pase y que nada quede
donde Git lo subiría. El SQL llama a privado.prueba_cargar y a privado.prueba_cargar_claves, que se prueban en
supabase/tests/prueba_entrada.sql y supabase/tests/diagnostico.sql.
"""
import contextlib
import copy
import hashlib
import json
import re
import resource
import signal
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import cargar_prueba_entrada as cargar

GUION = Path(cargar.__file__)
MARCA = "NoDebeSalir"  # va en todo lo que solo ve el equipo: si aparece en el SQL, se filtró
SECCION, EQUIPO = uuid.UUID(int=7), ["Ana@Equipo.example", "luis@equipo.example"]


def forma(letra: str) -> dict:
    preguntas = [{
        "id": f"e{i:02}", "unidad": 1 + i % 2, "contenido": f"{MARCA}-tema-{i % 3}", "tipo": "opcion" if i % 2 else "texto",
        "consigna": f"Pregunta {i} de {letra}, con $prueba$ y 'comillas'", "texto": None if i % 3 else "Una oración\ncon ñ.",
        "opciones": [{"id": "a", "texto": "uno"}, {"id": "b", "texto": "dos"}] if i % 2 else None,
        "puntos": 1, "clave": ["b"] if i % 2 else [f"{MARCA}-respuesta"], "porque": f"{MARCA}-porque",
    } for i in range(1, 13)]
    return {"forma": letra, "version": "ensayo", "instrucciones": "Lee con calma.", "preguntas": preguntas,
            "parrafo": {"id": "p1", "consigna": "Corrige.", "texto": "Un parrafo inventado.", "puntos": 8, "errores": [
                {"id": "x1", "contenido": f"{MARCA}-tema", "fragmento": "parrafo", "correccion": [f"{MARCA}-párrafo"]}]}}


GRADOS = [{"id": "abcdef"[i], "texto": t} for i, t in enumerate(["1 · Nunca", "2", "3", "4", "5 · Siempre", "Prefiero no responder"])]
ENCUESTA = {"version": "ensayo", "preguntas": [
    {"id": "h1", "parte": "Lectura", "tipo": "numero", "consigna": "¿Cuántos libros?", "opciones": None, "obligatoria": True},
    {"id": "h2", "parte": "Lectura", "tipo": "varias", "consigna": "¿Dónde?", "obligatoria": True,
     "opciones": [{"id": "a", "texto": "casa"}, {"id": "b", "texto": "bus"}, {"id": "c", "texto": "En ningún lado", "sola": True}]},
    {"id": "h3", "parte": "Música", "tipo": "escala", "consigna": "Toco un instrumento.", "opciones": GRADOS, "obligatoria": True}]}


def armar(a=None, b=None, encuesta=None, codigo="Sol-Mar 7", ensayo=EQUIPO):
    return cargar.armar_sql(a or forma("A"), b or forma("B"), encuesta or ENCUESTA, codigo, "entrada", SECCION, ensayo)


def rechaza(caso: str, **cambios) -> None:
    try:
        armar(**cambios)
    except cargar.Malo:
        return
    raise AssertionError(f"pasó: {caso}")


def cambiada(ruta: list, valor=None, quitar=False, base=None) -> dict:
    f = copy.deepcopy(base or forma("A"))
    d = f
    for k in ruta[:-1]:
        d = d[k]
    if quitar:
        del d[ruta[-1]]
    else:
        d[ruta[-1]] = valor
    return f


def comprobar_sql() -> None:
    sql, avisos = armar()
    assert not avisos, avisos
    assert MARCA not in sql, "una clave, un tema o una explicación llegó al SQL"
    for campo in cargar.PRIVADO:
        assert f'"{campo}"' not in sql, f"el SQL lleva «{campo}»"
    # Lo demás llega entero, también con comillas, saltos y las marcas de dólar dentro del texto.
    formas, encuesta = (json.loads(x) for _, x in re.findall(r"=> (\$\w+\$)(.*?)\1::jsonb", sql, re.S))
    assert encuesta == ENCUESTA
    for limpia, original in zip(formas, (forma("A"), forma("B")), strict=True):
        assert set(limpia) == {"forma", "version", "instrucciones", "preguntas", "parrafo"}
        assert set(limpia["parrafo"]) == {"id", "consigna", "texto"}
        for p, q in zip(limpia["preguntas"], original["preguntas"], strict=True):
            assert p == {k: q[k] for k in ("id", "tipo", "consigna", "texto", "opciones")}
    assert f"p_seccion => '{SECCION}'" in sql
    assert "p_ensayo => array['ana@equipo.example', 'luis@equipo.example']::text[]" in sql and "array[]::text[]" in armar(ensayo=[])[0]
    # Del código solo va su resumen, con otra sal cada vez.
    assert not re.search(r"sol.?mar", sql, re.I), "el código está en el SQL"
    sal, resumen = re.search(r"p_sal => '(\w{32})'", sql)[1], re.search(r"p_hash => '(\w{64})'", sql)[1]
    assert resumen == hashlib.sha256(f"{sal}:SOLMAR7".encode()).hexdigest()
    assert sal not in armar()[0], "la sal se repite"
    # Dos formas que no miden lo mismo se avisan.
    assert armar(b=forma("B") | {"preguntas": [{**p, "contenido": "otro"} for p in forma("B")["preguntas"]]})[1]


def comprobar_claves() -> None:
    a, b = forma("A"), forma("B")
    sql = cargar.armar_sql_claves(a, b, "salida")
    assert sql.startswith("-- CLAVES") and "privado.prueba_cargar_claves(" in sql and "p_momento => 'salida'" in sql
    assert "privado.prueba_cargar(" not in sql, "el archivo de claves no vuelve a cargar la prueba"
    formas = json.loads(re.search(r"=> (\$\w+\$)(.*?)\1::jsonb", sql, re.S)[2])
    publicas = json.loads(re.search(r"p_formas => (\$\w+\$)(.*?)\1::jsonb", armar(a, b)[0], re.S)[2])
    for x, publica, original in zip(formas, publicas, (a, b), strict=True):
        assert set(x) == {"forma", "version", "preguntas", "claves"}
        # Las mismas preguntas que carga el otro archivo: con ellas la base comprueba que las claves son de esa prueba.
        assert {"forma": x["forma"], "version": x["version"], **x["preguntas"]} == publica
        assert x["claves"]["parrafo"] == {k: original["parrafo"][k] for k in ("puntos", "errores")}
        for p, q in zip(x["claves"]["preguntas"], original["preguntas"], strict=True):
            assert p == {k: q[k] for k in ("id", "unidad", "contenido", "tipo", "puntos", "clave", "porque")}
    for malas in ((b, a, "entrada"), (cambiada(["preguntas", 0, "clave"], ["z"]), b, "entrada"), (a, b, "otro")):
        try:
            cargar.armar_sql_claves(*malas)
        except cargar.Malo:
            continue
        raise AssertionError("pasaron unas claves mal hechas")


def comprobar_rechazos() -> None:
    p1 = ["preguntas", 0]
    rechaza("la forma B en el lugar de la A", a=forma("B"))
    for campo in ("clave", "porque", "contenido", "unidad", "puntos", "consigna", "opciones"):
        rechaza(f"una pregunta sin {campo}", a=cambiada([*p1, campo], quitar=True))
    for caso, ruta, valor in [
        ("un campo desconocido", [*p1, "respuesta"], "b"), ("una clave que no es opción", [*p1, "clave"], ["z"]),
        ("una clave vacía", [*p1, "clave"], []), ("un tipo desconocido", [*p1, "tipo"], "abierta"),
        ("un id repetido", [*p1, "id"], "e02"), ("un id con espacios", [*p1, "id"], "e 1"),
        ("una consigna vacía", [*p1, "consigna"], " "), ("una sola opción", [*p1, "opciones"], [{"id": "b", "texto": "x"}]),
        ("la respuesta marcada en la opción", [*p1, "opciones", 0, "correcta"], True),
        ("opciones en una de texto", ["preguntas", 1, "opciones"], [{"id": "a", "texto": "x"}, {"id": "b", "texto": "y"}]),
        ("once preguntas", ["preguntas"], forma("A")["preguntas"][:11]), ("unidad 3", [*p1, "unidad"], 3),
        ("un error que no está en el párrafo", ["parrafo", "errores", 0, "fragmento"], "otra cosa"),
        ("un párrafo enorme", ["parrafo", "texto"], "parrafo " * 1000),
    ]:
        rechaza(caso, a=cambiada(ruta, valor))
    h = "preguntas"
    rechaza("una pregunta que se puede dejar en blanco", encuesta=cambiada([h, 0, "obligatoria"], False, base=ENCUESTA))
    rechaza("una encuesta sin decir si es obligatoria", encuesta=cambiada([h, 0, "obligatoria"], quitar=True, base=ENCUESTA))
    for caso, ruta, valor in [
        ("una pregunta sin parte", [h, 0, "parte"], " "), ("una parte partida en dos", [h, 0, "parte"], "Música"),
        ("«sola» en falso", [h, 1, "opciones", 2, "sola"], False), ("«sola» en una escala", [h, 2, "opciones", 5, "sola"], True),
        ("una escala de cinco", [h, 2, "opciones"], GRADOS[:5]), ("una escala al revés", [h, 2, "opciones"], GRADOS[4::-1] + GRADOS[5:]),
        ("una opción de encuesta sin texto", [h, 1, "opciones", 0, "texto"], ""), ("un tipo desconocido", [h, 0, "tipo"], "texto"),
        ("opciones en una de número", [h, 0, "opciones"], GRADOS),
    ]:
        rechaza(caso, encuesta=cambiada(ruta, valor, base=ENCUESTA))
    for codigo in ("", "corto", "12345678", "sol'); drop", "niñez-99", "aaaaaa", "ababab1", "Prueba", "PRUEBA-2027", "eduka 123", "abc123"):
        rechaza(f"el código «{codigo}»", codigo=codigo)
    for correo in ("ana", "ana@x", "a'b@equipo.example", "ana@equipo.example, luis@equipo.example"):
        rechaza(f"el correo «{correo}»", ensayo=[correo])
    # La última revisión no depende de que las lecturas quiten bien las claves.
    leer = cargar.leer_encuesta
    cargar.leer_encuesta = lambda e: {**leer(e), "nota": [{"clave": ["b"]}]}
    try:
        rechaza("una clave que se le escapó a la lectura")
    finally:
        cargar.leer_encuesta = leer


@contextlib.contextmanager
def tope_de_archivo(bytes_: int):
    """Hace fallar la escritura a la mitad, como un disco lleno."""
    antes = resource.getrlimit(resource.RLIMIT_FSIZE)
    senal = signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
    resource.setrlimit(resource.RLIMIT_FSIZE, (bytes_, antes[1]))
    try:
        yield
    finally:
        resource.setrlimit(resource.RLIMIT_FSIZE, antes)
        signal.signal(signal.SIGXFSZ, senal)


def comprobar_archivos() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        carpeta = Path(tmp)

        def correr(donde: Path, *extra: str) -> subprocess.CompletedProcess:
            for nombre, datos in (("a", forma("A")), ("b", forma("B")), ("e", ENCUESTA)):
                # Con la marca BOM, como los guarda el Bloc de notas.
                (donde / f"{nombre}.json").write_text(json.dumps(datos), encoding="utf-8-sig")
            # Sin terminal, getpass lee de la entrada: Enter pide un código inventado.
            return subprocess.run([sys.executable, "-W", "ignore", GUION, *(donde / f"{x}.json" for x in "abe"), 
                                   "--seccion", str(SECCION), "--salida", donde / "prueba.sql", *extra],
                                  input="\n", capture_output=True, text=True, start_new_session=True)

        r = correr(carpeta)
        assert r.returncode == 0, r.stderr
        sql, claves = carpeta / "prueba.sql", carpeta / "prueba-CLAVES.sql"
        assert claves.stat().st_mode & 0o077 == 0, "otros usuarios pueden leer las claves"
        assert MARCA in claves.read_text(encoding="utf-8") and MARCA not in sql.read_text(encoding="utf-8")
        assert sql.stat().st_mode & 0o077 == 0, "otros usuarios pueden leer el archivo"
        assert "p_momento => 'entrada'" in sql.read_text(encoding="utf-8")
        codigo = re.search(r"Código del aula: ([A-Z]{4}-\d{3})\.", r.stdout)[1]
        assert codigo not in sql.read_text(encoding="utf-8") and MARCA not in r.stdout + r.stderr
        assert correr(carpeta).returncode == 1, "reemplazó un archivo que ya existía"

        # Si uno de los dos ya existe no queda el otro a medias, y las claves se pueden sacar solas.
        sql.unlink()
        r = correr(carpeta)
        assert r.returncode == 1 and "CLAVES" in r.stderr and not sql.exists(), "dejó las preguntas sin sus claves"
        claves.unlink()
        r = correr(carpeta, "--solo-claves")
        assert r.returncode == 0 and claves.exists() and not sql.exists() and "Código del aula" not in r.stdout, r.stderr
        claves.unlink()
        assert correr(carpeta, "--momento", "salida").returncode == 0
        assert "p_momento => 'salida'" in sql.read_text(encoding="utf-8")

        # Medio emoji no se puede escribir: no queda un archivo vacío que impida volver a intentarlo.
        sql.unlink()
        for contenido, falla in (("\ud83d", UnicodeEncodeError), ("x" * 4096, OSError)):
            try:
                with tope_de_archivo(100):
                    cargar.escribir(sql, contenido)
            except falla:
                pass
            assert not sql.exists(), "quedó un archivo a medias"

        repo = carpeta / "repo"
        (repo / "privado").mkdir(parents=True)
        subprocess.run(["git", "init", "-q", repo], check=True)
        r = correr(repo)
        assert r.returncode == 1 and not list(repo.glob("*.sql")), "escribió dentro de un repositorio"
        (repo / ".gitignore").write_text("*.json\nprueba.sql\n")
        r = correr(repo)
        assert r.returncode == 1 and not list(repo.glob("*.sql")), "las claves quedaron donde Git las subiría"
        (repo / ".gitignore").write_text("privado/\n")
        assert correr(repo / "privado").returncode == 0, "una carpeta que Git ignora sí sirve"


if __name__ == "__main__":
    comprobar_sql()
    comprobar_claves()
    comprobar_rechazos()
    comprobar_archivos()
    print("Carga de la prueba de entrada: OK (sin claves, claves aparte, formato, código y archivos)")

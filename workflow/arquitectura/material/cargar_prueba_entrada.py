#!/usr/bin/env python3
"""Prepara la prueba de entrada: valida las formas y la encuesta y escribe dos archivos SQL, el de las preguntas (sin
claves) y, aparte, el de las claves.

  cargar_prueba_entrada.py formaA.json formaB.json encuesta.json --seccion <id> --ensayo ana@up.example --salida prueba.sql

No se conecta a ninguna base: una persona revisa el SQL y lo ejecuta en Supabase. El código del aula se pide por
teclado (Enter para que se invente uno) y al archivo solo va su resumen. Las claves van a prueba-CLAVES.sql, junto a
prueba.sql: solo las lee el equipo, para corregir. Con --solo-claves escribe únicamente ese archivo.
Formato y pasos: workflow/formato-prueba-entrada.md.
"""
from __future__ import annotations

import argparse
import getpass
import hashlib
import json
import os
import re
import secrets
import subprocess
import sys
import uuid
from collections import Counter
from pathlib import Path

PREGUNTAS = 12
MAX_PARRAFO = 6000  # el mismo tope de chat-ia/lib/prueba-entrada.ts: el alumno edita encima del original
ID = re.compile(r"[a-z][a-z0-9_-]{0,19}")
LETRAS = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # sin las que se confunden en una pizarra
# Lo que nunca va con las preguntas, porque el alumno las recibe. La base también lo rechaza.
PRIVADO = {"clave", "porque", "errores", "correccion", "fragmento", "contenido", "unidad", "puntos"}
# Lo primero que probaría cualquiera, solo o con números detrás.
FACILES = {"PRUEBA", "ENTRADA", "SALIDA", "EDUKA", "CODIGO", "CLASE", "CLAVE", "EXAMEN", "AULA", "CURSO", "LENGUAJE",
           "ABC", "ABCD", "ABCDE", "ABCDEF", "QWERTY", "PASSWORD"}


class Malo(Exception):
    pass


def exigir(condicion: object, mensaje: str) -> None:
    if not condicion:
        raise Malo(mensaje)


def campos(d: object, donde: str, *nombres: str) -> dict:
    """Todos los campos del formato y ninguno más: un nombre mal escrito no pasa callado."""
    exigir(isinstance(d, dict), f"{donde}: tiene que ser un objeto")
    faltan, sobran = set(nombres) - set(d), set(d) - set(nombres)
    exigir(not faltan, f"{donde}: falta {', '.join(sorted(faltan))}")
    exigir(not sobran, f"{donde}: sobra {', '.join(sorted(sobran))}")
    return d


def texto(d: dict, campo: str, donde: str) -> str:
    v = d[campo]
    exigir(isinstance(v, str) and v.strip(), f"{donde}: «{campo}» está vacío o no es texto")
    exigir("\0" not in v, f"{donde}: «{campo}» trae un carácter que la base no guarda")
    return v


def lista(v: object, donde: str) -> list:
    exigir(isinstance(v, list) and v, f"{donde}: tiene que ser una lista con algo")
    return v


def textos(v: object, donde: str) -> list[str]:
    exigir(all(isinstance(x, str) and x.strip() for x in lista(v, donde)), f"{donde}: hay algo vacío o que no es texto")
    return v


def positivo(d: dict, donde: str) -> None:
    exigir(type(d["puntos"]) in (int, float) and d["puntos"] > 0, f"{donde}: «puntos» tiene que ser un número mayor que cero")


def identificador(d: dict, donde: str, vistos: set[str]) -> str:
    exigir(isinstance(d["id"], str) and ID.fullmatch(d["id"]), f"{donde}: «id» lleva minúsculas, números y guiones")
    exigir(d["id"] not in vistos, f"{donde}: el id «{d['id']}» está repetido")
    vistos.add(d["id"])
    return d["id"]


def opciones(d: dict, donde: str, con_sola: bool = False) -> list[dict]:
    vistos: set[str] = set()
    salida = []
    for i, o in enumerate(lista(d["opciones"], f"{donde}, opciones"), 1):
        lugar = f"{donde}, opción {i}"
        sola = {"sola": True} if con_sola and isinstance(o, dict) and "sola" in o else {}
        campos(o, lugar, "id", "texto", *sola)
        exigir(not sola or o["sola"] is True, f"{lugar}: «sola» solo puede ser true; si no aplica, se quita")
        salida.append({"id": identificador(o, lugar, vistos), "texto": texto(o, "texto", lugar), **sola})
    exigir(len(salida) >= 2, f"{donde}: necesita al menos dos opciones")
    return salida


def leer_forma(f: object, letra: str) -> tuple[dict, Counter]:
    """La forma sin claves, y cuántas preguntas tiene de cada contenido, para comparar A con B."""
    donde = f"Forma {letra}"
    campos(f, donde, "forma", "version", "instrucciones", "preguntas", "parrafo")
    exigir(f["forma"] == letra, f"{donde}: el archivo dice que es la forma «{f['forma']}»")
    exigir(len(lista(f["preguntas"], donde)) == PREGUNTAS, f"{donde}: tiene {len(f['preguntas'])} preguntas y van {PREGUNTAS}")
    vistos: set[str] = set()
    reparto: Counter = Counter()
    preguntas = []
    for i, p in enumerate(f["preguntas"], 1):
        lugar = f"{donde}, pregunta {i}"
        campos(p, lugar, "id", "unidad", "contenido", "tipo", "consigna", "texto", "opciones", "puntos", "clave", "porque")
        exigir(p["unidad"] in (1, 2), f"{lugar}: «unidad» es 1 o 2")
        exigir(p["tipo"] in ("opcion", "texto"), f"{lugar}: «tipo» es opcion o texto")
        positivo(p, lugar)
        clave = textos(p["clave"], f"{lugar}, clave")
        texto(p, "porque", lugar)
        reparto[(p["unidad"], texto(p, "contenido", lugar))] += 1
        if p["tipo"] == "opcion":
            ops = opciones(p, lugar)
            exigir({o["id"] for o in ops} >= set(clave), f"{lugar}: la clave no es una de sus opciones")
        else:
            exigir(p["opciones"] is None, f"{lugar}: una pregunta de texto lleva «opciones» en null")
            ops = None
        preguntas.append({
            "id": identificador(p, lugar, vistos), "tipo": p["tipo"], "consigna": texto(p, "consigna", lugar),
            "texto": None if p["texto"] is None else texto(p, "texto", lugar), "opciones": ops,
        })
    lugar = f"{donde}, párrafo"
    q = campos(f["parrafo"], lugar, "id", "consigna", "texto", "puntos", "errores")
    positivo(q, lugar)
    parrafo = {"id": identificador(q, lugar, vistos), "consigna": texto(q, "consigna", lugar), "texto": texto(q, "texto", lugar)}
    exigir(len(parrafo["texto"].encode("utf-16-le")) // 2 <= MAX_PARRAFO * 3 // 4, f"{lugar}: es demasiado largo para corregirlo en pantalla")
    ids: set[str] = set()
    for i, e in enumerate(lista(q["errores"], f"{lugar}, errores"), 1):
        sitio = f"{lugar}, error {i}"
        campos(e, sitio, "id", "contenido", "fragmento", "correccion")
        identificador(e, sitio, ids)
        texto(e, "contenido", sitio)
        textos(e["correccion"], f"{sitio}, correccion")
        exigir(texto(e, "fragmento", sitio) in q["texto"], f"{sitio}: su fragmento no está en el párrafo")
    limpia = {"forma": letra, "version": texto(f, "version", donde), "instrucciones": texto(f, "instrucciones", donde),
              "preguntas": preguntas, "parrafo": parrafo}
    return limpia, reparto


def leer_encuesta(e: object) -> dict:
    campos(e, "Encuesta", "version", "preguntas")
    vistos: set[str] = set()
    partes: list[str] = []
    preguntas = []
    for i, p in enumerate(lista(e["preguntas"], "Encuesta"), 1):
        lugar = f"Encuesta, pregunta {i}"
        campos(p, lugar, "id", "parte", "tipo", "consigna", "opciones", "obligatoria")
        exigir(p["tipo"] in ("opcion", "varias", "numero", "escala"), f"{lugar}: «tipo» es opcion, varias, numero o escala")
        exigir(p["obligatoria"] is True, f"{lugar}: «obligatoria» va siempre en true: la encuesta se responde completa")
        exigir(p["tipo"] != "numero" or p["opciones"] is None, f"{lugar}: una de número lleva «opciones» en null")
        ops = None if p["tipo"] == "numero" else opciones(p, lugar, con_sola=p["tipo"] == "varias")
        if p["tipo"] == "escala":
            exigir(len(ops) == 6 and all(re.match(rf"{n}\b", o["texto"]) for n, o in enumerate(ops[:5], 1)),
                   f"{lugar}: una escala lleva seis opciones: del 1 al 5, que empiezan con su número, y «Prefiero no responder»")
        parte = texto(p, "parte", lugar)
        exigir(parte not in partes[:-1], f"{lugar}: las preguntas de la parte «{parte}» van juntas")
        if parte not in partes:
            partes.append(parte)
        preguntas.append({
            "id": identificador(p, lugar, vistos), "parte": parte, "tipo": p["tipo"], "consigna": texto(p, "consigna", lugar),
            "opciones": ops, "obligatoria": p["obligatoria"],
        })
    return {"version": texto(e, "version", "Encuesta"), "preguntas": preguntas}


def normalizar_codigo(codigo: str) -> str:
    """Igual que privado.prueba_resumen_codigo en la base: valen minúsculas, espacios y guiones."""
    return re.sub(r"[^A-Za-z0-9]", "", codigo).upper()


def revisar_codigo(codigo: str) -> str:
    limpio = normalizar_codigo(codigo)
    exigir(not re.search(r"[^\sA-Za-z0-9-]", codigo), "El código lleva solo letras sin tilde, números, espacios y guiones.")
    exigir(6 <= len(limpio) <= 20, "El código lleva entre 6 y 20 letras y números.")
    exigir(re.search(r"[A-Z]", limpio), "El código necesita alguna letra: uno de solo números se adivina antes.")
    exigir(len(set(limpio)) >= 4 and re.sub(r"\d", "", limpio) not in FACILES, "Ese código se adivina fácil. Usa otro, o Enter para inventar uno.")
    return limpio


def inventar_codigo() -> str:
    azar = secrets.SystemRandom()
    return "".join(azar.sample(LETRAS[:23], 4)) + "-" + "".join(azar.sample(LETRAS[23:], 3))


def claves_en(v: object) -> set[str]:
    if isinstance(v, dict):
        return set(v) | {k for x in v.values() for k in claves_en(x)}
    return {k for x in v for k in claves_en(x)} if isinstance(v, list) else set()


def literal(v: object) -> str:
    """JSON legible entre marcas de dólar que no aparecen en el contenido."""
    cuerpo = json.dumps(v, ensure_ascii=False, indent=2)
    marca = "$prueba$"
    while marca in cuerpo:
        marca = f"$p{secrets.token_hex(4)}$"
    return f"{marca}{cuerpo}{marca}"


def armar_sql(forma_a: object, forma_b: object, encuesta: object, codigo: str, momento: str,
              seccion: uuid.UUID, ensayo: list[str]) -> tuple[str, list[str]]:
    """El archivo SQL y los avisos que no impiden cargar."""
    exigir(momento in ("entrada", "salida"), "El momento es entrada o salida.")
    for correo in ensayo:
        exigir(re.fullmatch(r"[\w.+-]+@[\w-]+(\.[\w-]+)+", correo), f"«{correo}» no es un correo.")
    (a, reparto_a), (b, reparto_b) = leer_forma(forma_a, "A"), leer_forma(forma_b, "B")
    publico = {"formas": [a, b], "encuesta": leer_encuesta(encuesta)}
    if fugas := claves_en(publico) & PRIVADO:
        raise Malo(f"No se escribe el archivo: llevaría {', '.join(sorted(fugas))}.")
    avisos = []
    if reparto_a != reparto_b:
        difieren = sorted({c for _, c in (reparto_a - reparto_b) + (reparto_b - reparto_a)})
        avisos.append(f"Las formas no tienen las mismas preguntas por contenido: {', '.join(difieren)}.")
    sal = secrets.token_hex(16)
    resumen = hashlib.sha256(f"{sal}:{revisar_codigo(codigo)}".encode()).hexdigest()
    sql = f"""-- Prueba de {momento}. Archivo privado: lleva las preguntas (sin claves). No va al repositorio.
-- Revísalo y ejecútalo entero en el editor SQL de Supabase. Se niega si algún alumno ya empezó. Deja la prueba cerrada.
begin;

select privado.prueba_cargar(
  p_momento => '{momento}',
  p_seccion => '{seccion}',
  p_ensayo => array[{", ".join(f"'{c.lower()}'" for c in ensayo)}]::text[],
  p_sal => '{sal}',
  p_hash => '{resumen}',
  p_formas => {literal(publico["formas"])}::jsonb,
  p_encuesta => {literal(publico["encuesta"])}::jsonb
);

commit;
"""
    return sql, avisos


def claves_de(f: dict) -> dict:
    """Lo que solo ve el equipo, de una forma que ya pasó por leer_forma."""
    return {
        "preguntas": [{k: p[k] for k in ("id", "unidad", "contenido", "tipo", "puntos", "clave", "porque")} for p in f["preguntas"]],
        "parrafo": {k: f["parrafo"][k] for k in ("puntos", "errores")},
    }


def armar_sql_claves(forma_a: object, forma_b: object, momento: str) -> str:
    """El archivo SQL con las claves. Cada forma lleva sus preguntas para que la base compruebe que son las que cargó."""
    exigir(momento in ("entrada", "salida"), "El momento es entrada o salida.")
    formas = []
    for letra, f in (("A", forma_a), ("B", forma_b)):
        limpia, _ = leer_forma(f, letra)
        formas.append({"forma": limpia.pop("forma"), "version": limpia.pop("version"), "preguntas": limpia, "claves": claves_de(f)})
    return f"""-- CLAVES de la prueba de {momento}: lleva las respuestas correctas. No lo compartas y no lo subas al repositorio.
-- Se ejecuta entero en el editor SQL de Supabase, después del archivo de las preguntas. Solo las lee el equipo.
-- No cambia la prueba ni lo que respondieron los alumnos: se puede ejecutar antes, durante o después de la clase.
begin;

select privado.prueba_cargar_claves(
  p_momento => '{momento}',
  p_formas => {literal(formas)}::jsonb
);

commit;
"""


def fuera_del_repositorio(ruta: Path) -> None:
    """Ni las preguntas ni el SQL pueden quedar donde Git los subiría."""
    carpeta = ruta.resolve().parent
    exigir(carpeta.is_dir(), f"No existe la carpeta {carpeta}")
    dentro = subprocess.run(["git", "-C", str(carpeta), "rev-parse", "--is-inside-work-tree"], capture_output=True, text=True)
    if dentro.stdout.strip() == "true":
        ignorado = subprocess.run(["git", "-C", str(carpeta), "check-ignore", "-q", str(ruta.resolve())]).returncode == 0
        exigir(ignorado, f"{ruta} está dentro de un repositorio y Git lo subiría. Usa una carpeta privada, fuera de él.")


def escribir(ruta: Path, sql: str) -> None:
    """Archivo nuevo que solo lee su dueño. Entero o nada: uno a medias impediría volver a intentarlo."""
    cuerpo = sql.encode("utf-8")
    with open(os.open(ruta, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
        try:
            f.write(cuerpo)
            f.flush()
        except OSError:
            ruta.unlink()
            raise


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("forma_a", type=Path)
    p.add_argument("forma_b", type=Path)
    p.add_argument("encuesta", type=Path)
    p.add_argument("--momento", choices=["entrada", "salida"], default="entrada")
    p.add_argument("--seccion", type=uuid.UUID, required=True, help="id de la sección que da la prueba")
    p.add_argument("--ensayo", nargs="*", default=[], metavar="CORREO", help="correos del equipo: entran sin estar en la lista y no cuentan")
    p.add_argument("--salida", type=Path, required=True, help="archivo SQL nuevo, fuera del repositorio; el de las claves queda al lado")
    p.add_argument("--solo-claves", action="store_true", help="escribe solo el archivo de las claves; no pide el código")
    a = p.parse_args()
    salida_claves = a.salida.with_name(f"{a.salida.stem}-CLAVES.sql")
    try:
        for ruta in (a.forma_a, a.forma_b, a.encuesta, a.salida, salida_claves):
            fuera_del_repositorio(ruta)
        datos = [json.loads(ruta.read_text(encoding="utf-8-sig")) for ruta in (a.forma_a, a.forma_b, a.encuesta)]
        claves = armar_sql_claves(datos[0], datos[1], a.momento)
        if a.solo_claves:
            escribir(salida_claves, claves)
            print(f"Listo: {salida_claves}. Lleva solo las claves. Ejecútalo en Supabase para ver los puntajes.")
            return 0
        codigo = getpass.getpass("Código del aula (no se ve al escribir; Enter para inventar uno): ").strip()
        if not codigo:
            codigo = inventar_codigo()
            print(f"Código del aula: {codigo}. Anótalo ahora: no queda guardado en ningún archivo.")
        sql, avisos = armar_sql(*datos, codigo, a.momento, a.seccion, a.ensayo)
        escribir(a.salida, sql)
        try:
            escribir(salida_claves, claves)
        except (OSError, ValueError):
            a.salida.unlink()
            raise
    except FileExistsError as e:
        print(f"No escribí nada: ya existe {e.filename}.", file=sys.stderr)
        return 1
    except (Malo, OSError, ValueError) as e:
        print(f"No escribí nada: {e}", file=sys.stderr)
        return 1
    for aviso in avisos:
        print(f"Ojo: {aviso}")
    print(f"Listo: {a.salida}. Dos formas de {PREGUNTAS} preguntas y la encuesta, sin claves. Revísalo y ejecútalo en Supabase: deja la prueba cargada y cerrada.")
    print(f"Las claves van aparte: {salida_claves}. Ejecútalo después del otro.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

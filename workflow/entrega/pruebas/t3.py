"""Prueba sellada de T3. Uso:
  t3.py codigo  <repositorio>                       la rúbrica propia manda (sin red)
  t3.py banco   <repositorio> <publicado> <nuevo>   el banco nuevo es el publicado más las 58 redacciones (sin red)
  t3.py modelo  <repositorio> <nuevo> [tope USD]    174 respuestas con el modelo real. Gasta saldo: usa OPENAI_API_KEY"""
import datetime as dt
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

modo, repo = sys.argv[1], Path(sys.argv[2]).resolve()
sys.path.insert(0, str(repo / "workflow/arquitectura/material"))
import ejercicios as e  # noqa: E402

PRIVADO = Path(os.environ["EDUKA_PRIVADO"])
fallos = []


def exigir(bien, que):
    print(("bien  " if bien else "FALLA ") + que)
    if not bien:
        fallos.append(que)


def ejercicios(carpeta):
    return {x["id"]: x for f in sorted(Path(carpeta).glob("*.json")) if f.stem != "manifiesto"
            for x in ({"tema": f.stem, **y} for y in json.loads(f.read_text(encoding="utf-8"))["ejercicios"])}


def codigo():
    propia = ["Uno: 1 si cumple, 0 si no.", "Dos: 1 si cumple, 0 si no.", "Tres: 1 si cumple, 0 si no."]
    base = {"formato": "redaccion", "enunciado": "Redacta un párrafo de cinco oraciones.", "texto": "La biblioteca abrió."}
    for tema in ("estructura", "repaso", "correo", "coma"):
        item = e.preparar({**base, "rubrica": propia}, tema)
        exigir(bool(item) and item["rubrica"] == propia and e.rubrica_del_item(item, tema) == propia, f"{tema}: usa la rúbrica escrita en el banco")
    sin = e.preparar(base, "estructura")
    exigir(bool(sin) and len(sin["rubrica"]) == 3, "estructura sin rúbrica: usa la general, con tres criterios")
    exigir("cierr" not in " ".join(sin["rubrica"] if sin else ["cierra"]).lower(), "la rúbrica general no exige cierre")


def banco(publicado, nuevo):
    antes, ahora = ejercicios(publicado), ejercicios(nuevo)
    rubricas = json.loads((PRIVADO / "rubricas.json").read_text(encoding="utf-8"))
    originales = {x["id"]: x for x in json.loads((PRIVADO / "redacciones-ocultas.json").read_text(encoding="utf-8"))}
    exigir(all(ahora.get(i) == x for i, x in antes.items()), f"las {len(antes)} preguntas publicadas siguen iguales")
    exigir(set(ahora) - set(antes) == set(rubricas), "se agregan exactamente las 58 redacciones")
    mal = [i for i, r in rubricas.items() if i in ahora and (ahora[i].get("rubrica") != r["rubrica"]
           or any(ahora[i].get(k) != originales[i].get(k) for k in ("enunciado", "texto", "formato")))]
    exigir(not mal, f"cada redacción lleva su consigna y sus tres criterios {mal[:5] or ''}")
    listas = [i for i in rubricas if i in ahora and (p := e.preparar(ahora[i], ahora[i]["tema"])) and p["rubrica"] == rubricas[i]["rubrica"]]
    exigir(len(listas) == 58, f"el servidor acepta las redacciones con sus criterios: {len(listas)} de 58")


def modelo(nuevo, tope):
    import medir_flujo
    import quiz_practico as q
    from responder_pluma import generar_revision

    try:
        q.corpus_cacheado()
    except OSError as exc:
        print(f"FALLA falta el índice del manual ({exc}): corre workflow/arquitectura/material/descargar_indice.py")
        sys.exit(1)
    items = {i: e.preparar(x, x["tema"]) for i, x in ejercicios(nuevo).items() if x["formato"] == "redaccion"}
    casos = json.loads((PRIVADO / "pruebas.json").read_text(encoding="utf-8"))["casos"]
    notas, detalle = {}, []

    def uno(par):
        id_, cual = par
        if medir_flujo.gasto() >= tope:
            return par, None, "se llegó al tope de gasto"
        item = items[id_]
        fila = q.corregir([{"titulo": "x", "puntos": 3, "items": [item]}], {id_: {"respuesta": casos[id_][cual]["respuesta"]}},
                          generar_revision, q.corpus_cacheado, fecha=dt.date(2027, 2, 17))[0]
        return par, None if fila.get("pendiente") else fila["fraccion"] * 3, fila["explicacion"]

    with ThreadPoolExecutor(6) as grupo:
        for (id_, cual), nota, dicho in grupo.map(uno, [(i, c) for i in casos for c in ("cumple", "a_medias", "no_cumple")]):
            notas[id_, cual] = nota
            detalle.append({"id": id_, "caso": cual, "esperado": sum(map(float, casos[id_][cual]["puntajes"])), "nota": nota, "dijo": dicho})
    salida = PRIVADO / "medicion-redacciones.json"
    salida.write_text(json.dumps(detalle, ensure_ascii=False, indent=1), encoding="utf-8")
    con = [d for d in detalle if d["nota"] is not None]
    cerca = sum(abs(d["nota"] - d["esperado"]) <= 0.5 for d in con)
    altas = sum((notas[i, "cumple"] or 0) >= 2.5 for i in casos)
    bajas = sum(notas[i, "no_cumple"] is not None and notas[i, "no_cumple"] <= 1 for i in casos)
    orden = sum(None not in (a := [notas[i, c] for c in ("no_cumple", "a_medias", "cumple")]) and a[0] < a[2] and a[0] <= a[1] <= a[2] for i in casos)
    exigir(len(con) == len(detalle), f"todas se corrigen: {len(con)} de {len(detalle)}")
    exigir(altas >= 55, f"la respuesta buena saca 2,5 o más de 3: {altas} de 58 (mínimo 55)")
    exigir(bajas >= 55, f"la respuesta mala saca 1 o menos de 3: {bajas} de 58 (mínimo 55)")
    exigir(orden >= 55, f"mala ≤ a medias ≤ buena: {orden} de 58 (mínimo 55)")
    exigir(cerca >= 157, f"a medio punto o menos de lo esperado: {cerca} de 174 (mínimo 157)")
    print(f"Gasto: {medir_flujo.gasto():.2f} USD. Detalle: {salida}")


if modo == "codigo":
    codigo()
elif modo == "banco":
    banco(sys.argv[3], sys.argv[4])
else:
    modelo(sys.argv[3], float(sys.argv[4]) if len(sys.argv) > 4 else 3.0)
sys.exit(bool(fallos))

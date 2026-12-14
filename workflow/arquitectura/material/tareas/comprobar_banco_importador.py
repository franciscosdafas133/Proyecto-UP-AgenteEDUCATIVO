#!/usr/bin/env python3
"""Importador de solucionarios y ediciones del banco (ING-01, ING-02), sin red y con un Word sintético.

Cada ejercicio se comprueba contra el tramo del Word que indica `fuente`, no contra todo el documento;
la consigna, los requisitos y todas las claves (también las alternativas) tienen que estar ahí. En texto,
la clave del ítem de al lado no vale: tiene que estar a no más de dos líneas de su oración. Cada
importación escribe una edición nueva con manifiesto y solo lo enumerado se publica.
"""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import ediciones_banco as ed
import importar_solucionarios as imp
import subir_banco_quiz as subir

MATERIAL = Path(__file__).resolve().parent.parent

# Word sintético con marcas como las de extraer_solucionarios.py. La teoría menciona palabras que también
# son claves: antes bastaba con que aparecieran en cualquier parte del documento.
WORD = """⟦cu:I. Teoría de los nexos⟧
La conjunción subordinante une proposiciones. Ejemplo: Vino ya que lo llamaron.
Redacte un correo formal. Saludo cordial.

⟦c:EJERCICIOS⟧

I. Complete las oraciones con la conjunción adecuada.

Llegó tarde ⟦c:porque⟧ perdió el bus.
Estudia mucho ⟦c:pero/mas⟧ no aprueba.

II. Identifique las conjunciones de las siguientes oraciones.

Iremos al cine ⟦h:si⟧ termina la tarea.

III. Analice el sujeto de las siguientes oraciones.

⟦u:El⟧ ⟦u:perro⟧ ⟦c:S/P⟧ ⟦u:ladra.⟧
⟦c:MD    N⟧

IV. Encierre entre paréntesis las proposiciones.

⟦cu:(⟧⟦u:Ana canta⟧⟦cu:)⟧ ⟦cu:y⟧ ⟦cu:(⟧⟦u:Luis baila⟧⟦cu:)⟧⟦u:.⟧

V. Redacte una oración con la conjunción indicada.

Requisito: usar la conjunción aunque.
⟦c:Aunque llovía, salimos a correr.⟧
"""

BASE = {"tema": "nexos", "formato": "texto"}
EJERCICIOS = [
    # Aceptados.
    {**BASE, "fuente": "90, ejercicio I.1", "enunciado": "Complete las oraciones con la conjunción adecuada.",
     "texto": "Llegó tarde ___ perdió el bus.", "respuestas": [{"pregunta": "Conjunción", "correcta": "porque"}]},
    {**BASE, "fuente": "90, ejercicio I.2", "enunciado": "Complete las oraciones con la conjunción adecuada.",
     "texto": "Estudia mucho ___ no aprueba.",
     "respuestas": [{"pregunta": "Conjunción", "correcta": "pero", "tambien_valen": ["mas"]}]},
    {"tema": "sujeto", "formato": "sintaxis", "fuente": "90, ejercicio III.1",
     "enunciado": "Analice el sujeto de las siguientes oraciones.", "marcado": "El[MD] perro[N] |S/P| ladra."},
    {"tema": "oracion", "formato": "proposiciones", "fuente": "90, ejercicio IV.1",
     "enunciado": "Encierre entre paréntesis las proposiciones.", "marcado": "(Ana canta) y (Luis baila)."},
    {**BASE, "formato": "redaccion", "fuente": "90, ejercicio V.1",
     "enunciado": "Redacte una oración con la conjunción indicada.",
     "consigna": "Redacte una oración con la conjunción indicada.", "requisitos": ["usar la conjunción aunque"],
     "respuesta_modelo": "Aunque llovía, salimos a correr."},
    # La respuesta del segundo ítem no valida el primero: «pero» está en la oración de al lado.
    {**BASE, "fuente": "90, ejercicio I.1", "enunciado": "Complete las oraciones con la conjunción adecuada.",
     "texto": "Llegó tarde ___ perdió el bus.",
     "respuestas": [{"pregunta": "Conjunción", "correcta": "pero"}]},
    # Consigna ausente del tramo (está en la teoría, no en la sección II).
    {**BASE, "fuente": "90, ejercicio II.1", "enunciado": "Redacte un correo formal.",
     "texto": "Iremos al cine si termina la tarea.", "respuestas": [{"pregunta": "si", "correcta": "si"}]},
    # Alternativa ajena: la principal está en el Word; «ya que» solo aparece en la teoría.
    {**BASE, "fuente": "90, ejercicio I.1", "enunciado": "Complete las oraciones con la conjunción adecuada.",
     "texto": "Llegó tarde ___ perdió el bus.",
     "respuestas": [{"pregunta": "Conjunción", "correcta": "porque", "tambien_valen": ["ya que"]}]},
    # Clave que el Word no escribe en el tramo (solo resalta «si»): la clasificación está en la teoría.
    {**BASE, "fuente": "90, ejercicio II.1", "enunciado": "Identifique las conjunciones de las siguientes oraciones.",
     "texto": "Iremos al cine si termina la tarea.",
     "respuestas": [{"pregunta": "si", "correcta": "conjunción subordinante"}]},
    # Oración de otra sección.
    {**BASE, "fuente": "90, ejercicio II.2", "enunciado": "Identifique las conjunciones de las siguientes oraciones.",
     "texto": "Llegó tarde porque perdió el bus.", "respuestas": [{"pregunta": "Conjunción", "correcta": "si"}]},
    # Sigla que no es la del Word.
    {"tema": "sujeto", "formato": "sintaxis", "fuente": "90, ejercicio III.1",
     "enunciado": "Analice el sujeto de las siguientes oraciones.", "marcado": "El[MD] perro[MD] |S/P| ladra."},
    # Paréntesis que no son los del Word.
    {"tema": "oracion", "formato": "proposiciones", "fuente": "90, ejercicio IV.1",
     "enunciado": "Encierre entre paréntesis las proposiciones.", "marcado": "(Ana canta y Luis baila)."},
    # Redacción: requisito y modelo ausentes del Word.
    {**BASE, "formato": "redaccion", "fuente": "90, ejercicio V.1",
     "enunciado": "Redacte una oración con la conjunción indicada.",
     "consigna": "Redacte una oración con la conjunción indicada.", "requisitos": ["usar la conjunción porque"],
     "respuesta_modelo": "Aunque llovía, salimos a nadar."},
    # Sección que el Word no tiene.
    {**BASE, "fuente": "90, ejercicio VIII.1", "enunciado": "Complete las oraciones con la conjunción adecuada.",
     "texto": "Llegó tarde ___ perdió el bus.", "respuestas": [{"pregunta": "Conjunción", "correcta": "porque"}]},
]


def solucionarios(raiz: Path) -> Path:
    (raiz / "_texto").mkdir(parents=True)
    (raiz / "_quiz").mkdir()
    (raiz / "_texto" / "90. Prueba (sol.).txt").write_text(WORD, encoding="utf-8")
    (raiz / "_quiz" / "90.json").write_text(json.dumps(EJERCICIOS, ensure_ascii=False), encoding="utf-8")
    return raiz


def probar_tramos() -> None:
    seccion, ejercicio = imp.tramo(WORD, "90, ejercicio II.1")
    assert seccion.startswith("II. Identifique") and "Analice" not in seccion and "Teoría" not in seccion
    assert ejercicio == seccion
    assert imp.tramo(WORD, "90, ejercicio VIII.1") is None
    # Bloques (B/V) y subapartados numerados.
    word = "⟦cu:B/V⟧\n\nI. Añada b o v.\n\nDe⟦c:b⟧es ir.\n\n⟦cu:C/S/Z/X⟧\n\nI. Añada c o s.\n\n1. Grupo uno\nCa⟦c:s⟧a.\n2. Grupo dos\nPo⟦c:z⟧o.\n"
    seccion, ejercicio = imp.tramo(word, "19, ejercicio C/S/Z/X I.2.1")
    assert "Añada c o s" in seccion and "Debes" not in imp.Fuente(seccion).lineas[0]
    assert ejercicio.startswith("2. Grupo dos") and "Casa" not in imp.Fuente(ejercicio).palabras
    assert imp.tramo(word, "19, ejercicio B/V I.1")[0].startswith("I. Añada b o v")
    # Sin la línea EJERCICIOS no se toma la teoría como sección (allí está la clave del ejemplo).
    sin_encabezado = (
        "I. Teoría.\nVino ⟦c:ya que⟧ lo llamaron.\n\n"
        "Ejercicios\n\nI. Complete.\n\nLlegó tarde ⟦c:porque⟧ perdió el bus.\n"
    )
    assert imp.tramo(sin_encabezado, "90, ejercicio I.1") is None
    seccion, _ = imp.tramo(sin_encabezado.replace("Ejercicios", "EJERCICIOS", 1), "90, ejercicio I.1")
    assert seccion.startswith("I. Complete") and "Teoría" not in seccion
    # Sin EJERCICIOS, si el documento repite «1.» en teoría y ejercicios es ambiguo y devuelve None.
    teoria_y_ejercicios = (
        "I. Teoría.\n1. Primer punto teórico.\n2. Segundo punto teórico.\n\n"
        "II. Más teoría.\n1. Identifique el error.\nTexto real.\n2. Corrija la oración.\nOtro texto.\n"
    )
    assert imp.tramo(teoria_y_ejercicios, "1, ejercicio 1.1") is None
    # Documento sin romanos ni EJERCICIOS con apartados arábigos únicos.
    solo_arabigos = "1. Primera consigna.\nOración uno.\n2. Segunda consigna.\nOración dos.\n"
    sec_solo, _ = imp.tramo(solo_arabigos, "1, ejercicio 1.1")
    assert sec_solo.startswith("1. Primera consigna") and "Segunda consigna" not in sec_solo


def probar_clave_cerca() -> None:
    """Dos ítems seguidos: la clave del segundo no ancla el primero. A dos líneas sí; a tres, no."""
    oracion = "El tren salió ___ el reloj marcó la hora."
    vecinos = (
        "El tren salió ___ el reloj marcó la hora.\n"
        "El tren volvió ⟦c:porque⟧ faltaba un vagón.\n"
    )
    fuente = imp.Fuente(vecinos)
    assert fuente.respuesta("porque") is True
    assert fuente.respuesta("porque", oracion) is False
    assert fuente.respuesta("porque", "El tren volvió ___ faltaba un vagón.") is True
    a_dos = "El tren salió ___ el reloj marcó la hora.\n\n⟦c:cuando⟧\n"
    assert imp.Fuente(a_dos).respuesta("cuando", oracion) is True
    a_tres = "El tren salió ___ el reloj marcó la hora.\n\n\n⟦c:cuando⟧\n"
    assert imp.Fuente(a_tres).respuesta("cuando") is True
    assert imp.Fuente(a_tres).respuesta("cuando", oracion) is False


def probar_importacion(raiz: Path) -> None:
    bancos, resumen, problemas = imp.importar(raiz)
    listos = sum(c["listo"] for c in resumen.values())
    assert listos == 5, (listos, problemas)
    assert sorted(bancos) == ["nexos", "oracion", "sujeto"]
    revision = "\n".join(problemas["90"])
    assert "la consigna no está en la sección del Word: «Redacte un correo formal.»" in revision
    assert "la respuesta no está literal en el Word: «ya que»" in revision
    assert "la respuesta no está literal en el Word: «pero»" in revision
    llegados = [i for i in bancos["nexos"]["ejercicios"] if i["texto"].startswith("Llegó tarde")]
    assert len(llegados) == 1 and llegados[0]["soluciones"] == [{"0": "porque"}]
    assert "la respuesta no está literal en el Word: «conjunción subordinante»" in revision
    assert "la oración no está en el Word: «Llegó tarde porque perdió el bus.»" in revision
    assert "las siglas no coinciden con el Word" in revision
    assert "los paréntesis no coinciden con el Word" in revision
    assert "el requisito no está en la sección del Word: «usar la conjunción porque»" in revision
    assert "la respuesta modelo no está literal en el Word" in revision
    assert "90, ejercicio VIII.1: la sección que indica «fuente» no está en el Word" in revision
    assert len(problemas["90"]) == len(EJERCICIOS) - 5
    texto = next(i for i in bancos["nexos"]["ejercicios"] if i["fuente"] == "90, ejercicio I.2")
    assert {"0": "mas"} in texto["soluciones"]  # la alternativa del Word sí vale


def probar_ediciones(raiz: Path) -> None:
    ediciones = raiz / "_quiz" / "_ediciones"
    banco = lambda tema, n: {"estado": "aprobado", "tema": tema, "origen": "prueba",
                             "ejercicios": imp.importar(raiz)[0]["nexos"]["ejercicios"][:n]}
    # Edición anterior con un tema que después se retira.
    primera = ed.nueva_carpeta(ediciones)
    ed.escribir_edicion(primera, {"nexos": banco("nexos", 3), "coma": {**banco("nexos", 1), "tema": "coma"}})
    segunda = ed.nueva_carpeta(ediciones)
    assert segunda != primera and primera.is_dir(), "cada edición va en un directorio nuevo"
    ed.escribir_edicion(segunda, {"nexos": banco("nexos", 2)})
    # Un archivo viejo del tema retirado queda en la carpeta: no se publica.
    (segunda / "coma.json").write_bytes((primera / "coma.json").read_bytes())
    manifiesto, bancos, sobrantes = ed.leer_edicion(segunda)
    assert sorted(bancos) == ["nexos"] and sobrantes == ["coma.json"]
    _, publicables = subir.cargar(segunda)
    assert sorted(publicables) == ["nexos"], "el tema retirado no se publica"
    proc = subprocess.run(
        [sys.executable, str(MATERIAL / "subir_banco_quiz.py"), "--probar", "--local", str(segunda)],
        check=True, capture_output=True, env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    salida = proc.stdout.decode("utf-8")
    assert "no se comparó la cobertura: no se pasó --anterior" in salida, salida
    assert "caída de cobertura" not in salida
    assert ed.ultima_edicion(ediciones) == segunda
    caidas = ed.caidas(ed.conteos(primera), ed.conteos(segunda))
    assert caidas == ["coma: sale del banco (1 → 0)", "nexos: 3 → 2 (−1)"], caidas
    try:
        subir.revisar_caida(ed.conteos(primera), ed.conteos(segunda), "prueba", aceptar=False)
        raise AssertionError("con caída de cobertura no se sube sin --aceptar-caida")
    except SystemExit:
        pass
    # Un archivo alterado después de la importación no pasa.
    (segunda / "nexos.json").write_text("{}", encoding="utf-8")
    try:
        ed.leer_edicion(segunda)
        raise AssertionError("un hash distinto del manifiesto tiene que fallar")
    except ed.EdicionInvalida:
        pass
    # Una carpeta sin manifiesto (el _banco antiguo) no se publica.
    try:
        subir.cargar(raiz / "_quiz")
        raise AssertionError("sin manifiesto no se publica")
    except SystemExit:
        pass


def probar_corrida(raiz: Path) -> None:
    """El script completo: dos corridas, dos ediciones; la anterior queda intacta y se compara."""
    ediciones = raiz / "corridas"
    entorno = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    for _ in range(2):
        subprocess.run([sys.executable, str(MATERIAL / "importar_solucionarios.py"), "--local", str(raiz),
                        "--ediciones", str(ediciones)], check=True, capture_output=True, env=entorno, cwd=MATERIAL)
    carpetas = sorted(c for c in ediciones.iterdir() if c.is_dir())
    assert len(carpetas) == 2
    for carpeta in carpetas:
        manifiesto, bancos, sobrantes = ed.leer_edicion(carpeta)
        assert manifiesto["total"] == 5 and not sobrantes
    reporte = (carpetas[1] / "_reporte.md").read_text(encoding="utf-8")
    assert f"edición anterior ({carpetas[0]})" in reporte and "Revisión humana" in reporte
    assert not (raiz / "_quiz" / "_banco").exists() and not (raiz / "_quiz" / "_reporte.md").exists()


def probar_calidad_y_adaptaciones() -> None:
    """Colapsa «Identificación», deduplica etiquetas, separa barras, adapta pronombres y filtra ítems rotos."""
    word = """⟦c:EJERCICIOS⟧

I. Subraye los sustantivos presentes en las siguientes oraciones.

La tripulación del transbordador espacial observó la estrella.
⟦c:tripulación, transbordador, estrella⟧

II. Identifique las conjunciones y clasifíquelas.

Trabajará, sea en casa, sea en oficina.
⟦c:coordinante⟧

III. Complete con las conjunciones pertinentes.

Invirtió mucho, ⟦c:conque/así que/por (lo) tanto⟧ resultó un éxito.

IV. Reconozca el pronombre relativo ⟦h:que⟧ en las oraciones siguientes.

Supongo que tienes razón: las observaciones ⟦h:que⟧ nos compartiste son pertinentes.

V. Formule preguntas para las circunstancias resaltadas de las siguientes oraciones.

Ayer Lucía te entregó su parte del trabajo.
⟦c:¿Cuándo te entregó Lucía su parte del trabajo?⟧

VI. Añada h de ser necesario.

Aquella antigua ⟦c:[h]⟧arpa italiana es valiosa.
"""
    ejercicios = [
        # 1. Múltiples «Identificación» + consigna «Subraye» -> colapsa a un campo limpio + adapta verbo.
        {"tema": "sustantivo", "formato": "texto", "fuente": "91, ejercicio I.1",
         "enunciado": "Subraye los sustantivos presentes en las siguientes oraciones.",
         "texto": "La tripulación del transbordador espacial observó la estrella.",
         "respuestas": [
             {"pregunta": "Identificación", "correcta": "tripulación"},
             {"pregunta": "Identificación", "correcta": "transbordador"},
             {"pregunta": "Identificación", "correcta": "estrella"},
         ]},
        # 2. Fidelidad estricta: una respuesta inventada dentro de múltiples «Identificación» sigue rechazándose.
        {"tema": "sustantivo", "formato": "texto", "fuente": "91, ejercicio I.1",
         "enunciado": "Subraye los sustantivos presentes en las siguientes oraciones.",
         "texto": "La tripulación del transbordador espacial observó la estrella.",
         "respuestas": [
             {"pregunta": "Identificación", "correcta": "tripulación"},
             {"pregunta": "Identificación", "correcta": "planeta"},
         ]},
        # 3. Etiquetas repetidas no genéricas -> deduplicadas con ordinal.
        {"tema": "nexos", "formato": "texto", "fuente": "91, ejercicio II.1",
         "enunciado": "Identifique las conjunciones y clasifíquelas.",
         "texto": "Trabajará, sea en casa, sea en oficina.",
         "respuestas": [
             {"pregunta": "sea", "correcta": "coordinante"},
             {"pregunta": "sea", "correcta": "coordinante"},
         ]},
        # 4. Alternativas con «/» y opcional «(lo)» -> soluciones separadas limpias.
        {"tema": "nexos", "formato": "conjunciones", "fuente": "91, ejercicio III.1",
         "enunciado": "Complete con las conjunciones pertinentes.",
         "texto": "Invirtió mucho, ___ resultó un éxito.",
         "respuestas": ["conque/así que/por (lo) tanto"]},
        # 5. Pronombre relativo «que» -> formato marcar usando resaltado del Word.
        {"tema": "pronombres", "formato": "texto", "fuente": "91, ejercicio IV.1",
         "enunciado": "Reconozca el pronombre relativo que en las oraciones siguientes.",
         "texto": "Supongo que tienes razón: las observaciones que nos compartiste son pertinentes.",
         "respuestas": [{"pregunta": "Identificación", "correcta": "que"}]},
        # 6. Referencia visual rota («circunstancias resaltadas» sin resaltado) -> calidad lo envía a revisión humana.
        {"tema": "circunstancial", "formato": "texto", "fuente": "91, ejercicio V.1",
         "enunciado": "Formule preguntas para las circunstancias resaltadas de las siguientes oraciones.",
         "texto": "Ayer Lucía te entregó su parte del trabajo.",
         "respuestas": [{"pregunta": "Respuesta", "correcta": "¿Cuándo te entregó Lucía su parte del trabajo?"}]},
        # 7. Notación editorial cruda «[h]» -> calidad lo envía a revisión humana.
        {"tema": "letras", "formato": "texto", "fuente": "91, ejercicio VI.1",
         "enunciado": "Añada h de ser necesario.",
         "texto": "Aquella antigua ___arpa italiana es valiosa.",
         "respuestas": [{"pregunta": "Espacio 1", "correcta": "[h]"}]},
    ]
    with tempfile.TemporaryDirectory() as tmp:
        raiz = Path(tmp) / "Solucionarios"
        (raiz / "_texto").mkdir(parents=True)
        (raiz / "_quiz").mkdir()
        (raiz / "_texto" / "91. Calidad (sol.).txt").write_text(word, encoding="utf-8")
        (raiz / "_quiz" / "91.json").write_text(json.dumps(ejercicios, ensure_ascii=False), encoding="utf-8")
        bancos, resumen, problemas = imp.importar(raiz)
        assert sum(c["listo"] for c in resumen.values()) == 4, (resumen, problemas)
        sust = bancos["sustantivo"]["ejercicios"][0]
        assert sust["enunciado"].startswith("Identifique los sustantivos")
        assert len(sust["campos"]) == 1
        assert "sepáralos con comas" in sust["campos"][0]["etiqueta"]
        assert sust["soluciones"] == [{"0": "tripulación, transbordador, estrella"}]

        nexos = {it["fuente"]: it for it in bancos["nexos"]["ejercicios"]}
        assert [c["etiqueta"] for c in nexos["91, ejercicio II.1"]["campos"]] == [
            "sea (1.ª aparición)", "sea (2.ª aparición)",
        ]
        assert nexos["91, ejercicio III.1"]["soluciones"] == [
            {"0": "conque"}, {"0": "así que"}, {"0": "por lo tanto"}, {"0": "por tanto"},
        ]

        pron = bancos["pronombres"]["ejercicios"][0]
        assert pron["formato"] == "marcar" and pron["soluciones"] == [{"6": "x"}]

        rev = "\n".join(problemas["91"])
        assert "la respuesta no está literal en el Word: «planeta»" in rev
        assert "referencia_visual_rota" in rev
        assert "notacion_cruda" in rev
        assert "circunstancial" not in bancos and "letras" not in bancos

        # subir_banco_quiz.cargar() rechaza una edición si contiene errores de auditoría.
        ed_rota = ed.nueva_carpeta(raiz / "_quiz" / "_ediciones")
        ed.escribir_edicion(ed_rota, {
            "articulo": {
                "estado": "aprobado", "tema": "articulo", "origen": "prueba",
                "ejercicios": [{
                    "id": "abc123", "tema": "articulo", "formato": "texto",
                    "enunciado": "Reconozca los artículos.", "texto": "El perro y la gata.",
                    "campos": [{"id": "0", "etiqueta": "Identificación", "opciones": []},
                               {"id": "1", "etiqueta": "Identificación", "opciones": []}],
                    "soluciones": [{"0": "El", "1": "la"}], "explicacion": "",
                }],
            },
        })
        try:
            subir.cargar(ed_rota)
            raise AssertionError("subir.cargar debe rechazar ediciones con hallazgos de calidad")
        except SystemExit as exc:
            assert "hallazgos de calidad" in str(exc)


def main() -> None:
    probar_tramos()
    probar_clave_cerca()
    with tempfile.TemporaryDirectory() as tmp:
        raiz = solucionarios(Path(tmp) / "Solucionarios")
        probar_importacion(raiz)
        probar_ediciones(raiz)
        probar_corrida(raiz)
    probar_calidad_y_adaptaciones()
    print("importador: tramo por ejercicio, claves completas, ediciones con manifiesto y caída de cobertura")
    print("otro ítem: su respuesta no entra al banco")


if __name__ == "__main__":
    main()

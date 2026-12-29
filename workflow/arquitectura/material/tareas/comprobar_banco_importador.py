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
import preguntas_nuevas as nuevas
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


def probar_normativa_agrupada() -> None:
    """Una oración con dos errores se muestra una vez y sus errores valen en cualquier orden."""
    import auditar_banco_quiz as auditor
    import ejercicios as e
    oracion = "Interpreto de que sus muchos excesos lo llevaron a ese si no tan trágico."
    crudo = {"tema": "nexos", "formato": "normativa", "enunciado": "Corrija las siguientes oraciones.",
             "casos": [{"oracion": oracion, "error": "de que", "correccion": "que"},
                       {"oracion": oracion, "error": "si no", "correccion": "sino"}]}
    convertido, oraciones, _ = imp.convertir(crudo)
    assert oraciones == [oracion], oraciones
    assert convertido["texto"] == oracion, convertido["texto"]
    assert [c["etiqueta"] for c in convertido["campos"]] == ["Error 1", "Corrección 1", "Error 2", "Corrección 2"]
    item = e.preparar(convertido, "nexos")
    assert item and not [h for h in auditor.auditar_item(item, "nexos") if h["severidad"] == "error"]
    en_orden = e.comparar(item, {"0": "de que", "1": "que", "2": "si no", "3": "sino"})
    invertido = e.comparar(item, {"0": "si no", "1": "sino", "2": "de que", "3": "que"})
    assert en_orden["fraccion"] == 1 and invertido["fraccion"] == 1, (en_orden, invertido)
    # Dos oraciones distintas siguen numeradas, y una repetida en el banco viejo la marca el auditor.
    dos = imp.convertir({**crudo, "casos": [crudo["casos"][0], {"oracion": "Vino ayer.", "error": "CORRECTA",
                                                                  "correccion": "CORRECTA"}]})[0]
    assert dos["texto"].startswith("1. ") and "Error de la oración 2" in [c["etiqueta"] for c in dos["campos"]]
    viejo = {**item, "texto": f"1. {oracion}\n2. {oracion}"}
    assert any(h["regla"] == "oracion_repetida" for h in auditor.auditar_item(viejo, "nexos"))


def probar_consignas_ajustadas() -> None:
    """Sin tablas del Word, en singular si el ítem muestra una sola oración y con etiquetas claras."""
    import auditar_banco_quiz as auditor
    tabla = imp.ajustar_consigna({"formato": "texto", "texto": "caminar · primera · singular",
                                  "enunciado": "Conjugue los infinitivos de la tabla de acuerdo con los accidentes indicados.",
                                  "campos": [{"etiqueta": "verbo"}]})
    assert tabla["enunciado"] == "Conjugue el infinitivo de acuerdo con los accidentes indicados."
    assert tabla["campos"] == [{"etiqueta": "Forma conjugada"}]
    una = imp.ajustar_consigna({"formato": "texto", "texto": "Se tolerante y ganaras amigos.",
                                "enunciado": "Tilde diacrítica. Coloque las tildes necesarias en las siguientes oraciones."})
    assert una["enunciado"].endswith("en la siguiente oración."), una["enunciado"]
    mayus = imp.ajustar_consigna({"formato": "texto", "texto": "Vino.", "enunciado": "Las siguientes oraciones tienen errores."})
    assert mayus["enunciado"] == "La siguiente oración tienen errores." or mayus["enunciado"].startswith("La siguiente oración")
    # Dos oraciones en la misma línea, o dos líneas: queda en plural.
    for texto in ("Espero que vengas. De no ser así, avisa.", "1. Vino.\n2. Fue."):
        plural = imp.ajustar_consigna({"formato": "texto", "texto": texto, "enunciado": "Corrija las siguientes oraciones."})
        assert plural["enunciado"] == "Corrija las siguientes oraciones.", texto
    hallazgos = auditor.auditar_item({"formato": "texto", "enunciado": "Conjugue los verbos de la tabla.",
                                      "texto": "x", "campos": [{"etiqueta": "Forma"}], "soluciones": [{"0": "y"}]}, "verbo")
    assert any(h["regla"] == "referencia_visual_rota" for h in hallazgos), hallazgos


def probar_recuperacion_automatica() -> None:
    """Claves que están en el Word aunque no como palabra suelta junto a la oración."""
    # Letra en el hueco: «De⟦c:b⟧es» es «Debes»; la oración rellenada tiene que estar en el Word.
    word = imp.Fuente("I. Añada b o v.\nDe⟦c:b⟧es usar la esponja para a⟦c:b⟧sorber.\n")
    hueco = {"formato": "texto", "texto": "De___es usar la esponja para a___sorber.",
             "soluciones": [{"0": "b", "1": "b"}]}
    assert imp.huecos_verificados(hueco, word) == {"b"}
    assert imp.huecos_verificados({**hueco, "soluciones": [{"0": "v", "1": "b"}]}, word) == set()
    # Tabla «palabra | clave» y tabla con X bajo la columna de la clase.
    tabla = imp.Fuente("| error | corrección |\n| ⟦c:álbums⟧ | ⟦c:álbumes⟧ |\n| ⟦c:onceavo⟧ | ⟦c:undécimo / décimo primero⟧ |\n"
                       "|  | ⟦c:Tiempo⟧ | ⟦c:Modo⟧ |\n| ⟦c:despacio⟧ |  | ⟦c:X⟧ |\n")
    oracion = ["La tienda de álbums queda en el onceavo piso."]
    assert tabla.en_tabla("álbumes", oracion) and tabla.en_tabla("undécimo", oracion)
    assert not tabla.en_tabla("álbumes", ["Otra oración sin la palabra."])
    assert tabla.en_tabla("Modo", ["despacio"]) and not tabla.en_tabla("Tiempo", ["despacio"])
    # Un texto con 13 respuestas se parte por oración; un marcar de más de 60 palabras, también.
    texto = "Quizás piense mucho. Luego se acercó. " + " ".join(f"Verbo{i} corre." for i in range(11))
    respuestas = [{"pregunta": "piense", "correcta": "subjuntivo"}, {"pregunta": "acercó", "correcta": "indicativo"},
                  *[{"pregunta": f"Verbo{i}", "correcta": "indicativo"} for i in range(11)]]
    piezas = imp.partir({"formato": "texto", "texto": texto, "respuestas": respuestas})
    assert len(piezas) == 13 and piezas[0]["texto"] == "Quizás piense mucho." and len(piezas[0]["respuestas"]) == 1
    largo = " ".join(["palabra"] * 40) + ". " + " ".join(["otra"] * 30) + " fin."
    marcar = imp.partir({"formato": "marcar", "texto": largo, "marcadas": [0, 45]})
    assert [p["marcadas"] for p in marcar] == [[0], [5]], marcar
    # Pregunta del Word como ancla: la clave va debajo de la pregunta, no junto al texto de lectura.
    convertido, oraciones, _ = imp.convertir({"formato": "texto", "texto": "Texto largo.", "enunciado": "Responda.",
                                              "respuestas": [{"pregunta": "¿Cuántos párrafos presenta el texto?",
                                                              "correcta": "Dos."}]})
    assert "¿Cuántos párrafos presenta el texto?" in oraciones


def probar_formatos_de_revision() -> None:
    """Lo que necesitó la Fase 4: alternativas de signo, enclíticos, clases cerradas y párrafos largos."""
    import ejercicios as e
    # «[,/;]»: cualquiera de los dos signos vale; la clave del Word conserva la barra para compararla.
    texto, claves, completa = imp.puntuacion_completa("Llegó tarde [,/;] pero entró.")
    assert claves == [{"2": ","}, {"2": ";"}] and completa == {"2": ",/;"}, claves
    word = imp.Fuente("Llegó tarde⟦c:,/;⟧ pero entró.\n")
    assert word.puntuada(texto, completa) and not word.puntuada(texto, {"2": ":"})
    # «[…]» es parte del texto (omisión), no un signo.
    assert imp.puntuacion("Estimada profesora [:] Le escribo […]")[0].endswith("[…]")
    # «¿(Lo habrá…)?»: el signo de apertura va con la palabra; el paréntesis, antes.
    texto, clave = imp.proposiciones("¿(Lo habrá hecho) o (acaso no)?")
    assert texto.startswith("¿Lo") and clave == {"0": "(", "3": ")", "4": "(", "6": ")"}, clave
    # Sujeto tácito sin siglas: la clave es solo el límite.
    assert imp.sintaxis("Pronto descubrirán combustibles.", "ST/P")[1] == {"limite": "ST/P"}
    # Enclíticos separados con guion: se comparan con el Word unidos.
    assert imp.unir_encliticos("Salúda -las fríamente.") == "Salúdalas fríamente."
    # Clases cerradas de acentuación: acento y grupos vocálicos con los códigos del Word.
    assert imp.opciones_cerradas(["llana"], "acentuacion")[1] == {"llana": "grave"}
    assert imp.opciones_cerradas(["hd", "h"], "acentuacion")[1] == {"hd": "diptongo e hiato", "h": "hiato"}
    assert imp.opciones_cerradas(["h"], "letras") is None
    # Un párrafo de proposiciones de más de 60 palabras se reparte por oraciones con paréntesis.
    largo = "(" + " ".join(["uno"] * 30) + ") y (" + " ".join(["dos"] * 10) + "). " + " ".join(["sin"] * 25) + ". (" \
        + " ".join(["tres"] * 10) + "), luego fin."
    piezas = imp.partir({"formato": "proposiciones", "marcado": largo})
    assert len(piezas) == 2 and all("(" in p["marcado"] for p in piezas), [p["marcado"][:40] for p in piezas]
    # Singular con contracción: «de los siguientes textos» → «del siguiente texto».
    uno = imp.ajustar_consigna({"formato": "texto", "texto": "Corre.", "campos": [],
                                "enunciado": "Reconozca los verbos de los siguientes textos."})
    assert uno["enunciado"] == "Reconozca los verbos del siguiente texto.", uno["enunciado"]
    uno = imp.ajustar_consigna({"formato": "eleccion", "texto": "Corre.", "campos": [], "enunciado":
                                "Señale cuál(es) de los siguientes enunciados presenta(n) una oración completa."})
    assert uno["enunciado"] == "Señale si el siguiente enunciado presenta una oración completa.", uno["enunciado"]
    # El correo se califica con la estructura del correo formal, no como párrafo analizante.
    assert e.rubrica_del_item({}, "correo") == e.RUBRICA_CORREO
    # Los criterios escritos en el banco mandan en todos los temas.
    escrita = ["Uno del banco", "Dos del banco", "Tres del banco"]
    assert all(e.rubrica_del_item({"rubrica": escrita}, tema) == escrita for tema in e.TEMAS)
    # Un requisito que ya está en la consigna no se repite debajo.
    convertido, _, _ = imp.convertir({"formato": "redaccion", "enunciado": "Redacte un correo y solicite la prueba.",
                                      "requisitos": ["y solicite la prueba", "cinco oraciones"]})
    assert convertido["enunciado"] == "Redacte un correo y solicite la prueba.\n- cinco oraciones", convertido["enunciado"]


def probar_revision(raiz: Path) -> None:
    """La capa de revisión acepta claves que el Word no escribe, pero el texto visible sigue verificado."""
    quiz = raiz / "_quiz"
    previo = (quiz / "90.json").read_text(encoding="utf-8")
    fuente = "90, ejercicio II.1"
    # El Word solo resalta «si»: la clase no está escrita, así que sin revisión no entra.
    clase = {**BASE, "fuente": fuente, "enunciado": "Identifique las conjunciones de las siguientes oraciones.",
             "texto": "Iremos al cine si termina la tarea.",
             "respuestas": [{"pregunta": "si", "correcta": "conjunción subordinante"}]}
    try:
        (quiz / "90.json").write_text(json.dumps([clase], ensure_ascii=False), encoding="utf-8")
        bancos, _, _ = imp.importar(raiz)
        assert not any(b["ejercicios"] for b in bancos.values()), "sin revisión la clase no debe entrar"
        (quiz / "_revision.json").write_text(json.dumps({"ejercicios": {fuente: {"motivo": "prueba", "claves": True}}}),
                                             encoding="utf-8")
        bancos, resumen, _ = imp.importar(raiz)
        items = [i for b in bancos.values() for i in b["ejercicios"]]
        assert len(items) == 1 and items[0]["origen"] == "revision", items
        assert resumen["nexos"]["verificado por revisión"] == 1
        # Un reemplazo corrige la transcripción, pero una oración que no está en el Word no pasa.
        (quiz / "_revision.json").write_text(json.dumps({"ejercicios": {fuente: {
            "motivo": "prueba", "claves": True, "reemplazo": {"texto": "Una oración que no existe en el Word."}}}}),
            encoding="utf-8")
        bancos, _, problemas = imp.importar(raiz)
        assert not any(b["ejercicios"] for b in bancos.values()), problemas
        # Una revisión sin motivo se rechaza.
        (quiz / "_revision.json").write_text(json.dumps({"ejercicios": {fuente: {"claves": True}}}), encoding="utf-8")
        try:
            imp.importar(raiz)
            raise AssertionError("una revisión sin motivo debe rechazarse")
        except SystemExit:
            pass
    finally:
        (quiz / "90.json").write_text(previo, encoding="utf-8")
        (quiz / "_revision.json").unlink(missing_ok=True)


def probar_claves_por_color() -> None:
    """Alternativas emparejadas, selectores en conjunciones y resaltado que no se ve en la página."""
    base = {"tema": "nexos", "formato": "conjunciones", "fuente": "92, ejercicio I.1", "enunciado": "Complete la oración.",
            "texto": "Viajará, ___ en globo, ___ en velero.", "respuestas": ["ya/ora", "ya/ora"]}
    selector = {"pregunta": "Clase", "correcta": "conjunción coordinante",
                "opciones": ["conjunción coordinante", "conjunción subordinante"]}
    assert len(imp.convertir(base)[0]["soluciones"]) == 4, "sin «emparejadas» se cruzan"
    convertido = imp.convertir({**base, "emparejadas": True, "selectores": [selector]})[0]
    assert convertido["soluciones"] == [{"0": "ya", "1": "ya", "2": "conjunción coordinante"},
                                        {"0": "ora", "1": "ora", "2": "conjunción coordinante"}], convertido
    assert convertido["campos"][2]["opciones"] == selector["opciones"]
    try:
        import extraer_solucionarios as ex
    except ModuleNotFoundError:  # lxml solo hace falta para leer los .docx
        print("aviso: sin lxml no se prueba el resaltado invisible")
        return
    assert not ex.sombra_visible("FDFDFD") and not ex.sombra_visible("FFFFFF") and not ex.sombra_visible("auto")
    assert ex.sombra_visible("FFFF00") and ex.sombra_visible("D9D9D9")
    w = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    for color, esperado in (("white", ""), ("magenta", "h"), ("none", "")):
        run = ex.etree.fromstring(f'<w:r xmlns:w="{w}"><w:rPr><w:highlight w:val="{color}"/></w:rPr></w:r>')
        assert ex.marcas(run) == esperado, color


def probar_preguntas_nuevas() -> None:
    """Las preguntas propias se convierten con su clave, y se rechazan las copiadas, repetidas o mal escritas."""
    bien = """@ marcar | 20 | Marque los sustantivos de la oración.
> El sustantivo nombra.
El *perro* mira la *luna*.
@ normativa | 38 | Corrija el error. Si no hay error, escriba CORRECTA.
> El adverbio es invariable.
Está media dormida. => media > medio
Llegó temprano. => CORRECTA
@ sintaxis | 98 | Analice la oración.
> El verbo concuerda con el sujeto.
{La}MD {casa}N |S/P| {es}N {grande}PS.
ST/P {Vimos}N {el mar}OD.
"""
    with tempfile.TemporaryDirectory() as tmp:
        carpeta = Path(tmp)
        (carpeta / "repaso.txt").write_text(bien, encoding="utf-8")
        temas, problemas = nuevas.cargar(carpeta)
        assert not problemas, problemas
        marcar, error, correcta, sujeto, tacito = temas["repaso"]
        assert set(marcar["soluciones"][0]) == {"1", "4"}
        assert list(error["soluciones"][0].values()) == ["media", "medio"]
        assert set(correcta["soluciones"][0].values()) == {"CORRECTA"}
        assert sujeto["soluciones"][0]["limite"] == "2 S/P" and tacito["soluciones"][0]["limite"] == "ST/P"
        assert all(i["origen"] == "nuevo" and "(manual, p. " in i["explicacion"] for i in temas["repaso"])
        assert nuevas.cargar(carpeta, ["El perro mira la luna."])[1], "una oración del solucionario no puede entrar"
        for mala in ("El perro mira la luna.", "El *perro mira la luna."):
            (carpeta / "repaso.txt").write_text(f"@ marcar | 20 | Marque los sustantivos.\n{mala}\n", encoding="utf-8")
            assert nuevas.cargar(carpeta)[1], mala
        (carpeta / "repaso.txt").write_text("@ sintaxis | 98 | Analice.\n{La}MD casa |S/P| {es}N grande.\n", encoding="utf-8")
        assert nuevas.cargar(carpeta)[1], "un sujeto sin núcleo no puede entrar"


def main() -> None:
    probar_tramos()
    probar_clave_cerca()
    with tempfile.TemporaryDirectory() as tmp:
        raiz = solucionarios(Path(tmp) / "Solucionarios")
        probar_importacion(raiz)
        probar_ediciones(raiz)
        probar_corrida(raiz)
        probar_revision(raiz)
    probar_calidad_y_adaptaciones()
    probar_normativa_agrupada()
    probar_consignas_ajustadas()
    probar_recuperacion_automatica()
    probar_formatos_de_revision()
    probar_claves_por_color()
    probar_preguntas_nuevas()
    print("importador: tramo por ejercicio, claves completas, ediciones con manifiesto y caída de cobertura")
    print("otro ítem: su respuesta no entra al banco")


if __name__ == "__main__":
    main()

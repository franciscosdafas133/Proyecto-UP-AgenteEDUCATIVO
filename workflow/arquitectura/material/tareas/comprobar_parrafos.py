#!/usr/bin/env python3
"""Corregir párrafos, sin red: solo lo visto en clase, sin inventar errores y reconociendo la corrección bien hecha.

Corre por el camino publicado (flujo agente, que pasa los párrafos a flujo.py). El detector, el juez, la búsqueda y el
modelo que escribe son dobles; la fecha se fija como en una cuenta de prueba. Los párrafos son inventados.
"""
from __future__ import annotations

import base64
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import time
import unicodedata
import unittest
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from pathlib import Path

os.environ["PLUMA_SIN_RED"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import acentuacion  # noqa: E402
import agente  # noqa: E402
import calendario_curso  # noqa: E402
import config  # noqa: E402
import entender  # noqa: E402
import error_proveedor  # noqa: E402
import esquemas  # noqa: E402
import flujo  # noqa: E402
import responder_pluma as RP  # noqa: E402
import respaldo  # noqa: E402
import revision  # noqa: E402
import temas_manual  # noqa: E402

CORPUS = {f"m:p{n}": {"id": f"m:p{n}", "page": n, "title": f"Página {n}", "text": f"texto de la página {n}"}
          for n in range(1, 170)}

# Un error por tema (dos si el calendario lo parte): (tema del detector, caso, tipo, fragmento, corrección, oración).
ERRORES = [
    ("coma", "oraciones separadas con coma", "puntuacion", "temprano, Nadie", "temprano. Nadie", "Llegamos temprano, Nadie abrió la puerta."),
    ("acentuacion", "tilde en hiato", "tilde", "tecnologia", "tecnología", "La tecnologia ayuda en casa."),
    ("acentuacion", "más, adverbio de cantidad", "tilde", "mas", "más", "Hoy leemos mas que antes."),
    ("letras", "b/v", "otro", "absorver", "absorber", "La esponja puede absorver el agua."),
    ("sustantivo", "género del sustantivo", "concordancia", "Las problemas", "Los problemas", "Las problemas siguen."),
    ("adjetivo", "apócope del adjetivo numeral", "otro", "primer semana", "primera semana", "Fue la primer semana de clases."),
    ("adjetivo", "grado comparativo", "otro", "más mejor", "mejor", "Este libro es más mejor."),
    ("articulo", "artículo ante a tónica", "otro", "la aula", "el aula", "Limpiamos la aula grande."),
    ("adverbio", "adverbio invariable", "otro", "media cansada", "medio cansada", "Rosa quedó media cansada."),
    ("pronombres", "posesivo tras adverbio", "otro", "detrás mío", "detrás de mí", "Se sentó detrás mío."),
    ("verbo", "haber impersonal", "otro", "Habían muchas", "Había muchas", "Habían muchas sillas."),
    ("verboides", "gerundio de posterioridad", "otro", "cayó, rompiéndose", "cayó y se rompió", "El vaso cayó, rompiéndose luego."),
    ("nexos", "dequeísmo", "otro", "Pienso de que", "Pienso que", "Pienso de que vendrá."),
    ("coma", "coma entre sujeto y verbo", "puntuacion", "alumnos, leen", "alumnos leen", "Los alumnos, leen mucho."),
    ("punto-y-coma", "punto y coma ante sin embargo", "puntuacion", "llovía, sin embargo", "llovía; sin embargo", "Ayer llovía, sin embargo salimos."),
    ("oracion", "locución", "otro", "a grosso modo", "grosso modo", "Lo explicó a grosso modo."),
    ("sujeto", "concordancia sujeto y verbo", "concordancia", "es grande", "son grandes", "Las diferencias es grande."),
    ("objetos", "leísmo", "otro", "le vi", "la vi", "A María le vi ayer."),
    ("circunstancial", "régimen del complemento", "otro", "bajo a mi", "desde mi", "Lo miro bajo a mi ventana."),
    ("predicativos", "concordancia del predicativo subjetivo", "concordancia", "llegaron cansado", "llegaron cansados", "Ellos llegaron cansado."),
    ("voz-pasiva", "pasiva refleja", "concordancia", "se vende casas", "se venden casas", "Aquí se vende casas."),
    ("correo", "despedida del correo", "otro", "Chau nomás", "Atentamente", "Chau nomás."),
]
PARRAFO = "Revisa mi párrafo: " + " ".join(e[5] for e in ERRORES)
SEMANA_1 = ["temprano. Nadie", "tecnología", "más", "absorber", "Los problemas", "primera semana"]
HASTA_13 = [*SEMANA_1, "mejor", "el aula", "medio cansada"]
HASTA_30 = [*HASTA_13, "detrás de mí", "Había muchas", "cayó y se rompió", "Pienso que", "alumnos leen", "llovía; sin embargo"]
ESPERADO = {
    "2027-01-05": ["temprano. Nadie"],
    "2027-01-08": SEMANA_1,
    "2027-01-13": HASTA_13,
    "2027-01-19": [*HASTA_13, "detrás de mí"],
    "2027-01-22": [*HASTA_13, "detrás de mí", "Había muchas"],
    "2027-01-30": HASTA_30,
    "2027-02-13": [*HASTA_30, "grosso modo", "son grandes", "la vi", "desde mi", "llegaron cansados", "se venden casas"],
}
# T11 (documentacion/ia-decide/tareas.md): solo se marca un error si el manual trae su regla. El capítulo de letras
# (pp. 127-130) solo tiene ejercicios: esos errores se ven, pero no se marcan.
SIN_REGLA = [e[4] for e in ERRORES if e[0] == "letras"]


def con_regla(correcciones: list[str]) -> list[str]:
    return [c for c in correcciones if c not in SIN_REGLA]


GIULIANA = ("Revisa mi párrafo: La tecnologia cambió la forma de estudiar. Lo más importante es la manera y técnica que se usa "
            "más que el medio. Ademas, las diferencias entre ambos metodos es grande, segun varios autores.")


# (tema, tipo, fragmento, corrección, párrafo), las que cierran siempre, las que cierran solo si ENTENDER las señala y
# las que no cierran nunca. Salen de la tabla acordada y de las auditorías.
CIERRE = [
    (("acentuacion", "tilde", "mas", "más", "Hoy leemos mas que antes para preparar la clase."),
     ["más", "Más.", '"más"', "leemos más", "más, con tilde", "es más, con tilde", "creo que es más", "sería más",
      "Hoy leemos más que antes.", "ah, es más", "la correcta es más", "el más lleva tilde", "más, porque indica cantidad",
      "más lleva tilde en la a", "más en vez de mas", "a más le falta la tilde", "más tiene tilde"], [],
     ["mas", "más no lleva tilde", "mas en vez de más", "quiero más ayuda con la tilde", "no entiendo, explícame más", "dame una pista más", "está en la oración más larga", "¿más?",
      "Hoy leemos mas que antes", "revísalo una vez más", "más o mas"]),
    (("acentuacion", "tilde", "si", "sí", "Dijo que si vendría mañana a la reunión del grupo."),
     ["sí con tilde", "sí vendría", "dijo que sí vendría", "«sí»"], ["es sí"],
     ["sí", "creo que sí", "sí, creo que sí", "yo digo que sí", "sí, dame una pista", "sí, está bien así", "que sí", "sí, mañana"]),
    (("acentuacion", "tilde", "se", "sé", "Yo se que la reunión empieza temprano mañana."),
     ["sé con tilde", "sé se escribe con tilde", "yo sé", "yo sé que la reunión empieza temprano"], ["es sé"],
     ["cómo sé si lleva tilde", "sé si lleva tilde", "ya sé que está mal", "sé que no entiendo", "no sé", "ya lo sé"]),
    (("acentuacion", "tilde", "que", "qué", "Dime que pasó ayer durante la sesión de estudio."),
     ['"qué"', "qué pasó", "qué lleva tilde", "con tilde: qué", "qué en vez de que", "qué sí lleva la tilde"], ["es qué"],
     ["qué", "que", "qué palabra lleva tilde", "dime qué palabra", "no sé qué"]),
    (("acentuacion", "tilde", "tecnologia", "tecnología", "La tecnologia ayuda en casa y en la clase."),
     ["tecnología", "ok, tecnología", "entonces es tecnología", "se escribe tecnología", "la tecnología ayuda en casa",
      "no es tecnologia, es tecnología", "tecnología lleva tilde en la i", "profe, tecnología lleva tilde en la i",
      "tecnologia lleva tilde en la i", "a tecnología le falta la tilde", "tecnología en vez de tecnologia", "con tilde en la i: tecnología",
      "la palabra es tecnología", "bueno, ya, oye profesora: es tecnología", "oye profesora, bueno ya es tecnología", "No, va con tilde: tecnología",
      "tecnología, no tecnologia sin tilde"],
     ["yo escribiría tecnología", "la i de tecnología lleva tilde"],
     ["tecnologia", "tecnología o tecnologia", "tecnólogia", "no es tecnología", "tecnología sin tilde", "tecnología va sin tilde",
      "tecnología no lleva tilde", "tecnología lleva tilde en la o", "tecnologia en vez de tecnología", "nunca tecnología",
      "tecnología jamás lleva tilde", "tecnología tampoco lleva tilde", "tecnología es incorrecto con tilde",
      "no sé si tecnología lleva tilde", "tecnologia lleva tilde"]),
    (("sujeto", "concordancia", "es grande", "son grandes", "Las diferencias es grande en este caso concreto."),
     ["son grandes por que es plural",
      "son", "son grandes", "creo que son", "debe decir son", "sería son", "en vez de es, son", "son, en vez de es", "son grandes en lugar de es grande",
      "son grandes en vez de es grande", "sí, son grandes", "ah, son grandes",
      "ok, son grandes", "entonces son grandes", "profe, son grandes", "la respuesta es son grandes", "ok, son", "profe, son",
      "entonces sería son", "las diferencias son grandes", "no es grande, son grandes", "son grandes, no es grande",
      "son, en plural", "cambiaría es por son", "reemplazo es por son", "no es, son", "en vez de decir es, son", "no es grande sino son grandes",
      "está mal es grande, debe ser son grandes"],
     ["mejor son grandes que es grande", "cambiaría a son grandes", "no estoy seguro pero creo que son grandes", "yo pondría son grandes"],
     ["es grande en vez de son grandes", "es grande en lugar de son grandes", "creo que es grande en vez de son grandes",
      "es en vez de son", "en vez de son grandes, es grande", "cambio son por es", "es grande está bien, no son grandes", "nunca son grandes",
      "tampoco son grandes", "ni son grandes", "jamás son grandes", "dudo que son grandes", "son grandes es incorrecto", "la respuesta son grandes es incorrecta", "en vez de decir son grandes, es grande", "es falso son grandes",
      "por que son grandes", "por qué son grandes", "son grandes lleva tilde", "es", "son chicos", "¿es grande o son grandes?", "¿es o son?", "no son", "son o es", "son grande", "es grandes", "no son grandes",
      "es grande o son grandes", "son grandes o es grande", "no creo que sea son grandes", "son grandes está mal", "es grande, no son grandes", "no es son grandes",
      "son diferencias", "las diferencias son caso"]),
    (("sujeto", "concordancia", "es la causa", "son las causas", "Las lluvias es la causa principal del retraso."),
     ["son", "son las", "son las causas"], ["profe, yo diría son las causas"], ["es las causas", "la causa", "las causas"]),
    (("sujeto", "concordancia", "El gente son amables", "La gente es amable", "El gente son amables en este barrio de la ciudad."),
     ["la gente es amable", "creo que es la gente es amable"], ["mejor queda la gente es amable"],
     ["la", "la gente", "la gente son amables", "es amable"]),
    (("sujeto", "concordancia", "Los gente están cansados", "La gente está cansada", "Los gente están cansados de esperar el bus."),
     ["la gente está cansada"], [], ["la", "la gente", "está cansada"]),
    (("sujeto", "concordancia", "es el problema", "son los problemas", "Las deudas es el problema que nos preocupa ahora."),
     ["son", "son los problemas"], [], ["es los problemas", "los problemas"]),
    (("sujeto", "concordancia", "es amables", "son amables", "Los vecinos es amables con todos los estudiantes."),
     ["son", "son amables", "son amables, es plural"], [], ["es amable", "no es son amables"]),
    (("verboides", "otro", "rompió", "se rompió", "El vaso de vidrio rompió contra el piso del patio."),
     ["se rompió", "el vaso se rompió"], [], ["rompió", "se cayó"]),
    (("verboides", "otro", ", rompiéndose", "y se rompió", "El vaso cayó al piso, rompiéndose en mil pedazos."),
     ["y se rompió", "y se rompió en vez de , rompiéndose"], [], ["rompiéndose"]),
    (("verboides", "otro", "cayendo", "pero cayó", "Corrió hasta la puerta cayendo en la entrada del salón."),
     ["pero cayó", "corrió hasta la puerta pero cayó"], [], ["no es pero cayó", "cayendo o pero cayó"]),
    (("sustantivo", "concordancia", "Las problemas", "Los problemas", "Las problemas siguen en la ciudad donde vivimos todos."),
     ["los", "los problemas", "sería los", "los problemas siguen"], [], ["las problemas", "los temas", "las"]),
    (("pronombres", "otro", "detrás mío", "detrás de mí", "Se sentó detrás mío durante toda la reunión."),
     ["detrás de mí", "detras de mi", "sería detrás de mí", "lo correcto es detrás de mí"], ["yo escribiría detrás de mí"],
     ["detrás de yo", "detrás mío", "detrás", "detrás de", "delante de mí"]),
    (("verboides", "otro", "cayó y rompió", "cayó y se rompió", "El vaso cayó y rompió contra el piso del patio."),
     ["cayó y se rompió", "cayo y se rompio", "se rompió", "le falta el se: cayó y se rompió"], ["yo pondría cayó y se rompió"],
     ["cayó y rompe", "y no sé", "cayó y rompió", "se cayó y rompió", "ya sé"]),
    (("oracion", "otro", "a grosso modo", "grosso modo", "A veces lo explicó a grosso modo antes de empezar."),
     ["grosso modo", "sería grosso modo", "debe decir grosso modo", "creo que es grosso modo",
      "grosso modo sin la a", "es grosso modo, sin la a", "grosso modo y no a grosso modo", "grosso modo, se quita la a"], [],
     ["grosso modo lleva la a", "falta la a en grosso modo", "a grosso modo en vez de grosso modo", "a grosso modo", "no es grosso modo", "no sé"]),
    (("nexos", "otro", "Pienso de que", "Pienso que", "Pienso de que vendrá mañana con los apuntes."),
     ["pienso que", "sería pienso que", "debe decir pienso que", "pienso que vendrá"], [], ["pienso de que", "yo pienso que está bien"]),
    (("adjetivo", "otro", "más mejor", "mejor", "Este libro es más mejor para repasar el tema."),
     ["mejor", "sería mejor", "solo mejor", "mejor, sin más", "mejor sin el más"], [], ["más mejor", "es mejor que me expliques", "mejor repasar"]),
    (("articulo", "otro", "la aula", "el aula", "Salimos porque la aula grande estaba sucia después del examen."),
     ["el aula", "va el aula", "ah, el aula", "el", "salimos porque el aula grande estaba sucia"], ["yo usaría el aula"], ["la aula", "el salón", "creo que el verbo está mal"]),
    (("objetos", "otro", "le vi", "la vi", "A María le vi ayer en la plaza del barrio."),
     ["la vi", "es la vi", "la", "la vi, no lleva la tilde", "a María la vi ayer"], [], ["le vi", "la vi se dice le", "la vi va con le", "la respuesta", "creo que la respuesta es correcta"]),
    (("verbo", "otro", "Habían muchas", "Había muchas", "Habían muchas sillas o mesas en ese salón."),
     ["habia muchas", "había", "debería ser había", "Había muchas sillas o mesas."], ["yo pondría había muchas"],
     ["había o muchas", "habían", "había o habían", "había pensado otra cosa"]),
    (("verbo", "otro", "no habían", "no había", "Ayer no habían suficientes sillas en el patio."),
     ["no había", "había", "ayer no había suficientes sillas"], [], ["no habían", "no sé"]),
    (("coma", "puntuacion", "alumnos, leen", "alumnos leen", "Los alumnos, leen mucho todos los días en clase."),
     ["hay que borrar la coma, los alumnos leen",
      "alumnos leen", "ah, alumnos leen", "Los alumnos leen mucho", "alumnos leen, sin coma",
      "alumnos leen no lleva coma", "alumnos leen, le sobra la coma"], [],
     ["alumnos leen con coma", "alumnos leen falta la coma", "alumnos leen, ponle una coma", "alumnos leen, lleva coma", "alumnos leen no va sin coma", "Los alumnos, leen mucho", "Los alumnos; leen mucho", "Los alumnos leen, mucho"]),
    (("coma", "puntuacion", "llovía, sin embargo", "llovía; sin embargo", "Ayer llovía, sin embargo salimos todos a caminar."),
     ["cambiaría la coma por punto y coma: llovía; sin embargo",
      "llovía; sin embargo", "ayer llovía; sin embargo salimos", "llovía; sin embargo con punto y coma", "llovía; sin embargo no lleva coma"],
     ["yo pondría llovía; sin embargo"],
     ["llovía; sin embargo falta la coma", "llovía; sin embargo, ponle una coma", "llovía; sin embargo lleva coma", "llovía; sin embargo sin punto y coma", "llovía, sin embargo", "llovía sin embargo", "punto y coma", "ok;"]),
    (("acentuacion", "tilde", "se", "sé", "Yo no se nada de ese tema nuevo del curso."),
     ["yo no sé nada", "yo no sé nada de ese tema"], [], ["no sé", "yo no sé", "ya no sé"]),
    (("acentuacion", "otro", "porque", "por qué", "No sé porque llegaron tan tarde a la clase."),
     ["por qué", "no sé por qué llegaron"], [], ["no sé por qué", "porque"]),
    (("verbo", "otro", "produciera", "produjera/produjese", "Pidieron que la fábrica produciera más zapatos este año."),
     ["produjera/produjese"], [], ["produciera", "produciera en vez de produjera/produjese"]),
    (("verbo", "otro", "cabió", "cupo", "La maleta no cabió en el carro de mi tío."),
     ["cupo", "no cupo", "la maleta no cupo"], [], ["cabió está bien, no cupo", "cabió es correcto, no cupo"]),
    (("acentuacion", "tilde", "fué", "fue", "La reunión fué muy larga para todos los alumnos."),
     ["fue porque es monosílabo",
      "fue", "fue no lleva tilde", "fué no lleva tilde", "es fue, sin tilde", "fue está mal con tilde", "fue sin tilde", "sin tilde: fue",
      "fue va sin tilde", "le quitaría la tilde a fué", "fue, no fué", "fue en vez de fué", "en lugar de fué, fue",
      "la reunión fue muy larga", "fue nunca lleva tilde", "a fue le sobra la tilde", "fue no se escribe con tilde",
      "cambiaría fué por fue", "fue, no con tilde"], ["yo creo que ahí fue no lleva tilde profe"],
     ["fué", "fue lleva tilde", "sí, fue lleva tilde", "fue sí lleva tilde", "fue va con tilde", "creo que fue va con tilde",
      "fué en vez de fue", "en vez de fue, fué", "fué lleva tilde", "fue con tilde", "le falta la tilde a fue",
      "cambiaría fue por fué", "no es fue", "fue no va sin tilde", "fue no sé si lleva tilde", "dudo que fue no lleve tilde", "fue o fué"]),
    (("acentuacion", "tilde", "dió", "dio", "Mi hermana me dió un libro de cuentos ayer."),
     ["dio", "dio no lleva tilde", "me dio un libro", "No, dio va sin tilde"], [],
     ["dio sí lleva tilde", "dió", "me dió", "no sé si dio lleva tilde"]),
    (("acentuacion", "tilde", "tú", "tu", "Trajiste tú cuaderno a la clase de lenguaje."),
     ["es tu",
      "tu", "tu no lleva tilde", "tu cuaderno", "trajiste tu cuaderno", "tu sin tilde"], [],
     ["tu lleva tilde", "tú", "tú cuaderno", "tú en vez de tu", "tu ayuda porfa"]),
    (("acentuacion", "tilde", "tí", "ti", "Este regalo es para tí y tu familia entera."),
     ["ti", "para ti", "ti no lleva tilde", "ti sin tilde"], [],
     ["ti lleva tilde", "tí", "para tí", "tí con tilde"]),
    (("acentuacion", "tilde", "exámen", "examen", "El exámen de mañana será bastante largo."),
     ["el examen de lengua va sin acento",
      "examen", "examen no lleva tilde porque es llana", "el examen", "sin la tilde: examen"], [],
     ["exámen", "examén", "examen lleva tilde en la a", "examen está mal escrito"]),
    (("acentuacion", "tilde", "como", "cómo", "No entiendo como lograron resolver ese problema tan rápido."),
     ["cómo lleva tilde", "cómo lograron", "cómo, con tilde"], [],
     ["cómo sé si lleva tilde", "cómo", "como", "cómo se hace", "cómo lo corrijo"]),
    (("acentuacion", "otro", "porque", "por qué", "Nadie supo porque llegaron tan tarde a la clase."),
     ["por qué", "por qué llegaron tan tarde", "por qué en vez de porque", "es por qué, con tilde",
      "nadie supo por qué llegaron"], [],
     ["por que", "porqué", "porque", "porque en vez de por qué", "por que llegaron tan tarde", "no sé por qué",
      "por qué sin tilde"]),
    (("sujeto", "concordancia", "La mayoría opinan", "La mayoría opina", "La mayoría opinan que el curso ayuda bastante."),
     ["opina", "la mayoría opina", "opina, en singular", "opina en vez de opinan", "la mayoría opina que el curso ayuda"], ["debe concordar: opina con la mayoría opina"],
     ["opinan", "la mayoría opinan", "opinan en vez de opina", "opinaron", "la mayoría opinó"]),
    (("verbo", "otro", "hubieron problemas", "hubo problemas", "El martes hubieron problemas con la matrícula del curso."),
     ["hubo", "hubo problemas", "hubo, en singular", "hubo en vez de hubieron", "el martes hubo problemas"], ["haber es impersonal, entonces hubo problemas"],
     ["hubieron", "hubieron problemas en vez de hubo problemas", "habían problemas", "hubo o hubieron", "hubo está mal"]),
    (("verbo", "otro", "subir para arriba", "subir", "Tuvimos que subir para arriba con todas las cajas."),
     ["subir", "solo subir", "subir sin para arriba", "tuvimos que subir con todas las cajas"], [],
     ["subir para arriba", "subir arriba", "bajar"]),
    (("coma", "puntuacion", "Ana ven", "Ana, ven", "Ana ven a la pizarra cuando termines el ejercicio."),
     ["le falta la coma del vocativo: Ana, ven",
      "Ana, ven", "Ana, ven con coma", "Ana, ven a la pizarra", "ana, ven lleva coma"], [],
     ["Ana ven", "Ana, ven sin coma", "Ana; ven", "Ana ven, a la pizarra"]),
    (("acentuacion", "tilde", "el", "él", "Dijeron que el sabía la respuesta desde ayer."),
     ["él", "él sabía", "él lleva tilde", "él con tilde", "que él sabía la respuesta", "él en vez de el"], [],
     ["el", "el sabía", "él sin tilde", "el en vez de él", "él no lleva tilde"]),
    (("acentuacion", "tilde", "vió", "vio", "El profesor vió los exámenes antes del recreo largo."),
     ["vio va sin tilde porque es monosílabo", "los monosílabos no llevan tilde: vio", "sobra la tilde, es vio",
      "vio (sin tilde)", "le quito la tilde: vio", "vio, no se tilda"], ["según yo es vio nomás"],
     ["vio debe llevar tilde", "vió va con tilde", "no le quitaría la tilde a vio", "vio y vió", "vio tiene tilde",
      "vió es correcto"]),
    (("acentuacion", "tilde", "rapido", "rápido", "Mi primo corre muy rapido cuando llega tarde."),
     ["ahora sí: rápido con tilde en la a pues",
      "rápido", "muy rápido", "rápido se tilda", "corre muy rápido"], [],
     ["rapidó", "rapído", "rapido es esdrújula", "rápido no se tilda", "rápido con tilde en la i", "muy rapido"]),
    (("verbo", "otro", "haiga", "haya", "No creo que haiga suficiente comida para todos hoy."),
     ["se dice haya no haiga",
      "haya", "es haya", "que haya suficiente comida", "haya en lugar de haiga", "no es haiga, es haya"], [],
     ["haiga", "halla", "haiga está bien", "había", "ni haya ni haiga"]),
    (("oracion", "otro", "entrar adentro", "entrar", "Nos pidieron entrar adentro antes de la lluvia."),
     ["quitaría adentro: entrar",
      "entrar", "solo entrar", "entrar sin adentro", "nos pidieron entrar antes de la lluvia",
      "entrar, sin la palabra adentro"], [],
     ["entrar adentro", "adentro", "salir", "entrar para adentro"]),
    (("sujeto", "concordancia", "La gente vinieron", "La gente vino", "La gente vinieron desde muy lejos para la feria."),
     ["vino porque gente aunque sean varios es singular",
      "vino", "la gente vino", "la gente vino desde muy lejos"], [],
     ["la gente vinieron", "vinieron", "las gentes vinieron", "vino?", "la gente viene"]),
    (("verbo", "otro", "Van a haber", "Va a haber", "Van a haber dos exámenes en la última semana."),
     ["va a haber", "va", "Va a haber dos exámenes", "va a haber en vez de van a haber"], ["haber va en singular, va a haber"],
     ["van a haber", "van", "va a ver", "va a haber no, van a haber", "vamos a haber"]),
    (("pronombres", "otro", "los dije", "les dije", "Ayer los dije que trajeran sus libros a clase."),
     ["les dije", "les", "ayer les dije que trajeran sus libros", "les en vez de los"], [],
     ["los dije", "los", "los en vez de les", "le dije", "las dije"]),
    (("coma", "puntuacion", "libros cuadernos", "libros, cuadernos", "Compré libros cuadernos y lápices en la librería."),
     ["yo pondría la coma aquí: libros, cuadernos",
      "libros, cuadernos", "compré libros, cuadernos y lápices", "libros, cuadernos lleva coma",
      "falta la coma: libros, cuadernos"], [],
     ["libros cuadernos", "libros; cuadernos", "libros, cuadernos no lleva coma", "Compré, libros cuadernos",
      "libros cuadernos con coma"]),
]
# Sin «corrige», si ENTENDER leyó otra cosa, las palabras de la corrección no son una respuesta.
OTRA_COSA = [("mas", "más"), ("la aula", "el aula"), ("más mejor", "mejor")]


def propuesta(tema, caso, tipo, fragmento, correccion, *_):
    return {"tema": tema, "caso": caso, "tipo": tipo, "fragmento": fragmento, "correccion": correccion, "regla": "regla del caso"}


def ficha(quiere="revisar", temas=(), dice=None, corrige=(), consultas=("revisión",)):
    return {"analisis": "", "quiere": quiere, "sigue_tema": True, "tema": None, "seccion": None, "consultas": list(consultas),
            "palabra": None, "respuesta": None, "motivo": None, "corrige": list(corrige), "revisar_temas": list(temas),
            "revisar_dice": dice, "revisar_fuera": None, "falta": None, "avanza": False, "tildes": []}


def llamada(nombre, **args):
    return {"functionCall": {"name": nombre, "id": "c", "args": args}}


def registro(accion, temas=(), **args):
    return llamada("registrar_turno", **{"lectura": "", "accion": accion, "ejercicio": "abierto", "juicio": "no_aplica",
                                         "temas": list(temas), "tildes": [], **args})


class Base(unittest.TestCase):
    def setUp(self):
        nombres = ("pedir", "pedir_flujo", "recuperar", "indice", "version_del_indice", "generar_revision", "_revisor")
        self.antes = {n: getattr(RP, n) for n in nombres}
        self.config = config.FLUJO, config.PISO, config.JUEZ, config.DETECCIONES_TEXTO
        # Estas pruebas cuentan las detecciones: una pasada (la unión de dos se prueba en comprobar_ia_conversa).
        config.FLUJO, config.PISO, config.JUEZ, config.DETECCIONES_TEXTO = "agente", "0.40", True, 1
        RP.indice = lambda: {"corpus": CORPUS, "version_indice": "prueba"}
        RP.version_del_indice = lambda: "prueba"
        RP.recuperar, RP.pedir, RP.pedir_flujo, RP.generar_revision = self.recuperar, self.pedir, self.pedir_flujo, self.detector
        # Hilo propio por prueba: un juez en segundo plano de una prueba anterior no puede caer en la siguiente.
        RP._revisor = ThreadPoolExecutor(max_workers=config.HILOS_CHAT)
        RP._cache_busqueda.clear()
        self.propuestas, self.solo_tildes = [propuesta(*e) for e in ERRORES], [propuesta(*ERRORES[1]), propuesta(*ERRORES[2])]
        self.caido, self.cae_segunda, self.detecciones, self.fichas, self.guion, self.notas, self.claves = False, False, 0, [], [], [], []
        self.veredicto = "incorrecta"
        self.fijar("2027-02-13")

    def tearDown(self):
        RP._revisor.shutdown(wait=True)
        for n, valor in self.antes.items():
            setattr(RP, n, valor)
        config.FLUJO, config.PISO, config.JUEZ, config.DETECCIONES_TEXTO = self.config

    def fijar(self, dia):
        self.fecha_prueba = dia

    # ---------- Dobles ----------

    def recuperar(self, consulta, k=5):
        """La búsqueda del tema trae su teoría; cualquier otra, nada parecido.

        T11: la búsqueda de la regla de un error (su caso y su regla, respaldo.consulta) trae la teoría de su tema.
        """
        tema = max((t for t in temas_manual._temas() if consulta.startswith(t["tema"])), key=lambda t: len(t["tema"]), default=None)
        if tema is None:
            id_tema = "acentuacion" if "tilde" in consulta.casefold() else next(
                (e["tema"] for e in self.propuestas if e.get("caso") and e["caso"] in consulta), None)
            tema = temas_manual.tema(id_tema) if id_tema else None
        desde, score = (tema["paginas"][0], 0.7) if tema else (1, 0.1)
        return [{"passage_id": f"m:p{n}", "page": n, "title": f"Página {n}", "text": f"teoría de la regla de la página {n}",
                 "score": score} for n in range(desde, desde + 2)]

    def detector(self, sistema, usuario, esquema=None):
        if sistema == respaldo.SISTEMA:
            # T11: la cita del manual de cada error (no es una detección): cita el primer pasaje que llegó.
            import re
            refs = re.findall(r"^\[(P\d+)\] \(p\. \d+\) (.*)$", usuario, re.M)
            n = len(re.findall(r"^\d+\. ", usuario.split("<<<ERRORES>>>")[-1], re.M))
            ref, texto = refs[0] if refs else (None, None)
            return json.dumps({"reglas": [{"n": i, "pasaje": ref, "cita": texto} for i in range(1, n + 1)]}, ensure_ascii=False)
        if sistema == respaldo.SISTEMA_CONFIRMAR:      # T27: confirmar lo que el manual no explica no es detectar
            return json.dumps({"errores": []})
        self.detecciones += 1
        if self.caido or (self.cae_segunda and sistema == revision.SISTEMA_TILDES):
            raise error_proveedor.ErrorProveedor("HTTP 503")
        if sistema == revision.SISTEMA_TILDES:
            return json.dumps({"errores": [{k: e[k] for k in ("tipo", "fragmento", "correccion", "regla")} for e in self.solo_tildes]})
        if sistema == revision.SISTEMA_DETECTAR:
            return json.dumps({"errores": [{k: e[k] for k in ("tipo", "fragmento", "correccion", "regla")}
                                           for e in self.propuestas if e["tipo"] in ("tilde", "puntuacion", "concordancia")]})
        return json.dumps({"errores": [e for e in self.propuestas if f"{e['tema']} = " in sistema]})

    def pedir(self, body, reintentos=None, url=None):
        nombre = body["generationConfig"].get("nombreEsquema")
        if nombre == "ficha":
            dato = self.fichas.pop(0)
        else:
            self.claves.append(body["contents"][0]["parts"][0]["text"])
            dato = ({"revela": False, "que": None} if nombre == "revisor" else
                    {"analisis": "", "respuesta": self.veredicto, "motivo": None, "falta": None, "avanza": False})
        return {"candidates": [{"content": {"parts": [{"text": json.dumps(dato)}]}}]}

    def pedir_flujo(self, body):
        self.instrucciones = json.dumps(body, ensure_ascii=False)
        self.notas.append(json.dumps([c for c in body["contents"] if c["role"] != "model"], ensure_ascii=False))
        if self.guion:
            yield self.guion.pop(0)
        elif "Hay un texto suyo en revisión" in self.notas[-1]:
            # R1 (28/12/2026): con un texto en revisión el agente lee primero el mensaje; aquí sigue con el texto.
            yield llamada("seguir_revision")
        else:
            yield {"text": "Mira esa oración: ¿qué cambiarías? [P1]"}
        yield {"fin": "STOP", "uso": {}}

    # ---------- Conversación ----------

    def abrir(self):
        self.mensajes, self.prueba = [], {}

    def guardar(self, prueba):
        return json.loads(json.dumps(prueba))

    def decir(self, texto, *fichas, guion=(), cuenta_prueba=True):
        self.fichas, self.guion, self.notas, self.claves = list(fichas), list(guion), [], []
        self.mensajes.append({"role": "user", "content": texto})
        pedido = {"messages": self.mensajes, "prueba": self.prueba, "cuenta_prueba": cuenta_prueba}
        if self.fecha_prueba is not None:
            pedido["fecha_prueba"] = self.fecha_prueba
        fin = list(RP.fluir(pedido))[-1]
        self.mensajes.append({"role": "assistant", "content": fin["texto"]})
        self.prueba = self.guardar(fin.get("prueba") or {})
        return fin

    def pegar(self, parrafo, **kw):
        self.abrir()
        return self.decir(parrafo, ficha(), guion=[llamada("revisar_texto")], **kw)

    def pegar_con_tema(self, parrafo, tema, palabras, **kw):
        """T15: el alumno nombra el tema al pegar su párrafo («Revisa las tildes de mi párrafo: …»); la IA lo declara."""
        self.abrir()
        cuerpo = parrafo.split(": ", 1)[1] if parrafo.startswith("Revisa mi párrafo: ") else parrafo
        return self.decir(f"Revisa {palabras} de mi párrafo: {cuerpo}", ficha(),
                          guion=[llamada("revisar_texto", temas=[{"tema": tema, "palabras": palabras}], fuera="")], **kw)

    def pedir_tema(self, dice, *temas):
        return self.decir(dice, ficha("intento", temas, dice))

    def actual(self):
        estado = self.prueba["revision"]
        return revision.error_actual(estado, [])

    def recorrer(self):
        """Corrige cada error que EDÜKA le pone delante y devuelve cuáles fueron."""
        vistos = []
        while (error := self.actual()) is not None:
            vistos.append(error["correccion"])
            fin = self.decir(error["correccion"], ficha("intento"))
            self.assertNotEqual((self.actual() or {}).get("correccion"), error["correccion"], "no reconoció la corrección")
        return vistos, fin


class SoloLoVisto(Base):
    def test_todo_es_exactamente_lo_visto_en_las_siete_fechas(self):
        for dia, esperado in ESPERADO.items():
            with self.subTest(dia=dia):
                self.fijar(dia)
                self.pegar(PARRAFO)
                self.pedir_tema("todo", "todos")
                ocultos = [e for e in ERRORES if e[4] not in esperado]
                for e in ocultos:
                    self.assertFalse(any(f"→ <entrada_estudiante>{e[4]}<" in n for n in self.notas), f"{dia}: {e[4]}")
                vistos, fin = self.recorrer()
                self.assertCountEqual(vistos, con_regla(esperado))
                self.assertEqual(fin["politica"], "felicitar")
                self.assertNotIn("Ya no quedan errores", fin["texto"])   # quedan los de lo no visto
                self.assertIn("la estructura del párrafo", fin["texto"])  # se vio el 4/1: también es «todo»

    def test_el_mismo_texto_otra_semana_muestra_mas_sin_volver_a_detectar(self):
        self.fijar("2027-01-05")
        self.pegar(PARRAFO)
        self.pedir_tema("todo", "todos")
        antes = self.detecciones
        self.assertEqual(len(revision.visibles(self.prueba["revision"])), 1)
        self.fijar("2027-01-08")
        self.decir("sigue revisando todo", ficha("revisar", ["todos"], "todo"))
        self.assertEqual(len(revision.visibles(self.prueba["revision"])), len(con_regla(SEMANA_1)))
        self.assertEqual(self.detecciones, antes)

    def test_un_texto_terminado_no_se_reabre_solo_al_dia_siguiente(self):
        self.fijar("2027-01-05")
        self.pegar(PARRAFO)
        self.pedir_tema("todo", "todos")
        self.recorrer()
        self.fijar("2027-01-08")
        fin = self.decir("hola", guion=[registro("conversa", ejercicio="ninguno"), {"text": "¡Hola! ¿Qué quieres trabajar?"}])
        self.assertEqual(fin["politica"], "social")

    def test_lo_que_se_vio_entre_dos_mensajes_ya_cuenta(self):
        self.fijar("2027-01-05")
        self.pegar(PARRAFO)
        self.pedir_tema("todo", "todos")
        self.fijar("2027-01-08")
        fin = self.decir("temprano. Nadie", ficha("intento"))
        self.assertEqual(fin["politica"], "pista")                 # no da el texto por terminado
        self.assertEqual(self.actual()["correccion"], "tecnología")

    def test_el_menu_sale_del_calendario(self):
        casos = {"2027-01-05": (["párrafo y oración"], ["acentuación", "coma", "verbo"]),
                 "2027-01-06": (["acentuación (reglas generales"], ["diacrítica", "letras", "coma"]),
                 "2027-01-08": (["acentuación", "ortografía de letras", "sustantivo", "adjetivo (clases)"], ["coma", "verbo", "grados"]),
                 "2027-01-30": (["la coma", "punto y coma", "nexos"], ["sujeto", "pasiva", "correo"])}
        for dia, (si, no) in casos.items():
            # T15: con el agente ya no hay menú (sin tema nombrado se revisa lo visto); la pregunta del calendario
            # sigue en la revisión de siempre (flujo nuevo, archivos).
            texto = flujo.pregunta_de_tema(date.fromisoformat(dia))
            for nombre in si:
                self.assertIn(nombre, texto, dia)
            for nombre in no:
                self.assertNotIn(nombre, texto, dia)

    def test_antes_de_empezar_el_curso_no_nombra_temas(self):
        hoy_real, calendario_curso.hoy = calendario_curso.hoy, lambda: date(2026, 12, 28)
        self.fijar(None)
        try:
            # T15: sin tema nombrado se revisa lo visto, que todavía es nada: lo dice sin menú.
            self.assertIn("Todavía no han visto temas en clase", self.pegar(PARRAFO)["texto"])
            self.assertIsNone(self.actual())
        finally:
            calendario_curso.hoy = hoy_real

    def test_si_se_quito_algo_dice_que_reviso(self):
        self.fijar("2027-01-05")
        self.propuestas = [propuesta(*ERRORES[1])]
        self.pegar(PARRAFO)              # T15: sin tema nombrado, lo visto en clase («todos») desde el primer mensaje
        self.assertIn("Se corrige solo lo que ya vieron en clase (párrafo y oración)", self.notas[-1])
        self.assertIn("no digas que el texto está libre de errores", self.notas[-1])
        self.assertIn("cinco o seis oraciones", self.notas[-1])     # la estructura sí se vio
        self.assertNotIn("tecnología", self.notas[-1].split("Revisión verificada")[1])
        estado = {**self.prueba["revision"], "fecha": "2027-01-06"}
        self.assertIn("Revisé lo que ya vieron en clase (párrafo y oración", flujo.frase_sin_pendientes({**estado, "errores": []}))

    def test_el_tema_que_nombra_se_revisa_aunque_no_se_haya_visto(self):
        self.fijar("2027-01-05")
        self.pegar(PARRAFO)
        self.pedir_tema("las comas", "coma")
        self.assertEqual({e["correccion"] for e in revision.visibles(self.prueba["revision"])}, {"alumnos leen", "temprano. Nadie"})
        self.assertEqual(self.pedir_tema("la voz pasiva", "voz-pasiva")["politica"], "pista")
        self.assertEqual(self.actual()["correccion"], "se venden casas")

    def test_la_vispera_entra_lo_de_la_evaluacion(self):
        def ve(dia, n):
            return revision.visto(dict(propuesta(*ERRORES[n]), tipo=ERRORES[n][2]), date.fromisoformat(dia))
        adverbio, verbo, oracion, predicativo = 8, 10, 15, 19
        for n, clase, vispera in ((adverbio, "2027-01-11", "2027-01-12"), (verbo, "2027-01-20", "2027-01-21"),
                                  (oracion, "2027-01-31", "2027-02-01"), (predicativo, "2027-02-07", "2027-02-08")):
            self.assertFalse(ve(clase, n), clase)
            self.assertTrue(ve(vispera, n), vispera)
        # Sin evaluación al día siguiente, lo dictado ese día espera a mañana.
        self.assertFalse(ve("2027-01-25", 11))
        self.assertTrue(ve("2027-01-26", 11))

    def test_tema_a_medias_sin_marca_espera_al_tema_entero(self):
        suelto = {"tema": "adjetivo", "tipo": "otro", "caso": "uso del adjetivo", "correccion": "x"}
        self.assertFalse(revision.visto(suelto, date(2027, 1, 8)))
        self.assertTrue(revision.visto(suelto, date(2027, 1, 12)))
        mente = {"tema": "acentuacion", "tipo": "tilde", "clase": "esdrújula", "correccion": "fácilmente"}
        self.assertFalse(revision.visto(mente, date(2027, 1, 6)))
        self.assertTrue(revision.visto(mente, date(2027, 1, 7)))

    def test_las_marcas_usan_los_subtemas_del_calendario(self):
        pares = {(c["tema"], c["subtema"]) for c in calendario_curso.CALENDARIO["contenidos"]}
        self.assertEqual(set(revision.MARCAS_SUBTEMA) - pares, set())

    def test_un_adjunto_sigue_la_misma_regla(self):
        errores = [{"tipo": "tilde", "clase": "hiato", "fragmento": "tecnologia", "correccion": "tecnología", "regla": "", "estado": "pendiente"},
                   {"tipo": "puntuacion", "clase": "puntuacion", "fragmento": "a, b", "correccion": "a b", "regla": "", "estado": "pendiente"}]

        def tipos(dia, consulta):
            rev = {"estado": {"huella": "x", "errores": errores}}
            RP.situar_revision(rev, {"cuenta_prueba": True, "fecha_prueba": dia}, [{"role": "user", "content": consulta}])
            return [e["tipo"] for e in revision.visibles(rev["estado"])], revision.nota_revision(rev["estado"], [], "pista", "a, b")
        vistos, nota = tipos("2027-01-05", "revisa mi archivo")
        self.assertEqual(vistos, [])
        self.assertNotIn("No encontré errores de tildes", nota)
        self.assertEqual(tipos("2027-01-08", "revisa mi archivo")[0], ["tilde"])
        self.assertEqual(tipos("2027-01-05", "revisa las comas de mi archivo")[0], ["puntuacion"])


class FechaDePrueba(Base):
    def setUp(self):
        super().setUp()
        self.hoy, calendario_curso.hoy = calendario_curso.hoy, lambda: date(2027, 1, 5)
        self.fijar("2027-02-13")

    def tearDown(self):
        calendario_curso.hoy = self.hoy
        super().tearDown()

    def test_solo_vale_para_una_cuenta_de_prueba(self):
        fecha = calendario_curso.fecha_del_turno
        self.assertEqual(fecha({"cuenta_prueba": True, "fecha_prueba": "2027-02-13"}), date(2027, 2, 13))
        self.assertEqual(fecha({"cuenta_prueba": True, "fecha_prueba": "2027-01-04"}), date(2027, 1, 4))
        self.assertEqual(fecha({"cuenta_prueba": True, "fecha_prueba": "2027-02-18"}), date(2027, 2, 18))
        for data in ({}, {"cuenta_prueba": True}, {"cuenta_prueba": False, "fecha_prueba": "2027-02-13"},
                     {"cuenta_prueba": "true", "fecha_prueba": "2027-02-13"}, {"cuenta_prueba": 1, "fecha_prueba": "2027-02-13"},
                     {"PLUMA_FECHA_PRUEBA": "2027-02-13"}, {"prueba": {"cuenta_prueba": True, "fecha_prueba": "2027-02-13"}}):
            self.assertEqual(fecha(data), date(2027, 1, 5), data)
        for mala in (None, "", 20270112, ["2027-01-12"], "13/2/2027", "20270112", "2027-1-12", "2027-01-12\n",
                     " 2027-01-12 ", "2027-01-12T00:00:00Z", "2027-W02-2", "2027-01-32", "2027-01-03", "2027-02-19",
                     "2026-12-28", "٢٠٢٧-٠١-١٢"):
            self.assertEqual(fecha({"cuenta_prueba": True, "fecha_prueba": mala}), date(2027, 1, 5), repr(mala))
        os.environ["PLUMA_FECHA_PRUEBA"] = "2027-02-13"
        try:
            self.assertEqual(fecha({"cuenta_prueba": True}), date(2027, 1, 5))
        finally:
            os.environ.pop("PLUMA_FECHA_PRUEBA", None)

    def test_un_alumno_real_no_cambia_la_fecha_con_su_mensaje_ni_con_lo_guardado(self):
        self.pegar(PARRAFO, cuenta_prueba=False)
        self.prueba["revision"]["fecha"] = "2027-02-13"
        self.decir("todo", ficha("intento", ["todos"], "todo"), cuenta_prueba=False)
        self.assertEqual([e["correccion"] for e in revision.visibles(self.prueba["revision"])], ESPERADO["2027-01-05"])

    def test_la_hora_es_la_de_lima(self):
        self.assertEqual(self.hoy(datetime(2027, 1, 7, 4, 59, tzinfo=timezone.utc)), date(2027, 1, 6))


class SinInventar(Base):
    def test_detector_caido_lo_dice_y_lo_intenta_en_el_siguiente(self):
        self.caido = True
        fin = self.pegar_con_tema(PARRAFO, "acentuacion", "las tildes")
        self.assertTrue(fin["texto"].startswith("No pude revisar ahora"))
        self.assertNotIn("No encontré errores", fin["texto"])
        self.assertEqual(self.prueba["revision"]["detectados"], [])
        # Sigue caído y pregunta otra cosa: se le responde, sin dar el texto por revisado.
        fin = self.decir("¿qué es un hiato?", ficha("explicar", consultas=["Acentuación: hiato"]))
        self.assertEqual(fin["politica"], "explicar")
        self.assertIn("No se pudo revisar ahora", self.notas[-1])
        self.assertNotIn("No encontré errores", self.notas[-1])
        self.caido = False
        self.decir("ya", ficha("aclarar"))
        self.assertEqual({e["correccion"] for e in revision.visibles(self.prueba["revision"])}, {"tecnología", "más"})

    def test_respuesta_invalida_o_plazo_vencido_tampoco_es_sin_errores(self):
        self.assertIsNone(revision.detectar("texto", lambda *a: "no es json"))
        self.assertIsNone(revision.detectar("texto", lambda *a: '{"errores": "x"}'))
        self.assertEqual(revision.detectar("texto", lambda *a: '{"errores": []}'), [])
        original = RP.resolver_revision
        RP.resolver_revision = lambda tarea: {"estado": None, "nota": RP.REVISION_CAIDA}
        try:
            fin = self.pegar_con_tema(PARRAFO, "acentuacion", "las tildes")
        finally:
            RP.resolver_revision = original
        self.assertTrue(fin["texto"].startswith("No pude revisar ahora"))
        self.assertEqual(self.prueba["revision"]["elegidos"], ["acentuacion"])   # no pierde lo elegido

    def test_adjunto_con_el_detector_caido(self):
        self.caido = True
        adjunto = {"texto": GIULIANA}
        rev = RP.resolver_revision(RP.iniciar_revision([{"role": "user", "content": "revisa mi párrafo"}], None, adjunto=adjunto))
        self.assertIsNone(rev["estado"])
        self.assertIn("No pude revisar ahora", RP.nota_de_revision(rev, [], "pista"))

    def test_mas_sin_comprobar_no_se_senala(self):
        falsa = propuesta("acentuacion", "mas, conjunción", "tilde", "más", "mas")
        self.propuestas = [propuesta(*ERRORES[1]), falsa]
        self.solo_tildes = [propuesta(*ERRORES[1])]
        self.pegar(GIULIANA)
        self.pedir_tema("las tildes", "acentuacion")
        self.assertEqual([e["correccion"] for e in self.prueba["revision"]["errores"]], ["tecnología"])
        # La duda se guarda por fragmento y la nota conserva el aviso aunque haya otra tilde confirmada.
        self.assertEqual(self.prueba["revision"]["duda_diacritica"], ["más"])
        self.assertIn("sin confirmar", self.notas[-1])
        # Al resolver la única confirmada, no afirma que ya no quedan errores de acentuación.
        fin = self.decir("tecnología", ficha("intento"))
        self.assertEqual(fin["politica"], "felicitar")
        self.assertNotIn("Ya no quedan errores de acentuación", fin["texto"])
        # Con «todo» también conserva el aviso de duda aunque haya otra tilde confirmada.
        self.propuestas = [propuesta(*ERRORES[1]), falsa, propuesta(*ERRORES[16])]
        self.solo_tildes = [propuesta(*ERRORES[1])]
        self.pegar(GIULIANA)
        self.pedir_tema("todo", "todos")
        self.assertIn("sin confirmar", self.notas[-1])
        # Con adjunto también conserva el aviso de duda aunque haya otra tilde confirmada.
        adj_otra = revision.revisar_texto(GIULIANA, self.detector)
        self.assertEqual({e["correccion"] for e in adj_otra["errores"]}, {"tecnología", "son grandes"})
        self.assertEqual(adj_otra["duda_diacritica"], ["más"])
        nota_otra = revision.nota_revision(adj_otra, [], "pista", texto_explicito=GIULIANA)
        self.assertIn("no se pudo confirmar", nota_otra)
        # Si la única propuesta era la diacrítica en duda, no se señala ni dice que no hay errores.
        self.propuestas, self.solo_tildes = [falsa], []
        self.pegar(GIULIANA)
        fin = self.pedir_tema("las tildes", "acentuacion")
        self.assertEqual(self.prueba["revision"]["errores"], [])
        self.assertNotIn("No encontré errores", fin["texto"])
        self.assertNotIn("más", fin["texto"])
        # En adjunto sin otra tilde tampoco afirma que no hay errores de tildes.
        adj = revision.revisar_texto(GIULIANA, self.detector)
        self.assertEqual(adj["errores"], [])
        nota = revision.nota_revision(adj, [], "pista", texto_explicito=GIULIANA)
        self.assertNotIn("No encontré errores de tildes", nota)
        self.assertIn("no se pudo confirmar", nota)
        # Con dos revisiones que coinciden sí se señala.
        self.propuestas, self.solo_tildes = [propuesta(*ERRORES[1]), falsa], [falsa]
        self.pegar(GIULIANA)
        self.pedir_tema("las tildes", "acentuacion")
        self.assertEqual([e["correccion"] for e in self.prueba["revision"]["errores"]], ["tecnología", "mas"])
        self.assertNotIn("duda_diacritica", self.prueba["revision"])

    def test_tan_asi_es_no_se_senala(self):
        def quedan(texto, *pares, tipo="otro"):
            return [(e["fragmento"], e["correccion"]) for e in revision.verificar(
                texto, [propuesta("adverbio", "apócope", tipo, f, c) for f, c in pares], por_tema=True)]
        bien = "El examen fue largo, tan así es que nadie terminó. Tan así es que lo repitieron."
        for fragmento, correccion in [
                ("tan así es que", "tanto es así que"), ("largo, tan así es", "largo; tanto es así"), ("tan así es", "tan es así"),
                ("largo, tan", "largo; tan"), ("tan así", "tanto así"), ("así es que", "es así que"), ("largo, tan así es", "largo tan así es"),
                ("largo, tan así es", "largo y tan así es"), ("Tan así es que", "Tanto es así que")]:
            self.assertEqual(quedan(bien, (fragmento, correccion)), [], (fragmento, correccion))
        self.assertEqual(quedan(bien, ("largo, tan así es", "largo; tan así es"), tipo="puntuacion"), [])
        # Sin otras palabras en el fragmento, ninguna forma distinta corrige nada.
        for correccion in ["a tal punto que", "tanto que", "así es", "tanto es así, que"]:
            self.assertEqual(quedan(bien, ("tan así es que", correccion)), [], correccion)
        self.assertEqual(quedan("Fue largo tan así es que nadie terminó.", ("tan así es que", ", tanto es así que")),
                         [("tan así es que", ", tan así es que")])
        # Un signo dentro de la expresión tampoco, y una palabra repetida sí se señala.
        for correccion in ["tan así es, que", "tan así, es que"]:
            self.assertEqual(quedan(bien, ("tan así es que", correccion)), [], correccion)
        self.assertEqual(quedan("Fue largo, tan así es que que nadie terminó.", ("tan así es que que", "tan así es que")),
                         [("tan así es que que", "tan así es que")])
        # Lo que sí está mal se sigue señalando.
        self.assertEqual(quedan("Fue largo, tan es así que nadie terminó.", ("tan es así", "tanto es así")), [("tan es así", "tanto es así")])
        self.assertEqual(quedan("Fue largo, tanto así es que nadie terminó.", ("tanto así es", "tan así es")), [("tanto así es", "tan así es")])
        self.assertEqual(quedan("Fue largo, tan asi es que nadie terminó.", ("asi", "así"), tipo="tilde"), [("asi", "así")])
        self.assertEqual(quedan("Fue largo tan así es que nadie terminó.", ("largo tan así es", "largo, tanto es así")),
                         [("largo tan así es", "largo, tan así es")])
        self.assertEqual(quedan("Fue larga, tan así es, que nadie terminó.", ("tan así es, que", "tanto es así que")),
                         [("tan así es, que", "tan así es que")])
        self.assertEqual(quedan("Quedaron medios dormidos, tan así es que callaron.", ("medios dormidos, tan así es", "medio dormidos; tanto es así")),
                         [("medios dormidos, tan así es", "medio dormidos, tan así es")])
        # Por la conversación y en un archivo, junto a un error de verdad.
        texto = "Corrige mi párrafo: La tecnologia ayuda mucho en casa, tan así es que todos la usan. Hoy la clase fue muy corta."
        self.propuestas = [propuesta(*ERRORES[1]), propuesta("adverbio", "apócope", "otro", "tan así es que", "tanto es así que"),
                           propuesta("punto-y-coma", "punto y coma", "puntuacion", "casa, tan así es", "casa; tan así es")]
        self.pegar(texto)
        self.pedir_tema("todo", "todos")
        self.assertEqual([e["correccion"] for e in self.prueba["revision"]["errores"]], ["tecnología"])
        self.assertEqual([e["correccion"] for e in revision.revisar_texto(texto, self.detector)["errores"]], ["tecnología"])

    def test_de_puro_con_adjetivo_no_se_senala(self):
        def quedan(texto, fragmento, correccion, tipo="otro"):
            return [(e["fragmento"], e["correccion"]) for e in revision.verificar(
                texto, [propuesta("adjetivo", "concordancia", tipo, fragmento, correccion)], por_tema=True)]
        bien = "Usa una manta de pura lana. Mi prima no pidió ayuda de puro terca. De puro distraídas, ellas perdieron el bus."
        for fragmento, correccion in [
                ("de puro terca", "de pura terca"), ("puro terca", "pura terca"), ("puro", "pura"), ("ayuda de puro", "ayuda de pura"),
                ("De puro distraídas", "De puras distraídas"), ("De puro distraídas", "de puros distraídas")]:
            for tipo in ("otro", "concordancia"):
                self.assertEqual(quedan(bien, fragmento, correccion, tipo), [], (fragmento, correccion))
        for texto, fragmento, correccion in [
                ("CALLÓ DE PURO TERCA.", "DE PURO TERCA", "DE PURA TERCA"),
                ("CALLÓ DE PURO TERCA.", "DE PURO TERCA", "de pura terca"),
                ("Calló de puro\nterca.", "de puro\nterca", "de pura terca"),
                ("Mi prima calló de puro", "de puro", "de pura"),
                ("Calló de puro ingenua la pobre.", "de puro ingenua la", "de pura ingenua la"),
                ("Rieron de puro tercas y de puro necias.", "de puro tercas y de puro necias", "de puras tercas y de puro necias"),
                ("Usó una chompa de pura lana de puro terca.", "de pura lana de puro terca", "de pura lana de pura terca"),
                ("Calló de puro rabia.", "de puro rabia", "de pura rabia")]:
            self.assertEqual(quedan(texto, fragmento, correccion), [], (texto, correccion))
        # Estos adjetivos se parecen a un sustantivo femenino.
        for adjetivo in ["fría", "soez", "sombría", "bondadosa"]:
            self.assertEqual(quedan(f"Calló de puro {adjetivo}.", f"de puro {adjetivo}", f"de pura {adjetivo}"), [], adjetivo)
        # Con sustantivo femenino, «de pura» es correcto.
        for nombre in ["maldad", "lealtad", "emoción", "pasión", "timidez", "pereza", "ignorancia", "impaciencia", "tontería"]:
            self.assertEqual(quedan(f"Calló de puro {nombre}.", f"de puro {nombre}", f"de pura {nombre}"),
                             [(f"de puro {nombre}", f"de pura {nombre}")])
        # Si cambia algo más, la propuesta pasa como vino.
        for texto, fragmento, correccion in [
                ("Ella calló de pura terca.", "de pura terca", "de puro terca"),
                ("Calló de puro envidiosa.", "de puro envidiosa", "de pura envidia"),
                ("Calló de puro celosa.", "de puro celosa", "de puros celos"),
                ("Calló de puro verguenza.", "de puro verguenza", "de pura vergüenza"),
                ("Calló de puro inconciente.", "de puro inconciente", "de pura inconsciente"),
                ("Ella calló de puro mal criada.", "de puro mal criada", "de pura malcriada"),
                ("Mis primas no vino de puro tercas.", "no vino de puro tercas", "no vinieron de puras tercas"),
                ("Crio un potro de puro sangre.", "de puro sangre", "de purasangre"),
                ("Bebe agua puro.", "agua puro", "agua pura")]:
            self.assertEqual(quedan(texto, fragmento, correccion), [(fragmento, correccion)])
        self.assertEqual(quedan("Usa una manta de pura lana gruesa.", "de pura lana gruesa", "de pura lana gruesa"), [])

    def test_de_pura_con_sustantivo_se_cierra_bien(self):
        for escrito, nombre in [("envidiosa", "envidia"), ("floja", "flojera")]:
            for respuesta, cierra in [(f"de pura {nombre}", True), (f"de puro {nombre}", False)]:
                self.propuestas = [propuesta("adjetivo", "concordancia", "otro", f"de puro {escrito}", f"de pura {nombre}")]
                self.pegar(f"Revisa mi párrafo: Mi prima no saludó a nadie en la fiesta de puro {escrito} y se fue temprano.")
                self.pedir_tema("revisa los adjetivos", "adjetivo")
                self.assertEqual(self.actual()["correccion"], f"de pura {nombre}")
                self.decir(respuesta, ficha("intento"))
                self.assertEqual(self.actual() is None, cierra, respuesta)

    def test_de_pura_al_empezar_la_oracion_se_cierra_bien(self):
        for respuesta, cierra in [("De pura furia", True), ("De puro furia", False)]:
            self.propuestas = [propuesta("adjetivo", "concordancia", "otro", "De puro furiosa", "De pura furia")]
            self.pegar("Revisa mi párrafo: De puro furiosa, María cerró la puerta y no saludó a nadie en toda la tarde.")
            self.pedir_tema("revisa los adjetivos", "adjetivo")
            self.assertEqual(self.actual()["correccion"], "De pura furia")
            self.decir(respuesta, ficha("intento"))
            self.assertEqual(self.actual() is None, cierra, respuesta)

    def test_una_mayuscula_no_es_una_tilde(self):
        def quedan(fragmento, correccion):
            return [e["correccion"] for e in revision.verificar("Un vaso de agua para mi tia.", [
                propuesta("acentuacion", "tilde", "tilde", fragmento, correccion)], por_tema=True)]
        self.assertEqual(quedan("de", "De"), [])
        self.assertEqual(quedan("mi tia", "Mi tía"), ["tía"])

    def test_palabra_mal_formada_no_se_descarta_por_la_tilde(self):
        def quedan(texto, fragmento, correccion, tema="verbo", tipo="otro"):
            return [(e["tema"], e["tipo"], e["correccion"]) for e in revision.verificar(
                texto, [propuesta(tema, "palabra mal formada", tipo, fragmento, correccion)], por_tema=True)]
        self.assertEqual(quedan("Yo averigúo la hora.", "averigúo", "averiguo"), [("verbo", "otro", "averiguo")])
        self.assertEqual(quedan("Yo averigúo la hora.", "Yo averigúo", "Yo averiguo"), [("verbo", "otro", "Yo averiguo")])
        # La que solo tiene una tilde de más o de menos sigue siendo de Acentuación.
        self.assertEqual(quedan("El exámen fue largo.", "exámen", "examen"), [("acentuacion", "tilde", "examen")])
        self.assertEqual(quedan("La tecnologia ayuda.", "tecnologia", "tecnología"), [("acentuacion", "tilde", "tecnología")])
        # Quitarle la tilde a una palabra bien escrita no pasa.
        for palabra in ["número", "líderes", "régimen", "período", "estábamos", "adecúa"]:
            self.assertEqual(quedan(f"Dice {palabra} aquí.", palabra, acentuacion.sin_tildes(palabra)), [], palabra)
        self.assertEqual(quedan("Son carácteres raros.", "carácteres", "caracteres", "sustantivo"), [("sustantivo", "otro", "caracteres")])
        self.assertEqual(quedan("Ellos averigúan todo.", "averigúan", "averiguan"), [("verbo", "otro", "averiguan")])
        self.assertEqual(quedan("Aún no llega.", "Aún", "Aun"), [])
        self.assertEqual(quedan("El lívido color.", "lívido", "livido", tipo="tilde"), [])

    def test_el_pedido_dice_en_que_tema_va_cada_clase(self):
        todo = revision.sistema_por_tema()
        for clase in revision.CLASES_POR_TEMA.values():
            self.assertIn(clase, todo)
        self.assertLessEqual(set(revision.CLASES_POR_TEMA), set(temas_manual.temas_detectables()))
        solo_verbo = revision.sistema_por_tema(["verbo"])
        self.assertIn("mal conjugada", solo_verbo)
        self.assertNotIn("gerundio", solo_verbo)
        self.assertNotIn("También son errores", revision.sistema_por_tema(["coma"]))

    def test_duda_por_fragmento_se_quita_al_confirmarse(self):
        texto = ("Revisa mi párrafo: Hoy leemos mas que antes y dijo que si vendría mañana para repasar los apuntes "
                 "del curso con todos los compañeros antes de entregar el trabajo final de redacción académica en clase.")
        mas = propuesta("acentuacion", "más, adverbio", "tilde", "mas", "más")
        si = propuesta("acentuacion", "sí, afirmación", "tilde", "si", "sí")
        self.propuestas, self.solo_tildes = [mas, si], []
        self.pegar(texto)
        self.pedir_tema("las tildes", "acentuacion")
        estado = self.prueba["revision"]
        self.assertEqual(estado["duda_diacritica"], ["mas", "si"])
        self.assertTrue(revision.duda_diacritica_activa(estado))
        # Se confirma solo «mas»: «si» sigue en duda.
        estado["detectados"] = []
        self.solo_tildes = [mas]
        estado = revision.revisar_hilo([texto], estado, self.detector, por_tema=True, temas=["acentuacion"])
        self.assertEqual(estado["duda_diacritica"], ["si"])
        self.assertTrue(revision.duda_diacritica_activa(estado))
        # Se confirma también «si»: ya no queda ninguna duda.
        estado["detectados"] = []
        self.solo_tildes = [mas, si]
        estado = revision.revisar_hilo([texto], estado, self.detector, por_tema=True, temas=["acentuacion"])
        self.assertNotIn("duda_diacritica", estado)
        self.assertFalse(revision.duda_diacritica_activa(estado))

    def test_segunda_deteccion_caida_muestra_lo_confirmado_y_reintenta_solo_acentuacion(self):
        tec = propuesta(*ERRORES[1])
        mas = propuesta(*ERRORES[2])
        suj = propuesta(*ERRORES[16])
        parrafo = "Revisa mi párrafo: La tecnologia ayuda en casa. Hoy leemos mas que antes. Las diferencias es grande."
        self.propuestas, self.solo_tildes = [tec, mas, suj], [tec, mas]
        self.cae_segunda = True
        self.pegar(parrafo)
        fin = self.pedir_tema("todo", "todos")
        # Muestra lo confirmado (tecnología y son grandes); queda pendiente solo acentuación.
        self.assertEqual(fin["politica"], "pista")
        self.assertEqual({e["correccion"] for e in self.prueba["revision"]["errores"]}, {"tecnología", "son grandes"})
        self.assertEqual(revision.sin_buscar(self.prueba["revision"]), ["acentuacion"])
        self.assertIn("sujeto", self.prueba["revision"]["detectados"])
        self.assertIn("las tildes", self.notas[-1])
        # Al recuperarse en el siguiente mensaje, corrige «tecnología», reintenta solo acentuación y añade «más».
        self.cae_segunda = False
        antes = self.detecciones
        fin = self.decir("tecnología", ficha("intento"))
        self.assertEqual(self.detecciones - antes, 2)   # solo acentuación + confirmación de tildes
        self.assertEqual(revision.sin_buscar(self.prueba["revision"]), [])
        self.assertEqual([e["correccion"] for e in self.prueba["revision"]["errores"]], ["tecnología", "son grandes", "más"])
        self.assertEqual(fin["politica"], "pista")
        # Si la única propuesta era la diacrítica, dice que las tildes no se pudieron revisar y reintenta.
        self.propuestas, self.solo_tildes = [mas], [mas]
        self.cae_segunda = True
        self.pegar("Revisa mi párrafo: Hoy leemos mas que antes y queremos mejorar nuestro estilo.")
        fin = self.pedir_tema("las tildes", "acentuacion")
        self.assertTrue(fin["texto"].startswith("No pude revisar ahora las tildes"), fin["texto"])
        self.assertNotIn("No encontré errores", fin["texto"])
        self.assertEqual(revision.sin_buscar(self.prueba["revision"]), ["acentuacion"])
        self.cae_segunda = False
        fin = self.decir("intenta otra vez", ficha("revisar"))
        self.assertEqual([e["correccion"] for e in revision.visibles(self.prueba["revision"])], ["más"])
        self.assertEqual(fin["politica"], "pista")
        # En adjunto: conserva lo confirmado, avisa que las tildes no se pudieron revisar y reintenta en el siguiente turno.
        self.propuestas, self.solo_tildes = [tec, mas, suj], [tec, mas]
        self.cae_segunda = True
        texto_adj = "La tecnologia ayuda en casa. Hoy leemos mas que antes. Las diferencias es grande."
        adjunto = {"texto": texto_adj}
        msgs = [{"role": "user", "content": "revisa mi párrafo"}]
        rev = RP.resolver_revision(RP.iniciar_revision(msgs, None, adjunto=adjunto))
        self.assertEqual({e["correccion"] for e in rev["estado"]["errores"]}, {"tecnología", "son grandes"})
        nota = RP.nota_de_revision(rev, [], "pista", texto_explicito=texto_adj)
        self.assertIn("las tildes", nota)
        self.assertNotIn("No encontré errores de tildes", nota)
        self.cae_segunda = False
        msgs.append({"role": "user", "content": "revisa de nuevo"})
        rev2 = RP.resolver_revision(RP.iniciar_revision(msgs, rev["estado"], adjunto=adjunto))
        self.assertNotIn("diacriticas_pendientes", rev2["estado"])
        self.assertEqual({e["correccion"] for e in rev2["estado"]["errores"]}, {"tecnología", "son grandes", "más"})

    def test_trece_tildes_y_mas_al_final_no_pierde_la_diacritica(self):
        palabras = [
            ("tecnologia", "tecnología"), ("ademas", "además"), ("segun", "según"), ("metodo", "método"),
            ("analisis", "análisis"), ("publico", "público"), ("musica", "música"), ("telefono", "teléfono"),
            ("numero", "número"), ("tambien", "también"), ("pagina", "página"), ("titulo", "título"),
            ("ultimo", "último"),
        ]
        texto = "Revisa mi párrafo: " + " ".join(p for p, _ in palabras) + " y hoy leemos mas que antes."
        tildes = [propuesta("acentuacion", "tilde", "tilde", orig, corr) for orig, corr in palabras]
        mas = propuesta("acentuacion", "más, adverbio de cantidad", "tilde", "mas", "más")
        self.propuestas = [*tildes, mas]
        self.solo_tildes = [*tildes, mas]
        self.pegar(texto)
        self.pedir_tema("las tildes", "acentuacion")
        correcciones = [e["correccion"] for e in self.prueba["revision"]["errores"]]
        self.assertEqual(len(correcciones), 14)
        self.assertIn("más", correcciones)

    def test_mas_en_un_caso_entre_comillas(self):
        falsa = propuesta("acentuacion", "mas, conjunción", "tilde", "más", "mas")
        respuestas = [[propuesta(*ERRORES[1]), falsa], [propuesta(*ERRORES[1])]]
        # T11: la llamada de la cita del manual la contesta el doble de siempre; las detecciones, la lista de la prueba.
        RP.generar_revision = lambda s, u, esquema=None: (self.detector(s, u) if s == respaldo.SISTEMA
                                                          else json.dumps({"errores": respuestas.pop()}))
        self.assertEqual([e["correccion"] for e in agente.errores_del_caso("La tecnologia es más útil")], ["tecnología"])
        respuestas = [[falsa], [falsa]]
        self.assertEqual([e["correccion"] for e in agente.errores_del_caso("La tecnologia es más útil")], ["mas"])
        self.caido, RP.generar_revision = True, self.detector
        self.assertIsNone(agente.errores_del_caso("La tecnologia es más útil"))


class ReconocerYCerrar(Base):
    ES = {"tipo": "concordancia", "fragmento": "es grande", "correccion": "son grandes"}

    def concordancia(self):
        self.propuestas = [propuesta("sujeto", "concordancia sujeto y verbo", "concordancia", "ambos metodos es grande",
                                     "ambos métodos son grandes")]
        self.assertEqual(self.pegar_con_tema(GIULIANA, "sujeto", "la concordancia")["politica"], "pista")

    def abrir_caso(self, tema, caso, tipo, frag, corr, parrafo):
        err = propuesta(tema, caso, tipo, frag, corr)
        self.propuestas = [err]
        self.solo_tildes = [err] if tipo == "tilde" else []
        self.pegar("Revisa mi párrafo: " + parrafo)
        self.assertEqual(self.pedir_tema("revisa esto", tema)["politica"], "pista")

    def test_tabla_de_cierre_por_conversacion(self):
        """Cada respuesta va dos veces: con «corrige» y sin él. Solo «senaladas» depende de que ENTENDER la señale."""
        for (tema, tipo, frag, corr, parrafo), siempre, senaladas, nunca in CIERRE:
            esperado = [(r, c, True) for r in siempre for c in (False, True)] + [(r, c, False) for r in nunca for c in (False, True)]
            esperado += [(r, c, c) for r in senaladas for c in (False, True)]
            for resp, con_c, cierra in esperado:
                with self.subTest(error=f"{frag}→{corr}", resp=resp, corrige=con_c, cierra=cierra):
                    self.abrir_caso(tema, "caso", tipo, frag, corr, parrafo)
                    fin = self.decir(resp, ficha("intento", corrige=[1] if con_c else ()))
                    self.assertEqual((fin["politica"] == "felicitar", self.actual() is None), (cierra, cierra))

    def test_dos_errores_a_la_vez_tecnologia_y_mas(self):
        tec = propuesta(*ERRORES[1])
        mas = propuesta(*ERRORES[2])
        parrafo = "Revisa mi párrafo: La tecnologia ayuda en casa. Hoy leemos mas que antes."
        for resp in ("tecnología y más", "tecnología, más"):
            with self.subTest(resp=resp):
                self.propuestas, self.solo_tildes = [tec, mas], [tec, mas]
                self.pegar(parrafo)
                self.pedir_tema("las tildes", "acentuacion")
                fin = self.decir(resp, ficha("intento", corrige=[1, 2]))
                self.assertEqual(fin["politica"], "felicitar", resp)
                self.assertIsNone(self.actual(), resp)
        # «tecnología» sola cierra solo el primero y deja «más» pendiente.
        self.propuestas, self.solo_tildes = [tec, mas], [tec, mas]
        self.pegar(parrafo)
        self.pedir_tema("las tildes", "acentuacion")
        fin = self.decir("tecnología", ficha("intento"))
        self.assertEqual(fin["politica"], "pista")
        self.assertEqual(self.actual()["correccion"], "más")
        # Lo que dice de la tilde de una palabra no cuenta para la otra.
        fue = propuesta("acentuacion", "tilde", "tilde", "fué", "fue")
        self.propuestas, self.solo_tildes = [tec, fue], []
        self.pegar("Revisa mi párrafo: La tecnologia ayuda en casa. La reunión fué larga.")
        self.pedir_tema("las tildes", "acentuacion")
        self.assertEqual(self.decir("tecnología y fue sin tilde", ficha("intento", corrige=[1, 2]))["politica"], "felicitar")
        # Con «mas → más» pendiente junto a «más mejor → mejor», «más mejor» no cierra ninguno de los dos.
        mm = propuesta(*ERRORES[6])
        self.propuestas, self.solo_tildes = [mas, mm], [mas]
        self.pegar("Revisa mi párrafo: Hoy leemos mas que antes. Este libro es más mejor.")
        self.pedir_tema("todo", "todos")
        fin = self.decir("más mejor", ficha("intento", corrige=[1, 2]))
        self.assertEqual(fin["politica"], "pista")
        self.assertEqual(len([e for e in revision.visibles(self.prueba["revision"]) if e["estado"] == "pendiente"]), 2)

    def test_negacion_con_no_en_la_oracion_y_respuestas_de_giuliana(self):
        # Si la oración tiene «no», «no gustó» sigue siendo negación, pero la oración completa sí cierra.
        gusto = propuesta("acentuacion", "tilde aguda", "tilde", "gusto", "gustó")
        self.propuestas, self.solo_tildes = [gusto], [gusto]
        self.pegar("Revisa mi párrafo: El final no me gusto nada cuando lo leímos.")
        self.pedir_tema("las tildes", "acentuacion")
        self.assertNotEqual(self.decir("no gustó", ficha("intento"))["politica"], "felicitar")
        self.assertEqual(self.decir("El final no me gustó nada.", ficha("intento"))["politica"], "felicitar")
        # Las respuestas de Giuliana (con «No, …», «no es grande, …» y prefijo con «:») cierran al primer intento.
        for respuesta in ("son", "son grandes", "Son grandes.", "las diferencias son grandes",
                          "ya te respondí: son grandes", "no es grande, son grandes", "No, son grandes"):
            with self.subTest(respuesta=respuesta):
                self.concordancia()
                fin = self.decir(respuesta, ficha("intento"))
                self.assertEqual(fin["politica"], "felicitar")
                self.assertIsNone(self.actual())
        # Aunque ENTENDER se equivoque y ponga corrige=[1], una respuesta mala no cierra.
        for respuesta in ("es grandes", "son grande", "no son grandes", "son chicos", "¿es grande o son grandes?"):
            self.assertFalse(flujo.corrige_de_verdad(self.ES, respuesta, senalado=True), respuesta)

    def test_adjunto_actualizar_usa_la_misma_regla_de_cierre(self):
        texto = "Hoy leemos mas que antes para preparar la clase."
        estado = {"huella": revision.huella(texto), "errores": [
            {"tipo": "tilde", "clase": "diacrítica", "fragmento": "mas", "correccion": "más", "regla": "x", "estado": "pendiente"}]}
        for mala in ("revísalo una vez más", "no entiendo, explícame más", "¿más?", "mas"):
            res = revision.actualizar(estado, ["revisa mi archivo", mala], texto=texto)
            self.assertEqual(res["errores"][0]["estado"], "pendiente", mala)
        # También pasando por RP.iniciar_revision con adjunto.
        msgs = [{"role": "user", "content": "revisa mi archivo"}, {"role": "user", "content": "revísalo una vez más"}]
        rev = RP.resolver_revision(RP.iniciar_revision(msgs, estado, adjunto={"texto": texto}))
        self.assertEqual(rev["estado"]["errores"][0]["estado"], "pendiente")
        # Una corrección ya hecha en la misma oración no estorba.
        dos = {"huella": "x", "errores": [
            {"tipo": "concordancia", "fragmento": "Las problemas", "correccion": "Los problemas", "estado": "resuelto"},
            {"tipo": "concordancia", "fragmento": "es grande", "correccion": "son grandes", "estado": "pendiente"}]}
        res = revision.actualizar(dos, ["Los problemas son grandes"], texto="Las problemas es grande.")
        self.assertEqual(res["errores"][1]["estado"], "resuelto")
        # Con la corrección real sí lo resuelve.
        res = revision.actualizar(estado, ["revisa mi archivo", "leemos más"], texto=texto)
        self.assertEqual(res["errores"][0]["estado"], "resuelto")

    def test_caben_cuatro_temas_pedidos_con_tope(self):
        cuatro = ["acentuacion", "sujeto", "verbo", "adjetivo"]
        crudo = ficha("revisar", cuatro, "tildes y concordancia")
        # El esquema admite los cuatro temas y mantiene un tope.
        forma = entender.esquema()
        tope = forma["properties"]["revisar_temas"]["maxItems"]
        self.assertGreaterEqual(tope, 4)
        self.assertIsNotNone(esquemas.leer(json.dumps(crudo), forma, "prueba"))
        validada = entender.validar(crudo, "revisa las tildes y concordancia")
        self.assertEqual(validada["revisar_temas"], cuatro)
        exceso = ficha("revisar", temas_manual.temas_revisables()[:tope + 1], "todo")
        self.assertIsNone(esquemas.leer(json.dumps(exceso), forma, "prueba"))
        # En la conversación llegan los errores de los cuatro temas, incluido el cuarto (adjetivo).
        self.pegar(PARRAFO)
        self.pedir_tema("tildes y concordancia", *cuatro)
        temas_visibles = {e["tema"] for e in revision.visibles(self.prueba["revision"])}
        self.assertEqual(temas_visibles, set(cuatro))

    def test_se_reconoce_aunque_entender_no_vea_el_intento(self):
        self.concordancia()
        self.assertEqual(self.decir("ambos métodos son grandes", ficha("revisar"))["politica"], "felicitar")
        # Pero si ENTENDER leyó que pide otra cosa y no lo señaló, no se felicita.
        for (tema, tipo, frag, corr, parrafo), *_ in CIERRE:
            for quiere in ("aclarar", "explicar", "social", "pista", "solucion") if (frag, corr) in OTRA_COSA else ():
                with self.subTest(corr=corr, quiere=quiere):
                    self.abrir_caso(tema, "caso", tipo, frag, corr, parrafo)
                    self.decir(corr, ficha(quiere))
                    self.assertIsNotNone(self.actual())

    def test_bordes_de_la_regla(self):
        self.assertTrue(flujo.corrige_de_verdad(self.ES, "son grandes"))      # sin el texto, vale la corrección sola
        self.assertFalse(flujo.corrige_de_verdad({**self.ES, "correccion": "…"}, "son grandes", senalado=True))
        mas = {"tipo": "tilde", "fragmento": "mas", "correccion": "más"}
        self.assertTrue(flujo.corrige_de_verdad(mas, unicodedata.normalize("NFD", "más")))
        suelta = {"tipo": "concordancia", "fragmento": "Ellos es", "correccion": "Ellos son amigos"}
        self.assertFalse(flujo.corrige_de_verdad(suelta, "son"))

    def test_la_oracion_lleva_tambien_lo_ya_resuelto(self):
        for errores, parrafo, primero, segundo in (
                ((ERRORES[4], ERRORES[16]), "Las problemas es grande en la ciudad donde vivimos todos.", "los problemas", "Los problemas son grandes"),
                ((ERRORES[10], ERRORES[8]), "Habían muchas personas y Rosa quedó media cansada ayer.", "había muchas",
                 "Había muchas personas y Rosa quedó medio cansada ayer"),
                ((ERRORES[4], ERRORES[16]), "Las problemas es grande en la ciudad donde vivimos todos.",
                 "los problemas son grandes en la ciudad", "")):
            with self.subTest(segundo=segundo):
                self.propuestas = [propuesta(*e) for e in errores]
                self.pegar("Revisa mi párrafo: " + parrafo)
                self.pedir_tema("todo", "todos")
                for e in sorted(errores, key=lambda e: e[4] != self.actual()["correccion"]):
                    respuesta = {errores[0][4]: primero, errores[1][4]: segundo}[e[4]]
                    if respuesta:
                        fin = self.decir(respuesta, ficha("intento"))
                self.assertEqual(fin["politica"], "felicitar")

    # ---------- Un archivo en un turno y la respuesta en el siguiente ----------

    def adjuntar(self, texto, mensaje="Revisa este archivo adjunto.", seguir=False, adjunto=None):
        corpus = {i: {**p, "text": self.REGLAS.get(i, p["text"])} for i, p in CORPUS.items()}
        RP.indice = lambda: {"corpus": corpus, "version_indice": "prueba"}
        if not seguir:
            self.abrir()
        self.mensajes.append({"role": "user", "content": mensaje})
        fin = list(RP.fluir({"messages": self.mensajes, "prueba": self.prueba, "cuenta_prueba": True,
                             "fecha_prueba": self.fecha_prueba,
                             "adjunto": adjunto or {"tipo": "texto", "nombre": "tarea.txt", "texto": texto}}))[-1]
        self.mensajes[-1]["content"] = f"[Adjunto: tarea.txt]\n{mensaje}"   # así lo guarda Node en el historial
        self.mensajes.append({"role": "assistant", "content": fin["texto"]})
        self.prueba = self.guardar(fin["prueba"])
        return fin

    # Las páginas con la regla de cada tipo de error, como las busca flujo.REGLA_DEL_ERROR en el manual.
    REGLAS = {"m:p13": "hiato acentual", "m:p14": "TILDE DIACRÍTICA", "m:p60": "el verbo concuerda en persona y número"}
    PARRAFO_DOS = "Revisa mi párrafo: La tecnologia ayuda en casa. Las diferencias es grande."
    ADJUNTO = "La tecnologia ayuda en casa. Hoy leemos mas que antes. Las diferencias es grande."

    def test_adjunto_en_un_turno_y_respuestas_en_los_siguientes(self):
        for tec, mas, son in (("la tecnología", "leemos más", "las diferencias son grandes"),
                              ("la tecnología ayuda en casa", "más", "son")):
            self.propuestas, self.solo_tildes = [propuesta(*ERRORES[n]) for n in (1, 2, 16)], [propuesta(*ERRORES[2])]
            self.adjuntar(self.ADJUNTO)
            for respuesta, sigue in ((tec, "más"), (mas, "son grandes")):
                fin = self.decir(respuesta, ficha("intento"))
                self.assertEqual((fin["politica"], self.actual()["correccion"]), ("pista", sigue))
                self.assertIn(f"→ <entrada_estudiante>{sigue}<", self.notas[-1])
                self.assertIn("Está en la oración", self.notas[-1])
            # Una pregunta en medio no pierde el texto.
            self.decir("¿qué es el sujeto?", ficha("explicar", consultas=["Sujeto"]))
            self.assertEqual(self.actual()["correccion"], "son grandes")
            fin = self.decir(son, ficha("intento"))
            self.assertEqual(fin["politica"], "felicitar")
            # Lo corregido no queda pendiente y el texto sigue guardado, completo.
            self.assertIsNone(self.actual())
            self.assertEqual(self.prueba["revision"]["texto"], self.ADJUNTO)

    def test_el_texto_del_adjunto_no_se_pierde_en_medio(self):
        self.propuestas, self.solo_tildes = [propuesta(*ERRORES[16])], []
        self.adjuntar(self.ADJUNTO)
        elegir, flujo.elegir_reto = flujo.elegir_reto, lambda *a: {"id": "x"}
        texto, flujo.texto_del_reto = flujo.texto_del_reto, lambda item: "Reto"
        self.addCleanup(setattr, flujo, "elegir_reto", elegir)
        self.addCleanup(setattr, flujo, "texto_del_reto", texto)
        self.assertEqual(self.decir("dame el solucionario", ficha("volcado"))["politica"], "rechazar")
        self.assertEqual(self.actual()["correccion"], "son grandes")
        seccion = next(s for s in temas_manual.secciones() if flujo.tema_del_reto({"seccion": s}))
        self.assertIn("Reto", self.decir("quiero practicar", {**ficha("quiz"), "seccion": seccion})["texto"])
        self.assertEqual(self.actual()["correccion"], "son grandes")
        # Si pega otro párrafo, se trabaja ese.
        fin = self.decir(GIULIANA, ficha("revisar"))
        self.assertEqual(fin["politica"], "pedir_tema")
        self.assertNotIn("texto", self.prueba["revision"])

    def test_otro_archivo_quita_la_revision_del_anterior(self):
        ejercicio = "Complete: Los niños ____ (jugar) en el parque todas las tardes del verano."
        casos = (("¿Cómo se resuelve este ejercicio?", False), ("¿Qué te parece este otro?", False), ("Revisa este otro archivo", True))
        for mensaje, caido in casos:
            with self.subTest(mensaje=mensaje):
                self.caido, self.propuestas, self.solo_tildes = False, [propuesta(*ERRORES[16])], []
                self.adjuntar(self.ADJUNTO)
                self.assertEqual(self.actual()["correccion"], "son grandes")
                self.caido = caido
                self.adjuntar(ejercicio, mensaje, seguir=True)
                self.assertEqual(self.prueba["revision"]["texto"], ejercicio)
                self.assertNotIn("son grandes", json.dumps(self.prueba))
                self.assertEqual("No pude revisar ahora" in self.instrucciones, caido)
                self.caido = False
                if caido:
                    continue
                self.decir("juegan", guion=[registro("conversa", ejercicio="ninguno"), {"text": "¿Con qué palabra concuerda?"}])
                self.assertNotIn("son grandes", "".join(self.notas))
                self.assertEqual(self.prueba["revision"]["texto"], ejercicio)
        # El mismo archivo otra vez no pierde lo avanzado.
        self.adjuntar(self.ADJUNTO)
        self.adjuntar(self.ADJUNTO, "¿Qué te parece?", seguir=True)
        self.assertEqual(self.actual()["correccion"], "son grandes")

    def pedir_del_archivo(self, dice, temas=()):
        """Sin errores pendientes el turno es del agente, que llama a revisar_texto."""
        consultas = [temas_manual.tema(t)["tema"] for t in temas if t != "todos"] or ["revisión"]
        guion = [llamada("revisar_texto")] if config.FLUJO == "agente" and self.actual() is None else []
        return self.decir(dice, ficha("revisar", temas, dice if temas else None, consultas=consultas), guion=guion)

    def test_el_archivo_sigue_completo_al_terminar_y_despues_se_revisa_la_estructura(self):
        self.propuestas, self.solo_tildes = [propuesta(*ERRORES[n]) for n in (1, 2, 16)], [propuesta(*ERRORES[2])]
        texto = self.ADJUNTO.replace(". Hoy", ".\nHoy") + " Nadie sabe esto."
        fin = self.adjuntar(texto)
        self.assertNotIn("Nadie sabe esto", fin["texto"])
        self.recorrer()
        self.assertIsNone(self.actual())
        # Lo que no es del archivo lo atiende el agente, que sabe que el texto sigue ahí.
        fin = self.decir("hola", guion=[registro("conversa", ejercicio="ninguno"), {"text": "¡Hola! ¿Qué quieres trabajar?"}])
        self.assertEqual(fin["politica"], "social")
        self.assertIn("sigue guardado", self.notas[0])
        antes = self.detecciones
        self.pedir_del_archivo("revisa la estructura", ["estructura"])
        self.assertIn(json.dumps(texto, ensure_ascii=False)[1:-1], self.notas[-1])   # va entero
        self.assertIn("Oraciones detectadas: 4", self.notas[-1])
        self.assertEqual(self.detecciones, antes)
        # Otro tipo de error y otra revisión, sin volver a subirlo; lo corregido no se vuelve a pedir.
        self.propuestas = [*self.propuestas, propuesta("nexos", "conector", "otro", "Nadie sabe", "Pero nadie sabe")]
        self.pedir_del_archivo("ahora revisa los nexos", ["nexos"])
        self.assertEqual(self.actual()["correccion"], "Pero nadie sabe")
        self.assertEqual(self.decir("pero nadie sabe", ficha("intento"))["politica"], "felicitar")
        fin = self.pedir_del_archivo("revisa todo otra vez", ["todos"])
        self.assertIsNone(self.actual())
        self.assertEqual(self.prueba["revision"]["texto"], texto)

    def test_revisalo_otra_vez_no_repite_lo_corregido(self):
        self.fijar("2027-01-08")
        self.propuestas, self.solo_tildes = [propuesta(*ERRORES[n]) for n in (1, 2, 16)], [propuesta(*ERRORES[2])]
        self.adjuntar(self.ADJUNTO)
        self.recorrer()
        self.pedir_del_archivo("revísalo otra vez")
        self.assertIsNone(self.actual())
        self.assertIn("tecnología", [e["correccion"] for e in revision.visibles(self.prueba["revision"])])
        # Pregunta por un tema que aún no ven: ahora sí se lo señala.
        self.pedir_del_archivo("revisa la concordancia", ["sujeto"])
        self.assertEqual(self.actual()["correccion"], "son grandes")

    def test_pide_la_estructura_con_errores_pendientes(self):
        self.propuestas, self.solo_tildes = [propuesta(*ERRORES[1])], []
        self.adjuntar(self.ADJUNTO)
        self.pedir_del_archivo("revisa la estructura", ["estructura"])
        self.assertIn(self.ADJUNTO, self.notas[-1])
        self.pedir_del_archivo("ahora las tildes", ["acentuacion"])
        self.assertEqual(self.actual()["correccion"], "tecnología")

    def test_si_la_revision_del_archivo_falla_se_reintenta_con_lo_guardado(self):
        self.propuestas, self.solo_tildes, self.caido = [propuesta(*ERRORES[1])], [], True
        self.adjuntar(self.ADJUNTO)
        self.assertIn("No pude revisar ahora", self.instrucciones)
        self.assertEqual(self.prueba["revision"]["texto"], self.ADJUNTO)
        fin = self.decir("ya", ficha("aclarar"))                    # sigue caído
        self.assertTrue(fin["texto"].startswith("No pude revisar ahora"), fin["texto"])
        self.caido = False
        self.decir("¿y ahora?", ficha("aclarar"))
        self.assertEqual(self.actual()["correccion"], "tecnología")
        # Subir de nuevo el mismo archivo tampoco lo da por revisado sin haberlo hecho.
        self.caido = True
        self.adjuntar(self.ADJUNTO)
        self.caido = False
        self.adjuntar(self.ADJUNTO, seguir=True)
        self.assertEqual(self.actual()["correccion"], "tecnología")

    def test_el_primer_turno_guarda_el_archivo_aunque_no_pida_revisarlo(self):
        self.propuestas, self.solo_tildes = [propuesta(*ERRORES[1])], []
        self.abrir()
        self.prueba = None                                         # conversación nueva: aún no hay nada guardado
        self.adjuntar(self.ADJUNTO, "¿Qué te parece?", seguir=True)
        self.assertEqual(self.prueba["revision"]["texto"], self.ADJUNTO)
        self.pedir_del_archivo("revísalo")
        self.assertEqual(self.actual()["correccion"], "tecnología")

    def test_un_segundo_archivo_o_un_texto_nuevo_reemplaza_al_primero(self):
        segundo = "Los vecinos es amables con todos los estudiantes. Nada más por hoy."
        amables = propuesta("sujeto", "concordancia", "concordancia", "es amables", "son amables")
        largo = "Ayer salimos temprano de casa y caminamos mucho hasta llegar al parque. " * 3
        self.propuestas, self.solo_tildes = [propuesta(*ERRORES[1]), amables], []
        self.adjuntar(self.ADJUNTO)
        self.recorrer()
        self.adjuntar(segundo, "Revisa este otro archivo", seguir=True)
        self.assertEqual(self.actual()["correccion"], "son amables")
        self.decir("son amables", ficha("intento"))
        self.pedir_del_archivo("revisa la estructura", ["estructura"])
        self.assertIn(segundo, self.notas[-1])
        self.assertNotIn("Hoy leemos mas", self.notas[-1] + json.dumps(self.prueba))
        # Una pregunta larga, un pedido o un mensaje corto no lo reemplazan.
        self.decir("¿" + largo.strip() + "?", guion=[registro("conversa", ejercicio="ninguno"), {"text": "Dime."}])
        self.pedir_del_archivo("revísalo otra vez")
        self.assertEqual(self.prueba["revision"]["texto"], segundo)
        self.pedir_del_archivo("ahora quiero que mires la estructura de los párrafos, por favor", ["estructura"])
        self.pedir_del_archivo("revísalo otra vez")
        self.assertEqual(self.prueba["revision"]["texto"], segundo)
        self.pedir_del_archivo("La tecnologia ayuda en casa y también en la clase.")
        self.assertEqual(self.prueba["revision"]["texto"], segundo)
        # Y uno que pegó sin pedir nada: «revísalo» habla de ese, no del archivo.
        self.adjuntar(segundo)
        self.decir("son amables", ficha("intento"))
        self.decir(largo, guion=[registro("conversa", ejercicio="ninguno"), {"text": "¿Qué quieres hacer con él?"}])
        self.pedir_del_archivo("revísalo")
        self.assertNotIn(segundo, json.dumps(self.prueba["revision"], ensure_ascii=False))
        self.assertEqual(self.prueba["revision_aparte"]["texto"], segundo)

    def test_un_pedido_no_borra_el_archivo_ni_se_revisa_como_texto(self):
        pedidos = ("Ahora revisa esto: las comas y los puntos de todo lo que te pasé",
                   "Revísalo: fíjate si las ideas están bien conectadas entre sí por favor",
                   "Revisa mi texto: fíjate si las ideas están bien conectadas entre sí",
                   "Quiero que me ayudes a mejorar el segundo párrafo porque creo que no se entiende",
                   "Creo que hay un error en la oración que dice que las diferencias son muchas y variadas",
                   "Hola profe, ya revisé lo de las tildes y ahora quiero que me ayudes con la estructura del archivo que te mandé, "
                   "porque mi profesora dice que la idea principal no se entiende bien en el segundo párrafo y no sé cómo mejorarla.",
                   "Revisa esta oración: Hoy leemos mas que antes. Las diferencias es grande.",
                   "En mi archivo revisa esta parte: «La tecnologia ayuda en casa. Hoy leemos mas que antes.»",
                   "Mira mi archivo\nQuiero saber si se entiende. Es para mañana.",
                   "Revísalo otra vez, por favor\nCreo que cambié varias cosas. Quiero ver si quedó bien.",
                   "Corrige mi texto. Quiero ver primero las comas y luego las tildes.",
                   "Revisa mi texto\nFíjate si las ideas están bien conectadas entre sí",
                   "Revisa esto en mi archivo:\n- Las tildes de todo el texto\n- Las comas del segundo párrafo",
                   "La foto que mandé es de mi ensayo: Quiero que la revises completa con las comas",
                   "Hola, ya corregí las tildes que me dijiste. Ahora quiero que me ayudes con la estructura del archivo. Mi profesora dice "
                   "que la idea principal no se entiende. También creo que el segundo párrafo está muy largo. ¿Qué me recomiendas hacer?")
        self.propuestas, self.solo_tildes = [propuesta(*ERRORES[1])], []
        for pedido in pedidos:
            for terminado in (False, True):
                with self.subTest(pedido=pedido[:40], terminado=terminado):
                    self.adjuntar(self.ADJUNTO)
                    if terminado:
                        self.recorrer()
                    self.propuestas = []   # sobre el pedido mismo no encontraría nada
                    fin = self.pedir_del_archivo(pedido)
                    self.assertEqual(self.prueba["revision"]["texto"], self.ADJUNTO)
                    self.assertNotIn("no encontré errores", fin["texto"].lower())
                    self.propuestas = [propuesta(*ERRORES[1])]

    def test_un_texto_claramente_nuevo_reemplaza_al_archivo(self):
        largo = "Ayer salimos temprano de casa y caminamos mucho hasta llegar al parque. " * 3
        self.propuestas, self.solo_tildes = [propuesta(*ERRORES[1])], []
        corto = "El mercado de mi barrio abre muy temprano. Los vecinos compran fruta fresca y conversan. Despues vuelven a su casa."
        medio = corto + " Los domingos hay mas gente, porque llegan familias de otros distritos con sus hijos y pasan ahi la mañana."
        nuevos = (GIULIANA, largo, "Corrige mi párrafo: " + largo[:185], "Corrige mi párrafo: " + corto, "Corrige mi párrafo:\n" + corto,
                  "Ahora revisa este otro párrafo: " + corto, "¿Puedes corregir mi párrafo? " + medio, "Corrige este párrafo. " + medio,
                  "Hola profe\n¿me corriges este párrafo?\n" + corto, "Ahora corrige este párrafo, no el del archivo: " + corto,
                  "Corrige mi párrafo\n" + corto, "corrige mi parrafo: " + corto.lower(), "Corrige mi párrafo: «" + corto + "»",
                  "¿Me ayudas a mejorar este otro texto?\n" + medio, medio + " ¿Está bien escrito?", "Corrige mi párrafo: " + self.ADJUNTO + " Nadie lo duda.",
                  "Corrige mi oración: Los alumnos que llegaron tarde no pudo entrar al aula",
                  "En muchas zonas del Perú falta agua potable. " + medio, "La imagen de una ciudad depende de sus calles. " + medio,
                  "Ayer llegué tarde otra vez. " + medio)
        for nuevo in nuevos:
            for terminado in (False, True):
                with self.subTest(nuevo=nuevo[:30], terminado=terminado):
                    self.adjuntar(self.ADJUNTO)
                    if terminado:
                        self.recorrer()
                    self.pedir_del_archivo(nuevo)
                    self.assertNotIn("texto", self.prueba["revision"])
                    self.assertEqual(self.prueba["revision"]["huella"], revision.huella(nuevo.strip()))

    def test_un_tema_nombrado_despues_de_los_dos_puntos_no_es_otro_texto(self):
        self.propuestas, self.solo_tildes = [propuesta(*ERRORES[1])], []
        for dice, sigue in (("Corrige mi texto: Las tildes, las comas y los puntos del segundo párrafo por favor", True),
                            ("Revisa las tildes de esta oración: La biologia estudia a los seres vivos del planeta.", False)):
            self.adjuntar(self.ADJUNTO)
            self.decir(dice, ficha("revisar", ["acentuacion"], "as tildes"))
            self.assertEqual(self.prueba["revision"].get("texto") == self.ADJUNTO, sigue, dice)

    def test_un_parrafo_corto_sin_pedido_dice_que_sigue_con_el_archivo(self):
        corto = "El mercado de mi barrio abre muy temprano. Los vecinos compran fruta fresca y conversan."
        frase = ("Sigo con el texto de tu archivo. Si quieres que revise este otro, escribe “Corrige mi párrafo:” y pégalo después. "
                 "Si es un pedido sobre tu archivo, dímelo en una sola oración.")
        self.propuestas, self.solo_tildes = [propuesta(*ERRORES[1])], []
        for terminado in (False, True):
            with self.subTest(terminado=terminado):
                self.adjuntar(self.ADJUNTO)
                if terminado:
                    self.recorrer()
                antes = self.actual()
                fin = self.pedir_del_archivo(corto)
                self.assertEqual(fin["texto"], frase + "\n\nFuente: ninguna.")
                self.assertEqual((self.prueba["revision"]["texto"], self.actual()), (self.ADJUNTO, antes))
                # Hace lo que se le dijo, en dos mensajes.
                self.pedir_del_archivo("Corrige mi párrafo:")
                self.assertEqual(self.prueba["revision"]["texto"], self.ADJUNTO)
                self.pedir_del_archivo(corto)
                self.assertEqual(self.prueba["revision"]["huella"], revision.huella(corto))
        # Con el pedido en la misma línea o al final, tampoco queda ignorado.
        for dice in ("Corrige mi párrafo, por favor. " + corto, corto + " ¿Me lo corriges?", corto + " Corrígelo, por favor",
                     "¿Me corriges este párrafo? " + corto, "Hola, profe. Revisa mi texto. " + corto + " Gracias.",
                     "Hace frio en Puno. La gente usa ropa gruesa todo el año.",
                     # Un pedido de dos oraciones largas también la recibe: por eso la frase dice qué hacer.
                     "Revisa mi texto, por favor. Es para mañana en la universidad. Muchas gracias por la ayuda."):
            for terminado in (False, True):
                with self.subTest(dice=dice, terminado=terminado):
                    self.adjuntar(self.ADJUNTO)
                    if terminado:
                        self.recorrer()
                    antes = self.actual()
                    self.assertEqual(self.pedir_del_archivo(dice)["texto"], frase + "\n\nFuente: ninguna.")
                    self.assertEqual((self.prueba["revision"]["texto"], self.actual()), (self.ADJUNTO, antes))
        # Un pedido largo que nombra un tema se queda con el archivo, también cuando después dice «revísalo».
        pedido = ("Mi profesora me dijo que la idea principal no se entiende bien y que las oraciones están muy largas. Quiero que me ayudes "
                  "a ordenar las ideas para que se lea mejor y también a ver si el cierre tiene relación con lo que digo al inicio.")
        self.adjuntar(self.ADJUNTO)
        self.decir(pedido, ficha("revisar", ["estructura"], "ordenar las ideas"))
        self.pedir_del_archivo("revísalo otra vez")
        self.assertEqual(self.prueba["revision"]["texto"], self.ADJUNTO)
        # Ante la duda no lo dice: una respuesta, un pedido, algo del archivo, una sola oración o sin punto final.
        for dice, quiere in ((corto, "intento"), (corto, "pista"), ("Creo que falta algo. Es en la primera oración.", "revisar"),
                             ("El mercado de mi barrio abre muy temprano todos los días.", "revisar"), (corto[:-1], "revisar"),
                             ("Hoy leemos mas que antes. Las diferencias es grande.", "revisar"),
                             ("La palabra es tecnología. Lleva tilde porque es un hiato.", "revisar"),
                             ("Mejora el primer párrafo. Quiero que suene más formal.", "revisar"),
                             ("Mejora el primer párrafo de mi trabajo. Quiero que suene más formal porque es para la universidad.", "revisar"),
                             ("Revisa mi texto, por favor. Es para mañana. Gracias.", "revisar"),
                             ("Corrige esto, por favor. " + self.ADJUNTO, "revisar"),
                             ("Corrige mi párrafo, por favor. " + corto, "intento")):
            with self.subTest(dice=dice, quiere=quiere):
                self.adjuntar(self.ADJUNTO)
                self.assertNotIn("Sigo con el texto", self.decir(dice, ficha(quiere))["texto"])
                self.assertEqual(self.prueba["revision"]["texto"], self.ADJUNTO)

    def test_un_archivo_que_no_se_puede_leer_no_borra_el_anterior(self):
        self.propuestas, self.solo_tildes = [propuesta(*ERRORES[1])], []
        foto = {"tipo": "imagen", "nombre": "f.jpg", "imagenes": [{"mimeType": "image/jpeg", "datosBase64": base64.b64encode(b"\xff\xd8\xff0000").decode()}]}
        for adjunto, cual in ((foto, "la foto"), ({"tipo": "texto", "nombre": "a.txt", "texto": " "}, "el archivo")):
            self.adjuntar(self.ADJUNTO)
            self.notas = []
            fin = self.adjuntar("", "revisa esta foto", seguir=True, adjunto=adjunto)
            self.assertIn(f"No pude leer {cual}", fin["texto"])
            self.assertEqual(self.notas, [])                       # nadie finge haberla leído: no se llama al modelo
            self.assertEqual(self.prueba["revision"]["texto"], self.ADJUNTO)
            self.assertEqual(self.decir("tecnología", ficha("intento"))["politica"], "felicitar")

    def test_de_un_texto_muy_largo_dice_que_reviso_la_primera_parte(self):
        relleno = "Todos caminamos por la ciudad. " * 230
        self.propuestas, self.solo_tildes = [propuesta(*ERRORES[1])], []
        self.adjuntar(self.ADJUNTO + " " + relleno)
        self.assertIn("solo se revisó la primera parte", self.instrucciones)
        self.assertIn("la primera parte del texto de tu archivo", self.decir("tecnología", ficha("intento"))["texto"])
        self.assertIn("la primera parte del texto de tu archivo", self.pedir_del_archivo("ahora los nexos", ["nexos"])["texto"])
        # La estructura se mira en el texto entero: sola, no se dice que se revisó una parte.
        self.pedir_del_archivo("revisa la estructura", ["estructura"])
        self.assertNotIn("la primera parte", self.notas[-1])
        self.pedir_del_archivo("revisa los nexos y la estructura", ["nexos", "estructura"])
        self.assertIn("la estructura se mira en el texto entero", self.notas[-1])
        self.adjuntar(self.ADJUNTO)
        self.assertNotIn("la primera parte", self.instrucciones + self.decir("tecnología", ficha("intento"))["texto"])

    def test_un_salto_de_linea_separa_oraciones(self):
        texto = "Las diferencias es grande\nHoy no fuimos\na clase"
        self.assertEqual(revision._oracion_de("es grande", texto), (1, "Las diferencias es grande"))
        self.assertEqual(revision._oracion_de("no fuimos", texto)[1], "Hoy no fuimos\na clase")   # línea partida de un PDF

    def test_corrige_lo_ultimo_y_pide_otro_tema_en_el_mismo_mensaje(self):
        self.propuestas, self.solo_tildes = [propuesta(*ERRORES[1]), propuesta(*ERRORES[13])], []
        self.adjuntar(self.ADJUNTO.replace("casa.", "casa. Los alumnos, leen mucho."))
        self.decir("alumnos leen", ficha("intento"))
        self.assertEqual(self.actual()["correccion"], "tecnología")
        fin = self.decir("tecnología, y ahora la estructura", ficha("intento", ["estructura"], "estructura", corrige=[1]))
        self.assertNotEqual(fin["politica"], "felicitar")
        self.assertIn("Los alumnos, leen mucho", self.notas[-1])   # va el texto entero

    def test_lo_que_dice_de_dos_tildes_a_la_vez(self):
        fue, dio = propuesta("acentuacion", "m", "tilde", "fué", "fue"), propuesta("acentuacion", "m", "tilde", "dió", "dio")
        tec = propuesta(*ERRORES[1])
        for errores, dice, quedan in (([tec, fue], "fue y tecnología llevan tilde", ["fue"]), ([fue, dio], "fue no lleva tilde pero dio sí", ["dio"]),
                                      ([fue, dio], "fue y dio llevan tilde", ["fue", "dio"]), ([fue, dio], "fue y dio no llevan tilde", [])):
            with self.subTest(dice=dice):
                self.propuestas, self.solo_tildes = errores, []
                self.pegar("Revisa mi párrafo: La tecnologia ayuda. La reunión fué larga y me dió sueño.")
                self.pedir_tema("las tildes", "acentuacion")
                self.decir(dice, ficha("intento", corrige=[1, 2]))
                self.assertEqual([e["correccion"] for e in self.prueba["revision"]["errores"] if e["estado"] == "pendiente"], quedan)

    def test_ninguna_equivocada_cierra_con_ninguna_fila_de_la_tabla(self):
        """Las mismas formas de contestar con cada error de CIERRE, señalado o no."""
        for (_, tipo, vieja, nueva, parrafo), *_ in CIERRE:
            error = {"tipo": tipo, "fragmento": vieja, "correccion": nueva, "estado": "pendiente"}
            malas = [f.format(v=vieja, n=nueva) for f in (
                "{v} en vez de {n}", "en vez de {n}, {v}", "{v} y no {n}", "{v}, no {n}", "mejor {v} que {n}", "prefiero {v} a {n}",
                "no es {n}", "{n} está mal", "{n} no", "no va {n}", "cambiaría {n} por {v}", "{v}", "es {v}, {n} está mal",
                "{v} está bien", "{n} o {v}", "{v} pero no {n}", "{v} es la correcta, no {n}", "{n} no es la correcta",
                "la correcta no es {n}", "{v} me parece bien, {n} no", "dejaría {v}, {n} no")]
            if tipo == "tilde":
                sube = acentuacion.sin_tildes(nueva) != nueva
                malas += [f"{nueva} {'no ' * sube}{verbo} tilde" for verbo in ("lleva", "debería llevar", "necesita")]
                malas += [f"{nueva} pierde la tilde", f"no lleva tilde {nueva}"] if sube else [f"{nueva} con tilde"]
            for mala in malas:
                for senalado in (False, True):
                    with self.subTest(mala=mala, senalado=senalado):
                        self.assertFalse(flujo.corrige_de_verdad(error, mala, senalado, parrafo, [error]))

    def test_el_flujo_nuevo_tampoco_pierde_el_archivo(self):
        config.FLUJO = "nuevo"
        self.propuestas, self.solo_tildes = [propuesta(*ERRORES[1])], []
        self.adjuntar(self.ADJUNTO)
        self.recorrer()
        self.assertEqual(self.decir("gracias", ficha("social"))["politica"], "social")
        self.assertEqual(self.prueba["revision"]["texto"], self.ADJUNTO)
        self.pedir_del_archivo("revisa la estructura", ["estructura"])
        self.assertIn(self.ADJUNTO, self.notas[-1])

    def test_el_texto_del_archivo_no_sale_en_los_registros(self):
        self.propuestas, self.solo_tildes = [propuesta(*ERRORES[1])], []
        with contextlib.redirect_stderr(io.StringIO()) as registros:
            self.adjuntar(self.ADJUNTO)
            self.recorrer()
            self.pedir_del_archivo("revisa la estructura", ["estructura"])
        self.assertNotIn("Hoy leemos", registros.getvalue())

    def test_otro_tema_pendiente_no_cambia_la_felicitacion_de_un_parrafo_pegado(self):
        self.propuestas, self.solo_tildes = [propuesta(*ERRORES[1]), propuesta(*ERRORES[16])], []
        self.pegar(self.PARRAFO_DOS)
        self.pedir_tema("la concordancia", "sujeto")
        self.pedir_tema("mejor las tildes", "acentuacion")
        self.assertIn("Ya no quedan errores de acentuación", self.decir("tecnología", ficha("intento"))["texto"])

    def test_un_pedido_largo_no_es_otro_texto_y_lo_no_visto_no_se_da_por_limpio(self):
        self.fijar("2027-01-08")
        self.propuestas, self.solo_tildes = [propuesta(*ERRORES[n]) for n in (1, 2, 16)], [propuesta(*ERRORES[2])]
        self.adjuntar(self.ADJUNTO)
        self.decir("intenta de nuevo con las tildes del archivo que te mandé, por favor", ficha("revisar"))
        self.assertEqual(self.actual()["correccion"], "tecnología")
        self.decir("tecnología", ficha("intento"))
        fin = self.decir("más", ficha("intento"))
        self.assertIn("los errores de lo que ya vieron en clase", fin["texto"])   # queda el del sujeto, que no han visto
        self.assertNotIn("Ya no quedan errores", fin["texto"])
        self.propuestas, self.cae_segunda = [propuesta(*ERRORES[2]), propuesta(*ERRORES[16])], True
        self.adjuntar(self.ADJUNTO)
        self.cae_segunda, self.solo_tildes = False, []
        self.assertIn("de lo que ya vieron en clase", self.decir("ya", ficha("revisar"))["texto"])

    def test_adjunto_con_las_tildes_caidas_se_reintenta_sin_reenviarlo(self):
        self.propuestas, self.solo_tildes = [propuesta(*ERRORES[1]), propuesta(*ERRORES[2])], [propuesta(*ERRORES[2])]
        self.cae_segunda = True
        self.adjuntar(self.ADJUNTO)
        # Corrige lo único confirmado con el detector aún caído: se le reconoce y se le avisa que faltan las tildes.
        fin = self.decir("tecnología", ficha("intento"))
        self.assertIn("¡Muy bien! Corregiste «tecnología»", fin["texto"])
        self.assertIn("No pude revisar ahora las tildes", fin["texto"])
        self.assertNotIn("Ya no quedan errores", fin["texto"])
        # Se recupera: aparece «más», sin volver a adjuntar.
        self.cae_segunda = False
        fin = self.decir("ya", ficha("revisar"))
        self.assertEqual((fin["politica"], self.actual()["correccion"]), ("pista", "más"))
        self.assertEqual(self.decir("más", ficha("intento"))["politica"], "felicitar")
        # Sin nada confirmado: una pregunta se responde y el texto no se pierde; al comprobarlas, lo dice.
        self.propuestas, self.cae_segunda = [propuesta(*ERRORES[2])], True
        self.adjuntar(self.ADJUNTO)
        fin = self.decir("¿qué es la fotosíntesis?", {**ficha("explicar"), "sigue_tema": False})
        self.assertEqual(fin["politica"], "no_tengo_soporte")
        self.cae_segunda, self.solo_tildes = False, []
        self.assertIn("Ya revisé las tildes en el texto de tu archivo", self.decir("ya", ficha("revisar"))["texto"])
        self.propuestas, self.solo_tildes = [propuesta(*ERRORES[1]), propuesta(*ERRORES[2])], [propuesta(*ERRORES[2])]
        # Si la segunda revisión no confirma nada, el texto queda terminado sin inventar un error.
        self.cae_segunda = True
        self.adjuntar(self.ADJUNTO)
        self.cae_segunda, self.solo_tildes = False, []
        fin = self.decir("tecnología", ficha("intento"))
        self.assertEqual(fin["politica"], "felicitar")
        self.assertIsNone(self.actual())

    def test_elegir_el_tema_no_se_juzga_como_respuesta(self):
        self.veredicto = "correcta"
        self.concordancia()          # «la concordancia» elige qué revisar: guía, no felicita

    def test_reconoce_lo_corregido_aunque_falle_la_revision_de_otro_tema(self):
        self.concordancia()
        self.prueba["revision"]["elegidos"].append("coma")
        self.caido = True
        fin = self.decir("son grandes", ficha("intento"))
        self.assertIn("¡Muy bien! Corregiste", fin["texto"])
        self.assertIn("No pude revisar ahora", fin["texto"])


AVISO = "Ahora reviso lo que acabas de escribir. Si querías seguir con tu archivo, escribe “Sigue con mi archivo”."
FILTRO = Path(__file__).resolve().parents[4] / "chat-ia/lib/anonimizar.ts"
NODE = """import { anonimizar, anonimizarSesion } from %s;
let entrada = ""; for await (const trozo of process.stdin) entrada += trozo;
const { texto, sesion } = JSON.parse(entrada);
console.log(JSON.stringify(sesion ? anonimizarSesion(sesion) : anonimizar(texto)));""" % json.dumps(FILTRO.as_uri())


def con_node() -> bool:
    return bool(shutil.which("node")) and subprocess.run(
        ["node", "--experimental-strip-types", "--version"], capture_output=True).returncode == 0


@unittest.skipUnless(con_node() or os.environ.get("CI"), "falta Node 22 para usar el anonimizador de la app")
class ConLaSesionGuardada(Base):
    """Turnos completos como en la app: entre uno y otro, la sesión pasa por el anonimizador real."""
    ADJUNTO = ("Juan estudia mucho en su casa. La tecnologia ayuda en casa. Hoy leemos mas que antes. "
               "El profesor Carranza dictaron la clase. Las diferencias es grande.")
    NOMBRE = propuesta("sujeto", "concordancia", "concordancia", "Carranza dictaron", "Carranza dictó")
    REGLAS = ReconocerYCerrar.REGLAS
    subir, pedir_del_archivo = ReconocerYCerrar.adjuntar, ReconocerYCerrar.pedir_del_archivo

    def node(self, **entrada):
        salida = subprocess.run(["node", "--experimental-strip-types", "--no-warnings", "--input-type=module", "-e", NODE],
                                input=json.dumps(entrada), capture_output=True, text=True, check=True)
        return json.loads(salida.stdout)

    def guardar(self, prueba):
        return self.node(sesion=prueba)

    def pedir(self, body, reintentos=None, url=None):
        if any("inlineData" in p for p in body["contents"][0]["parts"]):
            return {"candidates": [{"finishReason": "STOP", "content": {"parts": [
                {"text": json.dumps({"legible": True, "texto": self.ADJUNTO})}]}}]}
        return super().pedir(body, reintentos, url)

    def adjunto(self, tipo):
        if tipo == "foto":
            foto = base64.b64encode(b"\xff\xd8\xff0000").decode()
            return {"tipo": "imagen", "nombre": "f.jpg", "imagenes": [{"mimeType": "image/jpeg", "datosBase64": foto}]}
        if tipo == "word":
            w, zip_ = "http://schemas.openxmlformats.org/wordprocessingml/2006/main", io.BytesIO()
            with zipfile.ZipFile(zip_, "w") as z:
                z.writestr("word/document.xml", f'<w:document xmlns:w="{w}"><w:body><w:p><w:r><w:t>{self.ADJUNTO}</w:t></w:r></w:p></w:body></w:document>')
            return {"tipo": "documento", "nombre": "t.docx", "datosBase64": base64.b64encode(zip_.getvalue()).decode(),
                    "mimeType": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}
        return {"tipo": "texto", "nombre": "t.txt", "texto": self.node(texto=self.ADJUNTO)}   # el .txt llega ya filtrado

    def test_foto_word_y_txt_guardan_lo_mismo_y_no_pierden_el_texto(self):
        guardado = self.node(texto=self.ADJUNTO)
        for tipo in ("foto", "word", "txt"):
            with self.subTest(tipo=tipo):
                nombre = self.NOMBRE if tipo != "txt" else {**self.NOMBRE, "fragmento": "[nombre] dictaron", "correccion": "[nombre] dictó"}
                self.propuestas, self.solo_tildes = [propuesta(*ERRORES[1]), nombre, propuesta(*ERRORES[16])], []
                self.subir("", adjunto=self.adjunto(tipo))
                self.assertEqual(self.prueba["revision"]["texto"], guardado)
                self.assertNotIn("Carranza", json.dumps(self.prueba))
                for error in self.prueba["revision"]["errores"]:
                    self.assertIn(error["fragmento"], guardado)
                for bien in ("la tecnología", "dictó", "son grandes"):
                    fin = self.decir(bien, ficha("intento"))
                self.assertEqual(fin["politica"], "felicitar")
                self.pedir_del_archivo("revisa la estructura", ["estructura"])
                self.assertIn(guardado, self.notas[-1])
                self.propuestas = [propuesta("nexos", "conector", "otro", "Hoy leemos", "Pero hoy leemos")]
                self.pedir_del_archivo("ahora los nexos", ["nexos"])
                self.assertEqual(self.actual()["correccion"], "Pero hoy leemos")
                self.assertEqual(self.prueba["revision"]["texto"], guardado)

    def test_con_el_detector_caido_el_archivo_espera(self):
        for tipo in ("foto", "word", "txt"):
            with self.subTest(tipo=tipo):
                self.propuestas, self.solo_tildes, self.caido = [propuesta(*ERRORES[1])], [], True
                self.subir("", adjunto=self.adjunto(tipo))
                self.assertTrue(self.decir("ya", ficha("aclarar"))["texto"].startswith("No pude revisar ahora"))
                self.caido = False
                self.decir("¿y ahora?", ficha("aclarar"))
                self.assertEqual(self.actual()["correccion"], "tecnología")
                self.assertIn("texto", self.prueba["revision"])

    # Sin mayúsculas ni puntos y con palabras de pedido: por la forma no se distingue de un pedido.
    MINUSCULA = ("los jovenes de hoy pasan mucho tiempo con la tecnologia y a veces cometen el error de creer que no les hace falta leer "
                 "el profesor Carranza dice que hay que corregir ese habito desde el colegio porque despues cuesta mucho mas trabajo")
    CORTO = "La biologia es una falta que muchos lamentan. El profesor Carranza la enseña bien."

    def subir_dos_errores(self, terminado=False):
        self.propuestas, self.solo_tildes = [propuesta(*ERRORES[1]), propuesta(*ERRORES[16])], []
        self.subir("", adjunto=self.adjunto("foto"))
        self.decir("tecnología", ficha("intento"))
        if terminado:
            self.decir("son grandes", ficha("intento"))
        return self.prueba["revision"]

    def escribir(self, texto, quiere="revisar", temas=()):
        """Pasa por el anonimizador, como en la app. El modelo no llama a revisar_texto: las frases no dependen de él."""
        texto = self.node(texto=texto)
        # R1 (28/12/2026): con un texto en revisión el agente lee primero el mensaje y sigue con el texto (el doble llama
        # a seguir_revision); sin texto abierto, conversa.
        abierto = agente._texto_pendiente({"prueba": self.prueba})
        guion = [] if abierto else [registro("conversa", ejercicio="ninguno"), {"text": "Dime."}]
        return texto, self.decir(texto, ficha(quiere, temas), guion=guion)

    def test_las_dos_frases_funcionan_siempre(self):
        formas = [(f.format(p),) for p in (self.MINUSCULA, self.CORTO, self.CORTO.lower()) for f in (
            "Corrige mi párrafo: {}", "“Corrige mi párrafo:” {}", "corrige mi parrafo:\n{}", "Corrige mi párrafo: «{}»")]
        formas += [(dice, p) for p in (self.MINUSCULA, self.CORTO) for dice in ("Corrige mi párrafo:", "“corrige mi párrafo:”")]
        for n, forma in enumerate(formas):
            for terminado in (False, True):
                # ENTENDER también puede leerlo mal o caerse.
                quiere = ("revisar", "intento", "aclarar", "explicar", "social")[n % 5]
                with self.subTest(forma=forma, terminado=terminado, quiere=quiere):
                    archivo = self.subir_dos_errores(terminado)
                    for dice in forma[:-1]:
                        self.escribir(dice)
                        self.assertNotIn("revision_aparte", self.prueba)
                        archivo = self.prueba["revision"]
                    texto, fin = self.escribir(forma[-1], quiere)
                    self.assertTrue(fin["texto"].startswith(AVISO), fin["texto"])
                    self.assertEqual(self.prueba["revision"]["huella"], revision.huella(texto))
                    self.assertEqual(self.prueba["revision_aparte"], archivo)
                    # Se trabaja ese párrafo, y el aviso no se repite.
                    self.propuestas = [propuesta("coma", "coma", "puntuacion", "mucho", "mucho,"), propuesta("coma", "coma", "puntuacion", "muchos", "muchos,")]
                    self.assertNotIn(AVISO, self.pedir_tema("las comas", "coma")["texto"])
                    self.assertIn(self.actual()["fragmento"], ("mucho", "muchos"))
                    self.assertEqual(self.prueba["revision"]["huella"], revision.huella(texto))
                    fin = self.escribir(("Sigue con mi archivo", "“sigue con mi archivo”.", "vuelve a mi archivo")[n % 3], quiere)[1]
                    self.assertNotIn(AVISO, fin["texto"])
                    self.assertEqual(self.prueba["revision"]["texto"], archivo["texto"])
                    if not terminado:
                        self.assertEqual(self.prueba["revision"], archivo)
                        self.assertEqual(self.actual()["correccion"], "son grandes")
                        self.assertEqual(self.decir("son grandes", ficha("intento"))["politica"], "felicitar")

    PEGADO = ("La biologia estudia la vida en el planeta y nos ayuda a entender a los animales. Los alumnos lee poco en casa y por eso no "
              "conocen a los cientificos mas importantes. En mi colegio la biblioteca abre todos los dias y casi nadie entra a pedir un "
              "libro para la tarea.")
    MEDIANO = "La biologia estudia la vida. Los alumnos lee poco en casa y no conocen a los cientificos mas importantes de su pais."

    def test_un_parrafo_sin_pedido_y_luego_revisalo_nunca_se_confunde_con_el_archivo(self):
        for parrafo in (self.PEGADO, self.MEDIANO):
            for terminado in (False, True):
                for dice, temas in (("revísalo", ()), ("revisa las tildes", ("acentuacion",)), ("revisa todo", ("todos",))):
                    with self.subTest(letras=len(parrafo), terminado=terminado, dice=dice):
                        archivo = self.subir_dos_errores(terminado)
                        self.escribir(parrafo, "revisar" if terminado else "otro")   # terminado, el agente conversa y no lo revisa
                        antes = self.prueba["revision"]
                        fin = self.decir(dice, ficha("revisar", temas), guion=[llamada("revisar_texto")])
                        cambio = "revision_aparte" in self.prueba
                        self.assertEqual(cambio, terminado and parrafo == self.PEGADO)
                        self.assertTrue(fin["texto"].startswith(AVISO if cambio else "Sigo con el texto de tu archivo."), fin["texto"])
                        self.assertEqual(self.prueba["revision_aparte" if cambio else "revision"], antes)
                        # La frase que enseña sí lo cambia, y el archivo vuelve igual.
                        self.assertTrue(cambio or self.escribir("Corrige mi párrafo: " + parrafo)[1]["texto"].startswith(AVISO))
                        self.escribir("Sigue con mi archivo")
                        self.assertEqual(self.prueba["revision"]["texto"], archivo["texto"])
                        self.assertTrue(terminado or self.prueba["revision"] == antes)

    def test_el_aviso_de_que_sigue_con_el_archivo_no_se_repite(self):
        self.subir_dos_errores()
        self.assertTrue(self.escribir(self.MEDIANO)[1]["texto"].startswith("Sigo con"))
        self.assertFalse(self.escribir("revísalo")[1]["texto"].startswith("Sigo con"))
        self.assertIn(revision.NOTA_ARCHIVO[:60], self.notas[-1])
        self.subir_dos_errores()
        self.escribir(self.MEDIANO, "otro")
        self.assertFalse(self.escribir("Sigue con mi archivo")[1]["texto"].startswith("Sigo con"))

    def test_con_correcciones_en_medio_la_respuesta_nombra_el_archivo(self):
        for parrafo in (self.PEGADO, self.MEDIANO):
            for terminado in (False, True):
                for dice, temas in (("revísalo", ()), ("revisa las tildes", ("acentuacion",)), ("revisa todo", ("todos",))):
                    with self.subTest(letras=len(parrafo), terminado=terminado, dice=dice):
                        self.propuestas, self.solo_tildes = [propuesta(*ERRORES[1]), self.NOMBRE, propuesta(*ERRORES[16])], []
                        self.subir("", adjunto=self.adjunto("foto"))
                        if terminado:
                            for bien in ("tecnología", "dictó", "son grandes"):
                                self.decir(bien, ficha("intento"))
                        self.escribir(parrafo, "otro")
                        for bien in ("tecnología", "dictó"):
                            self.decir(bien, ficha("intento"), guion=[registro("conversa", ejercicio="ninguno"), {"text": "Dime."}] * terminado)
                        fin = self.decir(dice, ficha("revisar", temas), guion=[llamada("revisar_texto")] * terminado)
                        self.assertIn("texto", self.prueba["revision"])
                        self.assertTrue("el texto de tu archivo" in fin["texto"] or self.notas and revision.NOTA_ARCHIVO[:60] in self.notas[-1],
                                        fin["texto"])
                        self.assertNotIn("tu texto", fin["texto"])

    def test_cada_frase_fija_nombra_el_texto_que_reviso(self):
        archivo, pegado = {"texto": "Hola."}, {}
        error = {**propuesta(*ERRORES[1]), "estado": "resuelto"}
        for estado, suyo, ajeno in ((archivo, "texto de tu archivo", "tu texto"), (pegado, "tu texto", "archivo")):
            for parcial in (False, True):
                e = {**estado, "parcial": parcial, "fecha": "2027-02-13", "por_tema": True, "errores": [], "detectados": ["acentuacion"]}
                donde = revision.nombre_texto(e)
                frases = [flujo.frase_sin_pendientes({**e, **mas}) for mas in (
                    {"elegidos": ["acentuacion"]}, {"elegidos": ["acentuacion"], "errores": [error]},
                    {"elegidos": ["acentuacion"], "duda_diacritica": ["mas"]}, {"elegidos": ["todos"], "fecha": "2026-12-01"})]
                frases += [flujo.felicitar_texto([error], donde=donde), flujo.felicitar_texto([{**error, "tema": None}], donde=donde)]
                frases += [f.format(revision.del_texto(e)) for f in (flujo.NO_PUDE_REVISAR, flujo.NO_PUDE_TILDES, RP.REVISION_CAIDA)]
                if estado:   # con «todo», solo el archivo hace falta nombrarlo
                    frases += [flujo.frase_sin_pendientes({**e, "elegidos": ["todos"]}), flujo.felicitar_texto([error], todos=True, donde=donde)]
                for frase in frases:
                    with self.subTest(frase=frase):
                        self.assertIn(suyo, frase)
                        self.assertNotIn(ajeno, frase)
                        self.assertNotRegex(frase, r"\bde el\b|[{}]")
                for nota in (revision.nota_revision({**e, "elegidos": ["acentuacion"]}, [], "pista", "Hola."),
                             revision.nota_revision({**e, "por_tema": False}, [], "pista", "Hola.")):
                    self.assertEqual(revision.NOTA_ARCHIVO in nota, bool(estado))
                    self.assertIn(f"en {donde}»", nota)

    def test_un_archivo_recien_subido_sin_detector_se_nombra_como_archivo(self):
        self.propuestas, self.solo_tildes, self.caido = [propuesta(*ERRORES[1])], [], True
        self.subir("", adjunto=self.adjunto("foto"))
        self.assertIn("los errores del texto de tu archivo", self.instrucciones)
        self.assertNotIn("de tu texto", self.decir("ya", ficha("aclarar"))["texto"])

    def test_la_frase_con_una_oracion_corta_tambien_cambia_de_texto(self):
        for forma in (("Corrige mi párrafo: Los niño juega en el patio.",), ("Corrige mi párrafo:", "Los niño juega en el patio.")):
            for terminado in (False, True):
                with self.subTest(forma=forma, terminado=terminado):
                    self.subir_dos_errores(terminado)
                    for dice in forma:
                        fin = self.escribir(dice)[1]
                    self.assertTrue(fin["texto"].startswith(AVISO), fin["texto"])
                    self.assertNotIn("texto", self.prueba["revision"])

    def test_un_pedido_corto_tras_la_frase_no_borra_los_errores_pendientes(self):
        parrafo = "La biologia estudia la vida. Los alumnos lee poco en casa del profesor Carranza."
        for pedido in ("solo las tildes por favor", "solo las tildes por favor.", "ahora las comas y los puntos.", "revisa la ortografía, gracias."):
            for frase in ("Corrige mi párrafo: ", "Corrige mi párrafo:\n"):
                for corregidos in (0, 1):
                    with self.subTest(pedido=pedido, frase=frase, corregidos=corregidos):
                        self.propuestas = [propuesta("acentuacion", "hiato", "tilde", "biologia", "biología"),
                                           propuesta("sujeto", "concordancia", "concordancia", "alumnos lee", "alumnos leen")]
                        self.solo_tildes = []
                        self.pegar("Corrige mi párrafo: " + parrafo)
                        self.pedir_tema("todo", "todos")
                        if corregidos:
                            self.decir(self.actual()["correccion"], ficha("intento"))
                        antes = self.prueba["revision"]
                        self.assertEqual([e["estado"] for e in antes["errores"]].count("pendiente"), 2 - corregidos)
                        fin = self.escribir(frase + pedido, temas=("acentuacion", "sujeto"))[1]
                        self.assertNotIn("No encontré errores", fin["texto"])
                        self.assertEqual(self.prueba["revision"]["huella"], antes["huella"])
                        self.assertEqual(self.prueba["revision"]["errores"], antes["errores"])

    def test_un_texto_hostil_no_ocupa_el_servicio(self):
        n = 20_000
        funciones = {
            "corrige": lambda t: revision.al_inicio(revision.CORRIGE_MI_PARRAFO, t),
            "tras_la_frase": lambda t: revision.tras_la_frase([t, "x"]),
            "sigue": lambda t: revision.al_inicio(revision.SIGUE_CON_ARCHIVO, t),
            "sin_preguntas": revision._sin_preguntas,
            "cortar": revision.cortar,
            "oracion": lambda t: flujo._oracion_corregida({"fragmento": "x", "correccion": "y"}, [], t, str),
        }
        hostiles = ["\n" * n + "a", " \n" * (n // 2) + "a", " " * n + "a", "." * n + "a", ". " * (n // 2) + "a", "?" * n + "a", "a" * n,
                    "?" + " " * n + "a", "¿" * n, ":\n" * (n // 2) + "a", "corrige mi párrafo" + ":" * n + "a", "¿?" * (n // 2) + "a"]
        for nombre, funcion in funciones.items():
            for texto in hostiles:
                with self.subTest(funcion=nombre, texto=texto[:20]):
                    inicio = time.perf_counter()
                    funcion(texto)
                    self.assertLess(time.perf_counter() - inicio, 0.1)

    def test_cortar_y_quitar_preguntas(self):
        self.assertEqual(revision.cortar("Uno. Dos \n\n Tres\nsigue\nÁrea"), ["Uno.", "Dos ", "Tres\nsigue", "Área"])
        for texto, queda in (("¿Qué es?\nEs algo. ¿Y esto? \n", "\nEs algo."), ("¿Sin cierre", "¿Sin cierre"), ("Hola. ", "Hola. "),
                             ("¿Una? ¿Dos?", ""), ("¿A?\n¿B?", "\n")):
            self.assertEqual(revision._sin_preguntas(texto), queda)

    def test_una_pregunta_tras_la_frase_no_es_un_parrafo(self):
        archivo = self.subir_dos_errores()
        fin = self.escribir("Corrige mi párrafo: ¿qué es un hiato y un diptongo?", "explicar")[1]
        self.assertNotIn(AVISO, fin["texto"])
        self.assertNotIn("revision_aparte", self.prueba)
        self.assertEqual(self.prueba["revision"], archivo)

    def test_pedir_la_revision_nunca_recibe_una_felicitacion(self):
        """ENTENDER puede leer el párrafo ya corregido como un intento correcto."""
        bien = "La tecnología ayuda en casa. Las diferencias son grandes."
        for forma in (("Corrige mi párrafo: " + bien,), ("Corrige mi párrafo:", bien), ("Corrige mi texto:", self.PEGADO),
                      ("Corrige mi párrafo: " + self.CORTO, "Corrige mi párrafo: " + bien)):
            with self.subTest(forma=forma):
                self.subir_dos_errores()
                for dice in forma[:-1]:
                    self.escribir(dice)
                fin = self.decir(forma[-1], {**ficha("intento", corrige=[1, 2]), "respuesta": "correcta", "motivo": "Corregiste los dos"})
                self.assertEqual(fin["politica"], "pedir_tema")
                self.assertTrue(fin["texto"].startswith(AVISO), fin["texto"])

    def test_cambiar_o_volver_no_cuenta_como_correccion(self):
        # El párrafo repite bien lo que en otra parte escribió mal: al mandarlo otra vez no lo ha corregido.
        parrafo = "Los alumnos lee poco en casa. Los alumnos leen mucho en clase."
        self.subir_dos_errores()
        self.propuestas = [propuesta("sujeto", "concordancia", "concordancia", "alumnos lee", "alumnos leen")]
        self.escribir("Corrige mi párrafo: " + parrafo)
        self.pedir_tema("la concordancia", "sujeto")
        self.escribir("Sigue con mi archivo")
        self.decir("Corrige mi párrafo: " + parrafo, ficha("intento", corrige=[1]))
        self.assertEqual(self.actual()["correccion"], "alumnos leen")
        # Y la frase para volver contiene por casualidad la corrección.
        self.ADJUNTO = "Ella guarda mis archivo de fotos en casa."
        self.propuestas = [propuesta("sujeto", "concordancia", "concordancia", "mis archivo", "mi archivo")]
        self.subir("", adjunto=self.adjunto("foto"))
        self.decir("Sigue con mi archivo", ficha("intento", corrige=[1]))
        self.assertEqual(self.actual()["correccion"], "mi archivo")

    def test_cuando_un_mensaje_reemplaza_al_archivo(self):
        """Una prueba por cada regla de revision.escribio_otro."""
        archivo, pide = "La tecnologia ayuda en casa. Las diferencias es grande.", "Corrige mi párrafo: "

        def otro(*usuarios, archivo=archivo, juzgado=lambda t: False):
            return revision.escribio_otro(list(usuarios), True, False, archivo, juzgado)
        viejo = pide + self.PEGADO
        self.assertTrue(otro(viejo, "revísalo"))
        for corte in ("[Adjunto: foto]\nrevisa", "Sigue con mi archivo"):          # lo anterior al archivo, o a volver a él, no cuenta
            self.assertFalse(otro(viejo, corte, "revísalo"), corte)
            self.assertTrue(otro(corte, viejo, "revísalo"), corte)
        self.assertFalse(otro("Mira esto que escribí. " + self.PEGADO, "ajá", "dale"))   # no hay un texto que revisar en su lugar
        self.assertTrue(otro(pide + self.MEDIANO))
        self.assertFalse(otro(pide + archivo))                                        # copió su propio archivo
        self.assertFalse(otro(pide, archivo))

    def test_ir_y_volver_dos_veces_no_pierde_nada(self):
        archivo = self.subir_dos_errores()
        parrafo = "Los alumnos, leen mucho en casa del profesor Carranza. La biologia les gusta a todos."
        self.propuestas = [propuesta(*ERRORES[13]), propuesta("acentuacion", "hiato", "tilde", "biologia", "biología")]
        self.escribir("Corrige mi párrafo: " + parrafo)
        self.pedir_tema("todo", "todos")
        self.decir("alumnos leen" if "alumnos leen" in self.actual()["correccion"] else "biología", ficha("intento"))
        del_parrafo = self.prueba["revision"]
        self.assertEqual(sorted(e["estado"] for e in del_parrafo["errores"]), ["pendiente", "resuelto"])
        self.mensajes = self.mensajes[-4:]                          # el historial que llega es corto: el párrafo ya no está
        for vuelta in range(2):
            self.escribir("Sigue con mi archivo")
            self.assertEqual(self.prueba["revision"], archivo)
            self.assertIn("La biologia les gusta", self.prueba["revision_aparte"]["texto"])
            self.escribir("Sigue con mi archivo")                   # repetirla no lo saca de su archivo
            self.assertEqual(self.prueba["revision"], archivo)
            antes = self.detecciones
            if vuelta:
                self.escribir("Corrige mi párrafo:")
            _, fin = self.escribir(parrafo if vuelta else "Corrige mi párrafo: " + parrafo)
            self.assertTrue(fin["texto"].startswith(AVISO))
            self.assertEqual(self.prueba["revision"]["errores"], del_parrafo["errores"])   # sigue donde se quedó
            self.assertEqual((self.prueba["revision_aparte"], self.detecciones), (archivo, antes))
        self.assertNotIn("Carranza", json.dumps(self.prueba))

    def test_un_pedido_que_parece_otro_texto_no_pierde_el_archivo(self):
        for pedido in ("Revisa mi texto: Fíjate si las ideas están bien conectadas entre sí.", "Corrige mi texto: Quiero que suene más formal y profesional.",
                       "Revisa mi texto: Es para mañana y vale la mitad de la nota", "Revisa mi párrafo.\nEs para un trabajo final. Tiene que quedar perfecto.",
                       "Corrige mi párrafo: fíjate si las ideas están bien conectadas entre sí"):
            with self.subTest(pedido=pedido):
                archivo = self.subir_dos_errores()
                self.assertTrue(self.escribir(pedido)[1]["texto"].startswith(AVISO))
                self.escribir("Sigue con mi archivo")
                self.assertEqual(self.prueba["revision"], archivo)

    def test_sin_archivo_la_frase_no_inventa(self):
        for antes in (None, "Revisa mi párrafo: La tecnologia ayuda en casa y en la clase."):
            self.abrir()
            if antes:
                self.pegar(antes)
            guardada = self.prueba.get("revision")
            fin = self.escribir("Sigue con mi archivo")[1]
            self.assertTrue(fin["texto"].startswith("No hay un archivo anterior en esta conversación."), fin["texto"])
            self.assertEqual(self.prueba.get("revision"), guardada)
        # Un archivo nuevo reemplaza a los dos.
        self.subir_dos_errores()
        self.escribir("Corrige mi párrafo: " + self.CORTO)
        self.subir("", seguir=True, adjunto={"tipo": "texto", "nombre": "b.txt", "texto": "Los vecinos es amables con todos los estudiantes."})
        self.assertNotIn("revision_aparte", self.prueba)
        self.escribir("Sigue con mi archivo")
        self.assertIn("Los vecinos", self.prueba["revision"]["texto"])

    def test_con_otro_parrafo_en_medio_el_archivo_sigue_guardado(self):
        archivo = self.subir_dos_errores()
        self.escribir("Corrige mi párrafo: " + self.CORTO)
        self.assertTrue(self.escribir("Corrige mi párrafo: " + self.MINUSCULA)[1]["texto"].startswith(AVISO))
        # Terminado el párrafo, el agente sabe que el archivo sigue ahí. Al regenerar llegan las dos revisiones.
        self.propuestas = []
        self.pedir_tema("las comas", "coma")
        self.escribir("hola", "social")
        self.assertIn("El texto del archivo que subió antes sigue guardado", self.notas[0])
        self.prueba = {k: self.prueba[k] for k in ("revision", "revision_aparte")}
        self.escribir("Sigue con mi archivo")
        self.assertEqual(self.prueba["revision"], archivo)

    def test_una_marca_en_la_correccion_no_estorba(self):
        self.propuestas, self.solo_tildes = [propuesta("coma", "vocativo", "puntuacion", "Juan ven", "Juan, ven")], []
        for respuesta, cierra in (("Juan, ven", True), ("no va Juan, ven", False)):
            # T15: nombra el tema al pegar; el detector ve el texto ya anonimizado.
            self.propuestas = [propuesta("coma", "vocativo", "puntuacion", "[nombre] ven", "[nombre], ven")]
            self.abrir()
            self.decir("Revisa las comas de mi párrafo: " + self.node(texto="Juan ven a la pizarra cuando termines la tarea."),
                       ficha(), guion=[llamada("revisar_texto", temas=[{"tema": "coma", "palabras": "las comas"}], fuera="")])
            fin = self.decir(self.node(texto=respuesta), ficha("intento", corrige=[1]))
            self.assertEqual(fin["politica"] == "felicitar", cierra, respuesta)

    def test_al_regenerar_basta_la_revision_guardada(self):
        self.propuestas, self.solo_tildes = [propuesta(*ERRORES[1])], []
        self.subir("", adjunto=self.adjunto("foto"))
        self.decir("tecnología", ficha("intento"))
        self.prueba = {"revision": self.prueba["revision"]}       # lo que manda route.ts
        self.pedir_del_archivo("revisa la estructura", ["estructura"])
        self.assertIn("La tecnologia ayuda en casa", self.notas[-1])


class EjercicioSuelto(Base):
    CASO = "Corrige: «Nos dijo de que la tecnologia avanza»"

    def setUp(self):
        super().setUp()
        self.propuestas = [propuesta("nexos", "dequeísmo", "otro", "dijo de que", "dijo que"), propuesta(*ERRORES[1])]
        self.abrir()

    def abre(self, mensaje=CASO, temas=()):
        return self.decir(mensaje, guion=[registro("abre_ejercicio", temas), {"text": "¿Qué parte te suena rara? [P1]"}])

    def test_solo_senala_lo_visto(self):
        self.fijar("2027-01-08")
        self.abre()
        self.assertIn("son 1 y son todos", self.notas[-1])
        self.assertIn("no digas que la oración está bien o completa", self.notas[-1])
        self.assertNotIn("dequeísmo", self.notas[-1])
        self.assertNotIn("dijo que", "".join(self.claves))
        # Al resolver lo visto con otro error aún oculto, la felicitación no pide decir que la oración está bien.
        self.veredicto = "correcta"
        fin = self.decir("tecnología", guion=[registro("responde_ejercicio", juicio="correcta"),
                                              {"text": "¡Bien! Corregiste la tilde de «tecnología»."}])
        self.assertEqual(fin["politica"], "felicitar")
        self.assertNotIn("Di por qué está bien", self.notas[-1])
        self.assertIn("no digas que la oración está bien o completa", self.notas[-1])
        # Con todos los temas ya vistos, no hay error oculto y la felicitación sí pide decir por qué está bien.
        self.fijar("2027-01-28")
        self.abrir()
        self.abre()
        self.assertIn("son 2 y son todos", self.notas[-1])
        self.assertNotIn("se ocultó un error", self.notas[-1])
        fin = self.decir("Nos dijo que la tecnología avanza", guion=[registro("responde_ejercicio", juicio="correcta"),
                                                                     {"text": "¡Bien! Corregiste todo."}])
        self.assertEqual(fin["politica"], "felicitar")
        self.assertIn("Di por qué está bien", self.notas[-1])

    def test_el_tema_que_nombra_si_se_corrige(self):
        self.fijar("2027-01-08")
        self.abre("¿Hay dequeísmo en «Nos dijo de que la tecnologia avanza»?", [{"tema": "nexos", "palabras": "dequeísmo"}])
        self.assertIn("son 2 y son todos", self.notas[-1])
        # Un tema que el alumno no nombró, o que solo está en el caso copiado, no abre nada.
        for dice in ("los nexos", "de que"):
            self.assertEqual(agente.temas_nombrados({"temas": [{"tema": "nexos", "palabras": dice}]}, self.CASO), [])

    def test_si_todo_es_de_un_tema_no_visto_no_lo_insinua(self):
        self.fijar("2027-01-05")
        fin = self.abre()
        self.assertEqual(fin["politica"], "pista")
        self.assertIn("no hay nada que corregir de eso", self.notas[-1])
        self.assertNotIn("dequeísmo", self.notas[-1])
        self.assertIn(agente.CLAVE_OCULTA, self.claves[-1])
        ejercicio = self.prueba["agente"]["ejercicio"]
        self.assertIn("Revisé tu caso con lo que ya vieron en clase", agente.pista_de_respaldo(ejercicio))
        # Por más que insista, no se llega a explicar un error que no han visto.
        for _ in range(4):
            fin = self.decir("no sé", guion=[registro("pide_ayuda"), {"text": "¿Quieres verlo por un tema?"}])
            self.assertEqual(fin["politica"], "pista")
        # Cuando nombra el tema, se trabaja.
        self.decir("míralo por el dequeísmo", guion=[registro("pide_ayuda", [{"tema": "nexos", "palabras": "dequeísmo"}]),
                                                     {"text": "¿Dirías «nos dijo de eso»?"}])
        self.assertIn("son 1 y son todos", self.notas[-1])

    def test_las_tildes_de_su_respuesta(self):
        tildes = [{"tipo": "tilde", "clase": "hiato", "fragmento": "tecnologia", "correccion": "tecnología"}]

        def quedan(dia, **ejercicio):
            return len(agente.tildes_vistas(tildes, {"fecha": dia, **ejercicio}))
        self.assertEqual(quedan("2027-01-05"), 0)
        self.assertEqual(quedan("2027-01-06"), 1)
        self.assertEqual(quedan("2027-01-05", reto={"tema": "acentuacion"}), 1)
        self.assertEqual(quedan("2027-01-05", temas=["acentuacion"]), 1)

    def test_el_juez_no_recibe_lo_no_visto_y_una_respuesta_mala_no_cierra(self):
        self.fijar("2027-01-08")
        self.abre()
        self.decir("tecnologia", guion=[registro("responde_ejercicio", juicio="correcta"), {"text": "Todavía no. ¿Y la vocal? [P1]"}])
        self.assertIsNotNone(self.prueba["agente"]["ejercicio"])     # manda el juez: «incorrecta»
        self.assertFalse(any("dijo que" in c for c in self.claves))

    def test_preguntar_por_un_tema_no_visto_se_responde_normal(self):
        self.fijar("2027-01-05")
        fin = self.decir("¿qué es la voz pasiva?", guion=[registro("pregunta_teoria", ejercicio="ninguno"), {"text": "Es la que… [P1]"}])
        self.assertEqual(fin["politica"], "explicar")
        self.assertNotIn("todavía no ven", self.notas[-1])


if __name__ == "__main__":
    unittest.main()

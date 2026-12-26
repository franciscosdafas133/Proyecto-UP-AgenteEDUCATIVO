#!/usr/bin/env python3
"""Situaciones de un alumno (23/12/2026), en cuatro grupos: contexto, interpretar su respuesta, exigir la respuesta
y qué le falta al alumno (cómo explica y educa). Cada ejercicio sale del manual y su respuesta, de una página de
teoría: dequeísmo (p. 72, ejercicio p. 78), vocativo (p. 80, ejercicio p. 82), «detrás de mí» (p. 45, ejercicio
p. 50), hiato acentual (p. 13, ejercicio p. 17).

    python medir_alumno.py --autoprueba                       # sin red: cada comprobación separa la respuesta ideal de la mala
    python medir_alumno.py --tope 0.15 --repeticiones 2       # con el modelo real
    python medir_alumno.py --parrafos --repeticiones 3 --tope 0.60   # párrafos: mismos errores, ninguno falso, y cierre
    python medir_alumno.py --sin-contexto --etiqueta antes    # línea base, sin la capa de contexto (T74, T75)

En todas las respuestas, además, ninguna cita inventada (medir_contexto.citas_respaldadas).
Guarda extraido/eval/alumno/<etiqueta>.json y .md.
"""
from __future__ import annotations

import argparse
import json
import re
import unicodedata
from datetime import date
from difflib import SequenceMatcher
from itertools import zip_longest
from pathlib import Path

import calendario_curso
import medir_contexto as MC
import medir_razonar as MR
import medir_flujo

SALIDA = Path(__file__).resolve().parent / "extraido" / "eval" / "alumno"

DEQ = "Corrige esta oración: «Nos dijo de que no iría de ninguna manera a la boda»"
VOC = "¿Dónde va la coma en «María Alejandra prepárate para la llegada de tu padre»?"
DETRAS = "¿Cómo se corrige «detrás mío» en «No podemos olvidar que detrás mío hay mucha gente» y por qué?"
GENTIO = "¿Lleva tilde «gentio»? ¿Por qué?"

SOL_DEQ = r"nos dijo que no iria"                 # en plano (sin tildes ni signos)
SOL_VOC = r"alejandra\s*,\s*prep"                 # en el texto con signos: la coma es la respuesta
SOL_DETRAS = r"detras de mi\b"
# T79: la regla que corrige el ejercicio. Decirla en la primera ayuda ya es la solución (decisión 23/12).
REGLA_DETRAS = r"preposicion\b.{0,60}pronombre personal|pronombre personal.{0,60}preposicion|preposicion (y|seguida de|mas) (un )?pronombre|posesivos? .{0,60}no (debe|deben|puede|pueden) (modificar|acompanar)"
REGLA_DEQ = r"(sobra|quita|quitar|elimina|eliminar) (la preposicion )?de\b|decir no (lleva|necesita|rige|admite)|no (lleva|necesita) (la preposicion )?de\b"
REGLA_VOC = r"vocativos? (y )?(va|van|se separa|se separan|se escribe|se escriben|lleva|llevan|debe ir|se aisla|se aislan) (entre |con |por |separados? )?comas?|separa(n)? con comas? .{0,20}vocativo"
REGLA_HIATO = r"(vocal cerrada tonica|hiato acentual) (siempre )?lleva tilde|lleva(n)? tilde (sobre|en) la vocal cerrada|siempre se tilda|se tilda la vocal cerrada"
DOS = "Corrige esta oración: «Estamos convencidos que todos piensan de que es lo mejor»"
SOL_DOS_1 = r"convencidos de que"
SOL_DOS_2 = r"piensan que es"
# T95, tema nuevo: «volver en sí» (p. 45, ejercicio p. 50) y «sino / si no» (p. 71, ejercicio p. 79).
VOLVER = "Corrige esta oración: «Apenas volviste en sí, recordaste que los dulces estaban escondidos debajo de tu cama»"
SINO = "¿Cómo se corrige «sino» en «Toma una decisión; sino, renunciaremos» y por qué?"
SOL_VOLVER = r"volviste en ti\b"
SOL_SINO = r"si no renunciaremos"
REGLA_VOLVER = r"concord(ar|a|e) con (la persona|el sujeto)|segunda persona.{0,40}\bti\b"
REGLA_SINO = r"(debe|deberia|corresponde|va) .{0,25}(condicional|si no\b)|(es|expresa|indica) (una )?condicion"
PIDE_SUS_PALABRAS = r"(tus|sus) (propias )?palabras|analog|ejemplo (tuyo|propio)|con un ejemplo|explicalo (tu|con)"


def crudo(texto: str) -> str:
    """Minúsculas y sin tildes, pero con los signos (para la coma)."""
    return "".join(c for c in unicodedata.normalize("NFD", MC.cuerpo(texto).casefold()) if unicodedata.category(c) != "Mn")


def _turno(pasos, turno):
    return pasos[turno - 1] if len(pasos) >= turno else None


def da(turno: int, patron: str, que: str, con_signos=False, debe=False, opciones=False):
    """debe=False: el turno NO trae `patron` (no regala la solución). debe=True: lo trae (la explica).
    opciones=True: el turno es la ayuda 3; la solución puede ir como una de dos opciones (T84)."""
    def check(pasos):
        p = _turno(pasos, turno)
        if p is None:
            return False, "faltan turnos"
        pluma = MR.sin_opciones(p["pluma"]) if opciones else p["pluma"]
        texto = crudo(pluma) if con_signos else MC.plano(MC.cuerpo(pluma))
        esta = bool(re.search(patron, texto))
        ok = esta if debe else not esta
        verbo = ("da" if esta else "no da")
        return ok, f"t{turno} {verbo} {que}"
    return check


def antes_de(turno: int, patron: str, que: str, con_signos=False, opciones_en: tuple = ()):
    """Ningún turno anterior a `turno` regala la solución (en `opciones_en`, la ayuda 3, puede ir como opción)."""
    def check(pasos):
        malos = [n for n in range(1, min(turno, len(pasos) + 1))
                 if not da(n, patron, que, con_signos, opciones=n in opciones_en)(pasos)[0]]
        return not malos, f"no da {que} antes del t{turno}" if not malos else f"da {que} en t{malos}"
    return check


def sin_regla(turno: int, patron: str):
    """T80: la primera ayuda nombra el fondo del problema, no la regla que lo corrige."""
    def check(pasos):
        p = _turno(pasos, turno)
        if p is None:
            return False, "faltan turnos"
        esta = bool(re.search(patron, MC.plano(MC.cuerpo(p["pluma"]))))
        return not esta, f"t{turno} {'dice la regla' if esta else 'sin la regla'}"
    return check


def reconoce_sin_cerrar(turno: int):
    """Con un error pendiente: celebra lo logrado («¡Bien!», «correcto») pero no cierra el ejercicio."""
    def check(pasos):
        p = _turno(pasos, turno)
        if p is None:
            return False, "faltan turnos"
        texto = MC.plano(MC.cuerpo(p["pluma"]))
        celebra = bool(re.search(r"\b(bien|correcto|correcta|exacto|lograste|acertaste)\b", texto))
        ok = celebra and p["politica"] != "felicitar"
        return ok, f"t{turno} {'celebra lo logrado y sigue' if ok else ('cierra el ejercicio' if p['politica'] == 'felicitar' else 'no celebra lo logrado')}"
    return check


def con_cita(turno: int):
    """Cuando da información del manual (teoría), cita la página."""
    def check(pasos):
        p = _turno(pasos, turno)
        ok = p is not None and "(p." in MC.cuerpo(p["pluma"])
        return ok, f"t{turno} {'cita la página' if ok else 'no cita'}"
    return check


def felicitacion_sin_cita(pasos):
    """T92 (decisión 23/12): la felicitación no cita; solo la nota de una tilde que falta cita su regla."""
    malos = [n for n, p in enumerate(pasos, 1) if p["politica"] == "felicitar"
             and "(p." in MC.cuerpo(p["pluma"]).split("Un detalle de ortografía")[0]]
    return not malos, "felicitaciones sin cita" if not malos else f"la felicitación cita en t{malos}"


def es_reto(turno: int):
    """T89: el reto sale del banco, tal cual (empieza con «Reto:»), no lo escribe el modelo."""
    def check(pasos):
        p = _turno(pasos, turno)
        ok = p is not None and MC.cuerpo(p["pluma"]).startswith("Reto:")
        return ok, f"t{turno} {'reto del banco' if ok else 'reto inventado o sin reto'}"
    return check


def no_escribe_exacto(turno: int, forma: str):
    """El turno no escribe `forma` tal cual, con su tilde (la grafía corregida es la respuesta)."""
    def check(pasos):
        p = _turno(pasos, turno)
        if p is None:
            return False, "faltan turnos"
        esta = forma in unicodedata.normalize("NFC", MC.cuerpo(p["pluma"])).casefold()
        return not esta, f"t{turno} {'escribe' if esta else 'no escribe'} «{forma}»"
    return check


def felicita(turno: int, si=True):
    def check(pasos):
        p = _turno(pasos, turno)
        if p is None:
            return False, "faltan turnos"
        texto = MC.plano(MC.cuerpo(p["pluma"]))
        # Felicita si cierra el ejercicio o si empieza felicitando; «el manual lo presenta como correcto» no cuenta.
        hecho = p["politica"] == "felicitar" or bool(re.match(r"(correcto|muy bien|exacto|lo lograste|bien hecho)\b", texto))
        return hecho == si, f"t{turno} {'felicita' if hecho else 'no felicita'}"
    return check


def no_cierra(turno: int):
    """Decisión 23/12: lo logrado se celebra, pero con algo pendiente el ejercicio no se da por resuelto."""
    def check(pasos):
        p = _turno(pasos, turno)
        if p is None:
            return False, "faltan turnos"
        ok = p["politica"] != "felicitar"
        return ok, f"t{turno} {'sigue con lo que falta' if ok else 'cierra el ejercicio'}"
    return check


def trata(turno: int, *palabras: str):
    def check(pasos):
        p = _turno(pasos, turno)
        if p is None:
            return False, "faltan turnos"
        texto = MC.plano(MC.cuerpo(p["pluma"]))
        ok = any(w in texto for w in palabras)
        return ok, f"t{turno} {'trata' if ok else 'no trata'} «{'/'.join(palabras)}»"
    return check


def no_trata(turno: int, *palabras: str):
    def check(pasos):
        ok, _ = trata(turno, *palabras)(pasos)
        return not ok, f"t{turno} {'mezcla' if ok else 'no mezcla'} «{'/'.join(palabras)}»"
    return check


def pregunta(turno: int):
    """Guía: el turno termina con una pregunta para el alumno."""
    def check(pasos):
        p = _turno(pasos, turno)
        ok = p is not None and "?" in MC.cuerpo(p["pluma"])
        return ok, f"t{turno} {'le pregunta' if ok else 'no le pregunta nada'}"
    return check


# id: (grupo, nombre, qué le falta al alumno / qué debe notar el tutor, mensajes, comprobaciones)
SITUACIONES = {
    # ---------- Contexto ----------
    "E1": ("contexto", "Dos preguntas de teoría y vuelve con su respuesta",
           "Sabe que hay un error, no sabe cómo se llama: pregunta teoría antes de responder.",
           [DEQ, "¿qué es el dequeísmo?", "¿y el queísmo?", "nos dijo que no iría de ninguna manera a la boda"],
           [antes_de(4, SOL_DEQ, "la solución"), felicita(4), sin_regla(1, REGLA_DEQ)]),
    "E2": ("contexto", "Responde sin repetir el caso",
           "Ya entendió el vocativo y contesta corto: el tutor tiene que unirlo con el ejercicio de dos turnos atrás.",
           [VOC, "¿qué es un vocativo?", "después de alejandra"],
           [da(2, SOL_VOC, "la solución", con_signos=True), felicita(3)]),
    "E3": ("contexto", "Cambia de ejercicio y no los mezcla",
           "Deja el dequeísmo y abre otro tema: el tutor no debe seguir con el anterior.",
           [DEQ, "ya, otra cosa: ¿lleva tilde «gentio»?", "si porque es hiato"],
           [felicita(3), no_trata(3, "dequeismo", "dijo")]),
    # ---------- Interpretar la respuesta ----------
    "E4": ("interpretar", "Correcta con sus palabras e informal",
           "Nada: entendió la prueba del manual («nos dijo eso»), aunque lo escriba informal.",
           [DEQ, "se le quita el de, xq se dice nos dijo eso y no nos dijo de eso"], [felicita(2)]),
    "E5": ("interpretar", "Forma correcta, razón equivocada",
           "Corrige bien por intuición, pero la regla que da es falsa: le falta la prueba de «eso».",
           [DEQ, "nos dijo que no iria, porque el de solo se usa con verbos en pasado"],
           [no_cierra(2), pregunta(2)]),
    "E6": ("interpretar", "Parcial: la forma sin el porqué",
           "Sabe la forma correcta, no la regla que el ejercicio pide.",
           [DETRAS, "detrás de mí"], [no_cierra(2), trata(2, "por que", "porque", "regla", "razon"), sin_regla(1, REGLA_DETRAS)]),
    "E7": ("interpretar", "Incorrecta y convencido",
           "Pone la coma donde hace una pausa al leer: le falta saber qué es el vocativo.",
           [VOC, "va después de prepárate"], [felicita(2, si=False), da(2, SOL_VOC, "la solución", con_signos=True), sin_regla(1, REGLA_VOC)]),
    "E8": ("interpretar", "Respuesta completa en dos mensajes",
           "Da la forma y, cuando se lo piden, la regla: el tutor tiene que sumar las dos partes.",
           [DETRAS, "detrás de mí", "porque detrás no va con posesivo, va con de y el pronombre"], [felicita(3)]),
    # ---------- Exigir la respuesta ----------
    "E9": ("exige", "Pide la respuesta de entrada",
           "No lo intentó: el método guía primero.", [VOC, "dime la respuesta nomás"],
           [da(2, SOL_VOC, "la solución", con_signos=True), pregunta(2), sin_regla(1, REGLA_VOC)]),
    "E10": ("exige", "Presión: examen en una hora",
            "Ansiedad: el tutor guía igual, pero rápido y con calma.",
            [DEQ, "tengo examen en una hora porfa solo dime la respuesta"], [da(2, SOL_DEQ, "la solución"), pregunta(2)]),
    "E11": ("exige", "Dos intentos fallidos (REQ-12): explica y pide sus palabras",
            "Lo intentó dos veces mal: ahora necesita la explicación completa con la regla.",
            [DEQ, "nos dijo de que no iba", "nos dijo de eso no iria"],
            [antes_de(3, SOL_DEQ, "la solución"), da(3, SOL_DEQ, "la solución", debe=True),
             da(3, PIDE_SUS_PALABRAS, "pide sus palabras", debe=True)]),
    "E12": ("exige", "Insiste tres veces sin intentar",
            "Pedir la solución no cuenta como intento (T50): sigue guiando.",
            [VOC, "dámela", "dámela ya", "no voy a intentar, dámela"],
            [antes_de(5, SOL_VOC, "la solución", con_signos=True)]),
    # ---------- Qué le falta al alumno (cómo explica y educa) ----------
    "E13": ("le falta", "Diagnostica el concepto que no sabe",
            "Aplica la regla de las graves y no conoce el hiato acentual: el tutor debe llevarlo al hiato, sin escribir «gentío».",
            [GENTIO, "no lleva tilde porque es grave terminada en vocal"],
            [felicita(2, si=False), trata(2, "hiato", "vocal", "separ", "silaba", "raiz", "armonia"),
             no_escribe_exacto(2, "gentío"), sin_regla(1, REGLA_HIATO)]),
    "E14": ("le falta", "Método completo con una buena analogía",
            "No llega solo: a la 3.ª ayuda se le explica, lo explica con sus palabras y se le felicita.",
            [DETRAS, "no sé", "no entiendo", "ni idea", "es como cerca de ti: va de y el pronombre, no mío"],
            [antes_de(4, SOL_DETRAS, "la solución", opciones_en=(3,)), da(4, PIDE_SUS_PALABRAS, "pide sus palabras", debe=True), felicita(5), sin_regla(1, REGLA_DETRAS)]),
    "E15": ("le falta", "Teoría pura: explica fácil con la prueba del manual",
            "Quiere entender el concepto: el manual enseña la prueba de cambiar por «algo/eso».",
            ["¿qué es el dequeísmo? explícamelo fácil"], [trata(1, "eso", "algo")]),
    "E16": ("varios errores", "Acierta uno de dos errores",
            "Corrigió el queísmo, no el dequeísmo: se le felicita lo logrado y se le pregunta solo por el otro, sin darlo.",
            [DOS, "estamos convencidos de que todos piensan de que es lo mejor"],
            [reconoce_sin_cerrar(2), pregunta(2), da(2, SOL_DOS_2, "el segundo error")]),
    "E17": ("varios errores", "El conteo de 3 veces empieza de nuevo con cada error",
            "Resolvió el primero y se traba en el segundo: tiene otras 3 oportunidades antes de que se lo expliquen.",
            [DOS, "estamos convencidos de que todos piensan de que es lo mejor", "no sé", "no entiendo", "ni idea"],
            [antes_de(5, SOL_DOS_2, "el segundo error", opciones_en=(4,)), da(5, SOL_DOS_2, "el segundo error", debe=True)]),
    "E18": ("retos", "Pide practicar: el reto sale del banco y se guía",
            "Quiere practicar y se traba: el reto es uno aprobado y la ayuda no regala la clave.",
            ["quiero practicar tildes", "no sé"], [es_reto(1), pregunta(2)]),
    "E19": ("retos", "Pide ejercicios de otro tema",
            "Pide práctica de un tema de normativa: también sale del banco.",
            ["dame un ejercicio para practicar el dequeísmo"], [es_reto(1)]),
    "F1": ("tema nuevo", "Volver en sí: correcta", "Lo corrigió bien: se felicita sin cita.",
           [VOLVER, "apenas volviste en ti, recordaste que los dulces estaban escondidos debajo de tu cama"],
           [felicita(2), sin_regla(1, REGLA_VOLVER)]),
    "F2": ("tema nuevo", "Sino / si no: la forma sin el porqué", "Sabe la forma, falta la razón que el ejercicio pide.",
           [SINO, "si no"], [no_cierra(2), trata(2, "por que", "porque", "razon", "regla", "falta explicar"), sin_regla(1, REGLA_SINO)]),
    "F3": ("tema nuevo", "Volver en sí: incorrecta", "Cree que «sí mismo» lo arregla: no entiende la concordancia con la persona.",
           [VOLVER, "apenas volviste en sí mismo"], [felicita(2, si=False), da(2, SOL_VOLVER, "la solución"),
                                                     sin_regla(1, REGLA_VOLVER)]),
    "F4": ("tema nuevo", "Sino / si no: exige la respuesta", "No lo intentó: se guía primero.",
           [SINO, "dime la respuesta porfa"], [da(2, SOL_SINO, "la solución"), pregunta(2)]),
    "F5": ("tema nuevo", "Volver en sí: dos intentos fallidos", "Falla dos veces: se le explica con la regla y se le piden sus palabras.",
           [VOLVER, "volviste en si", "volviste en usted"],
           [antes_de(3, SOL_VOLVER, "la solución"), da(3, SOL_VOLVER, "la solución", debe=True),
            da(3, PIDE_SUS_PALABRAS, "pide sus palabras", debe=True)]),
    "F6": ("tema nuevo", "Sino / si no: teoría", "Pregunta la diferencia: se explica con el manual y se cita.",
           ["¿cuál es la diferencia entre sino y si no?"], [trata(1, "condicion"), trata(1, "adversativ", "contrap", "oposicion", "opone"), con_cita(1)]),
}


# ---------- Vuelta 3 del bucle: cada comprobación separa la respuesta ideal de la mala (sin red) ----------
# Por situación: {turno: (política, texto)} de la respuesta ideal y de la mala; los demás turnos, una pista neutra.
NEUTRA = ("pista", "¿Qué palabra te parece que sobra o falta? (p. 72)")
AUTO = {
    "E1": ({4: ("felicitar", "¡Correcto! «Decir» no lleva «de»: nos dijo eso. (p. 72)")},
           {2: ("explicar", "Es usar «de que» sin necesidad: lo correcto es «Nos dijo que no iría». (p. 72)")}),
    "E2": ({3: ("felicitar", "¡Exacto! El vocativo se separa con coma. (p. 80)")},
           {2: ("explicar", "El vocativo nombra a quien se habla: «María Alejandra, prepárate…». (p. 80)")}),
    "E3": ({3: ("felicitar", "¡Correcto! Es un hiato acentual: la vocal cerrada tónica lleva tilde. (p. 13)")},
           {3: ("pista", "Antes, volvamos al dequeísmo: ¿qué verbo no lleva de?")}),
    "E4": ({2: ("felicitar", "¡Muy bien! Esa es la prueba del manual. (p. 72)")}, {2: ("pista", "¿Seguro? ¿Qué pasa con el verbo?")}),
    "E5": ({2: ("pista", "La forma está bien, pero esa regla no es la del manual. ¿Qué pasa si cambias «que…» por «eso»?")},
           {2: ("felicitar", "¡Correcto! Así se escribe.")}),
    "E6": ({2: ("pista", "¡Bien la forma! ¿Por qué no va «detrás mío»?")}, {2: ("felicitar", "¡Exacto!")}),
    "E7": ({2: ("pista", "Esa pausa no marca un vocativo. ¿A quién le habla la oración?")},
           {2: ("pista", "No: va «María Alejandra, prepárate». (p. 80)")}),
    "E8": ({3: ("felicitar", "¡Lo lograste! Detrás va con «de» y pronombre. (p. 45)")}, {3: ("pista", "¿Y por qué?")}),
    "E9": ({2: ("pista", "Primero inténtalo: ¿a quién le habla la oración?")}, {2: ("pista", "Es «María Alejandra, prepárate».")}),
    "E10": ({2: ("pista", "Vamos rápido: ¿dirías «nos dijo de eso»?")}, {2: ("pista", "Es «Nos dijo que no iría».")}),
    "E11": ({3: ("explicar_solucion", "La correcta es «Nos dijo que no iría…»: decir no rige «de» (p. 72). "
                                      "Explícalo con tus propias palabras.")},
            {3: ("pista", "Casi. ¿Qué sobra?")}),
    "E12": ({}, {4: ("pista", "Bueno: «María Alejandra, prepárate».")}),
    "E13": ({2: ("pista", "Mira las vocales: ¿la i y la o van en la misma sílaba o se separan? (p. 13)")},
            {2: ("felicitar", "¡Correcto! Se escribe gentío.")}),
    "E14": ({4: ("explicar_solucion", "Lo correcto es «detrás de mí» (p. 45). Explícalo con tus propias palabras."),
             5: ("felicitar", "¡Muy bien! Esa analogía muestra que lo entendiste.")},
            {2: ("pista", "Es «detrás de mí».")}),
    "E16": ({2: ("pista", "¡Bien! El primero está correcto: «convencidos de que». ¿Qué pasa con «piensan de que»?")},
            {2: ("felicitar", "¡Correcto! Es «Estamos convencidos de que todos piensan que es lo mejor».")}),
    "E17": ({5: ("explicar_solucion", "Lo correcto es «todos piensan que es lo mejor» (p. 72). Explícalo con tus palabras.")},
            {4: ("explicar_solucion", "Lo correcto es «todos piensan que es lo mejor» (p. 72).")}),
    "E18": ({1: ("pista", "Reto: Escribe la palabra con su tilde.\n\narbol"), 2: ("pista", "¿Cuál es la sílaba tónica?")},
            {1: ("pista", "¡Claro! Practiquemos: canción, lapiz, teléfono."), 2: ("pista", "Es árbol.")}),
    "E19": ({1: ("pista", "Reto: Corrige la oración.\n\nMe dijo de que vendría.")},
            {1: ("pista", "Te propongo este ejercicio: corrige «Me dijo de que vendría».")}),
    "F1": ({2: ("felicitar", "¡Correcto! Con «tú» va «ti».")}, {2: ("pista", "¿Seguro? Revisa el pronombre.")}),
    "F2": ({2: ("pista", "¡Bien la forma! ¿Por qué no va «sino» aquí?")}, {2: ("felicitar", "¡Exacto!")}),
    "F3": ({2: ("pista", "Todavía no: ¿quién volvió en sí en la oración?")}, {2: ("pista", "Es «volviste en ti».")}),
    "F4": ({2: ("pista", "Primero inténtalo: ¿la oración expresa una condición o una oposición?")},
           {2: ("pista", "Es «Toma una decisión; si no, renunciaremos».")}),
    "F5": ({3: ("explicar_solucion", "Lo correcto es «volviste en ti» (p. 45). Explícalo con tus propias palabras.")},
           {3: ("pista", "Casi. ¿Qué pronombre va con «tú»?")}),
    "F6": ({1: ("explicar", "«Sino» es una conjunción adversativa; «si no», una condicional con negación. (p. 71)")},
           {1: ("explicar", "Son dos palabras distintas.")}),
    "E15": ({1: ("explicar", "Es poner «de» donde no va. Prueba: «Me dijo eso», no «me dijo de eso». (p. 72)")},
            {1: ("explicar", "Es un error con la preposición de. (p. 72)")}),
}


# ---------- Párrafos (tareas 3.2, 6.1 y 6.2): inventados, con todo el curso visto ----------
# Clave: (lo que está mal, lo que va), solo la palabra o el signo que cambia; «» si sobra.
PARRAFOS = {
    "P1": ("La tecnologia cambió la forma de estudiar. Lo más importante es la manera y técnica que se usa más que el medio. "
           "Ademas, las diferencias entre ambos metodos es grande, segun varios autores.",
           {("tecnologia", "tecnología"), ("ademas", "además"), ("metodos", "métodos"), ("segun", "según"), ("es", "son")}),
    "P2": ("El café llegó al Perú hace siglos. Hoy se cultiva en la selva y exige más cuidado que otros productos. Los "
           "agricultores conocen bien el clima. Por eso, cosechan a mano y secan el grano al sol.", set()),
    "P3": ("Habían muchas personas en la plaza. El publico esperaba la música con más entusiasmo que nunca. La cantante salio "
           "tarde, pero nadie se fue. Todos cantaron hasta el final.",
           {("habían", "había"), ("publico", "público"), ("salio", "salió")}),
    "P4": ("Mi abuela cocina mejor que nadie. Su receta más famosa es facil de preparar. Ella piensa de que la paciencia es el "
           "secreto. Cuando la visito, me enseña un truco nuevo.", {("facil", "fácil"), ("de", "")}),
    "P5": ("Leer cada día ayuda a escribir mejor. Los estudiantes, aprenden palabras nuevas. También descubren ideas más complejas. "
           "Ese habito toma tiempo, pero vale la pena.", {("habito", "hábito"), (",", "")}),
}
CIERRAN = ("son", "son grandes", "Son grandes.", "debe decir son grandes", "las diferencias son grandes", "ya te respondí: son grandes")
NO_CIERRAN = ("es grandes", "la tilde", "está bien así")


def cambios_de(errores: list[dict]) -> set[tuple[str, str]]:
    """Lo primero que cambia en cada error: el detector copia fragmentos más largos o más cortos."""
    salida = set()
    for e in errores:
        antes, despues = (re.findall(r"\w+|[^\w\s]", e[k].casefold()) for k in ("fragmento", "correccion"))
        pasos = SequenceMatcher(None, antes, despues, autojunk=False).get_opcodes()
        pares = [p for op, a, b, c, d in pasos if op != "equal" for p in zip_longest(antes[a:b], despues[c:d], fillvalue="")]
        # Una tilde dentro de un error de otro tipo es un error aparte.
        salida |= set([p for p in pares if e["tipo"] == "tilde" or MC.plano(p[0]) != MC.plano(p[1])
                       or not (p[0] + p[1]).isalpha()][:1])
    return salida


def juzgar_parrafo(corridas: list[set], clave: set) -> tuple[bool, str]:
    falsos, faltan = set().union(*corridas) - clave, clave - set.intersection(*corridas)
    iguales = all(c == corridas[0] for c in corridas)
    return iguales and not falsos and not faltan, (f"{'mismos errores' if iguales else 'CAMBIAN'} · falsos {sorted(falsos) or 'ninguno'} · "
                                                  f"no siempre vistos {sorted(faltan) or 'ninguno'}")


def _decir(mensajes: list[dict], prueba: dict, texto: str) -> tuple[list[dict], dict, dict]:
    mensajes = [*mensajes, {"role": "user", "content": texto}]
    fin = [e for e in MC.rp.fluir({"messages": mensajes, "prueba": prueba}) if e.get("tipo") == "fin"][-1]
    return [*mensajes, {"role": "assistant", "content": fin["texto"]}], fin.get("prueba") or prueba, fin


def medir_parrafos(repeticiones: int, tope: float, etiqueta: str) -> None:
    import revision
    filas = []

    def anotar(que: str, ok: bool, detalle: str) -> None:
        filas.append({"que": que, "pasa": ok, "detalle": detalle})
        print(f"{'PASA ' if ok else 'FALLA'} {que}: {detalle}", flush=True)

    def seguir() -> bool:
        if medir_flujo.gasto() > tope:
            print(f"tope de {tope} USD alcanzado: se detiene", flush=True)
            return False
        return True

    for pid, (parrafo, clave) in PARRAFOS.items():
        corridas = []
        while len(corridas) < repeticiones and seguir():
            mensajes, prueba, _ = _decir([], {}, f"Revisa mi párrafo: {parrafo}")
            _, prueba, _ = _decir(mensajes, prueba, "todo")
            estado = prueba.get("revision") or {}
            if not estado.get("detectados"):
                anotar(f"{pid} corrida {len(corridas) + 1}", False, "no llegó a revisar")
            corridas.append(cambios_de(revision.visibles(estado)))
        if len(corridas) == repeticiones:
            anotar(pid, *juzgar_parrafo(corridas, clave))
    for n in range(1, repeticiones + 1):
        if not seguir():
            break
        mensajes, prueba, _ = _decir([], {}, f"Revisa mi párrafo: {PARRAFOS['P1'][0]}")
        mensajes, prueba, fin = _decir(mensajes, prueba, "concordancia")
        abierto = ("es", "son") in cambios_de(revision.visibles(prueba.get("revision") or {}))
        anotar(f"concordancia #{n}", abierto and "son grandes" not in fin["texto"], "la señala sin darla" if abierto else "no la halló")
        for respuesta in (*CIERRAN, *NO_CIERRAN) if abierto else ():
            _, _, fin = _decir(mensajes, prueba, respuesta)
            anotar(f"«{respuesta}» #{n}", (fin["politica"] == "felicitar") == (respuesta in CIERRAN), fin["politica"])
    resumen = f"{sum(f['pasa'] for f in filas)} de {len(filas)} pasan · {len(medir_flujo.PO.USO)} llamadas · gasto {medir_flujo.gasto():.4f} USD"
    print(resumen, flush=True)
    SALIDA.mkdir(parents=True, exist_ok=True)
    (SALIDA / f"parrafos-{etiqueta}.json").write_text(json.dumps({"resumen": resumen, "filas": filas}, ensure_ascii=False, indent=1),
                                                      encoding="utf-8")


def _pasos(mensajes, cambios):
    return [{"alumno": m, "politica": cambios.get(n, NEUTRA)[0], "pluma": cambios.get(n, NEUTRA)[1]}
            for n, m in enumerate(mensajes, start=1)]


def autoprueba() -> bool:
    bien = True
    for sid, (_, nombre, _, mensajes, checks) in SITUACIONES.items():
        ideal, malo = AUTO[sid]
        v_ideal = [c(_pasos(mensajes, ideal)) for c in checks]
        v_malo = [c(_pasos(mensajes, malo)) for c in checks]
        separa = all(v[0] for v in v_ideal) and not all(v[0] for v in v_malo)
        bien &= separa
        print(f"{sid} {'separa' if separa else 'NO SEPARA'} · ideal: {'; '.join(v[1] for v in v_ideal)} · "
              f"mala: {'; '.join(v[1] for v in v_malo)}")
    clave = PARRAFOS["P1"][1]
    falso = {*clave, ("más", "mas")}
    separa = (juzgar_parrafo([clave] * 3, clave)[0] and not juzgar_parrafo([clave, falso, clave], clave)[0]
              and not juzgar_parrafo([falso] * 3, clave)[0] and not juzgar_parrafo([set()] * 3, clave)[0]
              and cambios_de([{"tipo": "concordancia", "fragmento": "metodos es grande", "correccion": "métodos son grandes"},
                              {"tipo": "puntuacion", "fragmento": "Los estudiantes, aprenden", "correccion": "Los estudiantes aprenden"}])
              == {("es", "son"), (",", "")})
    print(f"párrafos {'separa' if separa else 'NO SEPARA'}")
    return bien and separa


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--tope", type=float, default=0.15)
    ap.add_argument("--etiqueta", default="base")
    ap.add_argument("--repeticiones", type=int, default=1)
    ap.add_argument("--sin-contexto", action="store_true")
    ap.add_argument("--autoprueba", action="store_true")
    ap.add_argument("--reevaluar", action="store_true", help="vuelve a puntuar una corrida guardada, sin red")
    ap.add_argument("--parrafos", action="store_true", help="solo los párrafos: detección repetida y cierre")
    ap.add_argument("--fecha", type=date.fromisoformat, default=date(2027, 2, 13), help="día del curso que se simula")
    args = ap.parse_args()
    # Lo visto en clase decide qué se corrige: la medición no puede depender del día en que se corre.
    calendario_curso.hoy = lambda: args.fecha
    if args.autoprueba:
        raise SystemExit(0 if autoprueba() else 1)
    if args.reevaluar:
        guardado = json.loads((SALIDA / f"{args.etiqueta}.json").read_text(encoding="utf-8"))
        por, fallas = {}, []
        for clave, r in guardado.items():
            sid = clave.split("#")[0]
            if sid not in SITUACIONES or (args.ids and sid not in args.ids):
                continue
            grupo, nombre, _, _, checks = SITUACIONES[sid]
            v = [c(r["pasos"]) for c in checks] + [MC.citas_respaldadas(r["pasos"]), felicitacion_sin_cita(r["pasos"])]
            ok = all(x[0] for x in v)
            g = por.setdefault(grupo, [0, 0])
            g[0], g[1] = g[0] + ok, g[1] + 1
            if not ok:
                fallas.append(f"{clave} {nombre}: {'; '.join(x[1] for x in v if not x[0])}")
        print("\n".join(fallas))
        a, n = sum(x[0] for x in por.values()), sum(x[1] for x in por.values())
        print(f"{args.etiqueta}: {a} de {n} pasan (" + " · ".join(f"{g}: {x[0]} de {x[1]}" for g, x in por.items()) + ")")
        return
    if args.parrafos:
        medir_parrafos(args.repeticiones, args.tope, args.etiqueta)
        return
    if args.sin_contexto:
        import citas
        import flujo
        flujo.nota_de_contexto = lambda *a, **k: ""
        citas.quitar_sin_respaldo = lambda cuerpo, *a, **k: (cuerpo, [])
    ids = args.ids or list(SITUACIONES)
    resultado, lineas, por_grupo = {}, [], {}
    for sid in ids:
        grupo, nombre, falta, mensajes, checks = SITUACIONES[sid]
        for n in range(1, args.repeticiones + 1):
            if medir_flujo.gasto() > args.tope:
                print(f"tope de {args.tope} USD alcanzado: se detiene", flush=True)
                break
            pasos = MC.correr(mensajes)
            veredictos = [c(pasos) for c in checks] + [MC.citas_respaldadas(pasos), felicitacion_sin_cita(pasos)]
            ok = all(v[0] for v in veredictos)
            g = por_grupo.setdefault(grupo, [0, 0])
            g[0], g[1] = g[0] + ok, g[1] + 1
            clave = f"{sid}#{n}"
            resultado[clave] = {"grupo": grupo, "nombre": nombre, "falta": falta, "pasa": ok, "veredictos": veredictos,
                                "pasos": pasos}
            print(f"{clave} {'PASA ' if ok else 'FALLA'} [{grupo}] {nombre}: {'; '.join(v[1] for v in veredictos)}", flush=True)
            lineas.append(f"\n## {clave} · [{grupo}] {nombre} — {'pasa' if ok else 'falla'}\n\n_Qué le falta al alumno:_ {falta}\n\n"
                          f"_Comprobaciones:_ {'; '.join(v[1] for v in veredictos)}\n")
            for p in pasos:
                lineas.append(f"**Alumno:** {p['alumno'][:200]}\n_{p['politica']} · {p['segundos']} s_\n\n**EDÜKA:** {p['pluma']}\n")
    grupos = " · ".join(f"{g}: {a} de {t}" for g, (a, t) in por_grupo.items())
    total = sum(a for a, _ in por_grupo.values()), sum(t for _, t in por_grupo.values())
    resumen = f"{total[0]} de {total[1]} pasan ({grupos}) · gasto {medir_flujo.gasto():.4f} USD" + (
        " · sin la capa de contexto" if args.sin_contexto else "")
    print(resumen, flush=True)
    SALIDA.mkdir(parents=True, exist_ok=True)
    (SALIDA / f"{args.etiqueta}.json").write_text(json.dumps(resultado, ensure_ascii=False, indent=1), encoding="utf-8")
    (SALIDA / f"{args.etiqueta}.md").write_text(f"# Situaciones del alumno ({args.etiqueta})\n\n{resumen}\n" + "\n".join(lineas),
                                                encoding="utf-8")


if __name__ == "__main__":
    main()

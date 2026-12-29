#!/usr/bin/env python3
"""Tarea 07 de la versión nueva (tutor): separar el texto del alumno de lo demás, sin red.

Comprueba que de lo que Luna copió se recupera el texto tal como lo escribió el alumno (con sus espacios, saltos de
línea y errores) y dónde empieza; que si no está o no es casi igual se devuelve None; y que `oraciones` parte en
oraciones con su posición sin cortar en abreviaturas ni números.
"""
import os
import random
import time
import sys
from pathlib import Path

os.environ.setdefault("PLUMA_SIN_RED", "1")
MATERIAL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(MATERIAL))

from tutor import revisar  # noqa: E402


def _comprobar(mensaje: str, copiado: str, esperado: str) -> None:
    hallado = revisar.ubicar(mensaje, copiado)
    assert hallado is not None, (mensaje, copiado)
    assert hallado["texto"] == esperado, hallado
    assert mensaje[hallado["inicio"]:hallado["inicio"] + len(esperado)] == esperado, hallado


# --- Ejemplos de la tarea ---

def prueba_saludo_oracion_y_gracias() -> None:
    mensaje = "Hola, profe. ¿Me revisas esta oración? Ayer fuimos al parque con mis primos. Gracias."
    _comprobar(mensaje, "Ayer fuimos al parque con mis primos.", "Ayer fuimos al parque con mis primos.")


def prueba_dobles_espacios_y_saltos() -> None:
    texto = "Mis  amigos llegaron\ntarde.\n\nLuego  comimos."
    mensaje = f"Revisa mi párrafo:\n{texto}\nGracias"
    _comprobar(mensaje, "Mis amigos llegaron tarde. Luego comimos.", texto)


def prueba_luna_corrigio_una_tilde() -> None:
    mensaje = "Corrige esto: El arbol esta en el jardin."
    _comprobar(mensaje, "El árbol está en el jardín.", "El arbol esta en el jardin.")


def prueba_lo_copiado_no_esta() -> None:
    mensaje = "Hola, ¿qué es un hiato?"
    assert revisar.ubicar(mensaje, "Los niños jugaban en la plaza.") is None
    assert revisar.ubicar(mensaje, "") is None
    assert revisar.ubicar("", "Hola") is None


def prueba_abreviatura_y_numero() -> None:
    texto = "El Sr. Díaz llegó a las 3.30. Saludó."
    partes = revisar.oraciones(texto)
    assert [p["texto"] for p in partes] == ["El Sr. Díaz llegó a las 3.30.", "Saludó."], partes
    for p in partes:
        assert texto[p["inicio"]:p["fin"]] == p["texto"], p


# --- Casos difíciles propios ---

def prueba_luna_quito_tildes() -> None:
    mensaje = "Mira: Él vendrá mañana y tú también."
    _comprobar(mensaje, "El vendra manana y tu tambien.", "Él vendrá mañana y tú también.")


def prueba_comillas_curvas_y_rectas() -> None:
    mensaje = 'Revisa: Ella dijo “ya voy” y se fue.'
    _comprobar(mensaje, 'Ella dijo "ya voy" y se fue.', "Ella dijo “ya voy” y se fue.")


def prueba_comillas_al_borde_se_conservan_si_luna_las_copio() -> None:
    mensaje = 'Revisa esto: «Hola», dijo Ana.'
    _comprobar(mensaje, '"Hola", dijo Ana.', "«Hola», dijo Ana.")


def prueba_comillas_que_envuelven_no_entran() -> None:
    mensaje = 'Revisa esta: "Tengo dos casa." Gracias'
    _comprobar(mensaje, "Tengo dos casa.", "Tengo dos casa.")


def prueba_luna_cambio_una_palabra() -> None:
    mensaje = "Hola. Ayer mis hermanos fue al cine con nosotros. ¿Está bien?"
    _comprobar(mensaje, "Ayer mis hermanos fueron al cine con nosotros.",
               "Ayer mis hermanos fue al cine con nosotros.")


def prueba_luna_cambio_la_primera_palabra() -> None:
    mensaje = "Revisa: Haci que todos llegaron temprano a la reunión. Gracias"
    _comprobar(mensaje, "Así que todos llegaron temprano a la reunión.",
               "Haci que todos llegaron temprano a la reunión.")


def prueba_muy_distinto_no_se_acepta() -> None:
    mensaje = "Revisa: Ayer mis hermanos fueron al cine con nosotros."
    assert revisar.ubicar(mensaje, "Mañana mis padres irán al teatro sin nosotros.") is None
    assert revisar.ubicar(mensaje, "Ayer mis hermanos fueron al estadio a ver un partido de fútbol.") is None


def prueba_texto_dos_veces_elige_el_mas_parecido() -> None:
    mensaje = "Antes escribí: El arbol es alto. Ahora escribo: El árbol es alto. ¿Cuál va?"
    hallado = revisar.ubicar(mensaje, "El árbol es alto.")
    assert hallado == {"texto": "El árbol es alto.", "inicio": mensaje.index("El árbol")}, hallado
    hallado = revisar.ubicar(mensaje, "El arbol es alto.")
    assert hallado == {"texto": "El arbol es alto.", "inicio": mensaje.index("El arbol")}, hallado


def prueba_texto_dos_veces_igual_elige_el_primero() -> None:
    mensaje = "Tengo dos casa. Sí, escribí Tengo dos casa."
    assert revisar.ubicar(mensaje, "Tengo dos casa.") == {"texto": "Tengo dos casa.", "inicio": 0}


def prueba_sin_punto_final_luna_igual_lo_encuentra() -> None:
    mensaje = "Corrige: los niños jugaban en la plaza, gracias"
    _comprobar(mensaje, "Los niños jugaban en la plaza", "los niños jugaban en la plaza")


def prueba_luna_cambio_una_palabra_en_parrafo_largo() -> None:
    relleno = " ".join(f"Oración de relleno número {i} sin nada raro." for i in range(200))
    parrafo = "Los alumnos llego tarde porque el bus se demoró mucho en la avenida principal."
    mensaje = f"{relleno} {parrafo} {relleno}"
    _comprobar(mensaje, "Los alumnos llegaron tarde porque el bus se demoró mucho en la avenida principal.", parrafo)


def prueba_oraciones_con_preguntas_y_exclamaciones() -> None:
    texto = "¿Vienes mañana? ¡Claro que sí! Nos vemos a las 8. Chao."
    assert [p["texto"] for p in revisar.oraciones(texto)] == [
        "¿Vienes mañana?", "¡Claro que sí!", "Nos vemos a las 8.", "Chao."]


def prueba_oraciones_con_iniciales_y_cifras() -> None:
    texto = "Leí a J. K. Rowling en la pág. 12. Costó 1.500 soles, etc. y me gustó. La Dra. Ruiz también."
    assert [p["texto"] for p in revisar.oraciones(texto)] == [
        "Leí a J. K. Rowling en la pág. 12.", "Costó 1.500 soles, etc. y me gustó.", "La Dra. Ruiz también."]


def prueba_oraciones_con_comillas_y_saltos() -> None:
    texto = "Dijo: «Ya voy.» Luego salió.\n\nTítulo sin punto\nOtra línea."
    partes = revisar.oraciones(texto)
    assert [p["texto"] for p in partes] == ["Dijo: «Ya voy.»", "Luego salió.", "Título sin punto\nOtra línea."]
    assert [p["n"] for p in partes] == [1, 2, 3]
    for p in partes:
        assert texto[p["inicio"]:p["fin"]] == p["texto"], p


def prueba_oraciones_vacio() -> None:
    assert revisar.oraciones("") == []
    assert revisar.oraciones("   \n ") == []
    assert [p["texto"] for p in revisar.oraciones("  sin punto final  ")] == ["sin punto final"]


# --- Revisión R1 ---

def prueba_error_en_el_borde_entra_entero() -> None:
    _comprobar("Corrige: Hechó la basura afuera.", "Echó la basura afuera.", "Hechó la basura afuera.")
    assert revisar.ubicar("Corrige: Hechó la basura afuera.", "Echó la basura afuera.")["inicio"] == 9
    _comprobar("Revisa: Hiba a casa de mi tía.", "Iba a casa de mi tía.", "Hiba a casa de mi tía.")
    _comprobar("Revisa: Ya lo comprendistess", "Ya lo comprendistes", "Ya lo comprendistess")


def prueba_no_calza_a_media_palabra() -> None:
    mensaje = "Fui a la casa. Volví a casa."
    assert revisar.ubicar(mensaje, "a casa") == {"texto": "a casa", "inicio": mensaje.index("Volví") + 6}
    assert revisar.ubicar("Hola, la casa es bonita.", "la") == {"texto": "la", "inicio": 6}


def prueba_un_pedazo_no_vale() -> None:
    mensaje = "Revisa: Ayer fui al cine. Hoy fui al parque. Mañana iré al museo."
    assert revisar.ubicar(mensaje, "Hoy fui al cine.") is None


def prueba_borde_distinto_no_se_cuela() -> None:
    mensaje = "Revisa: el perro come carne y duerme mucho en la tarde"
    hallado = revisar.ubicar(mensaje, "Hola profe: el perro come carne y duerme mucho en la tarde")
    assert hallado is None or not hallado["texto"].startswith("Revisa"), hallado
    _comprobar("Mis amigos llegaron tarde a la fiesta de ayer en la noche.", "Mis amigos llegaron tarde a la fiesta.",
               "Mis amigos llegaron tarde a la fiesta")


def prueba_luna_separo_una_palabra_junta() -> None:
    _comprobar("Él dijo sinembargo que vendría.", "Él dijo sin embargo que vendría.", "Él dijo sinembargo que vendría.")


def _tarda(funcion, tope: float) -> None:
    antes = time.perf_counter()
    funcion()
    tardo = time.perf_counter() - antes
    assert tardo < tope, (funcion, tardo)


def prueba_tiempo_texto_largo_con_palabra_cambiada() -> None:
    r = random.Random(2)
    palabras = "el la de que y a en un se no por con su para como le lo todo pero más casa perro niño".split()
    texto = ""
    while len(texto) < 6000:
        texto += " ".join(r.choice(palabras) for _ in range(9)).capitalize() + ". "
    texto = texto.strip()
    mensaje = f"Hola profe, revisa: {texto} Gracias."
    copiado = texto.replace(" casa ", " casas ", 3)
    _tarda(lambda: _comprobar(mensaje, copiado, texto), 0.3)


def prueba_tiempo_textos_repetidos() -> None:
    _tarda(lambda: revisar.ubicar(" ".join(["ja"] * 3000), " ".join(["ja"] * 1500)), 1.0)
    _tarda(lambda: revisar.ubicar("Ja" * 3000, "ja" * 2999), 1.0)
    _tarda(lambda: revisar.ubicar(" ".join(["la"] * 3000), " ".join(["la"] * 700 + ["lo"] + ["la"] * 700)), 1.0)


def prueba_tiempo_oraciones_largas() -> None:
    _tarda(lambda: revisar.oraciones("Hola. " * 35000), 1.0)
    _tarda(lambda: revisar.oraciones("a. " * 70000), 1.0)


def _partes(texto: str) -> list[str]:
    return [p["texto"] for p in revisar.oraciones(texto)]


def prueba_cortes_de_la_revision() -> None:
    assert _partes("Viajamos a EE. UU. en julio. Fue lindo.") == ["Viajamos a EE. UU. en julio.", "Fue lindo."]
    assert _partes("Viajó a EE. UU. El viaje fue largo.") == ["Viajó a EE. UU.", "El viaje fue largo."]
    assert _partes("Lista:\n1. Pan\n2. Leche") == ["Lista:\n1. Pan\n2. Leche"]
    assert _partes("—¿Qué hora es? —preguntó Juan.") == ["—¿Qué hora es? —preguntó Juan."]
    assert _partes("Llegó a las 3 p. m. Luego salió.") == ["Llegó a las 3 p. m.", "Luego salió."]
    assert _partes("Compré pan, leche, etc. Luego volví.") == ["Compré pan, leche, etc.", "Luego volví."]
    # Ante minúscula no se corta, aunque el alumno haya puesto punto: queda junta a propósito.
    assert _partes("Fui al cine. vi una película.") == ["Fui al cine. vi una película."]


if __name__ == "__main__":
    pruebas = [v for k, v in sorted(globals().items()) if k.startswith("prueba_")]
    for prueba in pruebas:
        prueba()
        print("ok", prueba.__name__)
    print(f"{len(pruebas)} pruebas de la tarea 07")

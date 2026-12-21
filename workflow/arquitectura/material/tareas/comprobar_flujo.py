"""El streaming muestra lo mismo que se guarda y no deja ver marcadores ni etiquetas internas. Sin red."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config as _config_flujo  # noqa: E402
_config_flujo.FLUJO = "main"  # Prueba el camino de main; el flujo nuevo está en comprobar_flujo_nuevo.py.

import responder_pluma as r
import servidor_pluma

PASAJES = [
    {"page": 5, "title": "Oración simple", "text": "…", "score": 0.8},
    {"page": 90, "title": "Ejemplos", "text": "…", "score": 0.75},
]


def prep(politica: str = "explicar", ultimo: str = "¿Qué es una oración simple?") -> dict:
    return {"rae": "", "politica": politica, "contenidos": [], "usados": PASAJES, "ultimo": ultimo}


def correr(trozos: list, politica: str = "explicar", ultimo: str = "¿Qué es una oración simple?") -> tuple[list[str], dict]:
    r.pasajes_del_hilo = lambda messages: PASAJES
    r.preparar = lambda messages, pasajes, *a, **k: prep(politica, ultimo)
    r.pedir_flujo = lambda body: iter(trozos)
    r.hablar = lambda *a, **k: "".join(t.get("text", "") for t in trozos)
    eventos = list(r.fluir({"messages": [{"role": "user", "content": ultimo}]}))
    partes = [e["texto"] for e in eventos if e["tipo"] in ("trozo", "reemplazo")]
    fin = eventos[-1]
    assert fin["tipo"] == "fin"
    # Como el cliente: el trozo se suma y el reemplazo borra lo mostrado.
    pantalla = ""
    for e in eventos:
        if e["tipo"] == "trozo":
            pantalla += e["texto"]
        elif e["tipo"] == "reemplazo":
            pantalla = e["texto"]
    assert pantalla == fin["texto"], "lo mostrado no coincide con lo guardado"
    for parte in partes:
        assert "[P" not in parte and "SIN_SOPORTE" not in parte, parte
        assert "Política de este turno" not in parte, parte
    return partes, fin


def prueba_e3_trozos_abiertos() -> None:
    """E3 (b): trozos que terminan en «*», «[P» o markdown sin cerrar: lo mostrado = lo guardado."""
    texto = "Sí colocaste bien las tildes en *experimentación*, *número*, *están* y *crías* [P1]. **Bien hecho** por eso."
    cortes = [texto[: texto.index("y *") + 3], texto[texto.index("y *") + 3 : texto.index("[P1") + 2], texto[texto.index("[P1") + 2 :]]
    partes, fin = correr([{"text": c} for c in cortes] + [{"fin": "STOP"}])
    assert "*crías*" in fin["texto"] and "(p. 5)" in fin["texto"], fin["texto"]


def prueba_e3_max_tokens() -> None:
    """E3 (a): si el modelo se corta (MAX_TOKENS), el alumno lo sabe y queda registrado."""
    cortado = "¡No te preocupes! Revisando tu párrafo, sí colocaste bien las tildes en *experimentación*, *número*, *están* y *"
    partes, fin = correr([{"text": cortado}, {"fin": "MAX_TOKENS", "uso": {"thoughtsTokenCount": 1950}}])
    assert fin.get("estado") == "cortado"
    assert fin.get("fin_modelo") == "MAX_TOKENS"
    assert r.AVISO_CORTE in fin["texto"], fin["texto"]
    # Tope de salida con espacio para el razonamiento (en Gemini 3 cuenta dentro de maxOutputTokens).
    assert r.config_chat(0.3)["maxOutputTokens"] >= 8192


def prueba_sin_soporte_a_media_frase() -> None:
    """El modelo empieza a explicar y marca [SIN_SOPORTE] a media frase (5/12, «estadísticas bayesianas»).

    Antes quedaba «…lleva tilde en la» en pantalla y en el historial, seguido de la frase fija.
    Ahora el mensaje entero se reemplaza por la frase fija.
    """
    texto = (
        "¡Hola! Qué buena pregunta. Antes de pasar a la explicación, ten en cuenta que la palabra "
        "«estadísticas» lleva tilde en la sílaba «dís». [SIN_SOPORTE] Las estadísticas bayesianas no están."
    )
    corte = texto.index("en la") + len("en la")
    partes, fin = correr([{"text": texto[:corte]}, {"text": texto[corte:]}, {"fin": "STOP"}])
    # El filtro de salida (T13) retiene los últimos caracteres: lo mostrado es un prefijo de lo que llegó.
    assert len(partes) == 2 and texto.startswith(partes[0]), partes
    assert fin["texto"].startswith(r.FRASE_SIN_SOPORTE), fin["texto"]
    assert "lleva tilde" not in fin["texto"], fin["texto"]


PRUEBAS_DOCENTE = [prueba_e3_trozos_abiertos, prueba_e3_max_tokens, prueba_sin_soporte_a_media_frase]


def main() -> None:
    for prueba in PRUEBAS_DOCENTE:
        prueba()
    texto = (
        "Política de este turno: explicar.\n"
        "Una oración simple tiene un solo verbo conjugado [P1]. "
        "Por ejemplo: José llegó temprano [P2].\n"
        # Más largo que lo que retiene el filtro de salida (T13), para que se vean trozos antes del final.
        "Fíjate en que «llegó» es el único verbo conjugado de la oración, así que tiene un solo predicado. "
        "Ahora prueba tú con otra oración del manual y dime cuántos verbos conjugados encuentras.\n"
        "¿Quieres un reto?"
    )
    trozos = [{"text": texto[i : i + 7]} for i in range(0, len(texto), 7)]
    trozos.append({"fin": "STOP"})
    partes, fin = correr(trozos)
    assert fin["estado"] == "ok"
    assert len(partes) > 3, f"no hubo streaming: {len(partes)} trozos"
    assert "(p. 5)" in fin["texto"] and "(p. 90)" in fin["texto"]
    assert fin["texto"].endswith("Fuente: material del curso (p. 5, p. 90).")

    # Solo la etiqueta: el alumno recibe una frase, nunca «pista» a medias.
    partes, fin = correr([{"text": "Pista"}, {"fin": "STOP"}])
    assert len(partes) == 1 and "Pista" not in fin["texto"]

    # Sin soporte: frase fija del servidor, sin streaming del modelo.
    partes, fin = correr([{"text": "Algo sobre fotosíntesis"}], politica="no_tengo_soporte")
    assert fin["texto"].startswith(r.FRASE_SIN_SOPORTE)

    # El modelo marca [SIN_SOPORTE] al inicio: no se adelanta nada.
    partes, fin = correr([{"text": "[SIN_SOPORTE] No aparece en el material, " * 3}, {"fin": "STOP"}])
    assert len(partes) == 1 and fin["texto"].startswith(r.FRASE_SIN_SOPORTE)

    # Llamada a herramienta (quiz): manda el resultado del quiz.
    r.quiz.ejecutar = lambda nombre, args, pasajes, gen: "Pregunta 1 de 5: ..."
    partes, fin = correr([{"functionCall": {"name": "hacer_quiz", "args": {}}}, {"fin": "STOP"}], ultimo="Quiero practicar")
    assert fin["texto"].startswith("Pregunta 1 de 5")

    # EOF del modelo sin finishReason: no es un cierre de éxito.
    r.pedir_flujo = lambda body: iter([{"text": "La tilde diacrítica distingue palabras que se escriben igual en el curso."}])
    eventos = list(r.fluir({"messages": [{"role": "user", "content": "¿Qué es la tilde diacrítica?"}]}))
    assert eventos[-1]["tipo"] == "fin" and eventos[-1]["estado"] == "cortado", eventos[-1]
    assert sum(1 for e in eventos if e["tipo"] == "fin") == 1

    def pedir_roto(body):
        del body
        # Más largo que lo retenido por el filtro de salida (T13): algo ya salió cuando se corta.
        yield {"text": "La tilde diacrítica distingue palabras que de otro modo se escribirían igual, como «él» "
                       "y «el» o «tú» y «tu». Fíjate en la función de cada una dentro de la oración."}
        yield {"text": " Sigue."}
        raise RuntimeError("sse")

    r.pedir_flujo = pedir_roto
    eventos = list(r.fluir({"messages": [{"role": "user", "content": "¿Qué es la tilde diacrítica?"}]}))
    fines = [e for e in eventos if e["tipo"] == "fin"]
    assert len(fines) == 1 and fines[0]["estado"] == "error", eventos
    assert any(e["tipo"] == "trozo" for e in eventos)

    escritos: list[dict] = []

    def roto():
        yield {"tipo": "trozo", "texto": "hola"}
        raise RuntimeError("corte")

    servidor_pluma.volcar_ndjson(escritos.append, roto())
    assert escritos[0]["tipo"] == "trozo"
    assert escritos[-1] == {"tipo": "fin", "estado": "error"}
    assert sum(1 for evento in escritos if evento.get("tipo") == "fin") == 1

    def antes():
        raise RuntimeError("antes")
        yield {"tipo": "trozo", "texto": "no"}

    try:
        servidor_pluma.volcar_ndjson([].append, antes())
        raise AssertionError("el fallo previo al primer evento no debe volverse NDJSON")
    except RuntimeError as exc:
        assert str(exc) == "antes"

    print(f"flujo: {7 + len(PRUEBAS_DOCENTE)} casos, lo mostrado = lo guardado")


if __name__ == "__main__":
    main()

"""El streaming muestra lo mismo que se guarda y no deja ver marcadores ni etiquetas internas. Sin red."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import responder_pluma as r

PASAJES = [
    {"page": 5, "title": "Oración simple", "text": "…", "score": 0.8},
    {"page": 90, "title": "Ejemplos", "text": "…", "score": 0.75},
]


def prep(politica: str = "explicar", ultimo: str = "¿Qué es una oración simple?") -> dict:
    return {"rae": "", "politica": politica, "contenidos": [], "usados": PASAJES, "ultimo": ultimo}


def correr(trozos: list, politica: str = "explicar", ultimo: str = "¿Qué es una oración simple?") -> tuple[list[str], dict]:
    r.pasajes_del_hilo = lambda messages: PASAJES
    r.preparar = lambda messages, pasajes: prep(politica, ultimo)
    r.pedir_flujo = lambda body: iter(trozos)
    r.hablar = lambda *a, **k: "".join(t.get("text", "") for t in trozos)
    eventos = list(r.fluir({"messages": [{"role": "user", "content": ultimo}]}))
    partes = [e["texto"] for e in eventos if e["tipo"] == "trozo"]
    fin = eventos[-1]
    assert fin["tipo"] == "fin"
    assert "".join(partes) == fin["texto"], "lo mostrado no coincide con lo guardado"
    for parte in partes:
        assert "[P" not in parte and "SIN_SOPORTE" not in parte, parte
        assert "Política de este turno" not in parte, parte
    return partes, fin


def main() -> None:
    texto = (
        "Política de este turno: explicar.\n"
        "Una oración simple tiene un solo verbo conjugado [P1]. "
        "Por ejemplo: José llegó temprano [P2].\n"
        "¿Quieres un reto?"
    )
    trozos = [{"text": texto[i : i + 7]} for i in range(0, len(texto), 7)]
    partes, fin = correr(trozos)
    assert len(partes) > 3, f"no hubo streaming: {len(partes)} trozos"
    assert "(p. 5)" in fin["texto"] and "(p. 90)" in fin["texto"]
    assert fin["texto"].endswith("Fuente: material del curso (p. 5, p. 90).")

    # Solo la etiqueta: el alumno recibe una frase, nunca «pista» a medias.
    partes, fin = correr([{"text": "Pista"}])
    assert len(partes) == 1 and "Pista" not in fin["texto"]

    # Sin soporte: frase fija del servidor, sin streaming del modelo.
    partes, fin = correr([{"text": "Algo sobre fotosíntesis"}], politica="no_tengo_soporte")
    assert fin["texto"].startswith(r.FRASE_SIN_SOPORTE)

    # El modelo marca [SIN_SOPORTE] al inicio: no se adelanta nada.
    partes, fin = correr([{"text": "[SIN_SOPORTE] No aparece en el material, " * 3}])
    assert len(partes) == 1 and fin["texto"].startswith(r.FRASE_SIN_SOPORTE)

    # Llamada a herramienta (quiz): manda el resultado del quiz.
    r.quiz.ejecutar = lambda nombre, args, pasajes, gen: "Pregunta 1 de 5: ..."
    partes, fin = correr([{"functionCall": {"name": "hacer_quiz", "args": {}}}], ultimo="Quiero practicar")
    assert fin["texto"].startswith("Pregunta 1 de 5")

    print("flujo: 5 casos, lo mostrado = lo guardado")


if __name__ == "__main__":
    main()

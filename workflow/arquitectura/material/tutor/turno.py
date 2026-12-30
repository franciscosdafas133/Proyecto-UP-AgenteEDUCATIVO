"""Entrada de la versión nueva: usa(data) decide si atiende el turno y fluir(data) emite el trozo y el fin.

Contrato con la página en PLAN/2-CONTRATOS.md. Luna conversa, busca en el manual y trabaja un texto (cerebro); la
fecha del turno (calendario_curso.fecha_del_turno) dice qué se puede corregir. Un archivo adjunto se lee
(archivo.leer) y su texto va a Luna como del alumno, por el mismo proceso que un texto pegado (tarea 20); si no se pudo
leer, Luna lo dice y la mesa queda igual. El archivo no se guarda. Si la IA o el manual fallan, el alumno recibe una respuesta corta
y honesta, sin contenido inventado, y la mesa queda como estaba, con su inicio en `antes` (como todo turno). Al
regenerar, la página manda `tutor_antes` (la mesa del inicio del turno que se regenera, porque la guardada ya lo
contó): se parte de ahí y no se devuelve aparte.

Tarea 21: el turno tiene TURNO_S segundos (modelo.turno); cada llamada a la IA usa a lo más lo que queda. Si una
herramienta falla, Luna lo sabe y lo dice; si Luna no responde ni al segundo intento, sale FRASE_FALLO con la mesa del
inicio (no cuenta una ayuda que el alumno no recibió).
"""
from __future__ import annotations

import time

import calendario_curso
import config
import quiz
from tutor import archivo, cerebro, mesa, modelo, traza

TURNO_S = modelo.TURNO_S
FRASE_FALLO = "Perdona, tuve un problema técnico y no pude responderte esta vez. ¿Me lo escribes de nuevo en un momento?"


def usa(data: dict) -> bool:
    """Verdadero con PLUMA_FLUJO=tutor, también con archivos. Un quiz de chat en curso sigue por el camino de siempre."""
    if config.FLUJO != "tutor":
        return False
    if "prueba" in data:
        quiz.fijar_estado(data.get("prueba"))
    return not quiz.en_curso()


def _responder(data: dict, abierta: dict, anotar) -> tuple[str, list[dict], str, dict]:
    """(texto de Luna, páginas de este turno, política, mesa nueva)."""
    leido = archivo.leer(data.get("adjunto"))
    if leido is not None:
        anotar.paso("archivo", {"foto": leido["foto"], "cortado": leido["cortado"], "avisos": leido["avisos"]},
                    f"{len(leido['texto'])} letras" if leido["texto"] else "no se pudo leer")
    else:   # el archivo de un trabajo que sigue en la mesa vuelve a estar a mano (revisión R1)
        leido = archivo.de_la_mesa(abierta)
    try:
        hecho = cerebro.conversar(data.get("messages"), abierta, anotar, calendario_curso.fecha_del_turno(data), leido)
    except cerebro.FALLOS as exc:
        anotar.paso("fallo", None, type(exc).__name__)
        return FRASE_FALLO, [], "conversar", mesa.recordar_antes(abierta)
    return (hecho.texto, cerebro.paginas(hecho.busquedas, hecho.trabajadas),
            cerebro.politica(hecho.busquedas, hecho.politicas), cerebro.anotar_explicado(hecho.mesa, hecho.busquedas))


def _mesa_de(prueba: dict) -> dict:
    """La mesa de la que parte el turno: la de `tutor_antes` si se regenera; si no, la guardada."""
    if "tutor_antes" not in prueba:
        return mesa.abrir(prueba.get("tutor"))
    antes = prueba["tutor_antes"] if isinstance(prueba["tutor_antes"], dict) else {}
    return mesa.abrir({**mesa.vacia(), **{k: antes[k] for k in ("abierto", "pausa", "explicado", "retos_vistos",
                                                                 "antes") if k in antes}})


def _ficha(p: dict) -> dict:
    return {"passage_id": p["id"], "page": p["pagina"], "title": p["titulo"]}


def fluir(data: dict):
    inicio, anotar = time.perf_counter(), traza.Turno(data.get("messages") or [])
    prueba = data.get("prueba") if isinstance(data.get("prueba"), dict) else {}
    abierta = _mesa_de(prueba)
    prueba = {k: v for k, v in prueba.items() if k != "tutor_antes"}
    with modelo.turno(TURNO_S):
        respuesta, halladas, politica, nueva = _responder(data, abierta, anotar)
    texto = respuesta + "\n\n" + cerebro.fuente(halladas)
    yield {"tipo": "trozo", "texto": texto}
    anotar.cerrar(texto)
    # Hoy todo lo recuperado se envía y va en la Fuente; citados sale de las mismas páginas que la línea Fuente.
    fichas = [_ficha(p) for p in halladas]
    yield {"tipo": "fin", "estado": "ok", "texto": texto,
           "pasajes": [{"page": p["pagina"], "title": p["titulo"]} for p in halladas],
           "latencia_ms": int((time.perf_counter() - inicio) * 1000), "politica": politica,
           "traza_pasajes": {"recuperados": fichas, "enviados": list(fichas), "citados": list(fichas)},
           "prueba": {**prueba, "tutor": mesa.guardar(nueva)}}

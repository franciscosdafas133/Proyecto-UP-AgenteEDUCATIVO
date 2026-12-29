"""Doble del revisor para las pruebas sin red (T30).

Las pruebas simulan `agente.revela_solucion` (solo la solución). La guardia ahora llama a `agente.revisar`, que mira
también el método. Este adaptador arma `revisar` con la simulación vigente (la busca en cada llamada, así una prueba
puede cambiarla a mitad) y da el método por bueno. Solo se usa donde `revela_solucion` está simulada: con la real,
`revela_solucion` llama a `revisar` y el adaptador daría una vuelta infinita.
"""
from __future__ import annotations


def adaptador(agente):
    def revisar(tarea, texto, clave, pregunta="", metodo=None):
        revela, que = agente.revela_solucion(tarea, texto, clave, pregunta)
        return {"revela": revela, "que": que or "", "metodo_ok": True, "falla": ""}
    return revisar

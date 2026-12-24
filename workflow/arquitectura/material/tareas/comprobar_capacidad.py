"""Las colas internas del tutor aguantan los cupos de la página. Sin red.

1. La página y el tutor leen los mismos cupos, con los mismos valores por defecto.
2. Cada grupo de hilos atiende a la vez todo lo que su cupo deja entrar.
3. Las detecciones de errores avanzan aunque el grupo que las pide esté lleno.
4. servidor_pluma.py deja esperando muchas más de 5 conexiones.
"""
from __future__ import annotations

import os
import re
import signal
import socket
import subprocess
import sys
import threading
import unittest
from pathlib import Path

CUPOS = ("PLUMA_CUPO_CHAT", "PLUMA_CUPO_PRACTICA")
for _nombre in CUPOS:
    os.environ.pop(_nombre, None)
os.environ["PLUMA_SIN_RED"] = "1"
MATERIAL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MATERIAL))

import agente  # noqa: E402
import config  # noqa: E402
import entender  # noqa: E402
import juez  # noqa: E402
import responder_pluma as RP  # noqa: E402
import socratico  # noqa: E402

# Lo que un turno pide a la vez a cada grupo, por su cupo. Al responder un ejercicio, _revisor lleva el juez y las tildes.
GRUPOS = {
    "_revisor": (RP._revisor, 2 * config.CUPO_CHAT),
    "_detector": (RP._detector, agente.DETECCIONES * config.CUPO_CHAT),
    "_comprensor": (RP._comprensor, config.CUPO_CHAT),
    "juez": (juez._pool, config.CUPO_CHAT),
    "entender": (entender._pool, config.CUPO_CHAT),
    "socratico": (socratico._hilos, config.CUPO_PRACTICA),
}
ESPERA_S = 10


class Capacidad(unittest.TestCase):
    def test_la_pagina_y_el_tutor_tienen_los_mismos_cupos(self):
        fuente = (MATERIAL.parents[2] / "chat-ia" / "lib" / "semaforo.ts").read_text(encoding="utf-8")
        pagina = {n: int(v) for n, v in re.findall(r"(PLUMA_CUPO_\w+): (\d+)", fuente)}
        self.assertEqual(pagina, {"PLUMA_CUPO_CHAT": config.CUPO_CHAT, "PLUMA_CUPO_PRACTICA": config.CUPO_PRACTICA})
        self.assertGreaterEqual(min(pagina.values()), 30)
        print(f"Cupos iguales en la página y el tutor: {pagina}")

    def test_las_variables_cambian_los_cupos_y_los_grupos(self):
        codigo = ("import config, juez, socratico; "
                  "print(config.CUPO_CHAT, config.CUPO_PRACTICA, juez._pool._max_workers, socratico._hilos._max_workers)")

        def con(chat: str, practica: str) -> list[int]:
            entorno = {**os.environ, "PLUMA_CUPO_CHAT": chat, "PLUMA_CUPO_PRACTICA": practica}
            salida = subprocess.run([sys.executable, "-c", codigo], cwd=MATERIAL, env=entorno, capture_output=True, text=True, timeout=60)
            return [int(n) for n in salida.stdout.split()]

        chat, practica, hilos_chat, hilos_practica = con("70", "55")
        self.assertEqual((chat, practica), (70, 55))
        self.assertGreaterEqual(hilos_chat, 70)
        self.assertGreaterEqual(hilos_practica, 55)
        # Un valor que no es un número de 1 a 9999 no apaga el servicio: valen los de siempre.
        self.assertEqual(con("0", "muchos")[:2], [config.CUPO_CHAT, config.CUPO_PRACTICA])

    def test_cada_grupo_atiende_su_cupo_a_la_vez(self):
        for nombre, (grupo, tareas) in GRUPOS.items():
            with self.subTest(grupo=nombre):
                # La barrera solo se abre si todas las tareas están corriendo al mismo tiempo.
                barrera = threading.Barrier(tareas)
                futuros = [grupo.submit(barrera.wait, ESPERA_S) for _ in range(tareas)]
                fallos = [f for f in futuros if f.exception(timeout=ESPERA_S * 2)]
                self.assertEqual(len(fallos), 0, f"{nombre} no atiende {tareas} tareas a la vez")
                print(f"{nombre}: {tareas} tareas a la vez")

    def test_las_detecciones_no_esperan_al_grupo_que_las_pide(self):
        suelta = threading.Event()
        ocupados = [RP._revisor.submit(suelta.wait, ESPERA_S * 3) for _ in range(RP._revisor._max_workers)]
        original, llamadas = RP.generar_revision, []

        def simulado(sistema: str, usuario: str, esquema=None) -> str:
            llamadas.append(usuario)
            return '{"errores": []}'

        RP.generar_revision = simulado
        resultado: list = []
        hilo = threading.Thread(target=lambda: resultado.append(agente.errores_del_caso("El arbol creció")), daemon=True)
        try:
            hilo.start()
            hilo.join(ESPERA_S)
            self.assertEqual(resultado, [[]], "la detección se quedó esperando un hilo de _revisor")
        finally:
            suelta.set()
            hilo.join(ESPERA_S)
            RP.generar_revision = original
            for futuro in ocupados:
                futuro.result(timeout=ESPERA_S)
        self.assertEqual(len(llamadas), agente.DETECCIONES)
        print("Con _revisor lleno, las detecciones terminan")

    @unittest.skipUnless(hasattr(signal, "SIGSTOP"), "necesita pausar el proceso (Mac o Linux)")
    def test_el_servidor_deja_esperando_mas_de_cinco_conexiones(self):
        # En pausa no acepta a nadie: lo que entra es lo que el sistema le guarda en la cola.
        total = config.CUPO_CHAT + config.CUPO_PRACTICA
        servidor = subprocess.Popen([sys.executable, str(MATERIAL / "servidor_pluma.py")], cwd=MATERIAL,
                                    env={**os.environ, "PLUMA_PUERTO": "0"}, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        abiertas = []
        try:
            puerto = int(servidor.stdout.readline().split()[1])
            servidor.send_signal(signal.SIGSTOP)
            try:
                for _ in range(total):
                    abiertas.append(socket.create_connection(("127.0.0.1", puerto), timeout=1))
            except OSError:
                pass
            self.assertEqual(len(abiertas), total, "conexiones que quedaron en espera")
            print(f"servidor_pluma.py: {total} conexiones en espera")
        finally:
            for conexion in abiertas:
                conexion.close()
            servidor.kill()
            servidor.wait(timeout=ESPERA_S)
            servidor.stdout.close()


if __name__ == "__main__":
    unittest.main(verbosity=1)

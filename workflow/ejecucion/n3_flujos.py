#!/usr/bin/env python3
"""N3 · flujo completo en la app local: repite los guiones de la docente (4/12) y toma capturas.

    (en chat-ia) npm run dev            # PLUMA_SERVIDOR=1 en .env.local
    python workflow/ejecucion/n3_flujos.py [G1 G2 G3 G4 H S]

Inicia sesión con la cuenta de prueba (PRUEBA_ALUMNO_* de .env.produccion; no se imprimen).
Ventana de 1366×768, como la de la docente. Capturas y textos en workflow/ejecucion/capturas-2026-12-04/.
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

REPO = Path(__file__).resolve().parents[2]
EVAL = REPO / "workflow" / "arquitectura" / "material" / "extraido" / "eval"
SALIDA = REPO / "workflow" / "ejecucion" / "capturas-2026-12-04"
URL = os.environ.get("PLUMA_URL", "http://localhost:3000")
PARRAFO = (EVAL / "parrafo-real-01.txt").read_text(encoding="utf-8").strip()


def credenciales() -> tuple[str, str]:
    valores = {}
    for linea in (REPO / ".env.produccion").read_text(encoding="utf-8").splitlines():
        if "=" in linea and not linea.startswith("#"):
            clave, valor = linea.split("=", 1)
            valores[clave.strip()] = valor.strip().strip('"').strip("'")
    return valores["PRUEBA_ALUMNO_EMAIL"], valores["PRUEBA_ALUMNO_PASS"]


def entrar(page: Page) -> None:
    correo, clave = credenciales()
    page.goto(f"{URL}/login")
    page.fill("#correo", correo)
    page.fill("#clave", clave)
    page.click("button[type=submit]")
    page.wait_for_url(lambda u: "/login" not in u, timeout=60000)
    page.wait_for_selector('[aria-label="Mensaje para EDÜKA"]', timeout=60000)


def captura(page: Page, nombre: str) -> str:
    ruta = SALIDA / f"{nombre}.png"
    page.screenshot(path=str(ruta))
    return ruta.name


def visible_sin_scroll(page: Page, selector: str) -> bool:
    caja = page.locator(selector).last.bounding_box()
    return bool(caja) and caja["y"] >= 0 and caja["y"] + caja["height"] <= page.viewport_size["height"]


def enviar(page: Page, texto: str) -> str:
    antes = page.locator(".prose-chat").count()
    page.fill('[aria-label="Mensaje para EDÜKA"]', texto)
    page.click('[aria-label="Enviar"]')
    page.wait_for_function(f"document.querySelectorAll('.prose-chat').length > {antes}", timeout=120000)
    time.sleep(1)
    page.wait_for_selector('[aria-label="Detener"]', state="detached", timeout=180000)
    time.sleep(0.5)
    return page.locator(".prose-chat").last.inner_text()


def nueva(page: Page) -> None:
    page.click("text=Nueva conversación")
    page.wait_for_selector('[aria-label="Mensaje para EDÜKA"]')


def chat(page: Page, nombre: str, mensajes: list[str]) -> dict:
    nueva(page)
    pasos = []
    for i, texto in enumerate(mensajes, start=1):
        respuesta = enviar(page, texto)
        pasos.append({"alumno": texto[:80], "pluma": respuesta, "captura": captura(page, f"{nombre}-{i}")})
        print(f"[{nombre} {i}] {respuesta[:140]!r}", flush=True)
    return {"guion": nombre, "pasos": pasos}


def practica(page: Page, nombre: str, tema: str, acciones: list[tuple[str, str]]) -> dict:
    page.click('button:has-text("Practicar")')
    page.click(f'.practica-temas button:has-text("{tema}")')
    page.wait_for_selector("#practica-pregunta", timeout=120000)
    pasos = [{"accion": "iniciar", "pregunta": page.inner_text("#practica-pregunta"), "captura": captura(page, f"{nombre}-0")}]
    for i, (accion, texto) in enumerate(acciones, start=1):
        antes = page.inner_text(".practica-tarjeta")
        if accion == "responder":
            page.fill("#practica-texto", texto)
            page.click('.practica-acciones button:has-text("Responder")')
        else:
            page.click(f'.practica-acciones button:has-text("{accion}")')
        page.wait_for_function(
            "(antes) => { const t = document.querySelector('.practica-tarjeta')?.innerText ?? '';"
            " return t !== antes && !t.includes('Revisando…') && !document.querySelector('.practica-acciones button:disabled:not([data-x])')?.innerText?.includes('…'); }",
            arg=antes, timeout=90000
        )
        time.sleep(1.2)
        mensajes = page.locator(".practica-msg").all_inner_texts()
        paso = {"accion": accion, "texto": texto, "mensajes": mensajes, "captura": captura(page, f"{nombre}-{i}")}
        if page.locator(".practica-caja").count():
            paso["caja"] = page.locator(".practica-caja").last.inner_text()
            paso["caja_sin_scroll"] = visible_sin_scroll(page, ".practica-caja")
        if mensajes:
            paso["mensaje_sin_scroll"] = visible_sin_scroll(page, ".practica-msg")
        pasos.append(paso)
        print(f"[{nombre} {i}] {accion}: {mensajes} caja={paso.get('caja', '')[:80]!r}", flush=True)
    page.click('.practica-cab button:has-text("Salir")')
    return {"guion": nombre, "pasos": pasos}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    pedidos = set(sys.argv[1:]) or {"G1", "G2", "G3", "G4", "H", "S"}
    SALIDA.mkdir(parents=True, exist_ok=True)
    resultados = []
    with sync_playwright() as p:
        navegador = p.chromium.launch()
        page = navegador.new_page(viewport={"width": 1366, "height": 768})
        entrar(page)
        if "G2" in pedidos:
            resultados.append(practica(page, "G2", "Correo electrónico formal", [("Pedir ayuda", ""), ("Pedir ayuda", ""), ("No sé", "")]))
        if "G3" in pedidos:
            resultados.append(practica(page, "G3", "Adverbio", [("responder", "debe decir medio pelada"), ("responder", "porque es invariable")]))
            resultados.append(practica(page, "G3b", "Adverbio", [("responder", "debe decir medio pelada"), ("No sé", "")]))
        if "G1" in pedidos:
            resultados.append(chat(page, "G1", ["¿Puedes corregir mi párrafo?", PARRAFO, "Hemos visto párrafo analizante y acentuación", "no las veo", "no entiendo"]))
        if "G4" in pedidos:
            resultados.append(chat(page, "G4", ["quiero practicar normativa", "Dame un reto de nivel 3 con el verbo entretener en pretérito indefinido.",
                                                "Nosotros nos entretuvimos toda la tarde con el ultimo capitulo"]))
        if "H" in pedidos:
            resultados.append(chat(page, "H", ["¿Cuál es el sujeto de «Los niños juegan»?"]))
        if "S" in pedidos:
            resultados.append(chat(page, "S", ["gracias"]))
        navegador.close()
    destino = SALIDA / f"n3-{'-'.join(sorted(pedidos))}.json"
    destino.write_text(json.dumps(resultados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(destino.relative_to(REPO))


if __name__ == "__main__":
    main()

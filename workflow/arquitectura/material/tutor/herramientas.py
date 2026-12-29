"""Las herramientas que Luna puede pedir: su definición y su ejecución. Contrato en PLAN/2-CONTRATOS.md («Herramientas»).

Hoy solo existe buscar_manual. Cada herramienta se describe por lo que hace, no por frases que la activen. Lo que
vuelve a Luna sigue la forma del contrato; lo demás (páginas completas, si hubo búsqueda) queda para el código.
"""
from __future__ import annotations

from dataclasses import dataclass

from tutor import manual

BUSCAR_MANUAL = {
    "type": "function",
    "name": "buscar_manual",
    "description": ("Busca en el manual del curso las páginas que tratan una duda y devuelve su página, título y "
                    "texto. Si el manual no trata esa duda, devuelve {\"encontrado\": false}."),
    "parameters": {
        "type": "object",
        "properties": {"duda": {"type": "string", "description": (
            "La duda completa y clara, escrita para que se entienda sola, sin depender de la conversación.")}},
        "required": ["duda"],
        "additionalProperties": False,
    },
    "strict": True,
}
DEFINICIONES = [BUSCAR_MANUAL]
FALLOS = (manual.IndiceCaido,)   # una herramienta que no puede trabajar: el turno no puede seguir con honestidad


@dataclass
class Hecho:
    """Lo que hizo una herramienta: `para_luna` va como resultado; `busqueda` solo si se buscó en el manual."""
    para_luna: object
    busqueda: dict | None = None   # {"duda", "encontrado", "paginas": [páginas completas de manual.buscar]}


def ofrecer() -> list[dict]:
    return [dict(d) for d in DEFINICIONES]


def _buscar_manual(args: dict) -> Hecho:
    duda = args.get("duda")
    if not isinstance(duda, str) or not duda.strip():
        return Hecho({"aviso": "Falta «duda»: escribe la duda completa y clara."})
    duda = duda.strip()
    hallado = manual.buscar(duda)   # IndiceCaido sube: no se puede decir que el manual no lo trata
    if not hallado.get("encontrado") or not hallado.get("paginas"):
        return Hecho({"encontrado": False}, {"duda": duda, "encontrado": False, "paginas": []})
    paginas = hallado["paginas"]
    return Hecho([{"pagina": p["pagina"], "titulo": p["titulo"], "texto": p["texto"]} for p in paginas],
                 {"duda": duda, "encontrado": True, "paginas": paginas})


EJECUTAR = {"buscar_manual": _buscar_manual}


def ejecutar(nombre: str, args: dict) -> Hecho:
    """Ejecuta la herramienta pedida. Una que no existe devuelve un aviso a Luna, sin fallar."""
    if nombre not in EJECUTAR:
        return Hecho({"aviso": f"La herramienta «{nombre}» no existe. Puedes usar: {', '.join(EJECUTAR)}."})
    return EJECUTAR[nombre](args if isinstance(args, dict) else {})

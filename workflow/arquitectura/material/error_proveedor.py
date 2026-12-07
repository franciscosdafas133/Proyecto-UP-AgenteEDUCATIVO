"""Fallo recuperable del adaptador del modelo.

`pedir` antes salía con SystemExit. Esa clase no la captura `except Exception`,
así que un error HTTP tumbaba todo el lote aunque la corrección por clave ya
estuviera lista.
"""


class ErrorProveedor(Exception):
    """El modelo no completó el pedido (HTTP, plazo u otra falla del adaptador)."""

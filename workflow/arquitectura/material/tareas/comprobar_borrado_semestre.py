"""El borrado de semestre falla en voz alta y no anota cero filas si no borró."""
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from etiquetar import borrar_textos_si_cerro

llamadas = []


def falla(method, camino, cuerpo=None):
    llamadas.append(method)
    raise RuntimeError("post fallo")


try:
    borrar_textos_si_cerro(date(2026, 12, 2), [{"fin_semestre": "2026-01-01"}], falla)
    raise SystemExit("el fallo del registro no debe parecer un éxito")
except RuntimeError as error:
    if "post fallo" not in str(error):
        raise

assert llamadas == ["POST"]
assert borrar_textos_si_cerro(date(2026, 12, 2), [{"fin_semestre": "2026-01-01"}], lambda *args: 4) == 4
assert borrar_textos_si_cerro(date(2026, 1, 1), [{"fin_semestre": "2026-12-31"}], lambda *args: 0) == 0
print("borrado semestre ok")

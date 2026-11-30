"""Token de acceso para Vertex AI.

En el servidor no hay gcloud: el token sale de una cuenta de servicio cuyo JSON
llega como secreto (nunca en git):
  - GOOGLE_APPLICATION_CREDENTIALS: ruta al archivo JSON (p. ej. /etc/secrets/sa.json)
  - GCP_SA_JSON: el JSON completo en una variable de entorno
Si no hay ninguno, se usa `gcloud auth application-default print-access-token`
como antes (máquina local). El token se guarda en memoria hasta poco antes de vencer.
"""

import json
import os
import subprocess
import time

SCOPES = ["https://www.googleapis.com/auth/cloud-platform"]

_creds = None
_gcloud_cache: tuple[str, float] | None = None


def _service_account():
    global _creds
    if _creds is not None:
        return _creds
    raw = os.environ.get("GCP_SA_JSON", "").strip()
    path = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS", "").strip()
    if not raw and not (path and os.path.isfile(path)):
        return None
    from google.oauth2 import service_account

    if raw:
        info = json.loads(raw)
        _creds = service_account.Credentials.from_service_account_info(info, scopes=SCOPES)
    else:
        _creds = service_account.Credentials.from_service_account_file(path, scopes=SCOPES)
    return _creds


def access_token() -> str:
    creds = _service_account()
    if creds is not None:
        from google.auth.transport.requests import Request

        # Renueva si no hay token o le quedan menos de 5 minutos.
        exp = getattr(creds, "expiry", None)
        if not creds.token or exp is None or (exp.timestamp() - time.time()) < 300:
            creds.refresh(Request())
        return creds.token

    global _gcloud_cache
    if _gcloud_cache and _gcloud_cache[1] > time.time():
        return _gcloud_cache[0]
    tok = subprocess.check_output(
        ["gcloud", "auth", "application-default", "print-access-token"], text=True
    ).strip()
    _gcloud_cache = (tok, time.time() + 30 * 60)
    return tok

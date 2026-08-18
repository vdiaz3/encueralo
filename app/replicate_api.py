"""Cliente mínimo de la API HTTP de Replicate (sin SDK — compatible con
cualquier versión de Python; el SDK oficial rompe en 3.14).

Docs: https://replicate.com/docs/reference/http
"""
import time

import httpx

from app import config

API = "https://api.replicate.com/v1"
POLL_SECONDS = 3
TIMEOUT_MINUTES = 15


def _headers():
    return {
        "Authorization": f"Bearer {config.REPLICATE_API_TOKEN}",
        "Content-Type": "application/json",
    }


def run(model: str, input_data: dict) -> str:
    """Crea una predicción, espera a que termine y devuelve la URL del output."""
    with httpx.Client(timeout=60) as http:
        if ":" in model:
            # formato owner/name:version -> endpoint genérico con version
            version = model.split(":", 1)[1]
            resp = http.post(
                f"{API}/predictions",
                headers=_headers(),
                json={"version": version, "input": input_data},
            )
        else:
            # formato owner/name -> endpoint del modelo (usa la última versión)
            resp = http.post(
                f"{API}/models/{model}/predictions",
                headers=_headers(),
                json={"input": input_data},
            )
        resp.raise_for_status()
        prediction = resp.json()

        poll_url = prediction["urls"]["get"]
        deadline = time.monotonic() + TIMEOUT_MINUTES * 60
        while prediction["status"] not in ("succeeded", "failed", "canceled"):
            if time.monotonic() > deadline:
                raise TimeoutError(f"Replicate no terminó en {TIMEOUT_MINUTES} min")
            time.sleep(POLL_SECONDS)
            prediction = http.get(poll_url, headers=_headers()).json()

    if prediction["status"] != "succeeded":
        raise RuntimeError(f"Replicate falló: {prediction.get('error') or prediction['status']}")

    output = prediction["output"]
    if isinstance(output, list):
        output = output[0]
    return str(output)

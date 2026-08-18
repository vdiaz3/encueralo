"""Cliente del endpoint serverless de RunPod.

El contenedor (ver runpod/) lleva FaceFusion + los videos base horneados en la
imagen. El worker le pasa la URL firmada de la foto y una URL firmada de PUT
para que el propio contenedor suba el resultado a Spaces — así el video nunca
pasa por nuestra API.

Docs: https://docs.runpod.io/serverless/endpoints/job-operations
"""
import time

import httpx

from app import config

POLL_SECONDS = 3
TIMEOUT_MINUTES = 15


def _base() -> str:
    return f"https://api.runpod.ai/v2/{config.RUNPOD_ENDPOINT_ID}"


def _headers():
    return {"Authorization": f"Bearer {config.RUNPOD_API_KEY}"}


def run(photo_url: str, video_id: str, duration: int, output_put_url: str) -> None:
    """Lanza el job y espera a que el contenedor confirme la subida del output."""
    payload = {
        "input": {
            "photo_url": photo_url,
            "video_id": video_id,
            "duration": duration,
            "output_put_url": output_put_url,
        }
    }
    with httpx.Client(timeout=60) as http:
        resp = http.post(f"{_base()}/run", headers=_headers(), json=payload)
        resp.raise_for_status()
        job_id = resp.json()["id"]

        deadline = time.monotonic() + TIMEOUT_MINUTES * 60
        while True:
            if time.monotonic() > deadline:
                raise TimeoutError(f"RunPod no terminó en {TIMEOUT_MINUTES} min")
            status = http.get(f"{_base()}/status/{job_id}", headers=_headers()).json()
            s = status.get("status")
            if s == "COMPLETED":
                out = status.get("output") or {}
                if not out.get("ok"):
                    raise RuntimeError(f"Handler falló: {out.get('error', 'sin detalle')}")
                return
            if s in ("FAILED", "CANCELLED", "TIMED_OUT"):
                raise RuntimeError(f"RunPod {s}: {status.get('error', '')}")
            time.sleep(POLL_SECONDS)

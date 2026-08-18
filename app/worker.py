"""Ejecuta un job contra el backend de GPU configurado (RunPod o Replicate),
deja el resultado en Spaces y actualiza el estado."""
import time

import httpx

from app import config, db, replicate_api, runpod_api, storage


def base_video_key(video_id: str, duration: int) -> str:
    # Los videos base ya están recortados a 5/7/10s por scripts/prepare_videos.py
    return f"{config.SPACES_BASE_VIDEO_PREFIX}/{video_id}/{duration}s.mp4"


def _run_runpod(job: dict, photo_url: str, output_key: str) -> None:
    """El contenedor lleva los videos base horneados y sube el output directo
    a Spaces vía URL firmada de PUT — el video nunca pasa por esta API."""
    put_url = storage.presigned_put(output_key, expires_minutes=30)
    runpod_api.run(photo_url, job["video_id"], job["duration"], put_url)


def _run_replicate(job: dict, photo_url: str, output_key: str) -> None:
    video_url = storage.presigned_get(
        base_video_key(job["video_id"], job["duration"]), expires_minutes=20
    )
    output_url = replicate_api.run(
        config.REPLICATE_MODEL,
        {
            config.REPLICATE_INPUT_SOURCE_KEY: photo_url,
            config.REPLICATE_INPUT_TARGET_KEY: video_url,
        },
    )
    # Descargar el resultado y guardarlo en NUESTRO bucket temporal
    # (las URLs de Replicate expiran y no controlamos su ciclo de vida)
    with httpx.Client(timeout=300) as http:
        storage.upload_bytes(output_key, http.get(output_url).content, "video/mp4")


def run_job(job_id: str):
    job = db.get_job(job_id)
    if not job:
        return
    try:
        db.update_job(job_id, status="processing")

        photo_url = storage.presigned_get(job["photo_key"], expires_minutes=20)
        output_key = f"{config.SPACES_OUTPUT_PREFIX}/{job_id}.mp4"

        if config.GPU_BACKEND == "runpod":
            _run_runpod(job, photo_url, output_key)
        else:
            _run_replicate(job, photo_url, output_key)

        # La foto del usuario ya no se necesita: borrarla YA
        storage.delete(job["photo_key"])

        db.update_job(job_id, status="done", output_key=output_key, finished_at=time.time())
    except Exception as e:
        storage.delete(job["photo_key"])
        db.update_job(job_id, status="error", error=str(e)[:500], finished_at=time.time())


def cleanup_expired():
    """Borra de Spaces y de la tabla jobs todo lo que pasó su TTL.
    El consent_log NO se toca: es permanente por diseño."""
    for job in db.expired_jobs(time.time()):
        storage.delete(job["photo_key"])
        if job.get("output_key"):
            storage.delete(job["output_key"])
        db.delete_job(job["id"])

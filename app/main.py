"""API FastAPI: catálogo de videos, creación de jobs, estado y descarga."""
import hashlib
import json
import uuid
from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app import config, db, storage, worker

app = FastAPI(title="FaceSwap App")

ROOT = Path(__file__).resolve().parent.parent
MANIFEST_PATH = ROOT / "videos" / "manifest.json"

db.init()


def client_ip(request: Request) -> str:
    # Detrás del proxy de DO App Platform la IP real viene en X-Forwarded-For
    fwd = request.headers.get("x-forwarded-for")
    return fwd.split(",")[0].strip() if fwd else (request.client.host if request.client else "?")


@app.get("/api/videos")
def list_videos():
    if not MANIFEST_PATH.exists():
        return {"videos": []}
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


@app.post("/api/jobs")
async def create_job(
    request: Request,
    background: BackgroundTasks,
    photo: UploadFile = File(...),
    video_id: str = Form(...),
    duration: int = Form(...),
    consent: bool = Form(...),
):
    if not consent:
        raise HTTPException(400, "Debes declarar que la foto es tuya.")
    if duration not in config.VALID_DURATIONS:
        raise HTTPException(400, f"Duración inválida. Opciones: {config.VALID_DURATIONS}")
    if photo.content_type not in ("image/jpeg", "image/png", "image/webp"):
        raise HTTPException(400, "Formato de foto no soportado (JPG, PNG o WebP).")

    data = await photo.read()
    if len(data) > config.MAX_PHOTO_MB * 1024 * 1024:
        raise HTTPException(400, f"La foto excede {config.MAX_PHOTO_MB} MB.")

    # Validar que el video existe en el catálogo
    manifest = list_videos()
    if not any(v["id"] == video_id for v in manifest.get("videos", [])):
        raise HTTPException(404, "Video base no encontrado.")

    job_id = uuid.uuid4().hex
    photo_sha = hashlib.sha256(data).hexdigest()

    # 1. Log de consentimiento (permanente, sin la foto)
    db.log_consent(
        ip=client_ip(request),
        user_agent=request.headers.get("user-agent", ""),
        photo_sha256=photo_sha,
        video_id=video_id,
        duration=duration,
    )

    # 2. Foto a Spaces (temporal, TTL corto)
    ext = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}[photo.content_type]
    photo_key = f"{config.SPACES_UPLOAD_PREFIX}/{job_id}/face.{ext}"
    storage.upload_bytes(photo_key, data, photo.content_type)

    # 3. Job en cola + proceso en background
    db.create_job(job_id, video_id, duration, photo_key)
    background.add_task(worker.run_job, job_id)
    background.add_task(worker.cleanup_expired)

    return {"job_id": job_id, "status": "queued"}


@app.get("/api/jobs/{job_id}")
def job_status(job_id: str):
    job = db.get_job(job_id)
    if not job:
        raise HTTPException(404, "Job no encontrado (pudo haber expirado).")
    resp = {"job_id": job_id, "status": job["status"]}
    if job["status"] == "error":
        resp["error"] = job["error"]
    if job["status"] == "done" and job["output_key"]:
        resp["download_url"] = storage.presigned_get(
            job["output_key"], expires_minutes=config.OUTPUT_TTL_MINUTES
        )
    return resp


@app.post("/api/jobs/{job_id}/downloaded")
def confirm_download(job_id: str):
    """El usuario confirmó la descarga: borrar todo rastro del media."""
    job = db.get_job(job_id)
    if not job:
        return {"ok": True}
    if config.DELETE_ON_DOWNLOAD:
        storage.delete(job["photo_key"])
        if job.get("output_key"):
            storage.delete(job["output_key"])
        db.delete_job(job_id)
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(ROOT / "app" / "static" / "index.html")


app.mount("/static", StaticFiles(directory=ROOT / "app" / "static"), name="static")

# Modo local (prepare_videos.py --local): sirve thumbs/clips desde disco
_media_dir = ROOT / "data" / "prepared"
if _media_dir.exists():
    app.mount("/media", StaticFiles(directory=_media_dir), name="media")

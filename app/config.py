import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


# Backend de GPU: "runpod" (contenedor propio, barato) o "replicate" (fallback)
GPU_BACKEND = _env("GPU_BACKEND", "runpod")

# RunPod
RUNPOD_API_KEY = _env("RUNPOD_API_KEY")
RUNPOD_ENDPOINT_ID = _env("RUNPOD_ENDPOINT_ID")

# Replicate
REPLICATE_API_TOKEN = _env("REPLICATE_API_TOKEN")
REPLICATE_MODEL = _env("REPLICATE_MODEL", "arabyai-replicate/roop_face_swap")
REPLICATE_INPUT_SOURCE_KEY = _env("REPLICATE_INPUT_SOURCE_KEY", "swap_image")
REPLICATE_INPUT_TARGET_KEY = _env("REPLICATE_INPUT_TARGET_KEY", "target_video")

# Spaces
SPACES_KEY = _env("SPACES_KEY")
SPACES_SECRET = _env("SPACES_SECRET")
SPACES_REGION = _env("SPACES_REGION", "nyc3")
SPACES_BUCKET = _env("SPACES_BUCKET")
SPACES_ENDPOINT = _env("SPACES_ENDPOINT", f"https://{SPACES_REGION}.digitaloceanspaces.com")
SPACES_BASE_VIDEO_PREFIX = _env("SPACES_BASE_VIDEO_PREFIX", "base")
SPACES_UPLOAD_PREFIX = _env("SPACES_UPLOAD_PREFIX", "uploads")
SPACES_OUTPUT_PREFIX = _env("SPACES_OUTPUT_PREFIX", "outputs")

# Ciclo de vida
UPLOAD_TTL_MINUTES = int(_env("UPLOAD_TTL_MINUTES", "60"))
OUTPUT_TTL_MINUTES = int(_env("OUTPUT_TTL_MINUTES", "30"))
DELETE_ON_DOWNLOAD = _env("DELETE_ON_DOWNLOAD", "1") == "1"

# App
PORT = int(_env("PORT", "8000"))
_db = Path(_env("DATABASE_PATH", "./data/app.db"))
DATABASE_PATH = _db if _db.is_absolute() else ROOT / _db
MAX_PHOTO_MB = int(_env("MAX_PHOTO_MB", "8"))

VALID_DURATIONS = (5, 7, 10)

DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)

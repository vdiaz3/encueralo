"""Pre-procesa los videos base UNA sola vez y los sube a Spaces.

Para cada .mp4 en ./base_videos/ genera:
  - recortes de 5, 7 y 10 segundos (h264, faststart)
  - un thumbnail .jpg del primer segundo
  - watermark opcional (WATERMARK_TEXT en .env)
y los sube a  {bucket}/{SPACES_BASE_VIDEO_PREFIX}/{id}/...
Al final escribe videos/manifest.json con el catálogo que consume la API.

Requiere ffmpeg en el PATH.  Uso:
    python scripts/prepare_videos.py            # procesa y sube a Spaces
    python scripts/prepare_videos.py --local    # solo procesa; sirve desde disco
                                                # (para probar la UI sin credenciales)
"""
import json
import subprocess
import sys
from pathlib import Path

LOCAL = "--local" in sys.argv

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import config, storage  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT / "base_videos"
OUT_DIR = ROOT / "data" / "prepared"
MANIFEST = ROOT / "videos" / "manifest.json"

WATERMARK = __import__("os").environ.get("WATERMARK_TEXT", "").strip()


def run(cmd):
    print("  $", " ".join(cmd))
    subprocess.run(cmd, check=True, capture_output=True)


def prepare(src: Path):
    vid = src.stem.lower().replace(" ", "-")
    out = OUT_DIR / vid
    out.mkdir(parents=True, exist_ok=True)
    print(f"[{vid}]")

    # Normalizar a máx 720px de ancho: el swap opera la cara a 128px interno,
    # así que 720p vs 4K no cambia el resultado pero sí ~9x el costo de GPU
    vf = ["scale='min(720,iw)':-2"]
    if WATERMARK:
        vf.append(
            f"drawtext=text='{WATERMARK}':x=w-tw-16:y=h-th-16:"
            "fontsize=20:fontcolor=white@0.6:box=1:boxcolor=black@0.3"
        )
    vf_args = ["-vf", ",".join(vf)] if vf else []

    for dur in config.VALID_DURATIONS:
        clip = out / f"{dur}s.mp4"
        run([
            "ffmpeg", "-y", "-i", str(src), "-t", str(dur), *vf_args,
            "-r", "25",  # normalizar FPS: el swap procesa frame a frame, 30->25 = 17% menos GPU
            "-c:v", "libx264", "-preset", "medium", "-crf", "20",
            "-c:a", "aac", "-movflags", "+faststart", str(clip),
        ])
        if not LOCAL:
            key = f"{config.SPACES_BASE_VIDEO_PREFIX}/{vid}/{dur}s.mp4"
            storage.upload_bytes(key, clip.read_bytes(), "video/mp4")
            print(f"  subido -> {key}")

    thumb = out / "thumb.jpg"
    run(["ffmpeg", "-y", "-i", str(src), "-ss", "1", "-frames:v", "1",
         "-vf", "scale=360:-2", str(thumb)])

    if LOCAL:
        thumb_url = f"/media/{vid}/thumb.jpg"
    else:
        thumb_key = f"{config.SPACES_BASE_VIDEO_PREFIX}/{vid}/thumb.jpg"
        storage.upload_bytes(thumb_key, thumb.read_bytes(), "image/jpeg")
        # URL firmada larga para el catálogo público del frontend; si prefieres,
        # marca los thumbs como públicos en Spaces y usa la URL directa.
        thumb_url = storage.presigned_get(thumb_key, expires_minutes=60 * 24 * 7)

    return {
        "id": vid,
        "title": src.stem.replace("-", " ").replace("_", " ").title(),
        "thumb_url": thumb_url,
    }


def main():
    if not SRC_DIR.exists():
        sys.exit(f"Crea la carpeta {SRC_DIR} y coloca ahí tus videos .mp4")
    videos = sorted(SRC_DIR.glob("*.mp4"))
    if not videos:
        sys.exit(f"No hay .mp4 en {SRC_DIR}")

    manifest = {"videos": [prepare(v) for v in videos]}
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nManifest escrito en {MANIFEST} con {len(manifest['videos'])} videos.")


if __name__ == "__main__":
    main()

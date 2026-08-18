"""Handler serverless de RunPod.

Input del job:
  photo_url      - URL firmada GET de la foto del usuario
  video_id       - id del video base (horneado en la imagen en /base_videos)
  duration       - 5 | 7 | 10
  output_put_url - URL firmada PUT para subir el mp4 resultante a Spaces

El contenedor lleva los videos base pre-recortados DENTRO de la imagen
(COPY data/prepared /base_videos), así que el único download por job es la
foto (~1 MB) y el único upload es el resultado. Los modelos de FaceFusion se
descargan en build (force-download), no en cold start.
"""
import subprocess
import tempfile
from pathlib import Path

import requests
import runpod

BASE_VIDEOS = Path("/base_videos")
FACEFUSION = Path("/facefusion")


def swap(photo: Path, target: Path, out: Path) -> None:
    cmd = [
        "python", str(FACEFUSION / "facefusion.py"), "headless-run",
        "--processors", "face_swapper", "face_enhancer",
        "-s", str(photo),
        "-t", str(target),
        "-o", str(out),
        "--execution-providers", "cuda",
        "--face-swapper-model", "inswapper_128",
        "--face-enhancer-model", "gfpgan_1.4",
        "--output-video-encoder", "libx264",
        "--output-video-quality", "80",
    ]
    r = subprocess.run(cmd, cwd=FACEFUSION, capture_output=True, text=True, timeout=600)
    if r.returncode != 0 or not out.exists():
        raise RuntimeError(f"facefusion rc={r.returncode}: {r.stderr[-800:]}")


def handler(job):
    inp = job["input"]
    video_id = inp["video_id"]
    duration = int(inp["duration"])

    target = BASE_VIDEOS / video_id / f"{duration}s.mp4"
    if not target.exists():
        return {"ok": False, "error": f"video base no horneado: {video_id}/{duration}s"}

    try:
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            photo = tmp / "face.jpg"
            photo.write_bytes(requests.get(inp["photo_url"], timeout=60).content)

            out = tmp / "out.mp4"
            swap(photo, target, out)

            resp = requests.put(
                inp["output_put_url"],
                data=out.read_bytes(),
                headers={"Content-Type": "video/mp4"},
                timeout=300,
            )
            resp.raise_for_status()
        return {"ok": True}
    except Exception as e:
        return {"ok": False, "error": str(e)[:800]}


runpod.serverless.start({"handler": handler})

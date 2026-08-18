# FaceSwap App

Web app sin registro: el usuario elige uno de tus videos base, sube su foto,
declara que es suya (se registra IP como constancia) y recibe el video con su
cara aplicada. La foto y el video generado se **eliminan automáticamente**
(TTL corto + borrado al descargar). Lo único permanente es el log de
consentimiento (IP + timestamp + hash de la foto, sin la foto).

## Stack

| Pieza | Tecnología |
|---|---|
| API + frontend | FastAPI + HTML estático (DO App Platform o droplet) |
| GPU por consumo | Replicate (face swap de video, pago por segundo) |
| Almacenamiento temporal | DO Spaces (S3), URLs firmadas con expiración |
| Estado de jobs / consentimiento | SQLite |
| Pre-procesado de videos base | ffmpeg (una sola vez, local) |

## Setup

1. **Credenciales** — copia `.env.example` a `.env` y rellena:
   - `REPLICATE_API_TOKEN` — replicate.com → Account → API tokens
   - `SPACES_*` — crea un bucket en DO Spaces y una key en Spaces → Keys
2. **Dependencias**
   ```
   pip install -r requirements.txt
   ```
3. **Videos base** — coloca tus ~10 masters `.mp4` (mínimo 10 s cada uno) en
   `./base_videos/` y ejecuta:
   ```
   python scripts/prepare_videos.py
   ```
   Esto recorta cada uno a 5/7/10 s, genera thumbnails, sube todo a Spaces y
   escribe `videos/manifest.json`. Se hace **una sola vez** (o cuando cambies
   los videos). Requiere `ffmpeg` en el PATH.
4. **Correr local**
   ```
   uvicorn app.main:app --reload --port 8000
   ```
   Abre http://localhost:8000

## Deploy en DigitalOcean

- **App Platform** (recomendado): apunta al repo, detecta el `Dockerfile`.
  Configura las variables de `.env` como variables de entorno cifradas de la app.
- El `DATABASE_PATH` en App Platform debe apuntar a un volumen persistente
  (o migra el consent_log a una DB gestionada si escalas).

## Privacidad / legal

- La foto se borra de Spaces apenas termina la generación (o por TTL de
  `UPLOAD_TTL_MINUTES` si el job falla).
- El video generado expira a los `OUTPUT_TTL_MINUTES` o al confirmar descarga.
- `consent_log` es permanente **por diseño**: es tu evidencia de que el usuario
  declaró que la foto era suya (IP, timestamp, hash SHA-256, video elegido).
- Activa `WATERMARK_TEXT` en `.env` antes de correr `prepare_videos.py` si
  quieres marca de agua en todos los outputs.

## Costos estimados (Replicate, video 720p de 7-10 s)

~$0.05–0.15 por generación, 30–90 s de espera. Si el volumen crece, migrar el
worker a RunPod Serverless con un contenedor FaceFusion propio baja el costo
~3-5× (los campos `RUNPOD_*` del `.env` ya están reservados para eso).

## Verificar el modelo de Replicate

El default es `arabyai-replicate/roop_face_swap` (inputs `swap_image` +
`target_video`). Antes de producción, confirma en replicate.com que el modelo
sigue activo; si eliges otro, ajusta `REPLICATE_MODEL` y los dos
`REPLICATE_INPUT_*_KEY` en `.env` — no hay que tocar código.

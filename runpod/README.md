# Worker RunPod Serverless

## Requisitos
- Docker con buildx
- Cuenta en runpod.io y en un registry (Docker Hub sirve)
- Haber corrido antes `python scripts/prepare_videos.py` (genera `data/prepared/`
  con los recortes que se hornean en la imagen)

## 1. Build & push

Desde la **raíz** del proyecto:

```bash
docker build -f runpod/Dockerfile -t TU_USUARIO/faceswap-worker:v1 .
docker push TU_USUARIO/faceswap-worker:v1
```

Nota: la imagen pesa varios GB (CUDA + modelos). El primer build tarda.

## 2. Crear el endpoint en RunPod

runpod.io → Serverless → New Endpoint:

- **Container image**: `TU_USUARIO/faceswap-worker:v1`
- **GPU**: RTX 4090 o A5000 (24 GB sobra; 16 GB también sirve)
- **Workers**: min 0 (pagas solo cuando hay jobs), max 2-3
- **Idle timeout**: 30-60 s (mantiene el worker caliente entre jobs cercanos)
- **Execution timeout**: 600 s

Copia el **Endpoint ID** y ponlo en `.env` como `RUNPOD_ENDPOINT_ID`.
El API key va en `RUNPOD_API_KEY` (runpod.io → Settings → API Keys).

## 3. Probar a mano

```bash
curl -X POST https://api.runpod.ai/v2/TU_ENDPOINT_ID/run -H "Authorization: Bearer TU_API_KEY" -H "Content-Type: application/json" -d "{\"input\": {\"photo_url\": \"https://...foto.jpg\", \"video_id\": \"urbano\", \"duration\": 5, \"output_put_url\": \"https://...put-firmado\"}}"
```

## Cuando cambies los videos base

1. `python scripts/prepare_videos.py` (re-procesa y re-sube a Spaces)
2. Rebuild + push de la imagen con tag nuevo (`:v2`)
3. Actualizar la imagen en el endpoint de RunPod

## Costos (referencia agosto 2026)

RTX 4090 serverless ≈ $0.00031/s. Un video de 7 s tarda ~30-60 s de GPU
→ **$0.01–0.02 por generación**. Cold start (~20-40 s) solo si el worker
estaba dormido; con idle timeout de 60 s los jobs seguidos no lo pagan.

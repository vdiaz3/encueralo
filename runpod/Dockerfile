# Imagen serverless de RunPod: FaceFusion + videos base horneados.
# Build DESDE LA RAÍZ del proyecto (necesita data/prepared):
#   docker build -f runpod/Dockerfile -t TU_USUARIO/faceswap-worker:v1 .
#   docker push TU_USUARIO/faceswap-worker:v1
FROM nvidia/cuda:12.4.1-cudnn-runtime-ubuntu22.04

ENV DEBIAN_FRONTEND=noninteractive PIP_NO_CACHE_DIR=1
RUN apt-get update && apt-get install -y --no-install-recommends \
        python3.10 python3-pip git curl ffmpeg && \
    ln -sf /usr/bin/python3.10 /usr/bin/python && \
    rm -rf /var/lib/apt/lists/*

# FaceFusion (pinear versión: verifica el último tag estable en github.com/facefusion/facefusion)
ARG FACEFUSION_VERSION=3.1.1
RUN git clone --depth 1 --branch ${FACEFUSION_VERSION} \
        https://github.com/facefusion/facefusion.git /facefusion
WORKDIR /facefusion
RUN python install.py --onnxruntime cuda --skip-conda

# Descargar los modelos AL BUILD (no en cold start)
RUN python facefusion.py force-download

# Handler + videos base pre-recortados (generados por scripts/prepare_videos.py)
RUN pip install runpod requests
COPY data/prepared /base_videos
COPY runpod/handler.py /handler.py

CMD ["python", "-u", "/handler.py"]

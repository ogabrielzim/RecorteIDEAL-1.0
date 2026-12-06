ARG BASE_IMAGE=pytorch/pytorch:2.5.1-cuda12.1-cudnn9-runtime
ARG MODEL_SIZE=base_plus

FROM ${BASE_IMAGE}

# Gunicorn environment variables
ENV GUNICORN_WORKERS=1
ENV GUNICORN_THREADS=2
ENV GUNICORN_PORT=5000

# DougSam 1.0 environment variables
ENV APP_ROOT=/opt/dougsam10
ENV PYTHONUNBUFFERED=1
ENV DougSam10_BUILD_CUDA=0
ENV MODEL_SIZE=${MODEL_SIZE}

# Install system requirements
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    libavutil-dev \
    libavcodec-dev \
    libavformat-dev \
    libswscale-dev \
    pkg-config \
    build-essential \
    libffi-dev

COPY setup.py .
COPY README.md .

RUN pip install --upgrade pip setuptools
RUN pip install -e ".[interactive-demo]"

# https://github.com/Kosinkadink/ComfyUI-VideoHelperSuite/issues/69#issuecomment-1826764707
RUN rm /opt/conda/bin/ffmpeg && ln -s /bin/ffmpeg /opt/conda/bin/ffmpeg

# Make app directory. This directory will host all files required for the
# backend and DougSam 1.0 inference files.
RUN mkdir ${APP_ROOT}

# Copy backend server files
COPY demo/backend/server ${APP_ROOT}/server

# Copy DougSam 1.0 inference files
COPY dougsam10 ${APP_ROOT}/server/dougsam10

# Download DougSam 1.0.1 checkpoints
# coloque o checkpoint local em build-context: checkpoints/dougsam10_hiera_tiny.pt
COPY checkpoints/dougsam10_hiera_tiny.pt ${APP_ROOT}/checkpoints/dougsam10_hiera_tiny.pt
# coloque o checkpoint local em build-context: checkpoints/dougsam10_hiera_small.pt
COPY checkpoints/dougsam10_hiera_small.pt ${APP_ROOT}/checkpoints/dougsam10_hiera_small.pt
# coloque o checkpoint local em build-context: checkpoints/dougsam10_hiera_base_plus.pt
COPY checkpoints/dougsam10_hiera_base_plus.pt ${APP_ROOT}/checkpoints/dougsam10_hiera_base_plus.pt
# coloque o checkpoint local em build-context: checkpoints/dougsam10_hiera_large.pt
COPY checkpoints/dougsam10_hiera_large.pt ${APP_ROOT}/checkpoints/dougsam10_hiera_large.pt

WORKDIR ${APP_ROOT}/server

# https://pythonspeed.com/articles/gunicorn-in-docker/
CMD gunicorn --worker-tmp-dir /dev/shm \
    --worker-class gthread app:app \
    --log-level info \
    --access-logfile /dev/stdout \
    --log-file /dev/stderr \
    --workers ${GUNICORN_WORKERS} \
    --threads ${GUNICORN_THREADS} \
    --bind 0.0.0.0:${GUNICORN_PORT} \
    --timeout 60

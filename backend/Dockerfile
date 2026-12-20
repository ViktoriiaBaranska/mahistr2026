# FoodEstimation API + ML pipeline. Build context = repository root (see docker-compose.yml).
#   docker compose build backend
# Model weights, the HuggingFace cache and uploads are mounted as volumes (not baked into the image).
# CPU-only image (no GPU, ~10x slower analysis): --build-arg TORCH_INDEX=https://download.pytorch.org/whl/cpu
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app

# torch first: the biggest layer, changes least often
ARG TORCH_INDEX=https://download.pytorch.org/whl/cu128
RUN pip install torch torchvision --index-url ${TORCH_INDEX}

# ML package (foodest) and its config; models_dir in the config resolves to /app/models (volume)
COPY ml/pyproject.toml ml/
COPY ml/src ml/src
RUN pip install ./ml
COPY ml/configs ml/configs

COPY backend backend
RUN pip install ./backend

EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --start-period=30s --retries=5 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/v1/health')"
CMD ["sh", "-c", "alembic -c backend/alembic.ini upgrade head && uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port 8000"]

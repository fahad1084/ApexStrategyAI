# ApexStrategy AI — API image.
# Build from the repository root (the API reads data/ and ml/artifacts/ next to backend/):
#   docker build -f backend/Dockerfile -t apexstrategy-api .
FROM python:3.12-slim

LABEL org.opencontainers.image.source="https://github.com/fahad1084/ApexStrategyAI" \
      org.opencontainers.image.description="ApexStrategy AI API (FastAPI + GRU lap-time model)" \
      org.opencontainers.image.licenses="MIT"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    TF_CPP_MIN_LOG_LEVEL=2 \
    APEX_DATABASE_URL=sqlite:////app/db/apexstrategy.db

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

# Keep the repository layout: settings resolve paths from the repository root.
COPY backend/pyproject.toml backend/
COPY backend/app backend/app
COPY ml/artifacts ml/artifacts
# Committed sample + results/circuits; data/processed/laps.csv is included if it exists locally.
COPY data data

# UID 1000 matches hosts that run containers as user 1000 (e.g. Hugging Face Spaces).
RUN useradd --create-home --uid 1000 apex \
    && mkdir -p /app/db \
    && chown -R apex /app/db /app/data
USER apex

WORKDIR /app/backend
EXPOSE 8000

# TensorFlow and the dataset take ~30 s to load on first start.
HEALTHCHECK --interval=30s --timeout=5s --start-period=90s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=4)" || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

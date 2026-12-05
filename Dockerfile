FROM python:3.10-slim
LABEL org.opencontainers.image.source="https://github.com/rayyme6/MLOPs-Activity-23i0531-B"
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt pytest==8.3.5
COPY src/ ./src/
COPY scripts/ ./scripts/
COPY tests/ ./tests/
COPY data/ ./data/
COPY dvc-store/ ./dvc-store/
COPY evidence/data_manifest.json ./evidence/data_manifest.json
RUN python -m scripts.restore_packaged && ln -s /app/data /data && mkdir -p /evidence /mlflow
ENV DATASET_PATH=/data/nvda.csv EVIDENCE_PATH=/evidence
EXPOSE 8000
CMD ["uvicorn", "src.api:app", "--host", "0.0.0.0", "--port", "8000"]

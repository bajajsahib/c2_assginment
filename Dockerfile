FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    FASTEMBED_CACHE_PATH=/models \
    SKA_DOCS_DIR=/app/sample_docs \
    SKA_KEYS_FILE=/app/data/api_keys.json \
    SKA_AUDIT_LOG=/app/logs/audit.jsonl

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Download the embedding and reranker models at build time so the container starts offline.
RUN python -c "from fastembed import TextEmbedding; from fastembed.rerank.cross_encoder import TextCrossEncoder; TextEmbedding('BAAI/bge-small-en-v1.5'); TextCrossEncoder('Xenova/ms-marco-MiniLM-L-6-v2')"

COPY ska ./ska
COPY sample_docs ./sample_docs
COPY data ./data

RUN useradd --create-home app && mkdir -p /app/logs && chown -R app /app/logs /models
USER app

EXPOSE 8000 8001
CMD ["python", "-m", "ska.api"]

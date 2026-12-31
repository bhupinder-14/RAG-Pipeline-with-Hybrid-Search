FROM python:3.11-slim AS build
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /build
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
RUN pip install --index-url https://download.pytorch.org/whl/cpu "torch==2.8.0"
COPY pyproject.toml ./
COPY src ./src
COPY eval/__init__.py eval/metrics.py eval/run_benchmark.py ./eval/
RUN pip install . && pip check

FROM python:3.11-slim
ENV PATH="/opt/venv/bin:$PATH" PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    HF_HOME=/home/rag/.cache/huggingface TOKENIZERS_PARALLELISM=false
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 libstdc++6 ca-certificates \
    && rm -rf /var/lib/apt/lists/* && useradd --create-home --uid 10001 rag
COPY --from=build /opt/venv /opt/venv
WORKDIR /app
COPY --chown=rag:rag data/corpus ./data/corpus
COPY --chown=rag:rag eval/golden_dataset.json ./eval/golden_dataset.json
RUN mkdir -p /app/data/index_store "$HF_HOME" && chown -R rag:rag /app /home/rag/.cache
USER rag
EXPOSE 8000
CMD ["uvicorn","src.api.main:app","--host","0.0.0.0","--port","8000"]

# Hybrid RAG knowledge assistant

Ask questions about NovaCloud's fictional engineering handbook. Inspect the retrieved source file, section or PDF page, cited text, verification result and latency for each answer. The sample collection contains 32 documents and 61 indexed chunks.

**The default demo runs both neural retrieval models locally on CPU.** Its mock generator copies an excerpt from the top result. To generate answers with a language model, configure OpenAI or Anthropic below. Neither an API key nor Docker is needed to start the local demo.

## Run on Windows

1. Use 64-bit Python 3.12 or 3.11 with the Windows `py` launcher. Extract the project to a short, writable path like `C:\Projects\NovaCloud`.
2. Double-click `start-windows.cmd`. The first run creates `.venv-rag`, installs CPU PyTorch and the project, and downloads BGE and MiniLM. Keep internet access available on the first run.
3. Once Uvicorn reports that it is ready, open [the local app](http://127.0.0.1:8000). Select **Index documents** once. The status should show **32 documents · 61 chunks**.
4. Choose the circuit breaker example, then **Ask**. Expect 15 seconds and three half-open probes. Try the GPU quota question to see an abstention. Press Ctrl+C in the terminal to stop.

If there is already an active Python environment, the launcher still uses its own project environment. For manual setup in PowerShell, run the following in the project directory.

```powershell
py -3.12 -m venv .venv-rag
.\.venv-rag\Scripts\python.exe -m pip install torch==2.8.0 --index-url https://download.pytorch.org/whl/cpu
.\.venv-rag\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv-rag\Scripts\python.exe -m uvicorn src.api.main:app --host 127.0.0.1 --port 8000
```

On Linux or WSL, use `python3.12 -m venv .venv-rag` and `source .venv-rag/bin/activate`, then run the final three commands using `python`. Start from the repository root. Local Qdrant uses RAM and restores vectors from the saved chunk snapshot on restart. The first boot of a large corpus may take time.

## Pipeline

```mermaid
flowchart TD
    Q[Question] --> D[BGE and Qdrant]
    Q --> B[BM25]
    D --> F[Reciprocal rank fusion]
    B --> F
    F --> R[MiniLM reranks 20 passages]
    R --> A{Enough evidence?}
    A -->|No| X[Abstain]
    A -->|Yes| G[Structured generation]
    G --> V{Citations pass?}
    V -->|No| X
    V -->|Yes| S[Answer with sources]
```

The default `hybrid_rerank` path merges the top 20 from each index, reranks up to 20 and passes five passages to generation. The `dense`, `bm25` and `hybrid` modes use the same retrieval class. Only reranked results have logits, so the confidence threshold applies only to that mode. Empty results always skip generation. See [the implementation notes](SPEC.md) for invariants and trade-offs.

## API

Use [Swagger UI](http://127.0.0.1:8000/docs) or the PowerShell commands below. The first command rebuilds the full sample index. Leave it out if you already indexed documents in the browser.

```powershell
$base = "http://127.0.0.1:8000"
Invoke-RestMethod "$base/ingest" -Method Post -ContentType "application/json" -Body '{"corpus_dir":"data/corpus","rebuild":true}'
Invoke-RestMethod "$base/health/ready"
$body = @{query="What promotion delay and flush command mitigate ERR_AUTH_4092 after key rotation?"; retrieval_mode="hybrid_rerank"; top_k=5} | ConvertTo-Json
Invoke-RestMethod "$base/query" -Method Post -ContentType "application/json" -Body $body | ConvertTo-Json -Depth 8
```

| Route | Behavior |
|---|---|
| `GET /health/live` | Process responds even when the vector database is unavailable after startup. |
| `GET /health/ready` | Compares Qdrant IDs and payloads with the in-process BM25 snapshot. Empty, synchronized indexes are ready to ingest. Drift or lost connectivity returns 503. |
| `GET /documents` | Lists indexed IDs, source paths and chunk counts. |
| `POST /ingest` | JSON defaults to replacing the full snapshot. Set `rebuild` to false to merge supplied documents by ID. Only directories under `CORPUS_DIR` are allowed. |
| `POST /ingest` with multipart | Pass one or more `files` fields. Uploads merge by default. Up to 20 files and 10 MiB total. Uploaded text is stored in the indexes, not written into the corpus directory. |
| `POST /query` | Returns the answer or an abstention, citation records, verification diagnostics, top logit and stage timings. Invalid payloads return 422. Provider failures return 502. |

If the corpus changes, use a full rebuild to remove vanished files. This also removes documents added only through uploads. Keep the originals. PDF extraction requires selectable text.

## Optional LLM and server mode

Copy `.env.example` to `.env` only if you need custom settings. Set `LLM_PROVIDER=openai` and `OPENAI_API_KEY`, or `LLM_PROVIDER=anthropic` and `ANTHROPIC_API_KEY`. Set a model available to your account and restart. Provider mode sends the question and retrieved passages to that provider and may incur charges. Never commit a populated `.env`.

For the two-container setup use a recent Docker Compose with optional `env_file` support.

```sh
docker compose config --quiet
docker compose up --build
```

Open the same local page and index the sample corpus. Compose uses an independent Qdrant collection, BM25 volume and model cache. Ports 6333 and 8000 bind to loopback. Run `docker compose down` to stop while preserving volumes. Keep the default single API worker. The service has no account system and should stay on a trusted local machine.

## Evaluation

The supplied [benchmark report](eval/report.md) and [per-query diagnostics](eval/results.json) were produced with the actual BGE and MiniLM models and in-memory Qdrant. The generator used `mock`. Two warmup queries per mode preceded timing on a shared Linux CPU with two Torch threads. The dataset includes 11 identifier questions, 11 semantic questions, 10 disambiguation questions and 8 unanswerable questions. Recall and MRR use 32 answerable questions. Retrieval timing uses all 40.

| Mode | Chunk Recall@5 | Doc Recall@5 | MRR@5 | p50 ms | p95 ms |
|---|---:|---:|---:|---:|---:|
| dense | 1.000 | 1.000 | 0.930 | 52.85 | 80.91 |
| bm25 | 0.938 | 0.938 | 0.906 | 0.34 | 1.83 |
| hybrid | 0.969 | 1.000 | 0.914 | 72.69 | 154.38 |
| hybrid_rerank | 1.000 | 1.000 | 0.939 | 1665.29 | 3504.70 |

Both dense and reranked search found the labeled passage within five results on all 32 answerable questions. Reranking raised MRR@5 by about 0.009, at a substantial latency cost. BM25 was the fastest option. These figures describe a small synthetic corpus and one machine.

**Abstention is the main weakness.** Selecting a cutoff on 20 calibration questions gave −9.0. On the 20 held-out questions it caught two of four unsupported questions and refused three answerable ones (F1 0.444). The app keeps the specified −1.0 starting value. Across all 40 questions that value blocked six of eight unsupported questions and eight answerable ones. In particular, a question about v3 can retrieve v2 limits with high confidence. A copied quote can pass validation and still answer the wrong question. Check the cited scope and version.

Run these checks with the virtual environment activated.

```sh
python -m pytest
python -m ruff check src tests eval scripts
python -m mypy src eval
python -m eval.run_benchmark --output-dir eval/local
python -m eval.run_benchmark --with-llm --output-dir eval/local-with-generation
```

The default benchmark creates an isolated index and writes `eval/results.json` and `eval/report.md`. The commands above preserve the bundled snapshot. The last command may make up to 160 billable requests if a paid provider is configured. The mock citation pass rate measures the verification path only. The offline tests inject lightweight encoders and exercise real local Qdrant, BM25 and provider SDKs with simulated HTTP responses.

## Troubleshooting

- **Missing weights on a first run.** Check access to Hugging Face. You can also set `EMBEDDING_MODEL` and `RERANKER_MODEL` to complete local model directories. Restart and re-ingest after changing models.
- **Port already in use.** Stop the previous API before switching between local and Compose modes.
- **Readiness returns 503.** Check Qdrant, then re-ingest from the original documents. Give this app its own collection. A full rebuild removes stale points.
- **Slow CPU inference.** Try dense or BM25 mode and compare stage timings. The reranker evaluates up to 20 query-passage pairs per question.

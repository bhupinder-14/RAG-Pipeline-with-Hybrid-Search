# Engineering notes and traceability

This repository implements a single-process retrieval service for a small, trusted engineering corpus. The corpus and its operational examples are fictional.

| Capability | Implementation | How to inspect it |
|---|---|---|
| Text, Markdown and PDF ingestion | `src/ingestion/loader.py` | Heading stacks skip fenced code. Text-based PDFs retain 1-based page numbers. |
| Contextual chunks | `src/ingestion/chunker.py` | Section-local windows use a 450-word estimate including header, up to 70 words of overlap, natural boundaries and short fence protection. |
| Stable identifiers | `src/schemas/documents.py` and chunker | A relative path slug plus a section sequence gives `adrs/adr-004-circuit-breaker::c02`. UUIDv5 maps this to Qdrant. Section insertion can renumber later chunks. |
| Persistent indexing | `src/ingestion/pipeline.py` | Upsert changed chunks, remove stale IDs, compare payloads, then atomically replace the BM25 JSON file. A process lock prevents concurrent reads of partially written data. |
| Dense retrieval | `src/retrieval/dense.py` | BAAI/bge-small-en-v1.5 produces 384 normalized dimensions. Only questions receive the retrieval instruction. Qdrant uses cosine similarity. |
| BM25Okapi | `src/retrieval/bm25.py` | Technical tokens keep dots, underscores and hyphens. Subtokens support partial lookups. The snapshot contains tokens and chunk metadata. |
| Fusion | `src/retrieval/fusion.py` | A rank contributes `1 / (60 + rank)` with ranks starting at one. Missing entries contribute zero. Break ties by chunk ID. |
| Cross-encoder | `src/retrieval/reranker.py` | cross-encoder/ms-marco-MiniLM-L-6-v2 receives pairs in one batch. Identity activation yields raw logits. Sigmoid values are exposed for inspection and are uncalibrated. |
| Four modes | `src/retrieval/pipeline.py` | Both the API and benchmark use this class. Source ranks and scores remain available in the diagnostics. |
| Grounded generation | `src/generation/llm_client.py`, `prompts.py` and `src/schemas/query.py` | OpenAI structured parsing and Anthropic forced tool use target the same Pydantic schema. Mock mode copies a line from the highest-ranked source. |
| Refusals | `src/generation/abstention.py` and `pipeline.py` | Empty candidates or a reranked score below the configured threshold bypass generation. Later failures distinguish insufficient context from citation failure. |
| Verification | `src/generation/verifier.py` | Restrict claims to retrieved IDs, check quote spans, reconcile inline markers and enforce one or more verified markers per sentence in strict mode. |
| Serving | `src/api/main.py` and `dependencies.py` | FastAPI lifespan constructs and closes the clients once. CPU work uses synchronous routes or a worker thread. Logs record stage timings and omit question text. |
| Measurement | `eval/run_benchmark.py` and `eval/metrics.py` | Query-level evidence strings validate labels. Compute chunk and document recall, reciprocal rank of the first labeled chunk, and interpolated retrieval p50 and p95. |
| Regression suite | `tests/unit` and `tests/integration` | Local Qdrant, deterministic encoder substitutes, bad citations, uploads, restart, drift and simulated provider responses. |

## What the checks guarantee

Exact quotes pass first. The second pass folds case, whitespace and Markdown characters. The last pass requires at least five tokens, at least four content tokens and 80% multiset token overlap. It guards against invented numeric tokens and changed negation. Overlap can accept word reordering and cannot establish logical support. A marker must match a verified ID. An uncited sentence in strict mode, zero valid citations or insufficient context produces a fixed fallback with no answer citations.

The confidence gate compares the highest raw logit with the threshold. On this small corpus, semantic questions sometimes retrieve a useful passage with a low score. Scores can also be high for a related but unsupported version. For resumed evaluation, collect more version, environment and scope mismatches before committing to a cutoff.

## Serving limitations

The collection belongs exclusively to this service. A JSON replacement is atomic on a single filesystem. Qdrant and the filesystem do not share a transaction. A partial write blocks retrieval until a successful rebuild or a fresh parity check. Readiness compares all stored IDs and payloads, which is appropriate for this collection size. It does not recompute vector values. Multiple API workers would need shared coordination or a unified index.

The loader estimates length using whitespace. Long code or punctuation-heavy sections may exceed the encoder's subword limit and be truncated by the model. Scanned PDFs require an earlier OCR stage. The service supports trusted files, with no built-in authentication, tenant isolation or document-level permissions.

## Reproducing the bundled experiment

The benchmark used a local copy of these model revisions. The default runtime accepts model names or local directories. Different revisions, library versions, hardware and load can change scores or timings.

| Model | Revision |
|---|---|
| BAAI/bge-small-en-v1.5 | `5c38ec7c405ec4b44b94cc5a9bb96e735b38267a` |
| cross-encoder/ms-marco-MiniLM-L6-v2 | `233902d25c440f23af6f7d6e94d2946bac0bee0a` |

Results include the package versions, per-query top five, scores, timings, categories and threshold sweep. Each of the 32 answerable questions has one labeled passage. The 20/20 split in the JSON was assigned before scoring. Each half includes four unsupported questions. The threshold sweep maximizes F1 on the calibration split with abstention as the positive class. The held-out scores are reported separately.

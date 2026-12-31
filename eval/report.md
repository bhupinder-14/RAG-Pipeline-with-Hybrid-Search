# NovaCloud retrieval benchmark

40 queries on 32 documents and 61 chunks. Recall and chunk MRR use the 32 answerable questions. Latency includes all queries after two warmups per mode. Generation and indexing are excluded from retrieval latency.

Linux x86_64, Python 3.12.16, 2 CPU threads, local in-memory Qdrant. Models are bge-small-en-v1.5 and ms-marco-MiniLM-L6-v2.

| Mode | Chunk Recall@5 | Doc Recall@5 | MRR@5 | p50 ms | p95 ms |
|---|---:|---:|---:|---:|---:|
| dense | 1.000 | 1.000 | 0.930 | 52.85 | 80.91 |
| bm25 | 0.938 | 0.938 | 0.906 | 0.34 | 1.83 |
| hybrid | 0.969 | 1.000 | 0.914 | 72.69 | 154.38 |
| hybrid_rerank | 1.000 | 1.000 | 0.939 | 1665.29 | 3504.70 |

## Chunk Recall@5 by question type

| Mode | Exact | Semantic | Disambiguation |
|---|---:|---:|---:|
| dense | 1.000 | 1.000 | 1.000 |
| bm25 | 1.000 | 0.818 | 1.000 |
| hybrid | 1.000 | 0.909 | 1.000 |
| hybrid_rerank | 1.000 | 1.000 | 1.000 |

## Abstention

The gate rejects scores below -9 after maximizing calibration F1 over −10 to 10 in steps of 0.5. Ties favor fewer false refusals and then proximity to −1. A positive means an unanswerable question. Only the final row uses the held-out split.

| Split | Logit | Precision | Recall | F1 | False refusals | Missed abstentions |
|---|---:|---:|---:|---:|---:|---:|
| Calibration (20) | -9 | 1.000 | 0.500 | 0.667 | 0 | 2 |
| Calibration (20) | -2 | 0.600 | 0.750 | 0.667 | 2 | 1 |
| Calibration (20) | -1 | 0.500 | 0.750 | 0.600 | 3 | 1 |
| Calibration (20) | 0 | 0.500 | 0.750 | 0.600 | 3 | 1 |
| Calibration (20) | 0.5 | 0.429 | 0.750 | 0.545 | 4 | 1 |
| Holdout (20) | -9 | 0.400 | 0.500 | 0.444 | 3 | 2 |

## Citation checks

Provider `mock` with configured cutoff -1. The denominator includes calls that returned insufficient context. A passing quote check does not establish that an answer is correct. Mock mode copies excerpts.

- **dense** had 100.0% passed across 40 calls.
- **bm25** had 100.0% passed across 39 calls.
- **hybrid** had 100.0% passed across 40 calls.
- **hybrid_rerank** had 100.0% passed across 26 calls.

One small synthetic corpus and one timing run. Use these results for local comparisons only.

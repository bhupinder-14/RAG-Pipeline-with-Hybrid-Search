"""Run against a fresh, isolated Qdrant instance. Never touch serving indexes."""

import argparse
import json
import platform
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory

from eval.metrics import calibrate, recall, reciprocal_rank, summarize
from src.api.dependencies import build_services
from src.config import Settings
from src.generation.llm_client import MockLLMClient
from src.generation.pipeline import answer_from_hits
from src.ingestion.loader import load_corpus
from src.schemas.documents import Chunk
from src.schemas.query import QueryRequest, RetrievalMode

MODES: tuple[RetrievalMode, ...] = ("dense", "bm25", "hybrid", "hybrid_rerank")


def validate(rows: list[dict], chunks: list[Chunk]):
    lookup = {c.chunk_id: c for c in chunks}
    if len(set(r["id"] for r in rows)) != len(rows):
        raise ValueError("Duplicate query ID")
    for row in rows:
        keys = row["relevant_chunk_ids"]
        if bool(keys) != row["answerable"] or {lookup[k].doc_id for k in keys} != set(
            row["relevant_doc_ids"]
        ):
            raise ValueError(f"Inconsistent labels at {row['id']}")
        if keys and not any(row["evidence"] in lookup[key].text for key in keys):
            raise ValueError(f"Missing evidence at {row['id']}")


def benchmark(settings: Settings, dataset: list[dict], with_llm: bool) -> dict:
    if settings.qdrant_url != ":memory:":
        raise ValueError("Benchmarks require an isolated in-memory collection")
    services = build_services(settings, llm=None if with_llm else MockLLMClient())
    try:
        services.index.ingest(load_corpus(settings.corpus_dir))
        retriever = services.index.retriever
        validate(dataset, retriever.bm25.chunks)
        results: dict[str, dict] = {}
        for mode in MODES:
            print(f"Benchmarking {mode}...", flush=True)
            for question in dataset[:2]:
                retriever.retrieve(question["query"], mode, 5)
            rows = []
            for q in dataset:
                hits, latency = retriever.retrieve(q["query"], mode, 5)
                ids = [h.chunk.chunk_id for h in hits]
                docs = [h.chunk.doc_id for h in hits]
                row = {
                    **q,
                    "retrieval_ms": latency.total_ms,
                    "stages_ms": latency.model_dump(),
                    "top_logit": hits[0].reranker_logit if hits else None,
                    "ranking": [
                        {
                            "id": h.chunk.chunk_id,
                            **h.model_dump(exclude={"chunk"}, exclude_none=True),
                        }
                        for h in hits
                    ],
                }
                if q["answerable"]:
                    row.update(
                        chunk_recall=recall(ids, q["relevant_chunk_ids"]),
                        doc_recall=recall(docs, q["relevant_doc_ids"]),
                        rr=reciprocal_rank(ids, q["relevant_chunk_ids"]),
                    )
                if with_llm:
                    result = answer_from_hits(
                        QueryRequest(query=q["query"], retrieval_mode=mode),
                        hits,
                        latency,
                        settings,
                        services.llm,
                    )
                    row.update(
                        generated=result.abstention_reason != "low_retrieval_confidence",
                        verified=result.verification.passed,
                        abstention_reason=result.abstention_reason,
                        verification=result.verification.model_dump(),
                        end_to_end_ms=result.latency.total_ms,
                    )
                rows.append(row)
            groups = sorted({r["category"] for r in rows if r["answerable"]})
            results[mode] = {
                "summary": summarize(rows),
                "categories": {
                    group: summarize([r for r in rows if r["category"] == group])
                    for group in groups
                },
                "rows": rows,
            }
        return {
            "environment": {
                "python": platform.python_version(),
                "platform": platform.system() + " " + platform.machine(),
                "cpu_threads": settings.cpu_threads,
                "packages": {
                    p: version(p)
                    for p in (
                        "sentence-transformers",
                        "transformers",
                        "torch",
                        "qdrant-client",
                        "rank-bm25",
                    )
                },
                "embedding_model": Path(settings.embedding_model).name,
                "reranker_model": Path(settings.reranker_model).name,
                "top_k_dense": settings.top_k_dense,
                "top_k_bm25": settings.top_k_bm25,
                "top_k_fused": settings.top_k_fused,
                "rrf_k": settings.rrf_k,
                "configured_logit": settings.rerank_abstention_logit,
                "provider": settings.llm_provider if with_llm else None,
                "warmups_per_mode": 2,
                "index": services.index.documents().model_dump(exclude={"documents"}),
            },
            "modes": results,
            "abstention": calibrate(results["hybrid_rerank"]["rows"]),
        }
    finally:
        services.close()


def report(data: dict) -> str:
    env = data["environment"]
    rows = data["modes"]["dense"]["rows"]
    n = sum(r["answerable"] for r in rows)
    lines = [
        "# NovaCloud retrieval benchmark",
        "",
        f"{len(rows)} queries on {env['index']['total_documents']} documents and {env['index']['total_chunks']} chunks. "
        f"Recall and chunk MRR use the {n} answerable questions. Latency includes all queries after "
        "two warmups per mode. Generation and indexing are excluded from retrieval latency.",
        "",
        f"{env['platform']}, Python {env['python']}, {env['cpu_threads']} CPU threads, local in-memory Qdrant. "
        f"Models are {env['embedding_model']} and {env['reranker_model']}.",
        "",
        "| Mode | Chunk Recall@5 | Doc Recall@5 | MRR@5 | p50 ms | p95 ms |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for name, mode in data["modes"].items():
        s = mode["summary"]
        lines.append(
            f"| {name} | {s['chunk_recall']:.3f} | {s['doc_recall']:.3f} | {s['mrr']:.3f} | {s['p50_ms']:.2f} | {s['p95_ms']:.2f} |"
        )
    lines += [
        "",
        "## Chunk Recall@5 by question type",
        "",
        "| Mode | Exact | Semantic | Disambiguation |",
        "|---|---:|---:|---:|",
    ]
    for name, mode in data["modes"].items():
        c = mode["categories"]
        lines.append(
            f"| {name} | {c['exact_code']['chunk_recall']:.3f} | {c['semantic']['chunk_recall']:.3f} | {c['disambiguation']['chunk_recall']:.3f} |"
        )
    gate = data["abstention"]
    selected = gate["selected"]["threshold"]
    lines += [
        "",
        "## Abstention",
        "",
        f"The gate rejects scores below {selected:g} after maximizing calibration F1 over −10 to 10 in steps of 0.5. "
        "Ties favor fewer false refusals and then proximity to −1. A positive means an unanswerable question. "
        "Only the final row uses the held-out split.",
        "",
        "| Split | Logit | Precision | Recall | F1 | False refusals | Missed abstentions |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for x in [r for r in gate["sweep"] if r["threshold"] in {-2, -1, 0, 0.5, selected}] + [
        gate["holdout"]
    ]:
        split = "Holdout" if x is gate["holdout"] else "Calibration"
        lines.append(
            f"| {split} ({x['n']}) | {x['threshold']:g} | {x['precision']:.3f} | {x['recall']:.3f} | {x['f1']:.3f} | {x['false_refusals']} | {x['missed']} |"
        )
    if env["provider"]:
        lines += [
            "",
            "## Citation checks",
            "",
            f"Provider `{env['provider']}` with configured cutoff {env['configured_logit']:g}. "
            "The denominator includes calls that returned insufficient context. A passing quote check does "
            "not establish that an answer is correct. Mock mode copies excerpts.",
            "",
        ]
        for name, mode in data["modes"].items():
            s = mode["summary"]
            rate = s["citation_pass_rate"]
            summary = (
                f"{rate:.1%} passed across {s['generated']} calls"
                if rate is not None
                else "no calls"
            )
            lines.append(f"- **{name}** had {summary}.")
    lines += [
        "",
        "One small synthetic corpus and one timing run. Use these results for local comparisons only.",
        "",
    ]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--with-llm",
        action="store_true",
        help="Run the configured generator for every mode. May incur API charges.",
    )
    parser.add_argument("--output-dir", type=Path, default=Path("eval"))
    args = parser.parse_args()
    dataset = json.loads(Path("eval/golden_dataset.json").read_text(encoding="utf8"))
    with TemporaryDirectory() as tmp:
        cfg = Settings(qdrant_url=":memory:", bm25_index_path=Path(tmp) / "index.json")
        data = benchmark(cfg, dataset, args.with_llm)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "results.json").write_text(
        json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf8"
    )
    md = report(data)
    (args.output_dir / "report.md").write_text(md, encoding="utf8")
    print(md)


if __name__ == "__main__":
    main()

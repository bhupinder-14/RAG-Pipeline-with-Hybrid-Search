from math import ceil, floor
from statistics import mean


def recall(retrieved: list[str], relevant: list[str], k: int = 5) -> float:
    targets = set(relevant)
    return len(targets.intersection(retrieved[:k])) / len(targets) if targets else 0.0


def reciprocal_rank(retrieved: list[str], relevant: list[str], k: int = 5) -> float:
    return next((1 / i for i, key in enumerate(retrieved[:k], 1) if key in relevant), 0.0)


def percentile(values: list[float], p: float) -> float:
    sorted_values = sorted(values)
    pos = (len(values) - 1) * p
    left, right = floor(pos), ceil(pos)
    return sorted_values[left] + (pos - left) * (sorted_values[right] - sorted_values[left])


def summarize(rows: list[dict]) -> dict:
    positives = [row for row in rows if row["answerable"]]
    times = [row["retrieval_ms"] for row in rows]
    attempts = [row for row in rows if row.get("generated")]
    return {
        "chunk_recall": mean(row["chunk_recall"] for row in positives),
        "doc_recall": mean(row["doc_recall"] for row in positives),
        "mrr": mean(row["rr"] for row in positives),
        "p50_ms": percentile(times, 0.5),
        "p95_ms": percentile(times, 0.95),
        "generated": len(attempts),
        "citation_pass_rate": mean(row["verified"] for row in attempts) if attempts else None,
    }


def gate_metrics(rows: list[dict], threshold: float) -> dict:
    # Positive class means that the system ought to abstain.
    rejected = [r for r in rows if r["top_logit"] is None or r["top_logit"] < threshold]
    tp = sum(not r["answerable"] for r in rejected)
    fp = len(rejected) - tp
    fn = sum(not r["answerable"] for r in rows) - tp
    precision = tp / len(rejected) if rejected else 0.0
    sensitivity = tp / (tp + fn) if tp + fn else 0.0
    return {
        "threshold": threshold,
        "precision": precision,
        "recall": sensitivity,
        "f1": 2 * tp / (2 * tp + fp + fn) if tp else 0.0,
        "false_refusals": fp,
        "missed": fn,
        "correct_abstentions": tp,
        "n": len(rows),
    }


def calibrate(rows: list[dict]) -> dict:
    train = [r for r in rows if r["split"] == "calibration"]
    test = [r for r in rows if r["split"] == "holdout"]
    sweep = [gate_metrics(train, x / 2) for x in range(-20, 21)]
    selected = max(
        sweep, key=lambda row: (row["f1"], -row["false_refusals"], -abs(row["threshold"] + 1))
    )
    return {
        "sweep": sweep,
        "selected": selected,
        "holdout": gate_metrics(test, selected["threshold"]),
    }

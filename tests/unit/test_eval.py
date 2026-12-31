import json
from pathlib import Path

import pytest

from eval.metrics import calibrate, gate_metrics, percentile, recall, reciprocal_rank
from eval.run_benchmark import validate
from src.ingestion.chunker import chunk_document
from src.ingestion.loader import load_corpus


def test_golden_labels():
    rows = json.loads(Path("eval/golden_dataset.json").read_text(encoding="utf8"))
    assert len(rows) == 40 and sum(q["answerable"] for q in rows) == 32
    for split in ("calibration", "holdout"):
        assert sum(not r["answerable"] and r["split"] == split for r in rows) == 4
    validate(rows, [c for doc in load_corpus(Path("data/corpus")) for c in chunk_document(doc)])


def test_metrics():
    assert recall(["a", "a", "x"], ["a", "b"]) == 0.5
    assert reciprocal_rank(["a", "b", "x"], ["x"]) == pytest.approx(1 / 3)
    assert reciprocal_rank(list("abcdef"), ["f"]) == 0
    assert percentile([10, 0], 0.95) == 9.5


def test_calibration_held_out():
    rows = [
        dict(split="calibration", answerable=True, top_logit=0),
        dict(split="calibration", answerable=False, top_logit=-3),
        dict(split="holdout", answerable=False, top_logit=2),
    ]
    gate = calibrate(rows)
    assert gate["selected"]["f1"] == 1
    assert gate["holdout"]["missed"] == 1
    assert gate_metrics(rows, 0)["false_refusals"] == 0

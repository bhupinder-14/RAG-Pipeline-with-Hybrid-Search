import json
import logging
from collections.abc import Iterator
from contextlib import contextmanager
from time import perf_counter

from src.schemas.query import LatencyBreakdown

logger = logging.getLogger("uvicorn.error.rag")


def event(name: str, **fields):
    logger.info(json.dumps({"event": name, **fields}, allow_nan=False))


def elapsed(start: float) -> float:
    return round((perf_counter() - start) * 1000, 3)


@contextmanager
def stage(latency: LatencyBreakdown, field: str) -> Iterator[None]:
    start = perf_counter()
    try:
        yield
    finally:
        setattr(latency, field, elapsed(start))

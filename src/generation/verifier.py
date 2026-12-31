"""Verify provenance and quote spans. This cannot prove semantic entailment."""

import re
from collections import Counter
from dataclasses import dataclass
from typing import Literal

from src.generation.abstention import FALLBACK
from src.retrieval.bm25 import STOP
from src.schemas.documents import RetrievedChunk
from src.schemas.query import LLMGroundedOutput, VerificationReport, VerifiedCitation

MARKER = re.compile(r"(?<!\w)\[([^\[\]\n]{1,256})\]")
TOKENS = re.compile(r"[-+]?\d+(?:\.\d+)?%?|\w+(?:[-_.]\w+)*")
NEGATION = {"not", "no", "never", "without", "cannot", "forbidden", "banned", "except"}
Match = Literal["exact_substring", "normalized_substring", "token_overlap"]


@dataclass
class VerificationResult:
    answer: str
    citations: list[VerifiedCitation]
    report: VerificationReport
    reason: str | None = None


def normalize(text: str) -> str:
    return " ".join(text.lower().translate(str.maketrans("", "", "*`#")).split())


def match_quote(quote: str, text: str) -> Match | None:
    q, body = normalize(quote), normalize(text)
    if not q or not any(ch.isalnum() for ch in q):
        return None
    if quote in text:
        return "exact_substring"
    if q in body:
        return "normalized_substring"
    words = TOKENS.findall(q)
    terms = [t for t in words if t not in STOP]
    if len(words) < 5 or len(terms) < 4:
        return None
    # Multiset overlap avoids credit for repeating a single term. Never relax numbers
    # or negation, even if a near-copy would exceed the overlap cutoff.
    source = Counter(TOKENS.findall(body))
    query = Counter(terms)
    if any(term in NEGATION or any(c.isdigit() for c in term) for term in query - source):
        return None
    if any(t in source and t not in query for t in NEGATION):
        return None
    if sum((query & source).values()) / len(terms) >= 0.8:
        return "token_overlap"
    return None


def verify(
    output: LLMGroundedOutput, hits: list[RetrievedChunk], strict_mode: bool = True
) -> VerificationResult:
    allowed = {h.chunk.chunk_id: h for h in hits}
    verified = []
    report = VerificationReport(
        passed=False, total_claimed_citations=len(output.citations), verified_citations_count=0
    )
    for citation in output.citations:
        key = citation.chunk_id
        hit = allowed.get(key)
        if not hit:
            report.dropped_invalid_chunk_ids.append(key)
            continue
        c = hit.chunk
        kind = match_quote(citation.quote, c.text)
        if not kind:
            report.dropped_ungrounded_quotes.append(key)
            continue
        verified.append(
            VerifiedCitation(
                chunk_id=key,
                doc_id=c.doc_id,
                source_file=c.source_file,
                section_title=c.section_title,
                page_number=c.page_number,
                quote=citation.quote,
                reranker_score=hit.reranker_logit,
                match_type=kind,
            )
        )

    ids = {v.chunk_id for v in verified}

    def reconcile(match: re.Match) -> str:
        if match[1] in ids:
            return match[0]
        report.dropped_orphan_inline_markers.append(match[1])
        return ""

    answer = MARKER.sub(reconcile, output.answer).strip()
    # Split on sentence punctuation or newlines. A version like v2.4 stays intact.
    sentences = [
        s for s in re.split(r"(?<=[.!?])\s+|\n+", answer) if re.search(r"\w", MARKER.sub("", s))
    ]
    report.uncited_sentences = sum(not any(k in ids for k in MARKER.findall(s)) for s in sentences)
    report.verified_citations_count = len(verified)
    reason = None
    if not output.sufficient_context:
        reason = "llm_insufficient_context"
    elif not verified or not sentences or (strict_mode and report.uncited_sentences):
        reason = "citation_verification_failed"
    if reason:
        report.fallback_triggered = True
        return VerificationResult(FALLBACK, [], report, reason)
    report.passed = True
    return VerificationResult(answer, verified, report)

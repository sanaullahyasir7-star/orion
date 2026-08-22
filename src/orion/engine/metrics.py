"""Deterministic retrieval and answer metrics.

These metrics require no LLM calls, so they are free and fast.
LLM-as-a-judge will be added later to supplement them.
"""
from collections import Counter


def _normalize(text: str) -> list[str]:
    """Lowercase and split into simple word tokens."""
    cleaned = text.lower().replace(".", " ").replace(",", " ").replace("?", " ")
    return [token for token in cleaned.split() if token]


def recall_at_k(retrieved: list[str], relevant: list[str], k: int) -> float:
    """Fraction of relevant documents found in the top-k retrieved."""
    if not relevant:
        return 0.0
    top_k = retrieved[:k]
    hits = sum(1 for doc in relevant if doc in top_k)
    return hits / len(relevant)


def precision_at_k(retrieved: list[str], relevant: list[str], k: int) -> float:
    """Fraction of top-k retrieved documents that are relevant."""
    top_k = retrieved[:k]
    if not top_k:
        return 0.0
    hits = sum(1 for doc in top_k if doc in relevant)
    return hits / len(top_k)


def reciprocal_rank(retrieved: list[str], relevant: list[str]) -> float:
    """1 / rank of the first relevant document (0 if none found)."""
    for rank, doc in enumerate(retrieved, start=1):
        if doc in relevant:
            return 1.0 / rank
    return 0.0


def token_f1(prediction: str, reference: str) -> float:
    """SQuAD-style token overlap F1 between answer and ground truth."""
    pred_tokens = _normalize(prediction)
    ref_tokens = _normalize(reference)
    if not pred_tokens or not ref_tokens:
        return 0.0
    common = Counter(pred_tokens) & Counter(ref_tokens)
    num_same = sum(common.values())
    if num_same == 0:
        return 0.0
    precision = num_same / len(pred_tokens)
    recall = num_same / len(ref_tokens)
    return 2 * precision * recall / (precision + recall)

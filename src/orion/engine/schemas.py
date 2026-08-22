"""Pydantic schemas for the evaluation engine."""
from pydantic import BaseModel


class EvalItem(BaseModel):
    """A single evaluation example with ground truth."""

    id: str
    question: str
    ground_truth_answer: str
    relevant_docs: list[str]


class ItemMetrics(BaseModel):
    """Deterministic metrics for one evaluated item."""

    item_id: str
    recall_at_k: float
    precision_at_k: float
    mrr: float
    answer_correctness: float
    latency_seconds: float
    cost_usd: float


class EvaluationResult(BaseModel):
    """Aggregated metrics over a dataset split."""

    split: str
    num_items: int
    avg_recall_at_k: float
    avg_precision_at_k: float
    avg_mrr: float
    avg_answer_correctness: float
    avg_latency_seconds: float
    total_cost_usd: float
    items: list[ItemMetrics]

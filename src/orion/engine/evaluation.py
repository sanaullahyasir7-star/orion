"""Evaluation engine: runs a RAG pipeline over a dataset and scores it."""
from collections.abc import Callable

from orion.engine.metrics import (
    precision_at_k,
    reciprocal_rank,
    recall_at_k,
    token_f1,
)
from orion.engine.schemas import EvalItem, EvaluationResult, ItemMetrics

PipelineFn = Callable[[str], dict]


class EvaluationEngine:
    """Scores any RAG pipeline against an evaluation dataset."""

    def __init__(self, pipeline: PipelineFn, top_k: int = 2):
        self.pipeline = pipeline
        self.top_k = top_k

    def evaluate(self, items: list[EvalItem], split: str = "public") -> EvaluationResult:
        """Run the pipeline on every item and aggregate deterministic metrics."""
        if not items:
            raise ValueError("No items to evaluate.")

        item_metrics: list[ItemMetrics] = []
        for item in items:
            result = self.pipeline(item.question)
            retrieved = result["context"]
            item_metrics.append(
                ItemMetrics(
                    item_id=item.id,
                    recall_at_k=recall_at_k(retrieved, item.relevant_docs, self.top_k),
                    precision_at_k=precision_at_k(retrieved, item.relevant_docs, self.top_k),
                    mrr=reciprocal_rank(retrieved, item.relevant_docs),
                    answer_correctness=token_f1(result["answer"], item.ground_truth_answer),
                    latency_seconds=result["latency"],
                    cost_usd=result["cost"],
                )
            )

        n = len(item_metrics)
        return EvaluationResult(
            split=split,
            num_items=n,
            avg_recall_at_k=sum(m.recall_at_k for m in item_metrics) / n,
            avg_precision_at_k=sum(m.precision_at_k for m in item_metrics) / n,
            avg_mrr=sum(m.mrr for m in item_metrics) / n,
            avg_answer_correctness=sum(m.answer_correctness for m in item_metrics) / n,
            avg_latency_seconds=sum(m.latency_seconds for m in item_metrics) / n,
            total_cost_usd=sum(m.cost_usd for m in item_metrics),
            items=item_metrics,
        )

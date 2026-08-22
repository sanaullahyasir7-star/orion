"""Designs controlled experiments from hypotheses."""
from pydantic import BaseModel, Field

from orion.models.hypothesis import Hypothesis


class ExperimentDraft(BaseModel):
    """A fully specified, reproducible experiment."""

    name: str
    baseline_config: dict
    changed_variable: str
    controlled_variables: dict
    dataset_split: str
    experiment_config: dict
    expected_result: str
    success_criteria: dict
    cost_limit_usd: float
    latency_limit_sec: float
    rollback_strategy: str


class ExperimentDesigner:
    """Maps each hypothesis to a controlled experiment configuration."""

    def design(self, hypothesis: Hypothesis) -> ExperimentDraft:
        if hypothesis.key == "H1":
            return ExperimentDraft(
                name="EXP-hybrid-retrieval",
                baseline_config={"retriever": "bm25", "top_k": 2},
                changed_variable="retriever: bm25 -> hybrid",
                controlled_variables={"generator": "auto", "dataset": "public"},
                dataset_split="public",
                experiment_config={"retriever": "hybrid", "top_k": 2},
                expected_result=hypothesis.expected_outcome,
                success_criteria={"min_recall_gain": 0.15},
                cost_limit_usd=0.50,
                latency_limit_sec=2.5,
                rollback_strategy="No persistent changes; default config remains bm25.",
            )
        if hypothesis.key == "H2":
            return ExperimentDraft(
                name="EXP-topk-4",
                baseline_config={"retriever": "bm25", "top_k": 2},
                changed_variable="top_k: 2 -> 4",
                controlled_variables={"retriever": "bm25", "generator": "auto", "dataset": "public"},
                dataset_split="public",
                experiment_config={"retriever": "bm25", "top_k": 4},
                expected_result=hypothesis.expected_outcome,
                success_criteria={"min_recall_gain": 0.10},
                cost_limit_usd=0.50,
                latency_limit_sec=2.5,
                rollback_strategy="No persistent changes; default top_k remains 2.",
            )
        if hypothesis.key == "H3":
            return ExperimentDraft(
                name="EXP-real-llm-generator",
                baseline_config={"retriever": "bm25", "top_k": 2, "generator": "auto"},
                changed_variable="generator: mock -> llm",
                controlled_variables={"retriever": "bm25", "top_k": 2, "dataset": "public"},
                dataset_split="public",
                experiment_config={"retriever": "bm25", "top_k": 2, "generator": "llm"},
                expected_result=hypothesis.expected_outcome,
                success_criteria={"min_correctness_gain": 0.10},
                cost_limit_usd=0.50,
                latency_limit_sec=2.5,
                rollback_strategy="No persistent changes; generator remains auto.",
            )
        return ExperimentDraft(
            name=f"EXP-{hypothesis.key.lower()}-generic",
            baseline_config={"retriever": "bm25", "top_k": 2},
            changed_variable="manual configuration required",
            controlled_variables={"dataset": "public"},
            dataset_split="public",
            experiment_config={"retriever": "bm25", "top_k": 2},
            expected_result=hypothesis.expected_outcome,
            success_criteria={"min_recall_gain": 0.0},
            cost_limit_usd=0.50,
            latency_limit_sec=2.5,
            rollback_strategy="No persistent changes.",
        )

"""Evidence-first hypothesis generation.

Generates competing hypotheses from deterministic evaluation evidence.
Optionally augments evidence with historical matches from research memory.
"""
from pydantic import BaseModel, Field

from orion.engine.schemas import EvaluationResult


class HypothesisDraft(BaseModel):
    """A hypothesis before it is persisted."""

    key: str
    description: str
    evidence: list[str]
    contradictory_evidence: list[str] = Field(default_factory=list)
    confidence: float
    proposed_experiment: str
    expected_outcome: str


class HypothesisEngine:
    """Derives competing hypotheses from per-item evaluation evidence."""

    def __init__(self, objectives: dict):
        self.objectives = objectives

    def generate(
        self,
        result: EvaluationResult,
        historical: list[dict] | None = None,
    ) -> list[HypothesisDraft]:
        n = result.num_items
        retrieval_failures = [m for m in result.items if m.recall_at_k < 1.0]
        generation_failures = [
            m for m in result.items
            if m.recall_at_k >= 1.0 and m.answer_correctness < 0.5
        ]

        # Historical evidence relevant to retrieval, from research memory.
        historical_retrieval = [
            h for h in (historical or [])
            if "retrieval" in h.get("tags", [])
            and h.get("outcome", "") not in ("REJECTED", "FAILED", "REGRESSION")
        ]

        drafts: list[HypothesisDraft] = []

        if retrieval_failures:
            share = len(retrieval_failures) / n
            evidence = [
                f"Average Recall@2 is {result.avg_recall_at_k:.2f}, below target.",
                f"{len(retrieval_failures)} of {n} evaluated items failed to retrieve the relevant document.",
                "Failing items: " + ", ".join(m.item_id for m in retrieval_failures[:5]) + ".",
            ]
            confidence = round(min(0.95, 0.5 + 0.5 * share), 2)
            if historical_retrieval:
                match = historical_retrieval[0]
                evidence.append(
                    f"Historical evidence: {match['summary']} outcome={match['outcome']}."
                )
                confidence = round(min(0.95, confidence + 0.05), 2)

            drafts.append(HypothesisDraft(
                key="H1",
                description="Lexical retrieval gap: the BM25 retriever misses semantically relevant documents.",
                evidence=evidence,
                contradictory_evidence=[
                    f"{n - len(retrieval_failures)} of {n} items retrieved the relevant document via keyword overlap."
                ],
                confidence=confidence,
                proposed_experiment="Compare BM25 against hybrid retrieval (keyword + semantic) on the public set.",
                expected_outcome="Recall@2 improves by at least 0.15 while latency stays below 2.5s.",
            ))

        if result.avg_precision_at_k < result.avg_recall_at_k:
            drafts.append(HypothesisDraft(
                key="H2",
                description="Noisy retrieval: the retriever returns irrelevant context that dilutes the answer.",
                evidence=[
                    f"Average Precision@2 is {result.avg_precision_at_k:.2f}, lower than Recall@2 ({result.avg_recall_at_k:.2f}).",
                ],
                contradictory_evidence=[
                    "Low precision may simply reflect a small top_k rather than a scoring problem."
                ],
                confidence=0.45,
                proposed_experiment="Increase top_k from 2 to 4 and compare Precision@K and Recall@K.",
                expected_outcome="Recall increases while precision changes measurably.",
            ))

        if generation_failures:
            drafts.append(HypothesisDraft(
                key="H3",
                description="Generation weakness: the generator ignores or distorts retrieved context.",
                evidence=[
                    f"{len(generation_failures)} of {n} items retrieved the relevant document but scored below 0.5 answer F1.",
                    "Affected items: " + ", ".join(m.item_id for m in generation_failures[:5]) + ".",
                ],
                contradictory_evidence=[
                    "With the mock generator, failures may reflect the mock rather than a real LLM."
                ],
                confidence=round(min(0.9, 0.4 + 0.5 * len(generation_failures) / n), 2),
                proposed_experiment="Swap the mock generator for a real LLM with a strict grounding prompt on failing items.",
                expected_outcome="Answer F1 on retrieval-successful items rises above 0.8.",
            ))

        drafts.append(HypothesisDraft(
            key="H4",
            description="Evaluation data issue: some ground-truth answers may be too strict or ambiguous.",
            evidence=[
                "Token-F1 penalizes correct answers that use different wording than the ground truth.",
            ],
            contradictory_evidence=[
                "Most items score consistently, suggesting the dataset is largely sound."
            ],
            confidence=0.25,
            proposed_experiment="Manually review items where retrieval succeeded but answer F1 is low.",
            expected_outcome="At most 1-2 items are reclassified as dataset issues.",
        ))

        drafts.append(HypothesisDraft(
            key="H5",
            description="Model capacity: the generator model may be too weak for the task.",
            evidence=[
                "The baseline currently uses a mock/naive generator rather than a real LLM.",
            ],
            contradictory_evidence=[
                "Retrieval failures cannot be explained by model capacity."
            ],
            confidence=0.2,
            proposed_experiment="Route generation to gpt-4o-mini and re-evaluate answer F1.",
            expected_outcome="Answer F1 improves while cost stays below $0.015 per request.",
        ))

        return sorted(drafts, key=lambda d: d.confidence, reverse=True)

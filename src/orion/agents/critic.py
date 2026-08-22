"""The Critic reviews experiment results and attempts to disprove their value."""
import json

from pydantic import BaseModel

from orion.models.experiment import Experiment, ExperimentRun


class CritiqueResult(BaseModel):
    """The Critic's verdict on a completed experiment run."""

    is_approved: bool
    notes: list[str]


class Critic:
    """Evaluates experiments for hidden flaws, overfitting, and bottlenecks."""

    def review(self, experiment: Experiment, run: ExperimentRun) -> CritiqueResult:
        if run.status != "COMPLETED" or not run.result_metrics:
            return CritiqueResult(
                is_approved=False,
                notes=["Run did not complete; nothing to approve."],
            )

        metrics = json.loads(run.result_metrics)
        base = metrics.get("baseline", {})
        exp = metrics.get("experiment", {})

        recall_gain = exp.get("avg_recall_at_k", 0.0) - base.get("avg_recall_at_k", 0.0)
        f1_gain = (
            exp.get("avg_answer_correctness", 0.0) - base.get("avg_answer_correctness", 0.0)
        )

        # Rule 1: hard budget/latency limits are non-negotiable.
        if run.cost_usd > experiment.cost_limit_usd:
            return CritiqueResult(
                is_approved=False,
                notes=[f"REJECT: cost ${run.cost_usd:.4f} exceeds limit ${experiment.cost_limit_usd:.2f}."],
            )
        if run.avg_latency_sec > experiment.latency_limit_sec:
            return CritiqueResult(
                is_approved=False,
                notes=[
                    f"REJECT: latency {run.avg_latency_sec:.3f}s exceeds limit "
                    f"{experiment.latency_limit_sec:.2f}s."
                ],
            )

        # Rule 2: retrieval gains without answer gains are a false positive.
        if recall_gain > 0.05 and f1_gain <= 0.001:
            return CritiqueResult(
                is_approved=False,
                notes=[
                    "REJECT: retrieval improved but answer quality did not. "
                    "The generator cannot use the extra context (generation bottleneck)."
                ],
            )

        notes: list[str] = []

        # Rule 3: suspiciously large gains deserve skepticism.
        if recall_gain > 0.40:
            notes.append(
                "WARNING: recall gain above 0.40 is suspiciously large; "
                "verify there is no data leakage before deployment."
            )

        # Rule 4: keep the global objective in view.
        if exp.get("avg_answer_correctness", 0.0) < 0.85:
            notes.append(
                f"NOTE: answer F1 {exp.get('avg_answer_correctness', 0.0):.3f} "
                "is still below the 0.85 objective."
            )

        if not notes:
            notes.append("No flaws found; experiment approved.")

        return CritiqueResult(is_approved=True, notes=notes)

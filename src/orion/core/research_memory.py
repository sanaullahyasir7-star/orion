"""Research memory: stores lessons from experiments and recalls similar ones."""
import json
import math
from collections import Counter

from sqlalchemy.orm import Session

from orion.engine.metrics import _normalize
from orion.models.experiment import Experiment, ExperimentRun
from orion.models.memory import ResearchMemory

TAG_VOCAB = [
    "retrieval", "hybrid", "bm25", "top_k", "generator",
    "prompt", "latency", "cost", "dataset",
]


def _cosine(a: list[str], b: list[str]) -> float:
    ca, cb = Counter(a), Counter(b)
    common = sum((ca & cb).values())
    if common == 0:
        return 0.0
    denom = math.sqrt(sum(v * v for v in ca.values())) * math.sqrt(
        sum(v * v for v in cb.values())
    )
    return common / denom


class ResearchMemoryStore:
    """Writes experiment lessons and recalls historically similar evidence."""

    def __init__(self, db: Session):
        self.db = db

    def record(self, experiment: Experiment, run: ExperimentRun) -> ResearchMemory:
        deltas = json.loads(run.result_metrics or "{}").get("deltas", {})
        recall_gain = deltas.get("recall_gain", 0.0)

        if not run.is_approved:
            outcome = "REJECTED"
            lesson = (json.loads(run.critique_notes or "[]") or ["Experiment rejected."])[0]
        else:
            outcome = run.validation_status or "APPROVED"
            lesson = (
                "Retrieval improvements must also move answer quality; "
                "validate on hidden data before trusting public gains."
            )

        text = f"{experiment.name} {experiment.changed_variable}".lower()
        tags = [t for t in TAG_VOCAB if t in text]

        entry = ResearchMemory(
            investigation_id=experiment.investigation_id,
            experiment_name=experiment.name,
            outcome=outcome,
            summary=(
                f"{experiment.name}: {experiment.changed_variable}; "
                f"recall gain {recall_gain:+.3f}."
            ),
            lesson=lesson,
            tags=json.dumps(tags),
            metrics_snapshot=json.dumps(deltas),
        )
        self.db.add(entry)
        self.db.commit()
        self.db.refresh(entry)
        return entry

    def store_for_investigation(self, investigation_id: str) -> list[ResearchMemory]:
        """Idempotently store one memory entry per critiqued run."""
        self.db.query(ResearchMemory).filter_by(investigation_id=investigation_id).delete()

        runs = (
            self.db.query(ExperimentRun)
            .join(Experiment, Experiment.id == ExperimentRun.experiment_id)
            .filter(Experiment.investigation_id == investigation_id)
            .all()
        )
        entries = []
        for run in runs:
            if run.critique_notes is None:
                continue
            experiment = self.db.query(Experiment).filter_by(id=run.experiment_id).first()
            entries.append(self.record(experiment, run))
        return entries

    def recall_similar(self, problem: str, top_k: int = 3) -> list[ResearchMemory]:
        """Deterministic lexical recall over summaries, lessons, and tags."""
        problem_tokens = _normalize(problem)
        if not problem_tokens:
            return []

        scored = []
        for entry in self.db.query(ResearchMemory).all():
            corpus = _normalize(
                f"{entry.summary} {entry.lesson} {' '.join(json.loads(entry.tags))}"
            )
            score = _cosine(problem_tokens, corpus)
            if score > 0:
                scored.append((score, entry.created_at, entry))

        scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
        return [entry for _, _, entry in scored[:top_k]]

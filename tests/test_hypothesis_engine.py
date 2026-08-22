import json

from orion.agents.hypothesis_engine import HypothesisEngine
from orion.core.database import Base, SessionLocal, engine
from orion.core.orchestrator import Orchestrator
from orion.engine.schemas import EvaluationResult, ItemMetrics
from orion.models.hypothesis import Hypothesis
from orion.models.investigation import Investigation
from orion.models.project import Project


def _item(item_id: str, recall: float, correctness: float) -> ItemMetrics:
    return ItemMetrics(
        item_id=item_id, recall_at_k=recall, precision_at_k=recall,
        mrr=recall, answer_correctness=correctness,
        latency_seconds=0.001, cost_usd=0.0,
    )


def _result() -> EvaluationResult:
    items = [
        _item("a", 0.0, 0.1),  # retrieval failure
        _item("b", 0.0, 0.0),  # retrieval failure
        _item("c", 1.0, 0.2),  # generation failure
        _item("d", 1.0, 0.9),  # success
    ]
    n = len(items)
    return EvaluationResult(
        split="public", num_items=n,
        avg_recall_at_k=sum(i.recall_at_k for i in items) / n,
        avg_precision_at_k=sum(i.precision_at_k for i in items) / n,
        avg_mrr=sum(i.mrr for i in items) / n,
        avg_answer_correctness=sum(i.answer_correctness for i in items) / n,
        avg_latency_seconds=0.001, total_cost_usd=0.0, items=items,
    )


def test_engine_generates_competing_hypotheses():
    hypo_engine = HypothesisEngine(objectives={"target_accuracy": 0.85})
    drafts = hypo_engine.generate(_result())

    keys = [d.key for d in drafts]
    assert "H1" in keys  # retrieval hypothesis
    assert "H3" in keys  # generation hypothesis
    assert "H4" in keys and "H5" in keys  # competing alternatives

    confs = [d.confidence for d in drafts]
    assert confs == sorted(confs, reverse=True)  # ranked by confidence

    h1 = next(d for d in drafts if d.key == "H1")
    assert h1.confidence > 0.5
    assert h1.evidence and h1.proposed_experiment and h1.expected_outcome
    assert h1.contradictory_evidence  # must consider counter-evidence


def test_orchestrator_persists_hypotheses():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        project = Project(name="Hypothesis Test Project", description="t")
        db.add(project)
        db.commit()
        db.refresh(project)

        orch = Orchestrator(db)
        inv = orch.run_baseline_investigation(project.id)
        assert inv.status == "DIAGNOSING"

        rows = orch.generate_hypotheses(inv.id)
        assert len(rows) >= 3
        db.refresh(inv)
        assert inv.status == "HYPOTHESES_GENERATED"

        stored = db.query(Hypothesis).filter_by(investigation_id=inv.id).all()
        assert len(stored) == len(rows)
        top = max(stored, key=lambda h: h.confidence)
        evidence = json.loads(top.evidence)
        assert isinstance(evidence, list) and evidence
    finally:
        db.rollback()
        db.query(Hypothesis).delete()
        db.query(Investigation).delete()
        db.query(Project).delete()
        db.commit()
        db.close()
        Base.metadata.drop_all(bind=engine)

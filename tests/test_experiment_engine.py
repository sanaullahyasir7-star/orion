import json

from orion.agents.experiment_designer import ExperimentDesigner
from orion.core.database import Base, SessionLocal, engine
from orion.core.orchestrator import Orchestrator
from orion.engine.dataset import load_dataset
from orion.engine.evaluation import EvaluationEngine
from orion.models.experiment import Experiment, ExperimentRun
from orion.models.hypothesis import Hypothesis
from orion.models.investigation import Investigation
from orion.models.project import Project
from target_rag.main import run_rag_pipeline


def test_designer_produces_full_spec():
    hypo = Hypothesis(
        investigation_id="x", key="H1", description="d",
        evidence="[]", contradictory_evidence="[]", confidence=0.7,
        proposed_experiment="p", expected_outcome="Recall improves.",
    )
    draft = ExperimentDesigner().design(hypo)

    assert draft.baseline_config and draft.experiment_config
    assert draft.changed_variable
    assert draft.controlled_variables
    assert draft.dataset_split == "public"
    assert draft.success_criteria
    assert draft.cost_limit_usd > 0
    assert draft.latency_limit_sec > 0
    assert draft.rollback_strategy


def test_hybrid_retriever_beats_baseline():
    items = load_dataset("public")
    base = EvaluationEngine(
        lambda q: run_rag_pipeline(q, {"retriever": "bm25", "top_k": 2}), top_k=2
    ).evaluate(items)
    hybrid = EvaluationEngine(
        lambda q: run_rag_pipeline(q, {"retriever": "hybrid", "top_k": 2}), top_k=2
    ).evaluate(items)
    assert hybrid.avg_recall_at_k > base.avg_recall_at_k


def test_executor_records_run_and_result():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        project = Project(name="Experiment Test Project", description="t")
        db.add(project)
        db.commit()
        db.refresh(project)

        orch = Orchestrator(db)
        inv = orch.run_baseline_investigation(project.id)
        orch.generate_hypotheses(inv.id)
        experiments = orch.design_experiments(inv.id)
        assert len(experiments) >= 1

        run = orch.run_experiment(experiments[0].id)

        assert run.status == "COMPLETED"
        assert experiments[0].status in ("SUCCESS", "FAILED")

        metrics = json.loads(run.result_metrics)
        assert "baseline" in metrics and "experiment" in metrics
        assert isinstance(metrics["success"], bool)
    finally:
        db.rollback()
        db.query(ExperimentRun).delete()
        db.query(Experiment).delete()
        db.query(Hypothesis).delete()
        db.query(Investigation).delete()
        db.query(Project).delete()
        db.commit()
        db.close()
        Base.metadata.drop_all(bind=engine)

import json

from orion.agents.critic import Critic
from orion.core.database import Base, SessionLocal, engine
from orion.core.orchestrator import Orchestrator
from orion.models.experiment import Experiment, ExperimentRun
from orion.models.hypothesis import Hypothesis
from orion.models.investigation import Investigation
from orion.models.project import Project


def _experiment() -> Experiment:
    return Experiment(
        investigation_id="i", hypothesis_id="h", name="EXP-test",
        baseline_config="{}", changed_variable="x", controlled_variables="{}",
        dataset_split="public", experiment_config="{}", expected_result="e",
        success_criteria="{}", cost_limit_usd=0.5, latency_limit_sec=2.5,
        rollback_strategy="r",
    )


def _run(recall_base, recall_exp, f1_base, f1_exp, cost=0.0, latency=0.001):
    metrics = {
        "baseline": {"avg_recall_at_k": recall_base, "avg_answer_correctness": f1_base},
        "experiment": {"avg_recall_at_k": recall_exp, "avg_answer_correctness": f1_exp},
    }
    return ExperimentRun(
        experiment_id="e", status="COMPLETED",
        result_metrics=json.dumps(metrics), cost_usd=cost, avg_latency_sec=latency,
    )


def test_critic_approves_genuine_improvement():
    result = Critic().review(_experiment(), _run(0.55, 0.89, 0.64, 0.80))
    assert result.is_approved


def test_critic_rejects_generation_bottleneck():
    result = Critic().review(_experiment(), _run(0.55, 0.78, 0.64, 0.64))
    assert not result.is_approved
    assert any("generation bottleneck" in n.lower() for n in result.notes)


def test_critic_rejects_cost_violation():
    result = Critic().review(_experiment(), _run(0.55, 0.90, 0.64, 0.90, cost=1.0))
    assert not result.is_approved


def test_orchestrator_persists_critique():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        project = Project(name="Critic Test Project", description="t")
        db.add(project)
        db.commit()
        db.refresh(project)

        orch = Orchestrator(db)
        inv = orch.run_baseline_investigation(project.id)
        orch.generate_hypotheses(inv.id)
        experiments = orch.design_experiments(inv.id)

        run = orch.run_experiment(experiments[0].id)
        run = orch.critique_experiment(run.id)

        assert run.critique_notes is not None
        assert isinstance(json.loads(run.critique_notes), list)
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

import json

import pytest

from orion.core.database import Base, SessionLocal, engine
from orion.core.orchestrator import Orchestrator
from orion.engine.dataset import load_dataset
from orion.models.experiment import Experiment, ExperimentRun
from orion.models.hypothesis import Hypothesis
from orion.models.investigation import Investigation
from orion.models.project import Project


def _run_full_flow(db):
    project = Project(name="Validation Test Project", description="t")
    db.add(project)
    db.commit()
    db.refresh(project)

    orch = Orchestrator(db)
    inv = orch.run_baseline_investigation(project.id)
    orch.generate_hypotheses(inv.id)
    experiments = orch.design_experiments(inv.id)

    runs = []
    for experiment in experiments:
        run = orch.run_experiment(experiment.id)
        run = orch.critique_experiment(run.id)
        runs.append(run)
    return orch, runs


def test_validation_requires_critic_approval():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        orch, runs = _run_full_flow(db)
        rejected = next(r for r in runs if not r.is_approved)
        with pytest.raises(ValueError):
            orch.validate_on_hidden(rejected.id)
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


def test_approved_run_validates_on_hidden():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        orch, runs = _run_full_flow(db)
        approved = next(r for r in runs if r.is_approved)

        run = orch.validate_on_hidden(approved.id)

        assert run.validation_status in (
            "GENERALIZES", "GENERALIZES_WITH_WARNING", "REGRESSION"
        )
        hidden = json.loads(run.hidden_metrics)
        expected_items = len(load_dataset("hidden", allow_hidden=True))
        assert hidden["baseline"]["num_items"] == expected_items
        assert hidden["experiment"]["num_items"] == expected_items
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

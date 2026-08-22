import json

from orion.core.database import Base, SessionLocal, engine
from orion.core.orchestrator import Orchestrator
from orion.core.research_memory import ResearchMemoryStore
from orion.models.experiment import Experiment, ExperimentRun
from orion.models.hypothesis import Hypothesis
from orion.models.investigation import Investigation
from orion.models.memory import ResearchMemory
from orion.models.project import Project


def _full_flow(db, name):
    project = Project(name=name, description="t")
    db.add(project)
    db.commit()
    db.refresh(project)

    orch = Orchestrator(db)
    inv = orch.run_baseline_investigation(project.id)
    orch.generate_hypotheses(inv.id)
    experiments = orch.design_experiments(inv.id)
    for experiment in experiments:
        run = orch.run_experiment(experiment.id)
        run = orch.critique_experiment(run.id)
        if run.is_approved:
            orch.validate_on_hidden(run.id)
    return orch, inv


def _cleanup(db):
    db.rollback()
    db.query(ResearchMemory).delete()
    db.query(ExperimentRun).delete()
    db.query(Experiment).delete()
    db.query(Hypothesis).delete()
    db.query(Investigation).delete()
    db.query(Project).delete()
    db.commit()
    db.close()
    Base.metadata.drop_all(bind=engine)


def test_memory_store_and_recall():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        orch, inv = _full_flow(db, "Memory Project A")
        entries = orch.store_research_memories(inv.id)
        assert len(entries) >= 2
        assert any(e.outcome == "REJECTED" for e in entries)  # failures are stored too

        store = ResearchMemoryStore(db)
        matches = store.recall_similar("retrieval recall dropped")
        assert matches
        assert any("retrieval" in json.loads(m.tags) for m in matches)
    finally:
        _cleanup(db)


def test_new_investigation_uses_historical_evidence():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        orch, inv = _full_flow(db, "Memory Project A")
        orch.store_research_memories(inv.id)

        project_b = Project(name="Memory Project B", description="t")
        db.add(project_b)
        db.commit()
        db.refresh(project_b)

        inv_b = orch.run_baseline_investigation(project_b.id)
        hypos = orch.generate_hypotheses(inv_b.id)

        h1 = next(h for h in hypos if h.key == "H1")
        evidence = json.loads(h1.evidence)
        assert any("historical evidence" in e.lower() for e in evidence)
        assert h1.confidence >= 0.72  # boosted by history
    finally:
        _cleanup(db)

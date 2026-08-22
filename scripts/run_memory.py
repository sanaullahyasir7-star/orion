"""Stores research memories and demonstrates recall on a new investigation."""
import json

from orion.core.database import Base, SessionLocal, engine
from orion.core.orchestrator import Orchestrator
from orion.core.research_memory import ResearchMemoryStore
from orion.models.experiment import Experiment, ExperimentRun
from orion.models.investigation import Investigation
from orion.models.project import Project


def _flow(orch: Orchestrator, db, project: Project) -> Investigation:
    investigation = (
        db.query(Investigation)
        .filter_by(project_id=project.id)
        .order_by(Investigation.created_at.desc())
        .first()
    )
    if investigation is None or investigation.status == "INITIATED":
        investigation = orch.run_baseline_investigation(project.id)
    if investigation.status == "DIAGNOSING":
        orch.generate_hypotheses(investigation.id)
    if investigation.status == "HYPOTHESES_GENERATED":
        orch.design_experiments(investigation.id)

    experiments = (
        db.query(Experiment).filter_by(investigation_id=investigation.id).all()
    )
    for experiment in experiments:
        run = (
            db.query(ExperimentRun)
            .filter_by(experiment_id=experiment.id)
            .order_by(ExperimentRun.created_at.desc())
            .first()
        )
        if run is None or run.status == "RUNNING":
            run = orch.run_experiment(experiment.id)
        if run.critique_notes is None:
            run = orch.critique_experiment(run.id)
        if run.is_approved and run.validation_status is None:
            run = orch.validate_on_hidden(run.id)
    return investigation


def main() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    orch = Orchestrator(db)

    project = db.query(Project).filter_by(name="Test RAG System").first()
    if not project:
        project = Project(name="Test RAG System", description="Baseline RAG")
        db.add(project)
        db.commit()
        db.refresh(project)

    investigation = _flow(orch, db, project)
    memories = orch.store_research_memories(investigation.id)

    print("--- RESEARCH MEMORY STORED ---")
    for m in memories:
        print(f"[{m.outcome}] {m.summary}")
        print(f"   lesson: {m.lesson}")

    store = ResearchMemoryStore(db)
    matches = store.recall_similar("retrieval recall dropped on our RAG system")
    print("\n--- RECALL: 'retrieval recall dropped on our RAG system' ---")
    for m in matches:
        print(f"match: [{m.outcome}] {m.summary}")

    # A brand-new investigation now benefits from history
    project2 = db.query(Project).filter_by(name="Second RAG System").first()
    if not project2:
        project2 = Project(name="Second RAG System", description="New system")
        db.add(project2)
        db.commit()
        db.refresh(project2)

    inv2 = orch.run_baseline_investigation(project2.id)
    hypos = orch.generate_hypotheses(inv2.id)
    h1 = next((h for h in hypos if h.key == "H1"), None)

    print("\n--- NEW INVESTIGATION: H1 evidence ---")
    if h1:
        print(f"confidence: {h1.confidence}")
        for line in json.loads(h1.evidence):
            print(f"   {line}")
    else:
        print("   (no H1 generated)")

    db.close()


if __name__ == "__main__":
    main()

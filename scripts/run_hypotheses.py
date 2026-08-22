"""Runs the investigation flow and prints ORION's competing hypotheses."""
import json

from orion.core.database import Base, SessionLocal, engine
from orion.core.orchestrator import Orchestrator
from orion.models.hypothesis import Hypothesis
from orion.models.investigation import Investigation
from orion.models.project import Project


def main() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    project = db.query(Project).filter_by(name="Test RAG System").first()
    if not project:
        project = Project(name="Test RAG System", description="Baseline RAG")
        db.add(project)
        db.commit()
        db.refresh(project)

    orch = Orchestrator(db)
    investigation = (
        db.query(Investigation)
        .filter_by(project_id=project.id)
        .order_by(Investigation.created_at.desc())
        .first()
    )
    if investigation is None or investigation.status == "INITIATED":
        investigation = orch.run_baseline_investigation(project.id)

    if investigation.status == "DIAGNOSING":
        hypotheses = orch.generate_hypotheses(investigation.id)
    else:
        hypotheses = (
            db.query(Hypothesis)
            .filter_by(investigation_id=investigation.id)
            .order_by(Hypothesis.confidence.desc())
            .all()
        )

    print(f"Investigation {investigation.id} [{investigation.status}]")
    for h in hypotheses:
        print(f"\n{h.key} (confidence {h.confidence:.2f}): {h.description}")
        for line in json.loads(h.evidence):
            print(f"   evidence: {line}")
        for line in json.loads(h.contradictory_evidence):
            print(f"   but:      {line}")
        print(f"   test:     {h.proposed_experiment}")
        print(f"   expect:   {h.expected_outcome}")

    db.close()


if __name__ == "__main__":
    main()

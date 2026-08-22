"""Validates Critic-approved experiments on the hidden dataset."""
import json

from orion.core.database import Base, SessionLocal, engine
from orion.core.orchestrator import Orchestrator
from orion.models.experiment import Experiment, ExperimentRun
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
        orch.generate_hypotheses(investigation.id)
    if investigation.status == "HYPOTHESES_GENERATED":
        orch.design_experiments(investigation.id)

    experiments = (
        db.query(Experiment)
        .filter_by(investigation_id=investigation.id)
        .order_by(Experiment.created_at)
        .all()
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

        public = json.loads(run.result_metrics or "{}").get("deltas", {})
        hidden = json.loads(run.hidden_metrics or "{}").get("deltas", {})

        verdict = "APPROVED" if run.is_approved else "REJECTED"
        validation = run.validation_status or "NOT_VALIDATED"
        print(f"{experiment.name} -> critic: {verdict} | validation: {validation}")
        if run.validation_status:
            print(
                f"   public recall gain: {public.get('recall_gain', 0):+.3f}"
                f" | hidden recall gain: {hidden.get('recall_gain', 0):+.3f}"
            )
        print()

    db.close()


if __name__ == "__main__":
    main()

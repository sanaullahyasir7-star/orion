"""Designs and runs ORION's experiments, then prints a comparison table."""
import json

from orion.core.database import Base, SessionLocal, engine
from orion.core.orchestrator import Orchestrator
from orion.models.experiment import Experiment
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
    if investigation is None or investigation.status in ("INITIATED",):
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
        if experiment.status in ("DESIGNED",):
            run = orch.run_experiment(experiment.id)
        else:
            from orion.models.experiment import ExperimentRun
            run = (
                db.query(ExperimentRun)
                .filter_by(experiment_id=experiment.id)
                .order_by(ExperimentRun.created_at.desc())
                .first()
            )

        metrics = json.loads(run.result_metrics) if run.result_metrics else {}
        base = metrics.get("baseline", {})
        exp = metrics.get("experiment", {})
        deltas = metrics.get("deltas", {})

        print(f"{experiment.name} [{experiment.changed_variable}]")
        print(f"  recall:    {base.get('avg_recall_at_k', 0):.3f} -> {exp.get('avg_recall_at_k', 0):.3f} (delta {deltas.get('recall_gain', 0):+.3f})")
        print(f"  answer F1: {base.get('avg_answer_correctness', 0):.3f} -> {exp.get('avg_answer_correctness', 0):.3f}")
        print(f"  success:   {metrics.get('success')} | status: {experiment.status}")
        print()

    db.close()


if __name__ == "__main__":
    main()

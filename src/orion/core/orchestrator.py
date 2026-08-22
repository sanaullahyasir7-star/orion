"""The Orchestrator controls the ORION workflow and state machine."""
import json
from sqlalchemy.orm import Session

from orion.agents.critic import Critic
from orion.agents.experiment_designer import ExperimentDesigner
from orion.agents.hypothesis_engine import HypothesisEngine
from orion.agents.system_analyst import SystemAnalyst
from orion.core.research_memory import ResearchMemoryStore
from orion.engine.dataset import load_dataset
from orion.engine.evaluation import EvaluationEngine
from orion.engine.experiment_executor import ExperimentExecutor
from orion.models.experiment import Experiment, ExperimentRun
from orion.models.hypothesis import Hypothesis
from orion.models.investigation import Investigation
from orion.models.memory import ResearchMemory
from orion.models.project import Project
from orion.models.security import Approval
from target_rag.main import run_rag_pipeline

class Orchestrator:
    def __init__(self, db: Session):
        self.db = db

    def run_baseline_investigation(self, project_id: str) -> Investigation:
        project = self.db.query(Project).filter_by(id=project_id).first()
        if not project:
            raise ValueError(f"Project {project_id} not found.")

        investigation = Investigation(
            project_id=project.id,
            status="INITIATED",
            objectives=json.dumps({
                "target_accuracy": 0.85,
                "max_latency_sec": 2.5,
                "max_cost_per_req": 0.015
            })
        )
        self.db.add(investigation)
        self.db.commit()

        analyst = SystemAnalyst()
        summary = analyst.analyze(project.name)
        investigation.target_summary = json.dumps(summary)

        dataset = load_dataset("public")
        engine = EvaluationEngine(pipeline=run_rag_pipeline, top_k=2)
        result = engine.evaluate(dataset, split="public")

        metrics_dict = {
            "recall_at_k": result.avg_recall_at_k,
            "precision_at_k": result.avg_precision_at_k,
            "mrr": result.avg_mrr,
            "answer_correctness": result.avg_answer_correctness,
            "latency_seconds": result.avg_latency_seconds,
            "total_cost_usd": result.total_cost_usd
        }
        investigation.baseline_metrics = json.dumps(metrics_dict)

        objectives = json.loads(investigation.objectives)
        is_accurate = metrics_dict["answer_correctness"] >= objectives["target_accuracy"]
        is_fast = metrics_dict["latency_seconds"] <= objectives["max_latency_sec"]
        is_cheap = metrics_dict["total_cost_usd"] <= objectives["max_cost_per_req"]

        if is_accurate and is_fast and is_cheap:
            investigation.status = "COMPLETED"
        else:
            investigation.status = "DIAGNOSING"

        self.db.commit()
        self.db.refresh(investigation)
        return investigation

    def generate_hypotheses(self, investigation_id: str) -> list[Hypothesis]:
        investigation = self.db.query(Investigation).filter_by(id=investigation_id).first()
        if not investigation:
            raise ValueError(f"Investigation {investigation_id} not found.")
        if investigation.status not in ("DIAGNOSING", "HYPOTHESES_GENERATED"):
            raise ValueError(f"Cannot generate hypotheses in status {investigation.status}.")

        dataset = load_dataset("public")
        engine = EvaluationEngine(pipeline=run_rag_pipeline, top_k=2)
        result = engine.evaluate(dataset, split="public")
        objectives = json.loads(investigation.objectives)

        # Query research memory with a problem description built from the metrics.
        problems = []
        if result.avg_recall_at_k < objectives.get("target_accuracy", 0.85):
            problems.append("retrieval recall degraded")
        if result.avg_answer_correctness < objectives.get("target_accuracy", 0.85):
            problems.append("answer quality low")
        store = ResearchMemoryStore(self.db)
        matches = store.recall_similar(" ".join(problems) or "system performance", top_k=3)
        historical = [
            {"summary": m.summary, "outcome": m.outcome, "tags": json.loads(m.tags)}
            for m in matches
        ]

        hypo_engine = HypothesisEngine(objectives=objectives)
        drafts = hypo_engine.generate(result, historical=historical)

        self.db.query(Hypothesis).filter_by(investigation_id=investigation.id).delete()

        rows: list[Hypothesis] = []
        for draft in drafts:
            row = Hypothesis(
                investigation_id=investigation.id,
                key=draft.key,
                description=draft.description,
                evidence=json.dumps(draft.evidence),
                contradictory_evidence=json.dumps(draft.contradictory_evidence),
                confidence=draft.confidence,
                proposed_experiment=draft.proposed_experiment,
                expected_outcome=draft.expected_outcome,
            )
            self.db.add(row)
            rows.append(row)

        investigation.status = "HYPOTHESES_GENERATED"
        self.db.commit()
        for row in rows:
            self.db.refresh(row)
        return rows

    def design_experiments(self, investigation_id: str) -> list[Experiment]:
        investigation = self.db.query(Investigation).filter_by(id=investigation_id).first()
        if not investigation:
            raise ValueError(f"Investigation {investigation_id} not found.")
        if investigation.status not in ("HYPOTHESES_GENERATED", "EXPERIMENTS_DESIGNED"):
            raise ValueError(f"Cannot design experiments in status {investigation.status}.")

        hypotheses = (
            self.db.query(Hypothesis)
            .filter_by(investigation_id=investigation.id)
            .filter(Hypothesis.confidence >= 0.4)
            .order_by(Hypothesis.confidence.desc())
            .all()
        )

        self.db.query(Experiment).filter_by(investigation_id=investigation.id).delete()

        designer = ExperimentDesigner()
        rows: list[Experiment] = []
        for hypo in hypotheses:
            draft = designer.design(hypo)
            row = Experiment(
                investigation_id=investigation.id,
                hypothesis_id=hypo.id,
                name=draft.name,
                baseline_config=json.dumps(draft.baseline_config),
                changed_variable=draft.changed_variable,
                controlled_variables=json.dumps(draft.controlled_variables),
                dataset_split=draft.dataset_split,
                experiment_config=json.dumps(draft.experiment_config),
                expected_result=draft.expected_result,
                success_criteria=json.dumps(draft.success_criteria),
                cost_limit_usd=draft.cost_limit_usd,
                latency_limit_sec=draft.latency_limit_sec,
                rollback_strategy=draft.rollback_strategy,
            )
            self.db.add(row)
            rows.append(row)

        investigation.status = "EXPERIMENTS_DESIGNED"
        self.db.commit()
        for row in rows:
            self.db.refresh(row)
        return rows

    def run_experiment(self, experiment_id: str) -> ExperimentRun:
        executor = ExperimentExecutor(self.db)
        return executor.run(experiment_id)

    def critique_experiment(self, run_id: str) -> ExperimentRun:
        run = self.db.query(ExperimentRun).filter_by(id=run_id).first()
        if not run:
            raise ValueError(f"ExperimentRun {run_id} not found.")
        experiment = self.db.query(Experiment).filter_by(id=run.experiment_id).first()

        critic = Critic()
        result = critic.review(experiment, run)

        run.is_approved = result.is_approved
        run.critique_notes = json.dumps(result.notes)
        self.db.commit()
        self.db.refresh(run)
        return run

    def validate_on_hidden(self, run_id: str) -> ExperimentRun:
        run = self.db.query(ExperimentRun).filter_by(id=run_id).first()
        if not run:
            raise ValueError(f"ExperimentRun {run_id} not found.")
        if not run.is_approved:
            raise ValueError("Only Critic-approved runs may be validated on the hidden set.")

        experiment = self.db.query(Experiment).filter_by(id=run.experiment_id).first()
        base_cfg = json.loads(experiment.baseline_config)
        exp_cfg = json.loads(experiment.experiment_config)

        hidden_items = load_dataset("hidden", allow_hidden=True)

        base_res = EvaluationEngine(
            lambda q: run_rag_pipeline(q, base_cfg), top_k=base_cfg.get("top_k", 2)
        ).evaluate(hidden_items, split="hidden")
        exp_res = EvaluationEngine(
            lambda q: run_rag_pipeline(q, exp_cfg), top_k=exp_cfg.get("top_k", 2)
        ).evaluate(hidden_items, split="hidden")

        public_deltas = json.loads(run.result_metrics or "{}").get("deltas", {})
        public_gain = public_deltas.get("recall_gain", 0.0)
        hidden_gain = exp_res.avg_recall_at_k - base_res.avg_recall_at_k

        if exp_res.avg_recall_at_k < base_res.avg_recall_at_k - 0.01:
            validation_status = "REGRESSION"
        elif public_gain - hidden_gain > 0.25:
            validation_status = "GENERALIZES_WITH_WARNING"
        else:
            validation_status = "GENERALIZES"

        run.hidden_metrics = json.dumps({
            "baseline": base_res.model_dump(),
            "experiment": exp_res.model_dump(),
            "deltas": {"recall_gain": hidden_gain},
            "validation_status": validation_status,
        })
        run.validation_status = validation_status

        investigation = self.db.query(Investigation).filter_by(id=experiment.investigation_id).first()
        if investigation:
            investigation.status = "VALIDATED"

        self.db.commit()
        self.db.refresh(run)
        return run

    def store_research_memories(self, investigation_id: str) -> list[ResearchMemory]:
        """Persist one lesson per critiqued experiment run (idempotent)."""
        store = ResearchMemoryStore(self.db)
        return store.store_for_investigation(investigation_id)

    def request_apply_config(self, investigation_id: str) -> Approval:
        """Request human approval before applying a validated configuration."""
        investigation = self.db.query(Investigation).filter_by(id=investigation_id).first()
        if not investigation:
            raise ValueError(f"Investigation {investigation_id} not found.")
        if investigation.status != "VALIDATED":
            raise ValueError("Only VALIDATED investigations may request deployment.")

        run = (
            self.db.query(ExperimentRun)
            .join(Experiment, Experiment.id == ExperimentRun.experiment_id)
            .filter(Experiment.investigation_id == investigation_id)
            .filter(ExperimentRun.is_approved == True)  # noqa: E712
            .order_by(ExperimentRun.created_at.desc())
            .first()
        )
        if not run:
            raise ValueError("No approved experiment run to apply.")
        experiment = self.db.query(Experiment).filter_by(id=run.experiment_id).first()

        approval = Approval(
            investigation_id=investigation.id,
            action=f"Apply config {experiment.experiment_config} to target system",
            reason=f"Experiment {experiment.name} passed Critic review and hidden validation.",
            expected_result=json.loads(run.hidden_metrics or "{}").get(
                "experiment", {}
            ).get("avg_recall_at_k", "n/a"),
            risk="Configuration change affects only the sandboxed target system.",
            rollback_plan=experiment.rollback_strategy,
            estimated_cost=f"${run.cost_usd:.4f} per run",
        )
        self.db.add(approval)
        investigation.status = "AWAITING_APPROVAL"
        self.db.commit()
        self.db.refresh(approval)
        return approval

    def mark_approved(self, approval_id: str) -> Approval:
        approval = self.db.query(Approval).filter_by(id=approval_id).first()
        if not approval:
            raise ValueError(f"Approval {approval_id} not found.")
        approval.status = "APPROVED"
        investigation = self.db.query(Investigation).filter_by(id=approval.investigation_id).first()
        if investigation:
            investigation.status = "APPROVED_FOR_DEPLOY"
        self.db.commit()
        self.db.refresh(approval)
        return approval

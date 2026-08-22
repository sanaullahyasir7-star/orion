"""Runs designed experiments inside a subprocess sandbox."""
import json
import sys

from sqlalchemy.orm import Session

from orion.engine.sandbox import run_in_sandbox
from orion.engine.schemas import EvaluationResult
from orion.models.experiment import Experiment, ExperimentRun

SANDBOX_SCRIPT = """
import json, sys
from orion.engine.dataset import load_dataset
from orion.engine.evaluation import EvaluationEngine
from target_rag.main import run_rag_pipeline

payload = json.loads(sys.argv[1])
cfg = payload["config"]
items = load_dataset(payload["split"])
result = EvaluationEngine(
    lambda q: run_rag_pipeline(q, cfg), top_k=cfg.get("top_k", 2)
).evaluate(items, split=payload["split"])
print(json.dumps(result.model_dump()))
"""


class ExperimentExecutor:
    """Executes baseline vs experiment configs in isolation."""

    def __init__(self, db: Session, sandbox_timeout_sec: int = 60):
        self.db = db
        self.sandbox_timeout_sec = sandbox_timeout_sec

    def _evaluate_in_sandbox(self, config: dict, split: str) -> EvaluationResult:
        payload = json.dumps({"split": split, "config": config})
        result = run_in_sandbox(
            [sys.executable, "-c", SANDBOX_SCRIPT, payload],
            timeout_sec=self.sandbox_timeout_sec,
        )
        if result.timed_out:
            raise RuntimeError(f"Sandbox timed out after {self.sandbox_timeout_sec}s.")
        if result.returncode != 0:
            raise RuntimeError(f"Sandbox execution failed: {result.stderr[-500:]}")
        return EvaluationResult.model_validate(json.loads(result.stdout))

    def run(self, experiment_id: str) -> ExperimentRun:
        experiment = self.db.query(Experiment).filter_by(id=experiment_id).first()
        if not experiment:
            raise ValueError(f"Experiment {experiment_id} not found.")

        run = ExperimentRun(experiment_id=experiment.id, status="RUNNING")
        self.db.add(run)
        experiment.status = "RUNNING"
        self.db.commit()

        try:
            baseline_cfg = json.loads(experiment.baseline_config)
            exp_cfg = json.loads(experiment.experiment_config)
            split = experiment.dataset_split

            base_res = self._evaluate_in_sandbox(baseline_cfg, split)
            exp_res = self._evaluate_in_sandbox(exp_cfg, split)

            criteria = json.loads(experiment.success_criteria)
            recall_gain = exp_res.avg_recall_at_k - base_res.avg_recall_at_k
            correctness_gain = (
                exp_res.avg_answer_correctness - base_res.avg_answer_correctness
            )

            success = (
                exp_res.total_cost_usd <= experiment.cost_limit_usd
                and exp_res.avg_latency_seconds <= experiment.latency_limit_sec
                and recall_gain >= criteria.get("min_recall_gain", 0.0)
                and correctness_gain >= criteria.get("min_correctness_gain", 0.0)
            )

            run.result_metrics = json.dumps({
                "baseline": base_res.model_dump(),
                "experiment": exp_res.model_dump(),
                "deltas": {
                    "recall_gain": recall_gain,
                    "correctness_gain": correctness_gain,
                },
                "success": success,
            })
            run.cost_usd = exp_res.total_cost_usd
            run.avg_latency_sec = exp_res.avg_latency_seconds
            run.status = "COMPLETED"
            experiment.status = "SUCCESS" if success else "FAILED"
        except Exception as exc:  # sandbox failures are recorded, never raised
            run.status = "ERROR"
            run.error = str(exc)
            experiment.status = "ERROR"

        self.db.commit()
        self.db.refresh(run)
        return run

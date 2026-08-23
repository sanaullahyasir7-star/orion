import pytest

from orion.engine.dataset import load_dataset
from orion.engine.evaluation import EvaluationEngine
from target_rag.main import run_rag_pipeline


def test_hidden_dataset_is_protected():
    with pytest.raises(PermissionError):
        load_dataset("hidden")


def test_evaluation_engine_runs_on_public_set():
    items = load_dataset("public")
    engine = EvaluationEngine(pipeline=run_rag_pipeline, top_k=2)
    result = engine.evaluate(items, split="public")

    assert result.split == "public"
    assert result.num_items == len(items)
    assert 0.0 <= result.avg_recall_at_k <= 1.0
    assert 0.0 <= result.avg_answer_correctness <= 1.0
    assert result.total_cost_usd == 0.0

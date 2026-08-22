"""Prints the baseline metrics of the target RAG system on the public set."""
from orion.engine.dataset import load_dataset
from orion.engine.evaluation import EvaluationEngine
from target_rag.main import run_rag_pipeline


def main() -> None:
    items = load_dataset("public")
    engine = EvaluationEngine(pipeline=run_rag_pipeline, top_k=2)
    result = engine.evaluate(items, split="public")

    print("--- BASELINE EVALUATION (public set) ---")
    print(f"Items evaluated: {result.num_items}")
    print(f"Recall@2:        {result.avg_recall_at_k:.3f}")
    print(f"Precision@2:     {result.avg_precision_at_k:.3f}")
    print(f"MRR:             {result.avg_mrr:.3f}")
    print(f"Answer F1:       {result.avg_answer_correctness:.3f}")
    print(f"Avg latency:     {result.avg_latency_seconds:.4f}s")
    print(f"Total cost:      ${result.total_cost_usd:.4f}")


if __name__ == "__main__":
    main()

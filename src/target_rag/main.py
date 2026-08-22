import time

from .generator import BaselineGenerator
from .retriever import BaselineRetriever, HybridRetriever

DEFAULT_CONFIG = {"retriever": "bm25", "top_k": 2, "generator": "auto"}


def make_retriever(name: str):
    if name == "hybrid":
        return HybridRetriever()
    return BaselineRetriever()


def run_rag_pipeline(query: str, config: dict | None = None) -> dict:
    config = {**DEFAULT_CONFIG, **(config or {})}
    start_time = time.time()

    retriever = make_retriever(config["retriever"])
    context = retriever.search(query, top_k=config["top_k"])

    generator = BaselineGenerator()
    answer = generator.generate(query, context)

    latency = time.time() - start_time

    return {
        "query": query,
        "context": context,
        "answer": answer,
        "latency": latency,
        "cost": 0.0,
    }


if __name__ == "__main__":
    result = run_rag_pipeline("What is the core loop of ORION?")
    print(f"Query: {result['query']}")
    print(f"Context: {result['context']}")
    print(f"Answer: {result['answer']}")
    print(f"Latency: {result['latency']:.4f}s")

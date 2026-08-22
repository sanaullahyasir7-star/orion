from target_rag.main import run_rag_pipeline

def test_rag_pipeline():
    result = run_rag_pipeline("What is BM25?")
    
    assert result["query"] == "What is BM25?"
    assert len(result["context"]) > 0, "Retriever failed to find context!"
    
    answer_lower = result["answer"].lower()
    assert "bm25" in answer_lower or "keyword" in answer_lower or "retrieval" in answer_lower
    assert result["latency"] > 0

from orion.engine.metrics import precision_at_k, reciprocal_rank, recall_at_k, token_f1

RELEVANT = ["doc A", "doc B"]


def test_recall_at_k():
    assert recall_at_k(["doc A", "doc C"], RELEVANT, 2) == 0.5
    assert recall_at_k(["doc C", "doc D"], RELEVANT, 2) == 0.0
    assert recall_at_k(["doc A", "doc B"], RELEVANT, 2) == 1.0


def test_precision_at_k():
    assert precision_at_k(["doc A", "doc C"], RELEVANT, 2) == 0.5
    assert precision_at_k([], RELEVANT, 2) == 0.0


def test_reciprocal_rank():
    assert reciprocal_rank(["doc C", "doc A"], RELEVANT) == 0.5
    assert reciprocal_rank(["doc A"], RELEVANT) == 1.0
    assert reciprocal_rank(["doc C"], RELEVANT) == 0.0


def test_token_f1():
    assert token_f1("BM25 is a keyword retrieval algorithm", "BM25 is a keyword-based retrieval algorithm") > 0.5
    assert token_f1("quantum computing", "BM25 is a keyword-based retrieval algorithm") == 0.0
    assert token_f1("", "anything") == 0.0

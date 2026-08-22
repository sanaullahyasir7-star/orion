import math
import re
from collections import Counter

from rank_bm25 import BM25Okapi

from .knowledge_base import DOCUMENTS


def naive_tokenize(text: str) -> list[str]:
    """Original flawed tokenizer (kept frozen as the baseline)."""
    return text.lower().split()


def clean_tokenize(text: str) -> list[str]:
    """Normalized tokenizer: strips punctuation and simple plurals."""
    tokens = re.sub(r"[^a-z0-9\s]", " ", text.lower()).split()
    return [t[:-1] if len(t) > 3 and t.endswith("s") else t for t in tokens]


class BaselineRetriever:
    def __init__(self):
        tokenized_corpus = [naive_tokenize(doc) for doc in DOCUMENTS]
        self.bm25 = BM25Okapi(tokenized_corpus)
        self.documents = DOCUMENTS

    def search(self, query: str, top_k: int = 2) -> list[str]:
        tokenized_query = naive_tokenize(query)
        scores = self.bm25.get_scores(tokenized_query)
        top_indices = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:top_k]
        return [self.documents[i] for i in top_indices if scores[i] > 0]


class HybridRetriever:
    """BM25 + TF-IDF cosine blend over normalized tokens."""

    def __init__(self, alpha: float = 0.5):
        self.alpha = alpha
        self.documents = DOCUMENTS
        self.doc_tokens = [clean_tokenize(doc) for doc in DOCUMENTS]
        self.bm25 = BM25Okapi(self.doc_tokens)

        self.vocab = sorted({t for doc in self.doc_tokens for t in doc})
        self.index = {w: i for i, w in enumerate(self.vocab)}

        df = Counter()
        for doc in self.doc_tokens:
            df.update(set(doc))
        self.idf = {
            w: math.log((len(DOCUMENTS) + 1) / (df[w] + 1)) + 1.0 for w in self.vocab
        }
        self.doc_vecs = [self._vec(t) for t in self.doc_tokens]

    def _vec(self, tokens: list[str]) -> list[float]:
        tf = Counter(tokens)
        vec = [0.0] * len(self.vocab)
        for t, c in tf.items():
            # Skip out-of-vocabulary tokens instead of crashing
            if t in self.index:
                vec[self.index[t]] = c * self.idf[t]
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]

    def search(self, query: str, top_k: int = 2) -> list[str]:
        q_tokens = clean_tokenize(query)
        bm25_scores = self.bm25.get_scores(q_tokens)
        max_s = max(bm25_scores) or 1.0
        bm25_norm = [s / max_s for s in bm25_scores]

        q_vec = self._vec(q_tokens)
        scores = [
            self.alpha * b + (1 - self.alpha) * sum(a * c for a, c in zip(q_vec, dv))
            for b, dv in zip(bm25_norm, self.doc_vecs)
        ]
        top_indices = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:top_k]
        return [self.documents[i] for i in top_indices if scores[i] > 0]

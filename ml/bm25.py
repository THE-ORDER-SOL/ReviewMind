"""BM25 over nonempty review bodies, shared by search and evaluation."""
import numpy as np
from sklearn.feature_extraction.text import CountVectorizer


class BM25:
    def __init__(self, texts, k1=1.5, b=0.75):
        self.vectorizer = CountVectorizer(stop_words="english", dtype=np.float32)
        counts = self.vectorizer.fit_transform(texts).tocsr()
        lengths = counts.sum(axis=1).A1
        df = np.bincount(counts.indices, minlength=counts.shape[1])
        idf = np.log1p((counts.shape[0] - df + .5) / (df + .5))
        norm = k1 * (1 - b + b * lengths / lengths.mean())
        counts.data *= (k1 + 1) / (counts.data + np.repeat(norm, np.diff(counts.indptr)))
        counts.data *= idf[counts.indices]
        self.matrix = counts.T

    def score(self, queries):
        q = self.vectorizer.transform(queries)
        q.data.fill(1)
        return (q @ self.matrix).toarray()

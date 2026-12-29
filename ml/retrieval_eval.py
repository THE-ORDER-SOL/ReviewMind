"""Evaluate known-title retrieval locally. Only aggregate metrics leave memory."""
from collections import Counter
import gzip
import json
import re

import numpy as np
from sklearn.model_selection import GroupShuffleSplit
from sklearn.preprocessing import normalize

from build import ROOT, SOURCE
from ml.index_reviews import encode, plain
from ml.retrieval import current, ranks

REPORT = ROOT / "docs" / "retrieval.json"
SEED = 42
METHODS = ("tfidf", "dense", "rrf", "linear", "bm25", "bm25_dense")
CUTS = (1, 5, 10)


def canonical(text):
    return " ".join(re.findall(r"\w+", text.casefold()))


def eligible(titles, bodies):
    ts, bs = [canonical(t) for t in titles], [canonical(b) for b in bodies]
    tc, bc = Counter(ts), Counter(bs)
    return np.array([i for i, (t, b) in enumerate(zip(ts, bs, strict=True))
                     if len(t.split()) >= 4 and len(b.split()) >= 8
                     and tc[t] == bc[b] == 1 and f" {t} " not in f" {b} "], dtype=int)


def rank_at_10(scores, target, lexical=False):
    """Average credit over ties is avoided by fixing corpus order, as in the app."""
    value = scores[target]
    if lexical and value <= 0:
        return 0
    higher = np.count_nonzero(scores > value)
    if higher >= 10:
        return 0
    pos = 1 + higher + np.count_nonzero(scores[:target] == value)
    return int(pos) if pos <= 10 else 0


def evaluate_row(lex, dense, bm, target):
    mix = bm / max(float(bm.max()), 1e-8)
    scores = (lex, dense, .55*ranks(lex) + .45*ranks(dense), .7*lex + .3*dense,
              bm, .7*mix + .3*dense)
    return [rank_at_10(score, target, method in ("tfidf", "bm25"))
            for score, method in zip(scores, METHODS, strict=True)]


def metrics(pos):
    result = {f"hit{k}": int(np.sum((pos > 0) & (pos <= k))) for k in CUTS}
    result["mrr10"] = round(float(np.mean((pos > 0) / np.maximum(pos, 1))), 6)
    return result


def summarize(positions, products):
    return dict(queries=len(products), products=len(set(products)),
                scores={name: metrics(positions[:, j]) for j, name in enumerate(METHODS)})


def paired(a, b, products):
    """Bootstrap the micro-average hit-rate difference by resampling products."""
    ah, bh = (a > 0) & (a <= 5), (b > 0) & (b <= 5)
    delta = ah.astype(int) - bh.astype(int)
    _, groups = np.unique(products, return_inverse=True)
    sizes = np.bincount(groups)
    gains = np.bincount(groups, weights=delta)
    rng = np.random.default_rng(SEED)
    draws = rng.integers(len(sizes), size=(5000, len(sizes)))
    rates = gains[draws].sum(axis=1) / sizes[draws].sum(axis=1)
    return dict(wins=int(sum(delta == 1)), losses=int(sum(delta == -1)),
                delta=round(float(delta.mean()), 6),
                ci95=np.quantile(rates, [.025, .975]).round(6).tolist())


def report(positions, products, overlap, n_docs, device):
    split = GroupShuffleSplit(n_splits=1, train_size=.30, random_state=SEED)
    dev, test = next(split.split(positions, groups=products))
    development = summarize(positions[dev], products[dev])
    scores = development["scores"]
    chosen = max(METHODS, key=lambda m: (scores[m]["hit5"], scores[m]["mrr10"]))
    ref = positions[test, METHODS.index(chosen)]
    comparisons = {m: paired(ref, positions[test, METHODS.index(m)], products[test])
                   for m in ("tfidf", "rrf", "bm25") if m != chosen}
    slices = {}
    for key, flag in (("shared", True), ("disjoint", False)):
        subset = test[overlap[test] == flag]
        if len(subset):
            slices[key] = summarize(positions[subset], products[subset])
    return dict(documents=n_docs, device=device, seed=SEED, selected=chosen,
                dev=development, test=summarize(positions[test], products[test]),
                test_slices=slices, paired_hit5=comparisons)


def main():
    import torch
    idx = current()
    if idx.dense is None or not SOURCE.is_file():
        raise SystemExit("Prepare the corpus and run python -m ml.index_reviews first.")
    with gzip.open(SOURCE, "rt", encoding="utf-8") as f:
        titles = [plain(json.loads(line)["title"]) for line in f]
    ids = eligible(titles, idx.texts)
    docs = np.flatnonzero(idx.valid)
    dense_docs = idx.dense[docs].T
    tf_docs = idx.sparse[docs].T
    bm25 = idx.bm25
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(len(ids), "queries /", len(docs), "documents on", device, flush=True)
    positions, overlap = [], []
    for start in range(0, len(ids), 48):
        batch = ids[start:start+48]
        queries = [titles[i] for i in batch]
        lex = (idx.tf.transform(queries) @ tf_docs).toarray()
        dense = normalize(encode(queries, device) - idx.center) @ dense_docs
        bm = bm25.score(queries)
        for j, target in enumerate(np.searchsorted(docs, batch)):
            positions.append(evaluate_row(lex[j], dense[j], bm[j], target))
            overlap.append(lex[j, target] > 0)
        if start % 960 == 0:
            print(len(positions), "queries evaluated", flush=True)
    result = report(np.asarray(positions), idx.products[ids], np.asarray(overlap), len(docs), device)
    REPORT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(REPORT, result["selected"], result["test"], result["paired_hit5"])


if __name__ == "__main__":
    main()

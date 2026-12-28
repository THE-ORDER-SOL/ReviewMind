"""Train an exportable text-only sentiment baseline. Python 3.11+."""
import argparse
import csv
import gzip
import json
import re
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.model_selection import train_test_split

ROOT = Path(__file__).resolve().parents[1]
PATTERN = r"[a-z0-9]+|[\u3400-\u9fff]"


def load_rows(path, limit):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8-sig", newline="") as f:
        rows = csv.DictReader(f) if ".csv" in path.suffixes else map(json.loads, f)
        seen = set()
        texts, labels, ids = [], [], []
        for idx, row in enumerate(rows):
            text = " ".join(re.findall(PATTERN, str(row.get("text") or "").lower()))
            try:
                rating = float(row["rating"])
            except (TypeError, KeyError, ValueError):
                continue
            if not text or text in seen or rating not in (1, 2, 3, 4, 5):
                continue
            seen.add(text)
            ids.append(idx)
            texts.append(text)
            labels.append("neg" if rating <= 2 else "pos" if rating >= 4 else "neu")
            if len(texts) >= limit:
                break
    return texts, labels, ids


def train(path, limit, evaluate):
    x, y, ids = load_rows(path, limit)
    if len(set(y)) < 3:
        raise ValueError("Include negative (1–2), neutral (3) and positive (4–5) examples.")
    if evaluate:
        x, test, y, truth, _, test_ids = train_test_split(x, y, ids, test_size=0.2, random_state=42, stratify=y)
    tf = TfidfVectorizer(token_pattern=PATTERN, ngram_range=(1, 2), max_features=25000)
    model = LogisticRegression(max_iter=500, class_weight="balanced", C=6)
    model.fit(tf.fit_transform(x), y)
    report = None
    if evaluate:
        features = tf.transform(test)
        predictions = model.predict(features)
        predictions[features.getnnz(axis=1) == 0] = "unk"
        scores = classification_report(truth, predictions, labels=model.classes_, output_dict=True, zero_division=0)
        scores["accuracy"] = float(np.mean(predictions == truth))
        print(classification_report(truth, predictions, labels=model.classes_, digits=4, zero_division=0))
        report = dict(scores=scores, matrix=confusion_matrix(truth, predictions, labels=[*model.classes_, "unk"])[:3].tolist(),
                      majority=truth.count(max(set(y), key=y.count))/len(truth), size=len(test),
                      test_ids=test_ids)
    weights = np.column_stack((tf.idf_, model.coef_.T)).round(8)
    return dict(classes=model.classes_.tolist(), bias=model.intercept_.tolist(),
                terms=dict(zip(tf.get_feature_names_out(), weights.tolist())), samples=len(x),
                demo=path.resolve() == (ROOT / "ml/seed.csv").resolve(), report=report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path, nargs="?", default=ROOT / "ml/seed.csv")
    parser.add_argument("--limit", type=int, default=50000)
    parser.add_argument("--evaluate", action="store_true")
    parser.add_argument("--out", type=Path, default=ROOT / "model.js")
    args = parser.parse_args()
    data = train(args.input, args.limit, args.evaluate)
    args.out.write_text("globalThis.MODEL = " + json.dumps(data, ensure_ascii=False,
                        separators=(",", ":")) + ";\n", encoding="utf-8")
    print(f"Exported {data['samples']} training examples, {len(data['terms'])} features.")

"""Run retrieval and live generation on authored reviews only."""
import csv
import json

from build import ROOT
from ml.grounded import generate
from ml.retrieval import ReviewIndex

from ml.qwen import MODEL, load_model
CASES = [
    ("包裹里有什么损坏？", "jar broken", 4),
    ("退款等了多久？", "refund month reply", 6),
    ("发货时有什么东西漏了？", "bottles leaked", 10),
    ("大家如何评价口味？", "flavors snacks", 14),
    ("能提供电池续航时间吗？", "battery runtime", None),
]


def run(complete):
    with (ROOT/"sample.csv").open(encoding="utf-8-sig") as source:
        index = ReviewIndex(list(csv.DictReader(source)), "sample")
    cases = []
    for question, query, expected in CASES:
        result = index.search(query, strategy="bm25")
        evidence = result["evidence"]
        row = dict(question=question, query=query, expected=expected,
                   retrieved=[e["id"] for e in evidence], points=[])
        if not evidence:
            row["status"] = "no_evidence"
        else:
            try:
                points = generate(question, result, complete=complete)
                row["points"] = points
                row["status"] = "cited" if any(expected in p["refs"] for p in points) else "other"
            except (ValueError, KeyError, TypeError):
                row["status"] = "rejected"
        cases.append(row)
    return cases


def main():
    complete, rev = load_model(download=True)
    rows = run(complete)
    report = dict(model=MODEL, revision=rev, cases=rows)
    output = ROOT/"private"/"rag-check.json"
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print("RAG_REPORT="+json.dumps(report, ensure_ascii=False))
    if any(r["status"] != ("cited" if r["expected"] else "no_evidence") for r in rows):
        raise SystemExit("Review failed cases before publishing the replay")


if __name__ == "__main__":
    main()

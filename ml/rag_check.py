"""Run retrieval and live generation on authored reviews only."""
import csv
import json

from build import ROOT
from ml.grounded import generate
from ml.qwen import MODEL, load_model
from ml.retrieval import ReviewIndex

# Keep the original ambiguous wording as a regression case alongside the clarification.
AMBIGUOUS = "发货时有什么东西漏了？"
CASES = [
    ("包裹里有什么损坏？", "jar broken", 4),
    ("退款等了多久？", "refund month reply", 6),
    (AMBIGUOUS, "bottles leaked", 10),
    ("运输途中有几个瓶子发生了泄漏？", "bottles leaked", 10),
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


def check_contract(rows):
    if len(rows) != len(CASES):
        raise ValueError("Incomplete test run")
    for row, (question, query, expected) in zip(rows, CASES, strict=True):
        if (row["question"], row["query"], row["expected"]) != (question, query, expected):
            raise ValueError("Unexpected case")
        if expected is None:
            if row["status"] != "no_evidence" or row["points"] or row["retrieved"]:
                raise ValueError("Unexpected evidence")
            continue
        if row["retrieved"][:1] != [expected]:
            raise ValueError("Top retrieval mismatch")
        if row["status"] != "cited" or not row["points"] or row["points"][0]["refs"] != [expected]:
            raise ValueError("Missing verified citation")


def main():
    # Only this sample.csv check prints model replies. The web service never logs them.
    complete, rev = load_model(download=True, trace=lambda value:print("SAMPLE_OUTPUT="+json.dumps(value,ensure_ascii=False)))
    rows = run(complete)
    report = dict(model=MODEL, revision=rev, cases=rows)
    output = ROOT/"private"/"rag-check.json"
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print("RAG_REPORT="+json.dumps(report, ensure_ascii=False))
    check_contract(rows)


if __name__ == "__main__":
    main()

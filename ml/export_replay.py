"""Prepare an inspected sample-only Qwen report for the public demo."""
import csv
import json

from build import ROOT
from ml.qwen import MODEL, REVISION
from ml.rag_check import check_contract
from ml.retrieval import ReviewIndex


def checked(report):
    if report["model"] != MODEL or report["revision"] != REVISION:
        raise ValueError("Unexpected model version")
    with (ROOT/"sample.csv").open(encoding="utf-8-sig") as f:
        index = ReviewIndex(list(csv.DictReader(f)), "sample")
    check_contract(report["cases"])
    excerpts = {}
    rows = []
    for row in report["cases"]:
        result = index.search(row["query"], strategy="bm25")
        if row["retrieved"] != [e["id"] for e in result["evidence"]]:
            raise ValueError("Retrieval results changed")
        if row["expected"]:
            item = result["evidence"][0]
            excerpts[str(item["id"])] = item["text"]
            for p in row["points"]:
                if (set(p) != {"quote","text","refs"} or p["refs"] != [item["id"]]
                        or p["quote"] != item["text"] or not 1 <= len(p["text"]) <= 350):
                    raise ValueError("Mismatched evidence")
        rows.append({k:row[k] for k in ("question","query","expected","retrieved","points","status")})
    return dict(model=MODEL, revision=REVISION, cases=rows, excerpts=excerpts)


if __name__ == "__main__":
    path = ROOT/"private"/"rag-check.json"
    replay = checked(json.loads(path.read_text(encoding="utf-8")))
    (ROOT/"docs"/"rag.json").write_text(
        json.dumps(replay, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")

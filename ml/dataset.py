"""Export aggregate dashboard data. Raw rows and fitted weights stay local."""
import json
import re
import subprocess
from collections import Counter

from build import ROOT, SOURCE, get_data
from ml.experiment import split_rows
from ml.index_reviews import plain
from ml.train import PATTERN, train


def build():
    rows = get_data()
    model = train(SOURCE, 50000, True)
    # Pass input through a pipe so that no intermediate dataset is published.
    result = subprocess.run(
        ["node", str(ROOT / "scripts" / "dataset.js")],
        input=json.dumps(dict(model=model, rows=rows)).encode(),
        stdout=subprocess.PIPE, check=True,
    )
    report = json.loads(result.stdout)
    _, labels, _, training, validation, test = split_rows()
    empty = sum(not re.search(PATTERN, row["text"].lower()) for row in rows)
    report["samples"] = dict(
        bodies=sum(bool(plain(row["text"])) for row in rows),
        noTokens=empty, duplicates=len(rows)-empty-len(labels),
        labels=dict(Counter(labels.tolist())),
        split=[len(training), len(validation), len(test)],
    )
    assert model["samples"] + len(test) == len(labels)
    target = ROOT / "docs" / "dataset.json"
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print(target)


if __name__ == "__main__":
    build()

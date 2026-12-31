"""Regenerate the public demo using only aggregate counts and authored prompts."""
import json
from pathlib import Path
import re
from build import ROOT, get_data, js
from ml.benchmarks import REAL, aggregate
from ml.predict import classify
from ml.publish_metrics import read_experiment, summarize_experiment

PAGE = ROOT / "docs" / "demo.html"
PROMPTS = [
    "A great starter box",
    "Not a great starter box",
    "It was okay, somewhat disappointing but still useful.",
    "I love the quality and would order again.",
    "The box arrived broken and I want a refund.",
]
PAIR = ["B07N1572VL","B07DNLTBG7"]


def build():
    data = aggregate(get_data(), REAL, public=True)
    groups = {}
    for key in ("all/any", "all/verified", "2021/any", "2022/any"):
        groups[key] = [dict(product=pid, **data["groups"][key][pid]) for pid in PAIR]
    metrics = summarize_experiment(read_experiment())
    payload = dict(groups=groups, topics=[item["name"] for item in data["topics"]],
                   prompts=[dict(text=t, **p) for t,p in zip(PROMPTS, classify(PROMPTS), strict=True)],
                   test=metrics["test"], models={key:metrics[key] for key in ("baseline","distilbert")})
    page = PAGE.read_text(encoding="utf-8")
    new, n = re.subn(r'(?<=<script type="application/json" id="payload">).*?(?=</script>)',
                     lambda _:js(payload),page,flags=re.S)
    if n != 1 or json.loads(js(payload)) != payload:
        raise ValueError("Check demo template and exported values")
    for tag, filename in (("retrieval", "retrieval.json"), ("productReport", "product.json"),
                          ("ragReport", "rag.json"), ("direct", "rag-direct.json"),
                          ("dialogue", "dialogue.json"), ("datasetReport", "dataset.json")):
        values = json.loads((ROOT / "docs" / filename).read_text(encoding="utf-8"))
        new, n = re.subn(rf'(?<=<script type="application/json" id="{tag}">).*?(?=</script>)',
                         lambda _:js(values), new, flags=re.S)
        if n != 1:
            raise ValueError(f"Missing {tag} in the template")
    turns = (ROOT/"turns.js").read_text(encoding="utf-8")
    new, n = re.subn(r"(?<=/\* begin turns \*/).*?(?=/\* end turns \*/)",
                     lambda _: "\n"+turns+"\n", new, flags=re.S)
    if n != 1 or "</script" in turns.lower():
        raise ValueError("Invalid conversation template")
    PAGE.write_text(new,encoding="utf-8")
    print(PAGE)


if __name__=="__main__":
    build()

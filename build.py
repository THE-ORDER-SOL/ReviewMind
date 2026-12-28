"""Build a portable, local-only dashboard from the official category file."""
import gzip
import hashlib
import json
import os
import shutil
import urllib.request
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
from ml.train import ROOT, train

STORE = ROOT / "private"
SOURCE = STORE / "Subscription_Boxes.jsonl.gz"
URL = "https://mcauleylab.ucsd.edu/public_datasets/data/amazon_2023/raw/review_categories/" + SOURCE.name
SHA256 = "52e08112faa2b8769b35d364cbd3b8ac674ddd56621b171e7531a5a2071f460f"


def get_data():
    STORE.mkdir(exist_ok=True)
    if not SOURCE.exists():
        downloaded = Path.home() / "Downloads" / SOURCE.name
        if downloaded.exists():
            shutil.copyfile(downloaded, SOURCE)
        else:
            print("Downloading Subscription_Boxes from McAuley Lab...")
            with urllib.request.urlopen(URL, timeout=45) as remote:
                contents = remote.read()
            if hashlib.sha256(gzip.decompress(contents)).hexdigest() != SHA256:
                raise ValueError("Unexpected dataset version, check the source.")
            SOURCE.write_bytes(contents)
    body = gzip.decompress(SOURCE.read_bytes())
    if hashlib.sha256(body).hexdigest() != SHA256:
        raise ValueError("Dataset checksum mismatch, see README.")
    keep = ("rating", "text", "parent_asin", "timestamp", "verified_purchase")
    return [{k: obj[k] for k in keep} for obj in map(json.loads, body.splitlines())]


def js(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")


def build():
    rows = get_data()
    model = train(SOURCE, 50000, True)
    benchmark = (ROOT / "comparison.js").read_text(encoding="utf-8")
    if (STORE / "v2" / "comparison.json").exists():
        from ml.publish_metrics import read_experiment, summarize_experiment
        experiment = read_experiment()
        if experiment["test_ids"] != model["report"]["test_ids"]:
            raise ValueError("Test IDs changed. Re-run python -m ml.experiment")
        benchmark = "globalThis.BENCHMARK=" + js(summarize_experiment(experiment)) + ";"
        model["paired"] = experiment["predictions"]
    page = (ROOT / "index.html").read_text(encoding="utf-8")
    page = page.replace('<script src="comparison.js"></script>', '')
    page = page.replace('<link rel="stylesheet" href="style.css">',
                        "<style>" + (ROOT / "style.css").read_text(encoding="utf-8") + "</style>")
    sources = {"model": "globalThis.MODEL=" + js(model) + ";\nglobalThis.AMAZON=" + js(rows) + ";"}
    for key in ("model", "core", "app"):
        content = sources[key] if key in sources else (ROOT / (key + ".js")).read_text(encoding="utf-8")
        if key == "app":
            content = benchmark + "\n" + content
        page = page.replace(f'<script src="{key}.js"></script>', "<script>\n" + content + "\n</script>")
    target = STORE / "ReviewMind.html"
    target.write_text(page, encoding="utf-8")
    (STORE / "metrics.json").write_text(json.dumps(model["report"], indent=2), encoding="utf-8")
    print(f"Built {target} with {len(rows)} ratings. Keep the private folder local.")


if __name__ == "__main__":
    build()

"""Product comparisons for the local service and portable demo."""
import argparse
import csv
from functools import lru_cache
import re

from build import ROOT, SOURCE, STORE, get_data, js
from ml.index_reviews import plain
from ml.retrieval import TOPICS, RULES, date_str

MIN_ROWS = 30
REAL = "Amazon Reviews 2023 · Subscription Boxes"


def aggregate(rows, source, *, public=False):
    """Roll up each product by UTC year and purchase verification, with bounded examples."""
    groups, evidence = {}, {}
    for ref, row in enumerate(rows, 1):
        text = plain(row["text"])
        if not text:
            continue
        product = row["parent_asin"]
        rating = int(row["rating"])
        date = date_str(row["timestamp"])
        verified = str(row.get("verified_purchase", "")).lower() == "true"
        hits = [i for i, rule in enumerate(RULES)
                if rating <= 2 and rule.search(row["text"])]
        for year in ("all", date[:4]):
            for scope in (["any", "verified"] if verified else ["any"]):
                bucket = groups.setdefault(year + "/" + scope, {})
                if product not in bucket:
                    bucket[product] = dict(n=0, stars=0, low=0, counts=[0]*len(TOPICS))
                    if not public:
                        bucket[product]["refs"] = [[] for _ in TOPICS]
                item = bucket[product]
                item["n"] += 1
                item["stars"] += rating
                item["low"] += int(rating <= 2)
                for i in hits:
                    item["counts"][i] += 1
                    if public:
                        continue
                    refs = item["refs"][i]
                    if len(refs) < 2 and all(evidence[str(r)]["text"] != text for r in refs):
                        refs.append(ref)
                        evidence[str(ref)] = dict(date=date, rating=rating, text=text, product=product)
    if public:
        groups = {key: {p: item for p, item in bucket.items() if item["n"] >= MIN_ROWS}
                  for key, bucket in groups.items()}
    return dict(source=source, public=public, minimum=MIN_ROWS,
                topics=[dict(name=t[0], action=t[4]) for t in TOPICS],
                groups=groups, evidence=evidence)


def sample():
    with (ROOT/"sample.csv").open(encoding="utf-8-sig") as f:
        return aggregate(csv.DictReader(f), "模拟评论 · 功能演示")


@lru_cache(maxsize=1)
def catalog():
    return aggregate(get_data(), REAL) if SOURCE.is_file() else sample()


def snapshot(public=False):
    data = [aggregate(get_data(), REAL, public=True), sample()] if public else [catalog()]
    page = (ROOT/"compare.html").read_text(encoding="utf-8")
    page = re.sub(r"<nav>.*?</nav>", "<nav>商品对比</nav>", page).replace('href="/"', 'href="#"')
    for css in ("style.css", "live.css", "compare.css"):
        page = page.replace(f'<link rel="stylesheet" href="/{css}">',
                            "<style>" + (ROOT/css).read_text(encoding="utf-8") + "</style>")
    script = "globalThis.PRODUCT_DATA=" + js(data) + ";\n" + (ROOT/"compare.js").read_text(encoding="utf-8")
    page = page.replace('<script src="/compare.js"></script>', "<script>" + script + "</script>")
    target = (ROOT/"releases"/"V5"/"ReviewMind-v5-demo.html" if public
              else STORE/"ReviewMind-Compare.html")
    target.parent.mkdir(exist_ok=True, parents=True)
    target.write_text(page, encoding="utf-8")
    print(target, len(data[0]["groups"]["all/any"]), "products")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--public-demo", action="store_true", help="Only aggregates and synthetic examples")
    snapshot(parser.parse_args().public_demo)

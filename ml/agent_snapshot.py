"""Portable V6 examples. Only synthetic examples may include review text."""
import csv
import re
from build import ROOT, get_data, js
from ml.agent import run
from ml.benchmarks import REAL, aggregate
from ml.retrieval import ReviewIndex

CASES = [
    ("两款对比", "对比评论最多的两款商品，找出差异最大的主题"),
    ("已验证购买排行", "2022年只看已验证购买，找出低星率前三的商品"),
    ("配送分析", "分析低星评论中的包装与配送问题"),
    ("指定商品", "分析 B07N1572VL 的价格问题"),
]


def examples():
    data = aggregate(get_data(), REAL)
    items = []
    for label, question in CASES:
        output = run(question, data=data, aggregate_only=True)
        if output["evidence"] or any(row["refs"] or row["n"] < 30 for row in output["rows"]):
            raise ValueError("Unsafe public example")
        items.append(dict(label=label, question=question, data=output))
    with (ROOT/"sample.csv").open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    question = "对比 Sample-A 和 Sample-B 的包装与配送问题"
    source = "模拟评论 · 功能演示"
    output = run(question, data=aggregate(rows,source), index=ReviewIndex(rows,source))
    items.append(dict(label="模拟原文", question=question, data=output))
    return items


def main():
    items = examples()
    page = (ROOT/"agent.html").read_text(encoding="utf-8")
    page = re.sub(r"<nav>.*?</nav>", "<nav>分析助手</nav>", page).replace('href="/"', 'href="#"')
    for css in ("style.css", "live.css", "ask.css", "agent.css"):
        page = page.replace(f'<link rel="stylesheet" href="/{css}">',
                            "<style>" + (ROOT/css).read_text(encoding="utf-8") + "</style>")
    script = "globalThis.AGENT_CASES=" + js(items) + ";\n" + (ROOT/"agent.js").read_text(encoding="utf-8")
    page = page.replace('<script src="/agent.js"></script>', "<script>" + script + "</script>")
    target = ROOT/"releases"/"V6"/"ReviewMind-v6-demo.html"
    target.parent.mkdir(exist_ok=True,parents=True)
    target.write_text(page, encoding="utf-8")
    print(target, len(items), "examples")


if __name__ == "__main__":
    main()

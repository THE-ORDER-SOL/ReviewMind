"""Save a private click-through snapshot with actual retrieved excerpts."""
import argparse
import csv
import re
from build import ROOT, STORE, js
from ml.retrieval import current, ReviewIndex


def main(public_demo=False):
    if public_demo:
        with (ROOT/"sample.csv").open(encoding="utf-8-sig") as f:
            index=ReviewIndex(list(csv.DictReader(f)),"模拟订阅盒评论 · 公开演示")
    else:
        index=current()
    meta = index.metadata()
    page = (ROOT/"ask.html").read_text(encoding="utf-8")
    questions = re.findall(r'<button type="button">([^<]+)</button>',page)
    if len(questions) != 4:
        raise ValueError("Check the question buttons in ask.html")
    snapshot = dict(source=meta["source"], total=meta["total"], valid=meta["valid"],
                    answers={q:index.search(q) for q in questions})
    page = re.sub(r'<nav>.*?</nav>', '<nav>评论问答</nav>',page)
    page = page.replace('href="/"','href="#"')
    page = re.sub(r'<form class="card" id="ask">.*?(?=<div class="actions examples">)',
                  '<form class="card" id="ask">',page,flags=re.S)
    for css in ("style.css","live.css","ask.css"):
        page=page.replace(f'<link rel="stylesheet" href="/{css}">',
                          "<style>"+(ROOT/css).read_text(encoding="utf-8")+"</style>")
    page = page.replace('<script src="/turns.js"></script>', '')
    script = "globalThis.QA_SNAPSHOT="+js(snapshot)+";\n"+(ROOT/"ask.js").read_text(encoding="utf-8")
    page=page.replace('<script src="/ask.js"></script>',"<script>"+script+"</script>")
    target=(ROOT/"releases"/"V4"/"ReviewMind-v4-demo.html" if public_demo else STORE/"ReviewMind-QA.html")
    target.parent.mkdir(exist_ok=True,parents=True)
    target.write_text(page,encoding="utf-8")
    print(target,[(q,len(v["evidence"]),v["method"]) for q,v in snapshot["answers"].items()])


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--public-demo", action="store_true", help="Use only synthetic sample.csv")
    main(parser.parse_args().public_demo)

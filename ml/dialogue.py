"""Use the same topic vocabulary in local BM25 search as in the public demo."""
import json
from functools import lru_cache
from build import ROOT


@lru_cache(maxsize=1)
def settings():
    return json.loads((ROOT/"docs"/"dialogue.json").read_text(encoding="utf-8"))["config"]


def config(index):
    products = set(index.products)
    pair = settings()["pair"]
    if not set(pair) <= products:
        pair = ["Sample-A","Sample-B"]
    return dict(intents=settings()["intents"], pair=pair if set(pair) <= products else [],
                years=sorted(set(index.years[index.valid].tolist()), reverse=True))

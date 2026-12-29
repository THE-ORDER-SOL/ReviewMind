"""Check the public demo container without a model, user account or external calls."""
import json
from urllib.request import build_opener, ProxyHandler, Request

ORIGIN = "http://127.0.0.1:8765"
client = build_opener(ProxyHandler({}))


def call(path, payload=None):
    body = None if payload is None else json.dumps(payload).encode()
    req = Request(ORIGIN+path, data=body,
                  headers={"Content-Type": "application/json", "Origin": ORIGIN})
    with client.open(req, timeout=40) as response:
        return json.load(response) if response.headers.get_content_type()=="application/json" else response.read()


def check(fetch=call):
    if fetch("/healthz") != {"status":"ok", "corpus":"sample", "checkpoint":False}:
        raise RuntimeError("Expected a healthy demo without private assets")
    if b"ReviewMind" not in fetch("/demo"):
        raise RuntimeError("Showcase missing")
    result = fetch("/api/agent", {"question":"对比两款商品的配送问题"})
    if result["task"]!="compare" or len(result["rows"])!=2 or not result["evidence"]:
        raise RuntimeError("Sample comparison failed")
    if not all(e["product"].startswith("Sample-") for e in result["evidence"]):
        raise RuntimeError("Unexpected evidence source")
    search = fetch("/api/ask", {"question":"damaged package", "strategy":"bm25"})
    if search["method"] != "BM25" or search["evidence"][0]["id"] != 4:
        raise RuntimeError("BM25 ranking failed")
    print("OK: health, offline showcase, sample comparison and BM25")


if __name__ == "__main__":
    check()

"""Independent reconstruction of public count tables via ReviewIndex.search."""
from itertools import product
import json

from build import ROOT, get_data
from ml.benchmarks import MIN_ROWS
from ml.retrieval import ReviewIndex, SCOPES

TERMS = ["refund refunds refunded","shipping delivery delivered shipment arrived",
         "late delayed delay","package packaging packaged packages","broken damaged cracked",
         "leak leaked leaking leaks","missing incomplete","price expensive overpriced value worth cost",
         "quality defective cheap","customer service support","cancel canceled cancelled cancellation",
         "charged charge renewal","small tiny size samples sample","variety selection repeat repeated duplicate",
         "flavor flavors taste tasty"]


def main():
    index = ReviewIndex(get_data(), "amazon")
    years = sorted(set(index.years[index.valid].tolist()),reverse=True)
    groups = {}
    for year, scope, pid, verified in product(["",*years], SCOPES,
                                               ["","B07N1572VL","B07DNLTBG7"], [False,True]):
        hits = []
        for term in TERMS:
            found = index.search(term, scope, pid, year, verified=verified, strategy="bm25")
            total = found["total"]
            if total < MIN_ROWS:
                break
            hits.append(found["matches"])
        if hits:
            group = "/".join([year,scope,pid,str(int(verified))])
            groups[group] = dict(n=total,hits=hits)
    assert len(groups)==143 and groups["/all//0"]["n"]==16205
    report = ROOT/"docs"/"dialogue.json"
    if report.exists():
        table = json.loads(report.read_text(encoding="utf8"))
        assert [t[2] for t in table["config"]["intents"]] == TERMS
        assert table["groups"] == groups
        print("Verified",len(groups)*len(TERMS),"count pairs")
    else:
        for group, values in groups.items():
            print("PUBLIC_GROUP="+json.dumps([group,values],separators=(",",":")))


if __name__=="__main__":
    main()

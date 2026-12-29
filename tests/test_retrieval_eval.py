import json
import unittest
import numpy as np

from ml.bm25 import BM25
from ml.retrieval_eval import (METHODS, REPORT, eligible, metrics, paired, rank_at_10, report)


class EvaluationTests(unittest.TestCase):
    def test_eligibility(self):
        titles = ["one two three four", "ONE TWO THREE FOUR!", "red orange pink yellow",
                  "red green pink white", "test title", "a b c d e", "no match here today",
                  "same long body repeated"]
        texts = [f"good fresh fruit of many different kinds today {n}" for n in range(8)]
        texts[2] += " RED orange, pink yellow."
        texts[5] = "short."
        texts[7] = texts[6] + "!"
        self.assertEqual(eligible(titles, texts).tolist(), [3])

    def test_bm25_tokens_and_zero_scores(self):
        bm = BM25(["cheap", "cheap small box", "box fresh fruit", "the and"])
        a, b, c = bm.score(["cheap cheap", "cheap", "the unknownword"])
        np.testing.assert_allclose(a, b)
        self.assertGreater(a[0], a[1])
        self.assertEqual(a[2], 0)
        self.assertFalse(c.any())

    def test_ties_truncation_and_abstention(self):
        self.assertEqual(rank_at_10(np.zeros(12), 2, True), 0)
        self.assertEqual(rank_at_10(np.ones(12), 2), 3)
        self.assertEqual(rank_at_10(np.ones(12), 10), 0)
        self.assertEqual(metrics(np.array([1, 2, 0, 10])),
                         dict(hit1=1, hit5=2, hit10=3, mrr10=.4))

    def test_selection_uses_development_products_only(self):
        products = np.repeat(np.arange(20), 2)
        overlap = np.tile([True, False], 20)
        pos = np.zeros((40, len(METHODS)), dtype=int)
        pos[:, 1] = 1
        data = report(pos, products, overlap, 100, "cpu")
        self.assertEqual(data["selected"], "dense")
        self.assertEqual(data["dev"]["products"] + data["test"]["products"], 20)
        self.assertEqual(data["dev"]["queries"], 12)
        self.assertEqual(paired(pos[:, 1], pos[:, 0], products)["ci95"], [1, 1])

    def test_aggregate_consistency(self):
        r = json.loads(REPORT.read_text(encoding="utf-8"))
        self.assertEqual(set(r), {"dev","test","test_slices","seed","selected","device",
                                  "documents","paired_hit5"})
        self.assertEqual(r["documents"], 16205)
        test = r["test"]
        slices = list(r["test_slices"].values())
        self.assertEqual(test["queries"], sum(s["queries"] for s in slices))
        for split in [test, r["dev"], *slices]:
            self.assertEqual(set(split), {"queries", "scores", "products"})
            self.assertEqual(set(split["scores"]), set(METHODS))
            for scores in split["scores"].values():
                self.assertEqual(set(scores), {"hit1","hit5","hit10","mrr10"})
                self.assertTrue(0 <= scores["hit1"] <= scores["hit5"] <= scores["hit10"] <= split["queries"])
                self.assertTrue(0 <= scores["mrr10"] <= 1)
        for method, scores in test["scores"].items():
            for k in ("hit1", "hit5", "hit10"):
                self.assertEqual(scores[k], sum(s["scores"][method][k] for s in slices))
        for method, comparison in r["paired_hit5"].items():
            self.assertEqual(comparison["wins"] - comparison["losses"],
                             test["scores"][r["selected"]]["hit5"] - test["scores"][method]["hit5"])

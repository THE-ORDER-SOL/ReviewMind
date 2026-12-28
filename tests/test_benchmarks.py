import unittest
from unittest.mock import patch

from build import SOURCE, js
from ml.benchmarks import aggregate, catalog, sample
from server import create_app


def row(text, stars=1, verified=True, year=2023):
    return dict(text=text, rating=stars, verified_purchase=verified, parent_asin="X",
                timestamp=1672531200000 if year == 2023 else 1640995200000)


class Benchmarks(unittest.TestCase):
    def test_scope_and_evidence(self):
        rows = [row("  "), row("Not worth the price. Refund!"), row("Great price", 5),
                row("Refund!", verified="false"), row("Refund!", year=2022)]
        data = aggregate(rows, "demo")
        groups = data["groups"]
        total = groups["all/any"]["X"]
        self.assertEqual((total["n"], total["low"], total["stars"]), (4, 3, 8))
        self.assertEqual(total["counts"][:3], [1, 0, 3])
        self.assertEqual(total["refs"][2], [2, 4])
        self.assertEqual(groups["2023/verified"]["X"]["refs"][2], [2])
        self.assertEqual(groups["2022/verified"]["X"]["refs"][2], [5])
        self.assertEqual(groups["2023/any"]["X"]["n"], 3)

    def test_public_boundary(self):
        rows = [row("private price phrase")]*29 + [row("other", verified=False)]
        data = aggregate(rows, "demo", public=True)
        self.assertEqual(data["groups"]["all/verified"], {})
        self.assertEqual(data["groups"]["all/any"]["X"]["n"], 30)
        self.assertEqual(data["evidence"], {})
        for field in ("private price phrase", "refs", "timestamp", "text"):
            self.assertNotIn(field, js(data))

    @patch("ml.benchmarks.catalog", side_effect=sample)
    def test_routes(self, _):
        app = create_app("sqlite://")
        self.addCleanup(app.extensions["engine"].dispose)
        client = app.test_client()
        for path in ("/compare", "/compare.css", "/compare.js"):
            with client.get(path) as response:
                self.assertEqual(response.status_code, 200)
        data = client.get("/api/benchmarks").json
        self.assertEqual(data["groups"]["all/verified"]["Sample-A"]["n"], 5)
        self.assertEqual(client.get("/private/ReviewMind-Compare.html").status_code, 404)

    @unittest.skipUnless(SOURCE.is_file(), "requires the verified local dataset")
    def test_real_corpus(self):
        data = catalog()
        group = data["groups"]["all/any"]
        self.assertEqual(len(group), 641)
        self.assertEqual(sum(p["n"] for p in group.values()), 16205)
        self.assertEqual(sum(p["low"] for p in group.values()), 4067)
        self.assertEqual(sum(p["counts"][0] for p in group.values()), 1602)
        for key, products in data["groups"].items():
            for pid, item in products.items():
                for count, refs in zip(item["counts"], item["refs"]):
                    self.assertLessEqual(len(refs), min(2, count))
                    for ref in refs:
                        entry = data["evidence"][str(ref)]
                        self.assertEqual(entry["product"], pid)
                        self.assertLessEqual(entry["rating"], 2)
                        self.assertIn(key.split("/")[0], ("all", entry["date"][:4]))

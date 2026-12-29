import json
import unittest

import numpy as np

from build import ROOT, STORE, get_data
from ml.experiment import OUT, SOURCE, evaluate, split_rows, product_split
from ml.publish_metrics import read_experiment, summarize_experiment


class ExperimentTests(unittest.TestCase):
    def test_abstain_counts_as_an_error(self):
        report = evaluate(["neg", "neu", "pos"], ["neg", "neu", "unk"])
        self.assertAlmostEqual(report["accuracy"], 2/3)
        self.assertEqual(report["matrix"][2][3], 1)

    @unittest.skipUnless(SOURCE.exists(), "local category required")
    def test_disjoint_splits(self):
        x, _, ids, train, val, test = split_rows()
        self.assertEqual([len(train), len(val), len(test)], [10998, 1572, 3143])
        indices = np.concatenate((train, val, test))
        self.assertEqual(len(set(x[indices])), len(indices))
        self.assertEqual(len(set(ids[indices])), len(indices))

    @unittest.skipUnless((OUT / "comparison.json").exists(), "local experiment required")
    def test_saved_metrics(self):
        data = read_experiment()
        _, y, ids, _, _, test = split_rows()
        self.assertEqual(ids[test].tolist(), data["test_ids"])
        self.assertEqual(data["best_epoch"], max(data["history"], key=lambda h:h["val_macro"])["epoch"])
        for model in ("baseline", "distilbert"):
            actual = evaluate(y[test], np.array(data["predictions"][model]))
            self.assertEqual(actual["matrix"], data[model]["matrix"])
            for key in ["macro","accuracy"]:
                self.assertAlmostEqual(actual[key], data[model][key])
        public = json.dumps(summarize_experiment(data))
        self.assertNotIn("test_ids", public)
        self.assertNotIn("predictions", public)

    def test_group_split_has_no_leakage_and_is_deterministic(self):
        products = np.repeat(np.arange(20), np.arange(1,21))
        parts = product_split(products)
        self.assertEqual(sorted(np.concatenate(parts)), list(range(len(products))))
        self.assertEqual(sum(len(set(products[x])) for x in parts), 20)
        for a, b in zip(parts, product_split(products)):
            np.testing.assert_array_equal(a,b)

    def test_public_product_experiment(self):
        d = json.loads((ROOT/"docs"/"product.json").read_text(encoding="utf-8"))
        self.assertEqual([d["train"], d["val"], d["test"]], [11047,1587,3079])
        self.assertNotIn("predictions",d)
        self.assertNotIn("test_ids",d)
        self.assertEqual(d["best_epoch"], max(d["history"], key=lambda h:h["val_macro"])["epoch"])
        for name in ("baseline","distilbert"):
            self.assertEqual(sum(map(sum,d[name]["matrix"])), d["test"])

    @unittest.skipUnless((STORE/"v8-product"/"comparison.json").exists() and SOURCE.exists(),
                         "product experiment requires the private run")
    def test_product_experiment_alignment(self):
        data = json.loads((STORE/"v8-product"/"comparison.json").read_text(encoding="utf-8"))
        public = json.loads((ROOT/"docs"/"product.json").read_text(encoding="utf-8"))
        products = np.asarray([r["parent_asin"] for r in get_data()])
        _, y, ids, train, val, test = split_rows(products)
        sets = [set(products[ids[part]]) for part in (train, val, test)]
        self.assertEqual(sum(map(len,sets)),len(set.union(*sets)))
        self.assertEqual(list(map(len,sets)),public["product_counts"])
        self.assertEqual(data["test_ids"],ids[test].tolist())
        for model in ("baseline", "distilbert"):
            self.assertEqual(evaluate(y[test],np.array(data["predictions"][model])),public[model])

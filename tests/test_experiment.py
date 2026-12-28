import json
import unittest

import numpy as np

from ml.experiment import OUT, SOURCE, evaluate, split_rows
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

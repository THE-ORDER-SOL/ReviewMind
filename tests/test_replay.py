import json
import unittest
from build import ROOT
from ml.export_replay import checked


class ReplayTests(unittest.TestCase):
    def test_saved_replay_matches_current_retrieval_and_original_words(self):
        report = json.loads((ROOT/"docs"/"rag.json").read_text(encoding="utf-8"))
        self.assertEqual(checked(report), report)
        direct = json.loads((ROOT/"docs"/"rag-direct.json").read_text(encoding="utf-8"))
        self.assertEqual(direct["revision"],report["revision"])
        self.assertEqual(len(direct["cases"]), len(report["cases"]))
        for old, new in zip(direct["cases"], report["cases"], strict=True):
            for key in ("expected", "retrieved", "query", "question"):
                self.assertEqual(old[key], new[key])
            for point in old["points"]:
                self.assertEqual(point["quote"], report["excerpts"][str(old["expected"])])
        report["cases"][0]["points"][0]["quote"] = "different text"
        with self.assertRaises(ValueError):
            checked(report)

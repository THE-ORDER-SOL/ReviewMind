import csv
import os
import unittest
from unittest.mock import patch

from build import ROOT
from ml.grounded import generate, validate_points
from ml.qwen import answer_one
from ml.rag_check import check_contract, run
from ml.retrieval import ReviewIndex
from server import create_app


class GroundingTests(unittest.TestCase):
    def test_exact_quote_is_required_from_the_right_source(self):
        refs = {"R3":"The food was stale.", "R4":"The food was cold."}
        good = dict(text="食物不新鲜。", ref="R3", quote="food was stale")
        self.assertEqual(validate_points({"points":[good]}, refs)[0]["refs"], [3])
        for bad in ({"quote":"food was fresh"}, {"quote":"food was cold"}, {"quote":"was stale"},
                    {"ref":"R4"}, {"ref":"R5"}, {"text":"见 R100"}, {"ref":[]}, {"quote":None}):
            with self.assertRaises(ValueError):
                validate_points({"points":[good, {**good, **bad}]}, refs)
        for obj in (None, {}, {"points":[]}, {"points":[good]*4}, {"points":[False]}):
            with self.assertRaises(ValueError):
                validate_points(obj, refs)

    def test_only_visible_snippet_is_citable(self):
        source = {"evidence":[dict(id=1, rating=3, text="x"*900+" hidden after cutoff")]}
        def complete(_, payload):
            self.assertEqual(len(payload["evidence"][0]["review"]), 900)
            return dict(points=[dict(text="引用", ref="R1", quote="hidden after cutoff")])
        with self.assertRaises(ValueError):
            generate("测试", source, complete=complete)

    def test_local_binding_and_abstention(self):
        sent = []
        def reply(system, message):
            sent.append(message)
            return "样例回答。"
        data = run(lambda _, payload: answer_one(payload, reply))
        self.assertEqual(len(sent), 5)
        self.assertEqual([r["status"] for r in data], ["cited"]*5 + ["no_evidence"])
        check_contract(data)
        data[2].update(status="rejected",points=[])
        with self.assertRaises(ValueError):
            check_contract(data)
        self.assertNotIn("bottles", sent[1])
        payload = dict(question="test",evidence=[dict(ref="R1",review="no matching details")])
        for answer in ("", "证据不足。", "not supported"):
            with self.assertRaises(ValueError):
                answer_one(payload, lambda *_:answer)
        retry = iter(["证据不足", "没有匹配的细节", "没有给出细节。"])
        point = answer_one(payload, lambda *_:next(retry))["points"][0]
        self.assertEqual(point["quote"],"no matching details")
        self.assertEqual(point["text"],"没有给出细节。")

    @patch.dict(os.environ, {"REVIEWMIND_LOCAL_QWEN":"1", "REVIEWMIND_CHAT_URL":"https://example.invalid",
                             "REVIEWMIND_MODEL":"should-not-run"})
    @patch("ml.grounded.requests.post")
    @patch("ml.qwen.cached_model")
    def test_bilingual_query_local_only_and_no_remote_fallback(self, loader, post):
        with (ROOT/"sample.csv").open(encoding="utf-8-sig") as stream:
            index = ReviewIndex(list(csv.DictReader(stream)), "sample")
        app = create_app("sqlite://")
        self.addCleanup(app.extensions["engine"].dispose)
        client = app.test_client()
        data = dict(strategy="bm25", question="退款花了多久？", keywords="refund month reply")
        with patch("ml.retrieval.current", return_value=index):
            self.assertTrue(client.get("/api/corpus").json["local_qwen"])
            self.assertEqual(client.post("/api/ask", json=data).json["mode"], "local")
            self.assertEqual(client.post("/api/ask", json={**data,"keywords":[]}).status_code, 400)
            data["generate"] = True
            miss = client.post("/api/ask", json={**data, "keywords":"battery"}).json
            self.assertFalse(miss["evidence"])
            loader.assert_not_called()
            loader.return_value = lambda _, payload: answer_one(payload, lambda *_:"等了一个月。")
            result = client.post("/api/ask", json=data).json
            self.assertEqual(result["mode"],"generated")
            self.assertEqual(result["points"][0]["refs"], [6])
            self.assertIn("refund took a month", result["points"][0]["quote"])
            loader.side_effect = OSError("unavailable")
            failed = client.post("/api/ask", json=data).json
            self.assertTrue(failed["warning"])
            self.assertEqual(failed["mode"], "local")
            self.assertNotIn("points",failed)
        post.assert_not_called()

import csv
import json
import os
import unittest
from unittest.mock import patch

from build import ROOT
from ml import deepseek, grounded
from ml.retrieval import ReviewIndex
from server import create_app


class DialogueTests(unittest.TestCase):
    def test_public_contract(self):
        report = json.loads((ROOT/"docs"/"dialogue.json").read_text(encoding="utf-8"))
        self.assertEqual(set(report), {"config","minimum","groups"})
        self.assertEqual(report["minimum"],30)
        self.assertEqual(len(report["groups"]),143)
        for row in report["groups"].values():
            self.assertEqual(set(row), {"n","hits"})
            self.assertGreaterEqual(row["n"],30)
            self.assertEqual(len(row["hits"]),15)
            self.assertTrue(all(type(n) is int and 0<=n<=row["n"] for n in row["hits"]))

    def test_purchase_filter_and_api(self):
        with (ROOT/"sample.csv").open(encoding="utf-8-sig") as f:
            index = ReviewIndex(list(csv.DictReader(f)), "sample")
        app = create_app("sqlite://")
        self.addCleanup(app.extensions["engine"].dispose)
        client = app.test_client()
        with patch("ml.retrieval.current",return_value=index):
            meta = client.get("/api/corpus").json
            self.assertEqual(meta["dialogue"]["pair"],["Sample-A","Sample-B"])
            with client.get("/turns.js") as response:
                self.assertEqual(response.status_code,200)
            query = dict(strategy="bm25",keywords="quality",question="质量")
            self.assertEqual(client.post("/api/ask",json=query).json["matches"],3)
            self.assertEqual(client.post("/api/ask",json={**query,"verified":True}).json["matches"],2)
            self.assertEqual(client.post("/api/ask",json={**query,"verified":"false"}).status_code,400)

    @patch("ml.deepseek.key",return_value="mock-value")
    @patch("ml.grounded.requests.post")
    def test_official_host_and_json_mode(self,post,key):
        with patch.dict(os.environ,{},clear=False):
            deepseek.activate()
            post.return_value.status_code=200
            post.return_value.json.return_value={"choices":[{"message":{"content":'{"test":true}'}}]}
            self.assertEqual(grounded.chat_json("Return JSON",{}),{"test":True})
            self.assertEqual(post.call_args.args[0], deepseek.URL)
            req=post.call_args.kwargs
            self.assertEqual(req["headers"]["Authorization"],"Bearer mock-value")
            self.assertFalse(req["allow_redirects"])
            self.assertEqual(req["json"]["response_format"],{"type":"json_object"})
            self.assertEqual(req["json"]["thinking"],{"type":"disabled"})
            os.environ["REVIEWMIND_CHAT_URL"]="https://example.invalid"
            with self.assertRaises(ValueError):
                grounded.chat_json("test",{})
            self.assertEqual(post.call_count,1)

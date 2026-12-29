import json
import os
import re
import unittest
from unittest.mock import patch
from sqlalchemy.exc import OperationalError

from build import ROOT, SOURCE
from ml.check_chat import main as check_chat
from ml.showcase import PROMPTS, PAGE
from scripts.smoke import check
from server import create_app, model_available


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app("sqlite://")
        self.client = self.app.test_client()
        self.engine = self.app.extensions["engine"]
        self.addCleanup(self.engine.dispose)

    def test_health_and_demo(self):
        status = self.client.get("/healthz").json
        self.assertEqual(status, {"status":"ok","corpus":"amazon" if SOURCE.exists() else "sample",
                                  "checkpoint":model_available()})
        with self.client.get("/demo") as response:
            self.assertEqual(response.data, PAGE.read_bytes())
        with patch.object(self.engine, "connect", side_effect=OperationalError("internal", {}, Exception())):
            reply = self.client.get("/healthz")
            self.assertEqual(reply.status_code, 503)
            self.assertEqual(reply.json, {"status":"unavailable"})
        for path in ["/Dockerfile","/compose.yaml","/docs/demo.html","/.env"]:
            self.assertEqual(self.client.get(path).status_code,404)

    def test_container_contract(self):
        from ml.benchmarks import sample
        from ml.retrieval import ReviewIndex
        import csv
        with (ROOT/"sample.csv").open(encoding="utf-8-sig") as f:
            index = ReviewIndex(list(csv.DictReader(f)), "demo")
        def fetch(path, payload=None):
            with (self.client.post(path,json=payload) if payload else self.client.get(path)) as response:
                self.assertEqual(response.status_code,200)
                return response.json if response.is_json else response.data
        with patch("server.PRIVATE",ROOT/"tests"/"missing"), patch("server.model_available",return_value=False), \
                patch("ml.agent.catalog",side_effect=sample), patch("ml.agent.current",return_value=index), \
                patch("ml.retrieval.current",return_value=index):
            check(fetch)

    def test_public_payload(self):
        payload = json.loads(re.search(r'id="payload">(.+?)</script>',PAGE.read_text(encoding="utf-8"))[1])
        self.assertEqual(set(payload), {"models","groups","topics","test","prompts"})
        self.assertEqual([x["text"] for x in payload["prompts"]], PROMPTS)
        for rows in payload["groups"].values():
            for row in rows:
                self.assertEqual(set(row), {"product","n","low","counts","stars"})
                self.assertGreaterEqual(row["n"],30)
        benchmark = json.loads((ROOT/"comparison.js").read_text(encoding="utf-8").split("=",1)[1].strip(" ;\n"))
        for key in ("distilbert","baseline"):
            self.assertEqual(payload["models"][key],benchmark[key])

    @patch("ml.grounded.requests.post")
    def test_diagnostic_only_uses_a_fixed_example(self,post):
        with patch.dict(os.environ, {"REVIEWMIND_CHAT_URL":"", "REVIEWMIND_MODEL":""}):
            self.assertEqual(check_chat(),2)
            post.assert_not_called()
        with patch.dict(os.environ, {"REVIEWMIND_CHAT_URL":"https://example.invalid/v1/chat/completions",
                                     "REVIEWMIND_MODEL":"mock"}):
            post.return_value.status_code=200
            post.return_value.json.return_value={"choices":[{"message":{
                "content":json.dumps({"task":"compare","topic":"包装与配送"})}}]}
            self.assertEqual(check_chat(),0)
            query=json.loads(post.call_args.kwargs["json"]["messages"][1]["content"])
            self.assertEqual(query,{"instruction":"对比两款商品的物流问题"})
            post.return_value.status_code=401
            self.assertEqual(check_chat(),1)

import csv
import json
import os
import unittest
from unittest.mock import patch

from build import ROOT, SOURCE
from ml.agent import plan, run
from ml.benchmarks import aggregate
from ml.retrieval import ReviewIndex
from server import create_app


class AgentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with (ROOT/"sample.csv").open(encoding="utf-8-sig") as f:
            cls.rows = list(csv.DictReader(f))
        cls.data = aggregate(cls.rows, "demo")
        cls.index = ReviewIndex(cls.rows, "demo")

    def execute(self, text, model=False):
        return run(text, model, data=self.data, index=self.index)

    def test_scope_is_preserved(self):
        r = self.execute("2023年只看已验证购买，对比 sample-b 和 Sample-A 的价格")
        self.assertEqual(r["task"], "compare")
        self.assertEqual(r["topic"], "价格与价值")
        self.assertEqual([row["product"] for row in r["rows"]], ["Sample-B", "Sample-A"])
        for e in r["evidence"]:
            original = self.rows[e["id"]-1]
            self.assertEqual(original["verified_purchase"], "true")
            self.assertEqual(e["product"], original["parent_asin"])
            self.assertTrue(e["date"].startswith("2023-"))
        self.assertEqual(len(r["trace"]), 5)

    def test_overview_and_empty(self):
        r = self.execute("分析配送差评")
        self.assertEqual((r["rows"][0]["low"],r["rows"][0]["hits"]),(8,3))
        self.assertIn("不足",r["action"])
        empty = self.execute("分析 Sample-A 的口味")
        self.assertFalse(empty["evidence"])
        self.assertIn("没有匹配",empty["action"])

    def test_no_fabricated_filters_or_fallback_products(self):
        for q in ["无关问题", "对比 Sample-A 与 Sample-A", "对比 Sample-A", "分析 B000000000",
                  "对比 B07ABC 和 Sample-A", "2021年和2022年差评", "2021年差评", "最近三年差评",
                  "分析2023年销量", "分析质量和物流", "分析差评率前五", "低星率前三",
                  "退款问题", "未验证购买的差评", "查询好评", " ", None]:
            with self.subTest(q=q), self.assertRaises(ValueError):
                self.execute(q)

    def test_disagreeing_counts_stop_evidence(self):
        data = aggregate(self.rows, "demo")
        data["groups"]["all/any"]["Sample-A"]["counts"][0] += 1
        with self.assertRaisesRegex(ValueError, "范围不一致"):
            run("Sample-A 价格",data=data,index=self.index)

    @patch.dict(os.environ, {"REVIEWMIND_CHAT_URL":"https://model.example.invalid/chat",
                             "REVIEWMIND_MODEL":"test"})
    @patch("ml.grounded.requests.post")
    def test_model_can_only_choose_an_allowed_plan(self, post):
        self.execute("对比两款商品")
        post.assert_not_called()
        post.return_value.status_code = 200

        def reply(obj):
            post.return_value.json.return_value = {
                "choices":[{"message":{"content":json.dumps(obj)}}]}
        reply({"task":"overview","topic":"包装与配送"})
        text = "2023年看看运送速度"
        result = self.execute(text, True)
        self.assertIn("模型规划", result["planner"])
        self.assertEqual(result["topic"],"包装与配送")
        body = post.call_args.kwargs["json"]["messages"][1]["content"]
        self.assertEqual(json.loads(body), {"instruction":text})
        self.assertEqual(post.call_count,1)
        for obj in [{"task":"overview","topic":None,"year":1999},
                    {"task":"run_shell","topic":None}, {"task":"compare","topic":"价格与价值"},
                    {"task":"overview","topic":"其他"}, ["bad"]]:
            reply(obj)
            result = self.execute("2023年分析物流差评",True)
            self.assertTrue(result["warning"])
            self.assertEqual(result["topic"],"包装与配送")
            self.assertEqual(result["year"],"2023")
        post.side_effect = TimeoutError
        self.assertIn("本地规则", self.execute("差评",True)["warning"])

    @patch.dict(os.environ, {"REVIEWMIND_CHAT_URL": "http://bad.example.invalid", "REVIEWMIND_MODEL":"test"})
    @patch("ml.grounded.requests.post")
    def test_unconfigured(self, post):
        self.assertIn("未配置", plan("对比两款商品", self.data, True).warning)
        post.assert_not_called()

    def test_service(self):
        app = create_app("sqlite://")
        self.addCleanup(app.extensions["engine"].dispose)
        client = app.test_client()
        for path in ("/agent","/agent.css","/agent.js","/api/agent"):
            with client.get(path) as response:
                self.assertEqual(response.status_code, 200)
        with patch("ml.agent.catalog",return_value=self.data), patch("ml.agent.current",return_value=self.index):
            for payload in ({},{"question":"差评","use_model":"no"},{"question":"差评","url":"x"}):
                self.assertEqual(client.post("/api/agent",json=payload).status_code,400)
            answer=client.post("/api/agent",json={"question":"分析价格问题"})
            self.assertEqual(answer.status_code,200)
            self.assertEqual(answer.json["rows"][0]["n"],14)

    @unittest.skipUnless(SOURCE.is_file(),"requires the verified local dataset")
    def test_real_workflow(self):
        ranked = run("2022年只看已验证购买，低星率前三")
        self.assertEqual([r["low"] for r in ranked["rows"]], [14,15,20])
        self.assertEqual([r["n"] for r in ranked["rows"]], [46,51,74])
        self.assertEqual(len(ranked["evidence"]),6)
        self.assertEqual({e["date"][:4] for e in ranked["evidence"]},{"2022"})
        ids = [r["product"] for r in ranked["rows"][:2]]
        report = run("2022年只看已验证购买，对比 "+" 和 ".join(ids))
        self.assertEqual([r["product"] for r in report["rows"]],ids)
        self.assertEqual([r["low"] for r in report["rows"]],[14,15])
        self.assertEqual({i for r in report["rows"] for i in r["refs"]},
                         {e["id"] for e in report["evidence"]})
        default = run("对比评论量最多的两款")
        self.assertEqual([r["hits"] for r in default["rows"]],[187,74])
        self.assertIn("-5.94",default["summary"])
        self.assertIn("+4.27",default["summary"])

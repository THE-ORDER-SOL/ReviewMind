import json
import os
import unittest
from unittest.mock import patch

from build import SOURCE
from ml.retrieval import ReviewIndex, current
from server import create_app


def row(text, rating=1, product="A", time=1672531200000):
    return dict(text=text, rating=rating, parent_asin=product, timestamp=time)


class RetrievalTests(unittest.TestCase):
    def setUp(self):
        self.index=ReviewIndex([row("Shipping was slow!"),row("Shipping was slow."),
                                row("I was denied a refund."),row("Customer service took days."),
                                row("Excellent value for the price.",5,"B",1640995200000),
                                row("",1)],"sample")
        self.app=create_app("sqlite://")
        self.client=self.app.test_client()
        self.addCleanup(self.app.extensions["engine"].dispose)
        mock=patch("ml.retrieval.current",return_value=self.index)
        mock.start()
        self.addCleanup(mock.stop)

    def ask(self,question,**filters):
        return self.client.post("/api/ask",json=dict(question=question,**filters))

    def test_routes(self):
        for path in ["/ask","/ask.css","/ask.js"]:
            with self.client.get(path) as response:
                self.assertEqual(response.status_code,200)
        meta=self.client.get("/api/corpus").json
        self.assertEqual((meta["total"],meta["valid"]),(6,5))
        self.assertNotIn("text",meta)

    def test_bm25_respects_filters_and_deduplicates(self):
        data = self.ask("refund shipping", strategy="bm25").json
        self.assertEqual((data["method"], data["matches"], data["total"]), ("BM25", 3, 5))
        self.assertEqual({item["id"] for item in data["evidence"]}, {1, 3})
        self.assertEqual(data["findings"][0]["refs"], [x["id"] for x in data["evidence"]])
        for filters in (dict(product="A"), dict(year="2023"), dict(scope="low")):
            self.assertFalse(self.ask("price", strategy="bm25", **filters).json["evidence"])
        self.assertEqual(self.ask("price", strategy="bm25").json["evidence"][0]["id"], 5)
        self.assertFalse(self.ask("unknownxyz", strategy="bm25").json["evidence"])
        self.assertEqual(self.ask("price", strategy="other").status_code, 400)

    def test_scope_and_deduplication(self):
        data=self.ask("低星评论里的配送问题").json
        self.assertEqual(data["total"],4)
        self.assertEqual(data["matches"],2)
        self.assertEqual(len(data["evidence"]),1)
        self.assertEqual(data["findings"][0]["count"],2)
        high=self.ask("好评的价格如何",year="2022",product="B").json
        self.assertEqual(high["evidence"][0]["id"],5)
        self.assertFalse(self.ask("好评的价格如何",product="A").json["evidence"])

    def test_narrow_refund_topic_and_unsupported_questions(self):
        self.assertEqual(self.ask("退款有哪些问题？").json["findings"][0]["refs"],[3])
        for q in ["外星人穿什么颜色的鞋","Which quantum computer", "refundxyzabc qwertyunknown"]:
            self.assertFalse(self.ask(q).json["evidence"])
        self.assertEqual(self.ask("  ").status_code,400)
        self.assertEqual(self.ask("abc",scope="bad").status_code,400)
        self.assertEqual(self.ask("abc",generate="false").status_code,400)

    @patch.dict(os.environ,{"REVIEWMIND_CHAT_URL":"https://chat.example.invalid/v1/chat/completions",
                            "REVIEWMIND_MODEL":"test"})
    @patch("ml.grounded.requests.post")
    def test_opt_in_and_citation_guard(self,post):
        self.ask("退款有哪些问题？")
        self.ask("天气怎么样",generate=True)
        post.assert_not_called()
        post.return_value.status_code=200
        for ref,expected in [("R3","generated"),("R999","local")]:
            content=json.dumps({"points":[{"text":"用户反馈退款被拒。","ref":ref,"quote":"denied a refund"}]})
            post.return_value.json.return_value={"choices":[{"message":{"content":content}}]}
            reply=self.ask("退款有哪些问题？",generate=True).json
            self.assertEqual(reply["mode"],expected)
            self.assertEqual("points" in reply,expected=="generated")
            self.assertEqual(reply["evidence"][0]["id"],3)
        self.assertNotIn("product",post.call_args.kwargs["json"]["messages"][1]["content"])

    @unittest.skipUnless(SOURCE.is_file(),"requires the verified local dataset")
    def test_full_dataset_alignment(self):
        index=current()
        result=index.search("差评主要在抱怨什么？")
        self.assertEqual(result["total"],4067)
        self.assertEqual([x["count"] for x in result["findings"]],[1602,1185,869])
        self.assertEqual({n for f in result["findings"] for n in f["refs"]},
                         {e["id"] for e in result["evidence"]})
        for item in result["evidence"]:
            self.assertEqual(index.texts[item["id"]-1],item["text"])
            self.assertLessEqual(item["rating"],2)
        if index.dense is not None:
            self.assertEqual(result["method"],"TF-IDF + DistilBERT")

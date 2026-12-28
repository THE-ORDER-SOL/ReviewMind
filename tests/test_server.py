import unittest

from server import create_app, model_available


def fake_predict(texts):
    return [dict(label="pos", scores={"pos":.8, "neu":.15, "neg":.05}) for _ in texts]


class ServerTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app("sqlite://", predictor=fake_predict)
        self.app.testing = True
        self.client = self.app.test_client()
        self.credentials = {"name":"reviewer", "password":"test-only-example"}

    def tearDown(self):
        self.app.extensions["engine"].dispose()

    def register(self):
        self.assertEqual(self.client.post("/api/register", json=self.credentials).status_code, 200)

    def test_pages_and_static_allowlist(self):
        for url in ["/", "/core.js", "/live.css", "/live.js", "/style.css", "/dashboard"]:
            with self.client.get(url) as response:
                self.assertEqual(response.status_code, 200, url)
                if url == "/dashboard":
                    self.assertIn("实时分析", response.get_data(as_text=True))
        for url in ["/private/history.db", "/server.py", "/private/v2/checkpoint/config.json", "/.git/config"]:
            self.assertEqual(self.client.get(url).status_code, 404)

    def test_rejects_invalid_input_and_foreign_origins(self):
        for texts in [[], ["中文"], [None], [True], ["x"*4001], ["good"]*17, "bad"]:
            self.assertEqual(self.client.post("/api/predict",json={"texts":texts}).status_code,400)
        self.assertEqual(self.client.post("/api/predict",data="bad").status_code,415)
        self.assertEqual(self.client.post("/api/predict",json={"texts":["test"]},
                                          headers={"Origin":"https://example.org"}).status_code,403)
        self.assertEqual(self.client.get("/api/status",headers={"Host":"example.org"}).status_code,403)

    def test_guest_and_opt_in(self):
        self.assertEqual(self.client.post("/api/predict",json={"texts":["good"]}).status_code,200)
        self.assertEqual(self.client.get("/api/history").status_code,401)
        self.assertEqual(self.client.post("/api/predict",json={"texts":["good"],"save":True}).status_code,401)
        self.register()
        self.client.post("/api/predict",json={"texts":["good"]})
        self.assertEqual(self.client.get("/api/history").json["items"],[])

    def test_login_and_private_history(self):
        self.register()
        other=self.app.test_client()
        self.assertEqual(other.post("/api/register",json=self.credentials).status_code,409)
        result=self.client.post("/api/predict",json={"texts":["one","two"],"save":True})
        self.assertEqual([x["text"] for x in result.json["results"]],["one","two"])
        self.client.post("/api/logout",json={})
        self.assertEqual(self.client.get("/api/history").status_code,401)
        wrong=dict(self.credentials,password="bad-password")
        self.assertEqual(self.client.post("/api/login",json=wrong).status_code,401)
        self.assertEqual(self.client.post("/api/login",json=self.credentials).status_code,200)
        entry=self.client.get("/api/history").json["items"][0]
        self.assertEqual(entry["text"],"two")
        other.post("/api/register",json=dict(self.credentials,name="other"))
        self.assertFalse(other.get("/api/history").json["items"])
        path="/api/history/"+str(entry["id"])
        self.assertEqual(other.delete(path,json={}).status_code,404)
        self.assertEqual(self.client.delete(path,json={}).status_code,204)
        self.assertEqual(len(self.client.get("/api/history").json["items"]),1)

    def test_pagination(self):
        self.register()
        for i in range(2):
            self.client.post("/api/predict",json={"texts":["row"]*16,"save":True})
        first=self.client.get("/api/history").json
        second=self.client.get("/api/history?before="+str(first["next"])).json
        self.assertEqual((len(first["items"]),len(second["items"])),(20,12))
        self.assertEqual(len({x["id"] for x in first["items"]+second["items"]}),32)
        self.assertIsNone(second["next"])

    @unittest.skipUnless(model_available(), "requires local V2 weights and PyTorch")
    def test_finetuned_model(self):
        from ml.predict import _load, classify
        app=create_app("sqlite://")
        try:
            client=app.test_client()
            texts=["Not a great starter box","A great starter box"]
            r=client.post("/api/predict",json={"texts":texts})
            self.assertEqual(r.status_code,200)
            self.assertEqual(r.json["results"],[dict(text=t,**res) for t,res in zip(texts,classify(texts))])
            for item in r.json["results"]:
                self.assertAlmostEqual(sum(item["scores"].values()),1,places=4)
            hits=_load.cache_info().hits
            self.assertEqual(client.post("/api/predict",json={"texts":["Average, it was okay."]}).status_code,200)
            self.assertGreater(_load.cache_info().hits,hits)
        finally:
            app.extensions["engine"].dispose()

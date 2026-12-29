"""ReviewMind's local inference service. Start with python server.py --open."""
import argparse
import os
import re
import secrets
import webbrowser
from datetime import datetime, timezone
from pathlib import Path

from flask import Flask, abort, jsonify, request, send_file, session
from sqlalchemy import Column, ForeignKey, Integer, JSON, MetaData, String, Table, create_engine, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.serving import make_server

ROOT = Path(__file__).resolve().parent
PRIVATE = ROOT / "private"
CHECKPOINT = PRIVATE / "v2" / "checkpoint"
os.environ.setdefault("OMP_NUM_THREADS", "2")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
metadata = MetaData()
accounts = Table("accounts", metadata, Column("id", Integer, primary_key=True),
                 Column("name", String(32), unique=True, nullable=False),
                 Column("password_hash", String(255), nullable=False))
reviews = Table("analysis", metadata, Column("id", Integer, primary_key=True),
                Column("owner", ForeignKey("accounts.id"), nullable=False, index=True),
                Column("created", String(40), nullable=False), Column("result", JSON, nullable=False))


def model_available():
    return all((CHECKPOINT / f).is_file() for f in ("config.json", "model.safetensors", "tokenizer.json"))


def create_app(database=None, predictor=None):
    app = Flask(__name__, static_folder=None)
    app.config.update(SECRET_KEY=secrets.token_hex(32), MAX_CONTENT_LENGTH=512*1024,
                      SESSION_COOKIE_NAME="reviewmind", SESSION_COOKIE_SAMESITE="Strict",
                      SESSION_COOKIE_HTTPONLY=True)
    PRIVATE.mkdir(exist_ok=True)
    url = database or os.getenv("REVIEWMIND_DATABASE_URL") or "sqlite:///" + (PRIVATE / "history.db").as_posix()
    engine = create_engine(url, future=True)
    metadata.create_all(engine)
    app.extensions["engine"] = engine

    @app.before_request
    def local_request():
        if request.host.split(":")[0].lower() not in ("127.0.0.1", "localhost"):
            abort(403)
        if request.method not in ("GET", "HEAD"):
            if request.headers.get("Origin") not in (None, request.host_url.rstrip("/")):
                abort(403)
            if request.mimetype != "application/json":
                abort(415)

    @app.after_request
    def headers(response):
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    def body():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            abort(400)
        return data

    def owner():
        if not session.get("uid"):
            abort(401)
        return session["uid"]

    @app.get("/")
    def home():
        return send_file(ROOT / "live.html")

    @app.get("/demo")
    def demo():
        return send_file(ROOT / "docs" / "demo.html")

    @app.get("/healthz")
    def health():
        try:
            with engine.connect() as con:
                con.execute(select(accounts.c.id).limit(0)).close()
        except SQLAlchemyError:
            return jsonify(status="unavailable"), 503
        return jsonify(status="ok",
                       corpus="amazon" if (PRIVATE/"Subscription_Boxes.jsonl.gz").is_file() else "sample",
                       checkpoint=model_available())

    @app.get("/dashboard")
    def dashboard():
        page = PRIVATE / "ReviewMind.html"
        if not page.exists():
            page = ROOT / "index.html"
        html = page.read_text(encoding="utf-8").replace(
            '<div class="status"><i></i>本地运行</div>',
            '<a class="status" href="/">← 实时分析</a>')
        return html

    @app.get("/ask")
    def ask_page():
        return send_file(ROOT / "ask.html")

    @app.get("/compare")
    def compare_page():
        return send_file(ROOT / "compare.html")

    @app.get("/agent")
    def agent_page():
        return send_file(ROOT / "agent.html")

    @app.get("/api/agent")
    def agent_info():
        from ml.grounded import configured
        return jsonify(chat=configured(), deepseek=os.getenv("REVIEWMIND_DEEPSEEK_DPAPI")=="1",
                       sample=not (PRIVATE/"Subscription_Boxes.jsonl.gz").is_file())

    @app.post("/api/agent")
    def agent():
        from ml.agent import run
        data = body()
        if set(data) - {"question", "use_model"}:
            return jsonify(error="请检查请求参数。"), 400
        try:
            return jsonify(run(data.get("question"), data.get("use_model", False)))
        except ValueError as exc:
            return jsonify(error=str(exc)), 400

    @app.get("/api/benchmarks")
    def benchmarks():
        from ml.benchmarks import catalog
        return jsonify(catalog())

    @app.get("/api/corpus")
    def corpus():
        from ml.retrieval import current
        from ml.grounded import configured
        local = os.getenv("REVIEWMIND_LOCAL_QWEN") == "1"
        from ml.dialogue import config
        index = current()
        return jsonify(**index.metadata(), dialogue=config(index), chat=local or configured(), local_qwen=local,
                       deepseek_check=app.config.get("DEEPSEEK_CHECK"),
                       deepseek=os.getenv("REVIEWMIND_DEEPSEEK_DPAPI")=="1")

    @app.post("/api/ask")
    def ask():
        from ml.retrieval import current
        from ml.grounded import configured, generate
        data = body()
        question = data.get("question")
        filters = {k:data.get(k,default) for k,default in
                   [("product",""),("year",""),("scope","auto"),("strategy","topics")]}
        use_chat = data.get("generate",False)
        verified = data.get("verified",False)
        keywords = data.get("keywords","")
        if (not isinstance(question,str) or not 1<=len(question.strip())<=250 or
                not isinstance(keywords,str) or len(keywords)>120 or
                (keywords.strip() and filters["strategy"]!="bm25") or
                not isinstance(use_chat,bool) or not isinstance(verified,bool) or
                any(not isinstance(v,str) or len(v)>40 for v in filters.values())):
            return jsonify(error="请填写 1–250 个字符的问题，并检查筛选条件。"),400
        try:
            result = current().search(keywords.strip() or question.strip(),verified=verified,**filters)
        except ValueError:
            return jsonify(error="请检查检索方式、星级筛选或重新生成索引。"),400
        if use_chat and result["evidence"]:
            if os.getenv("REVIEWMIND_LOCAL_QWEN") == "1":
                try:
                    from ml.qwen import local_complete
                    result["points"] = generate(question, result, complete=local_complete)
                    result["mode"] = "generated"
                    result["generator"] = "Qwen2.5 · 本机"
                except (ImportError,OSError,RuntimeError,ValueError,KeyError,TypeError,IndexError,AttributeError):
                    result["warning"]="本机模型不可用或引用校验失败，已保留原始证据。"
            elif configured():
                try:
                    result["points"] = generate(question,result)
                    result["mode"] = "generated"
                    if os.getenv("REVIEWMIND_DEEPSEEK_DPAPI") == "1":
                        result["generator"] = "DeepSeek"
                except (OSError,ValueError,KeyError,TypeError,IndexError,AttributeError):
                    result["warning"]="生成服务不可用或引用校验未通过，以下为本地检索结果。"
            else:
                result["warning"]="未配置生成服务，以下为本地检索结果。"
        return jsonify(result)

    @app.get("/<name>")
    def asset(name):
        if name not in {"style.css", "live.css", "live.js", "app.js", "core.js", "comparison.js",
                        "model.js", "turns.js", "ask.js", "ask.css", "compare.js", "compare.css",
                        "agent.js", "agent.css"}:
            abort(404)
        return send_file(ROOT / name)

    @app.get("/api/status")
    def status():
        return jsonify(user=session.get("name"), ready=bool(predictor or model_available()),
                       model="DistilBERT", max_batch=16, max_chars=4000)

    @app.post("/api/<action>")
    def authenticate(action):
        if action == "logout":
            session.clear()
            return jsonify(user=None)
        if action not in ("login", "register"):
            abort(404)
        data = body()
        name, password = data.get("name"), data.get("password")
        if not isinstance(name, str) or not re.fullmatch(r"[\w.-]{2,32}", name):
            return jsonify(error="用户名需为 2–32 个字母、汉字、数字或 . _ -"), 400
        if not isinstance(password, str) or not 8 <= len(password) <= 128:
            return jsonify(error="密码长度需为 8–128 个字符"), 400
        with engine.begin() as con:
            if action == "register":
                digest = generate_password_hash(password, method="pbkdf2:sha256:600000")
                try:
                    uid = con.execute(accounts.insert().values(name=name, password_hash=digest)).inserted_primary_key[0]
                except IntegrityError:
                    return jsonify(error="该用户名已注册"), 409
            else:
                account = con.execute(select(accounts).where(accounts.c.name == name)).first()
                if not account or not check_password_hash(account.password_hash, password):
                    return jsonify(error="用户名或密码错误"), 401
                uid = account.id
        session.clear()
        session.update(uid=uid, name=name)
        return jsonify(user=name)

    @app.post("/api/predict")
    def predict():
        data = body()
        texts, save = data.get("texts"), data.get("save", False)
        if not isinstance(save, bool) or not isinstance(texts, list) or not 1 <= len(texts) <= 16:
            return jsonify(error="每次请求需包含 1–16 条评论"), 400
        for i, text in enumerate(texts, 1):
            if not isinstance(text, str) or len(text)>4000 or not re.search("[a-zA-Z]", text):
                return jsonify(error=f"第 {i} 条需含英文，每条最多 4,000 字符"), 400
        if save:
            uid = owner()
        if not predictor and not model_available():
            return jsonify(error="找不到微调权重，请先按 README 完成 V2 训练。"), 503
        try:
            if predictor:
                results = predictor(texts)
            else:
                from ml.predict import classify
                results = classify(texts)
        except (ImportError, RuntimeError, OSError, ValueError) as exc:
            app.logger.error("Model error: %s", type(exc).__name__)
            return jsonify(error="模型运行失败，请检查启动窗口中的环境和权重。"), 503
        records = [dict(text=t, **r) for t,r in zip(texts,results,strict=True)]
        if save:
            created = datetime.now(timezone.utc).isoformat()
            with engine.begin() as con:
                con.execute(reviews.insert(), [dict(owner=uid, created=created, result=r) for r in records])
        return jsonify(results=records)

    @app.get("/api/history")
    def history():
        query = select(reviews).where(reviews.c.owner==owner())
        before = request.args.get("before",type=int)
        if before:
            query = query.where(reviews.c.id < before)
        with engine.connect() as con:
            rows = con.execute(query.order_by(reviews.c.id.desc()).limit(21)).all()
        return jsonify(items=[dict(id=r.id,created=r.created,**r.result) for r in rows[:20]],
                       next=rows[19].id if len(rows)>20 else None)

    @app.delete("/api/history/<int:entry>")
    def remove(entry):
        query = reviews.delete().where(reviews.c.owner==owner(), reviews.c.id==entry)
        with engine.begin() as con:
            if not con.execute(query).rowcount:
                abort(404)
        return "", 204

    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--open", action="store_true")
    parser.add_argument("--deepseek", action="store_true", help="Use saved DeepSeek credentials on Windows")
    args = parser.parse_args()
    app = create_app()
    if args.deepseek:
        from ml import deepseek
        deepseek.activate()
        app.config["DEEPSEEK_CHECK"] = deepseek.probe()
    with make_server("127.0.0.1", args.port, app, threaded=True) as server:
        address = f"http://127.0.0.1:{server.server_port}/"
        print(f"ReviewMind  {address}   Ctrl+C to stop", flush=True)
        if args.open:
            webbrowser.open(address + ("ask" if args.deepseek else ""))
        server.serve_forever()

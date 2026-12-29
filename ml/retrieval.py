"""Retrieve evidence from the fixed public corpus. No account data is read."""
from collections import Counter
import csv
from datetime import datetime, timezone
import functools
import re
from threading import Lock

import numpy as np
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer
from sklearn.preprocessing import normalize

from build import ROOT, SOURCE, get_data
from ml.bm25 import BM25
from ml.index_reviews import INDEX, BASE, FILES, encode, plain


# Chinese aliases allow questions about frequent themes without an online translator.
# Each rule labels mentions. A mention alone cannot establish a cause.
TOPICS = [
    ("价格与价值", "价格|价钱|贵|划算|性价比|值不值|价值|不值|费用|便宜",
     r"price|money|worth|expensive|value|overpaid|cost|价格|太贵|性价比",
     "price value worth the money expensive cost",
     "对照售价与盒内商品的单件价值，检查详情页是否清楚写出每件商品的规格。"),
    ("包装与配送", "快递|物流|配送|包装|破损|发货|到货|漏液|延误|运输|送货|收货",
     r"packag|shipping|shipment|deliver|arrived|leak|damag|物流|包装|漏液",
     "shipping delivery arrived late packaging damaged leaking",
     "把延误和破损分开复核，再检查发货时效与包材。"),
    ("续订与售后", "扣费|订阅取消|取消|退款|续订|续费|售后|客服|退货|退订",
     r"cancel|refund|charg(?:e|ed|ing)|renew|customer service|return|退款|续订|客服",
     "cancel subscription customer service refund charged renewal return",
     "检查取消入口、扣费提醒和退款进度能否让用户方便地查询。"),
    ("规格与数量", "数量|尺寸|太小|太少|小样|大小|规格|缺件|少件|分量",
     r"tiny|small|size|missing|sample|only \d|too few|数量|小样|缺件",
     "small size tiny sample missing items not enough",
     "在页面区分正装与小样，并抽查缺件订单。"),
    ("产品质量", "质量|劣质|品质|损坏|过期|坏了|做工",
     r"quality|broke|defect|expired|cheap|stale|poorly|质量|坏了|过期",
     "quality broken defective expired cheap stale",
     "按商品编号抽查质量反馈，优先核实破损和过期描述。"),
    ("选品与重复", "重复|选品|种类|多样|款式|雷同",
     r"duplicate|same (?:thing|item|product|stuff|box)|variety|repeat|selection|assortment|重复|选品",
     "duplicate repeat same items variety selection assortment",
     "对照相邻月份的清单，检查同款重复率和替换选项。"),
    ("口味与气味", "味道|气味|香味|口味|口感|难吃|好吃",
     r"flavor|taste|smell|scent|stink|香味|味道",
     "flavor taste smell scent",
     "按口味和香型归类反馈，检查是否需要提供偏好选择。"),
]
RULES = [re.compile(t[2], re.I) for t in TOPICS]
QUERY_RULES = [re.compile(r"\b(?:"+t[2]+r")(?:s|ed|ing|ment|ments)?\b",re.I) for t in TOPICS]
FOCUS = [
    ("退款|refund",r"refund\w*"), ("退订|取消|cancel",r"cancel\w*"),
    ("扣费|续费|续订|renew|charged",r"charg(?:e|ed|ing)|renew\w*"),
    ("破损|损坏|damaged",r"damag\w*|broke\w*"), ("延误|迟到|delay",r"late|delay\w*"),
    ("缺件|少件|missing",r"missing"), ("过期|expired",r"expired"),
    ("重复|duplicate",r"repeat\w*|duplicate\w*|same (?:thing|item|product|stuff|box)"),
]
SCOPES = {"low":(1,2), "high":(4,5), "middle":(3,), "all":(1,2,3,4,5)}
LEXICAL_SKIP = set(ENGLISH_STOP_WORDS) | set(
    "review reviews product products say customers users complaint complaints complain complaints "
    "feedback people main common problem problems issues box boxes bad good negative positive "
    "worst best like dislike top subscription".split())
_init_lock = Lock()


def date_str(value):
    return datetime.fromtimestamp(int(value)/1000, tz=timezone.utc).date().isoformat()


def ranks(values):
    # Reciprocal ranks keep lexical and dense similarities on the same scale.
    order = np.argsort(-values, kind="stable")
    out = np.empty(len(order))
    out[order] = 1.0 / (60 + np.arange(1,len(order)+1))
    return out


def parse_query(question, scope):
    if scope == "auto":
        scope = ("high" if re.search("好评|高星|正面|满意之处|优点|表扬|positive|high.star",question,re.I)
                 else "middle" if re.search("中性|三星|3星|neutral",question,re.I)
                 else "low" if re.search("低星|差评|负面|投诉|不满|吐槽|问题|抱怨|缺点|complain|negative|low.star",question,re.I)
                 else "all")
    requested = [i for i,t in enumerate(TOPICS) if re.search(t[1],question) or QUERY_RULES[i].search(question)]
    words = [w for w in re.findall(r"[a-z]+",question.lower()) if len(w)>1 and w not in LEXICAL_SKIP]
    return scope,requested,words


class ReviewIndex:
    def __init__(self, rows, source, vectors=None, encoder=None):
        self.source = source
        self.texts = [plain(r["text"]) for r in rows]
        self.products = np.array([r["parent_asin"] for r in rows])
        self.dates = [date_str(r["timestamp"]) for r in rows]
        self.years = np.array([d[:4] for d in self.dates])
        self.stars = np.array([int(r["rating"]) for r in rows])
        self.valid = np.array([bool(t.strip()) for t in self.texts])
        self.verified = np.array([str(r.get("verified_purchase", "")).lower() == "true" for r in rows])
        self.tags = np.array([[bool(rule.search(r["text"] or "")) for rule in RULES] for r in rows])
        self.tf = TfidfVectorizer(stop_words="english", sublinear_tf=True, max_features=36000,
                                  ngram_range=(1,2), dtype=np.float32)
        self.sparse = self.tf.fit_transform(self.texts)
        self.dense = None
        if vectors is not None and encoder:
            if vectors.shape != (len(rows),768) or not np.isfinite(vectors).all():
                raise ValueError("Review index mismatch")
            arr = vectors.astype(np.float32)
            self.center = arr[self.valid].mean(axis=0)
            self.dense = normalize(arr-self.center)
            self.encoder = encoder

    def metadata(self):
        return dict(source=self.source, total=len(self.texts), valid=int(self.valid.sum()),
                    years=sorted(set(self.years.tolist()),reverse=True),
                    products=Counter(self.products.tolist()).most_common(),
                    hybrid=self.dense is not None)

    @functools.cached_property
    def bm25(self):
        return BM25([self.texts[i] for i in np.flatnonzero(self.valid)])

    def search(self, question, scope="auto", product="", year="", *, verified=False, topic_id=None,
               strategy="topics"):
        if strategy not in ("topics", "bm25"):
            raise ValueError("无效的检索方式")
        keyword = strategy == "bm25"
        if keyword and scope == "auto":
            scope = "all"
        if scope not in (*SCOPES,"auto"):
            raise ValueError("无效的星级筛选")
        scope,requested,words = parse_query(question,scope)
        if topic_id is not None:
            if not 0 <= topic_id < len(TOPICS):
                raise ValueError("无效的主题")
            requested, words = [topic_id], []
        mask = self.valid & np.isin(self.stars,SCOPES[scope])
        if verified:
            mask &= self.verified
        if product:
            mask &= self.products == product
        if year:
            mask &= self.years == year
        total = int(mask.sum())
        result = dict(scope=scope, total=total, source=self.source, matches=0,
                      evidence=[], findings=[], method="BM25" if keyword else "关键词", mode="local")
        if total == 0:
            return {**result, "message":"所选范围内没有含正文的评论，请放宽筛选条件。"}
        # Refuse unsupported questions instead of relying solely on nearest neighbors.
        if not keyword and not requested and not words and not re.search(
                r"差评|低星|好评|高星|投诉|不满|抱怨|吐槽|反馈|评价|评论|主要问题|常见问题|优点|缺点|总结|complain|reviews?|feedback|negative|positive",
                question,re.I):
            return {**result, "message":"暂时找不到对应主题。可以试试价格、配送、退款、质量，或输入英文关键词。"}
        if keyword:
            scores = np.zeros(len(mask), dtype=np.float32)
            scores[self.valid] = self.bm25.score([question])[0]
            mask &= scores > 0
        elif requested:
            mask &= self.tags[:,requested].any(axis=1)
            focus = [] if topic_id is not None else [pattern for key,pattern in FOCUS if re.search(key,question,re.I)]
            if focus:
                match = re.compile(r"\b(?:"+"|".join(focus)+r")\b",re.I)
                for idx in np.flatnonzero(mask):
                    mask[idx] = bool(match.search(self.texts[idx]))
        elif words:
            for word in set(words):
                literal = self.tf.transform([word])
                mask &= (self.sparse @ literal.T).toarray().ravel()>0
        hits = np.flatnonzero(mask)
        result["matches"] = len(hits)
        if not len(hits):
            return {**result,"message":"此范围内没有匹配的评论，无法据此给出结论。"}
        counts = self.tags[hits].sum(axis=0)
        order = sorted(requested or range(len(TOPICS)),key=lambda i:-int(counts[i]))
        chosen = [i for i in order if counts[i]][:3]
        if keyword or not chosen or (words and not requested):
            chosen = [None]
        if not keyword:
            corpus = self.sparse[hits]
        used = set()
        dense = self.dense is not None and not keyword
        queries = [" ".join(words+([TOPICS[i][3]] if i is not None else [])) for i in chosen]
        if dense:
            try:
                query_vectors = normalize(self.encoder(queries)-self.center)
            except (ImportError, OSError, RuntimeError, ValueError):
                dense = False
        if dense:
            result["method"]="TF-IDF + DistilBERT"
        for slot,topic in enumerate(chosen):
            allowed = np.ones(len(hits),bool) if topic is None else self.tags[hits,topic]
            indices = np.flatnonzero(allowed)
            if keyword:
                score = scores[hits[indices]]
            else:
                q = self.tf.transform([queries[slot]])
                score = (corpus[indices] @ q.T).toarray().ravel()
            if dense:
                neural = self.dense[hits[indices]] @ query_vectors[slot]
                score = .55*ranks(score) + .45*ranks(neural)
            if not keyword:
                score *= np.array([.55 if len(self.texts[n])<42 else 1 for n in hits[indices]])
            ordered = hits[indices[np.argsort(-score,kind="stable")]]
            refs = []
            for idx in ordered:
                row_id = int(idx)+1
                text = self.texts[idx]
                signature = " ".join(re.findall(r"\w+",text.casefold()))
                if signature in used:
                    continue
                used.add(signature)
                refs.append(row_id)
                result["evidence"].append(dict(id=row_id, date=self.dates[idx],
                    product=str(self.products[idx]), rating=int(self.stars[idx]), text=text))
                if len(refs) >= (5 if len(chosen)==1 else 2):
                    break
            if not refs:
                continue
            name = TOPICS[topic][0] if topic is not None else "关键词匹配"
            action = TOPICS[topic][4] if topic is not None and scope=="low" else ""
            result["findings"].append(dict(topic=name,count=len(indices),refs=refs,action=action))
        result["message"]="按主题词统计提及量，一条评论可计入多个主题。请对照原文判断具体态度。"
        if keyword:
            result["message"]="统计至少命中一个有效检索词的正文，按 BM25 得分展示最多五条去重原文。匹配不代表认同或投诉。"
        return result


@functools.lru_cache(maxsize=1)
def _load():
    if not SOURCE.exists():
        with (ROOT/"sample.csv").open(encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
        return ReviewIndex(rows,"模拟样例")
    rows = get_data()
    vectors = None
    if INDEX.exists() and all((BASE/name).is_file() for name in FILES):
        vectors = np.load(INDEX,allow_pickle=False)
    return ReviewIndex(rows,"Amazon Reviews 2023 · Subscription Boxes",vectors,encode)


def current():
    with _init_lock:
        return _load()

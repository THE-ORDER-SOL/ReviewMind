"""ReviewMind V2: matched baseline and DistilBERT on fixed review IDs."""
import argparse
import hashlib
import json
import math
import os
import time
import urllib.request

from build import SOURCE, STORE, SHA256, get_data
from ml.train import PATTERN, load_rows
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix, f1_score
from sklearn.model_selection import train_test_split

os.environ.setdefault("HF_HOME", str(STORE / "cache"))
os.environ.setdefault("USE_TF", "0")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
BASE = STORE / "base"
OUT = STORE / "v2"
LABELS = ["neg", "neu", "pos"]
REVISION = "12040accade4e8a0f71eabdb258fecc2e7e948be"
FILES = {
    "model.safetensors": "5e3f1108e3cb34ee048634875d8482665b65ac713291a7e32396fb18f6ff0063",
    "vocab.txt": "07eced375cec144d27c900241f3e339478dec958f92fddbc551f295c992038a3",
}


def prepare_base():
    BASE.mkdir(exist_ok=True, parents=True)
    for name, digest in FILES.items():
        dest = BASE / name
        if not dest.exists():
            url = f"https://huggingface.co/distilbert/distilbert-base-uncased/resolve/{REVISION}/{name}"
            with urllib.request.urlopen(url, timeout=120) as response:
                data = response.read()
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError(f"Unexpected content for {name}")
            dest.write_bytes(data)
        if hashlib.sha256(dest.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Check the original file at {dest}")


def product_split(groups):
    """Pick by size only, without looking at class labels or predictions."""
    _, inverse, counts = np.unique(groups, return_inverse=True, return_counts=True)
    if len(counts) < 10:
        raise ValueError("Expected at least ten products")
    rng = np.random.default_rng(42)
    sizes = np.array([.7, .1, .2]) * len(groups)
    cuts = np.round(np.array([.7, .8]) * len(counts)).astype(int)
    best = float("inf")
    for _ in range(100):
        parts = np.split(rng.permutation(len(counts)), cuts)
        error = np.abs([counts[x].sum() for x in parts] - sizes).sum()
        if error < best:
            best, chosen = error, parts
    return tuple(np.flatnonzero(np.isin(inverse, part)) for part in chosen)


def split_rows(products=None):
    texts, labels, ids = load_rows(SOURCE, 50000)
    y = np.asarray(labels)
    if products is not None:
        groups = np.asarray(products)[ids]
        return np.asarray(texts, dtype=object), y, np.asarray(ids), *product_split(groups)
    pool, test = train_test_split(np.arange(len(y)), test_size=.2, random_state=42, stratify=y)
    train, val = train_test_split(pool, test_size=.125, random_state=42, stratify=y[pool])
    return np.asarray(texts, dtype=object), y, np.asarray(ids), train, val, test


def evaluate(truth, pred):
    stats = classification_report(truth, pred, labels=LABELS, output_dict=True, zero_division=0)
    return dict(accuracy=float(np.mean(np.array(truth) == pred)),
                macro=stats["macro avg"]["f1-score"], classes={k: stats[k] for k in LABELS},
                matrix=confusion_matrix(truth, pred, labels=LABELS+["unk"])[:3].tolist())


def baseline(texts, y, train, test):
    tf = TfidfVectorizer(token_pattern=PATTERN, ngram_range=(1, 2), max_features=25000)
    clf = LogisticRegression(max_iter=500, C=6, class_weight="balanced")
    clf.fit(tf.fit_transform(texts[train]), y[train])
    x = tf.transform(texts[test])
    pred = clf.predict(x)
    pred[x.getnnz(axis=1) == 0] = "unk"
    return pred


def write_result(path, result):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(result, indent=2, allow_nan=False), encoding="utf-8")
    tmp.replace(path)


def run(args):
    import torch
    from transformers import (DistilBertConfig, DistilBertForSequenceClassification,
                              DistilBertTokenizerFast, get_linear_schedule_with_warmup, set_seed)
    rows = get_data()
    prepare_base()
    grouped = args.split == "product"
    out = STORE / "v8-product" if grouped else OUT
    out.mkdir(exist_ok=True)
    products = np.asarray([row["parent_asin"] for row in rows])
    texts, labels, ids, train, val, test = split_rows(products if grouped else None)
    product_sets = [set(products[ids[part]]) for part in (train, val, test)]
    if grouped and sum(map(len, product_sets)) != len(set.union(*product_sets)):
        raise RuntimeError("Product overlap detected")
    set_seed(42)
    rng = np.random.default_rng(42)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    use_bf16 = device.type == "cuda" and torch.cuda.is_bf16_supported()
    print(f"{device} BF16={use_bf16}, split: {len(train)}/{len(val)}/{len(test)}", flush=True)
    tokenizer = DistilBertTokenizerFast(vocab_file=str(BASE / "vocab.txt"), do_lower_case=True)
    config = DistilBertConfig(id2label=dict(enumerate(LABELS)), label2id={k:i for i,k in enumerate(LABELS)})
    model = DistilBertForSequenceClassification.from_pretrained(
        BASE, config=config, local_files_only=True, use_safetensors=True).to(device)
    tokens = tokenizer(texts.tolist(), truncation=True, max_length=128, padding="max_length",
                       return_tensors="pt")["input_ids"]
    lengths = (tokens != 0).sum(1).numpy()
    tokens = tokens.to(device)
    targets = torch.tensor([LABELS.index(k) for k in labels], device=device)
    weight = torch.bincount(targets[train.tolist()]).float().rsqrt()
    opt = torch.optim.AdamW(model.parameters(), lr=2e-5, weight_decay=.01)
    steps = math.ceil(len(train)/args.batch) * args.epochs
    scheduler = get_linear_schedule_with_warmup(opt, int(steps*.08), steps)

    def forward(idx):
        width = int(math.ceil(lengths[idx].max()/8)*8)
        batch = tokens[idx.tolist(), :width]
        with torch.autocast("cuda", dtype=torch.bfloat16, enabled=use_bf16):
            return model(input_ids=batch, attention_mask=batch.ne(0).long()).logits.float()

    @torch.inference_mode()
    def predict(indices):
        model.eval()
        logits = torch.cat([forward(indices[i:i+args.batch]) for i in range(0,len(indices),args.batch)])
        return np.asarray(LABELS)[logits.argmax(1).cpu().numpy()]

    best = -1
    history = []
    for epoch in range(1, args.epochs+1):
        start = time.monotonic()
        model.train()
        # Group nearby lengths, shuffle both examples and batches each epoch.
        order = rng.permutation(train)
        order = order[np.argsort(lengths[order] // 16, kind="stable")]
        batches = [order[i:i+args.batch] for i in range(0, len(order), args.batch)]
        rng.shuffle(batches)
        running = 0.
        for j, idx in enumerate(batches, 1):
            opt.zero_grad(set_to_none=True)
            loss = torch.nn.functional.cross_entropy(forward(idx), targets[idx.tolist()], weight=weight)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1., error_if_nonfinite=True)
            opt.step()
            scheduler.step()
            running += loss.item()*len(idx)
            if j%100==0:
                print(f"epoch {epoch}, batch {j}/{len(batches)}, loss {loss.item():.4f}", flush=True)
        valid = predict(val)
        score = float(f1_score(labels[val], valid, average="macro"))
        history.append(dict(epoch=epoch, train_loss=running/len(train), val_macro=score,
                            val_accuracy=float(np.mean(labels[val]==valid)), seconds=round(time.monotonic()-start,1)))
        print(history[-1], flush=True)
        if score > best:
            best, best_epoch = score, epoch
            model.save_pretrained(out / "checkpoint", safe_serialization=True)
            tokenizer.save_pretrained(out / "checkpoint")
        write_result(out / "history.json", history)

    del opt, model
    model = DistilBertForSequenceClassification.from_pretrained(
        out / "checkpoint", local_files_only=True, use_safetensors=True).to(device)
    deep = predict(test)
    linear = baseline(texts, labels, train, test)
    results = dict(dataset_sha256=SHA256, revision=REVISION, seed=42, max_length=128, batch=args.batch,
                   bf16=use_bf16, best_epoch=best_epoch, history=history, train=len(train), val=len(val),
                   test=len(test), test_ids=ids[test].tolist(), baseline=evaluate(labels[test],linear),
                   distilbert=evaluate(labels[test],deep), predictions=dict(baseline=linear.tolist(),
                   distilbert=deep.tolist()))
    results["split"] = args.split
    results["product_counts"] = [len(items) for items in product_sets]
    for name in ("baseline", "distilbert"):
        print(name, results[name])
    write_result(out / "comparison.json", results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--batch", type=int, default=24)
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--split", choices=["random", "product"], default="random")
    args = parser.parse_args()
    if not 1 <= args.epochs <= 20 or args.batch < 1:
        parser.error("Choose a positive batch size and 1 to 20 epochs")
    run(args)

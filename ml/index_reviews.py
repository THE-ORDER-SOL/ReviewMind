"""Build a local, row-aligned DistilBERT index. Run python -m ml.index_reviews."""
from functools import lru_cache
import html
import os
import re
import time
import numpy as np

from build import SHA256, STORE, get_data
from ml.experiment import BASE, FILES, prepare_base

INDEX = STORE / "v4" / ("vectors-" + SHA256[:12] + "-" + FILES["model.safetensors"][:12] + "-mean-v1.npy")


def plain(text):
    return " ".join(html.unescape(re.sub(r"<[^>]*>", " ", text or "")).split())


@lru_cache(maxsize=2)
def load_encoder(device):
    from transformers import DistilBertConfig, DistilBertModel, DistilBertTokenizerFast
    tok = DistilBertTokenizerFast(vocab_file=str(BASE/"vocab.txt"), do_lower_case=True)
    encoder = DistilBertModel.from_pretrained(BASE, config=DistilBertConfig(),
                                            local_files_only=True, use_safetensors=True)
    return tok, encoder.eval().to(device)


def encode(texts, device="cpu"):
    import torch
    tok, encoder = load_encoder(device)
    with torch.inference_mode():
        args = tok(texts, truncation=True, max_length=128, padding=True,
                   return_tensors="pt", return_special_tokens_mask=True).to(device)
        mask = (args["attention_mask"] - args.pop("special_tokens_mask")).unsqueeze(-1)
        with torch.autocast("cuda", enabled=device=="cuda"):
            features = encoder(**args).last_hidden_state
        pooled = (features.float()*mask).sum(1) / mask.sum(1).clamp(min=1)
        return torch.nn.functional.normalize(pooled, dim=1).cpu().numpy()


def build_index():
    import torch
    records = get_data()
    prepare_base()
    texts = [plain(row["text"]) for row in records]
    order = sorted(range(len(texts)), key=lambda i:len(texts[i]))
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"Encoding {len(texts)} reviews on {device}", flush=True)
    start = time.monotonic()
    vectors = np.zeros((len(texts),768), dtype=np.float32)
    size = 48 if device=="cuda" else 12
    for i in range(0,len(order),size):
        positions = order[i:i+size]
        vectors[positions] = encode([texts[j] for j in positions],device)
        if i%(48*50)==0:
            print(f"Processed {i+len(positions)} rows",flush=True)
    if not np.isfinite(vectors).all():
        raise ValueError("Nonfinite vector values")
    INDEX.parent.mkdir(parents=True,exist_ok=True)
    tmp = INDEX.with_suffix(f".{os.getpid()}.tmp")
    with tmp.open("wb") as file:
        np.save(file,vectors.astype(np.float16),allow_pickle=False)
    tmp.replace(INDEX)
    print(INDEX, vectors.shape, round(time.monotonic()-start,2), "seconds")


if __name__=="__main__":
    build_index()

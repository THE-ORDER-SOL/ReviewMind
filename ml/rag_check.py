"""Run retrieval and live generation on authored reviews only."""
import csv
import json
import os
from pathlib import Path

from build import ROOT
from ml.grounded import generate, parse_answer
from ml.retrieval import ReviewIndex

MODEL = "Qwen/Qwen2.5-1.5B-Instruct"
CASES = [
    ("包裹里有什么损坏？", "jar broken", 4),
    ("退款等了多久？", "refund month reply", 6),
    ("发货时有什么东西漏了？", "bottles leaked", 10),
    ("大家如何评价口味？", "flavors snacks", 14),
    ("能提供电池续航时间吗？", "battery runtime", None),
]


def load_model(revision=None):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    device = "cuda" if torch.cuda.is_available() else "cpu"
    dtype = torch.float16 if device == "cuda" else torch.float32
    torch.set_num_threads(min(os.cpu_count() or 1, 4))
    tokenizer = AutoTokenizer.from_pretrained(MODEL, revision=revision)
    model = AutoModelForCausalLM.from_pretrained(
        MODEL, revision=revision, use_safetensors=True, torch_dtype=dtype,
        low_cpu_mem_usage=True).eval().to(device)

    @torch.inference_mode()
    def complete(system, payload):
        messages = [{"role":"system", "content":system},
                    {"role":"user", "content":json.dumps(payload, ensure_ascii=False)}]
        prompt = tokenizer.apply_chat_template(messages, add_generation_prompt=True, tokenize=False)
        inputs = tokenizer(prompt, return_tensors="pt", add_special_tokens=False).to(device)
        tokens = model.generate(**inputs, do_sample=False, max_new_tokens=256,
                                pad_token_id=tokenizer.eos_token_id)
        reply = tokenizer.decode(tokens[0, inputs.input_ids.shape[1]:], skip_special_tokens=True)
        return parse_answer(reply.strip())
    return complete, model.config._commit_hash


def run(complete):
    with (ROOT/"sample.csv").open(encoding="utf-8-sig") as source:
        index = ReviewIndex(list(csv.DictReader(source)), "sample")
    cases = []
    for question, query, expected in CASES:
        result = index.search(query, strategy="bm25")
        evidence = result["evidence"]
        row = dict(question=question, query=query, expected=expected,
                   retrieved=[e["id"] for e in evidence], points=[])
        if not evidence:
            row["status"] = "no_evidence"
        else:
            try:
                points = generate(question, result, complete=complete)
                row["points"] = points
                row["status"] = "cited" if any(expected in p["refs"] for p in points) else "other"
            except (ValueError, KeyError, TypeError):
                row["status"] = "rejected"
        cases.append(row)
    return cases


def main():
    complete, rev = load_model(os.environ.get("REVIEWMIND_QWEN_REVISION"))
    rows = run(complete)
    report = dict(model=MODEL, revision=rev, cases=rows)
    output = ROOT/"private"/"rag-check.json"
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print("RAG_REPORT="+json.dumps(report, ensure_ascii=False))
    if any(r["status"] != ("cited" if r["expected"] else "no_evidence") for r in rows):
        raise SystemExit("Review failed cases before publishing the replay")


if __name__ == "__main__":
    main()

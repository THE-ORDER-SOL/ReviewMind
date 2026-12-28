"""Classify English reviews locally using the best saved checkpoint."""
import argparse
import json
import re
from ml.experiment import OUT, PATTERN


def classify(sentences):
    import torch
    from transformers import DistilBertTokenizerFast, DistilBertForSequenceClassification

    path = OUT / "checkpoint"
    tokenizer = DistilBertTokenizerFast.from_pretrained(path, local_files_only=True)
    model = DistilBertForSequenceClassification.from_pretrained(path, local_files_only=True,
                                                                use_safetensors=True).eval()
    texts = [" ".join(re.findall(PATTERN, sentence.lower())) for sentence in sentences]
    if not texts or not all(texts):
        raise ValueError("Provide a non-empty review for each argument.")
    data = tokenizer(texts, truncation=True, max_length=128, padding=True, return_tensors="pt")
    with torch.inference_mode():
        scores = model(**data).logits.softmax(-1)
    return [{"label": model.config.id2label[int(row.argmax())],
             "scores": {model.config.id2label[i]: round(float(value), 5)
                        for i, value in enumerate(row)}} for row in scores]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("reviews", nargs="+")
    print(json.dumps(classify(parser.parse_args().reviews), indent=2))

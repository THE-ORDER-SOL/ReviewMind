"""Write an aggregate-only report for the public static demo."""
import json
from build import STORE, ROOT, SHA256


def summarize_experiment(data):
    if data["dataset_sha256"] != SHA256:
        raise ValueError("Experiment source does not match the dashboard")
    result = {k:data[k] for k in ("baseline", "distilbert", "train", "val", "test",
                                "history", "best_epoch", "seed", "max_length", "batch", "bf16")}
    for key in ("baseline", "distilbert"):
        if sum(map(sum, result[key]["matrix"])) != result["test"]:
            raise ValueError("Confusion matrix count mismatch")
    return result


def read_experiment():
    path = STORE / "v2" / "comparison.json"
    return json.loads(path.read_text(encoding="utf-8"))


def export_product():
    path = STORE / "v8-product" / "comparison.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("split") != "product":
        raise ValueError("Expected a product-disjoint experiment")
    result = summarize_experiment(data)
    result["product_counts"] = data["product_counts"]
    (ROOT / "docs" / "product.json").write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--product", action="store_true")
    if parser.parse_args().product:
        export_product()
        raise SystemExit(0)
    metrics = summarize_experiment(read_experiment())
    (ROOT / "comparison.js").write_text("globalThis.BENCHMARK = " +
        json.dumps(metrics, indent=2, allow_nan=False) + ";\n", encoding="utf-8")

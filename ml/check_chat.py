"""Opt-in test of the configured planner using a fixed synthetic instruction."""
from ml.agent import plan
from ml.benchmarks import sample
from ml.grounded import configured


def main():
    if not configured():
        print("未配置可用的模型地址和名称。未发出请求。")
        return 2
    result = plan("对比两款商品的物流问题", sample(), use_model=True)
    if result.warning or result.task != "compare" or result.topic != 1:
        print("模型未通过计划校验。请检查地址、模型、凭据和 JSON 输出。")
        return 1
    print("通过。模型成功解析双商品对比和包装与配送主题。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

# ReviewMind · 电商评论分析与决策系统

[**试试连续追问**](https://the-order-sol.github.io/ReviewMind/#chat) · [**在线体验**](https://the-order-sol.github.io/ReviewMind/) · [**直接看问答回放**](https://the-order-sol.github.io/ReviewMind/#rag) · [**本机运行 Qwen**](docs/deployment.md)

A local-first workbench for Amazon review sentiment classification, evidence retrieval and product comparison.

**差评更多的商品，低星率一定更高吗？** 在 Amazon Reviews 2023 订阅盒品类中，评论量最多的两款商品分别有 431 条和 356 条低星评论。按各自的有效评论总量计算，第一款的低星率反而低了 5.94 个百分点。把范围缩小到 2021 年，排序再次反转。

ReviewMind 把这类问题拆成三个可以核对的步骤。先确认比较范围和分母，再找出提及率差异较大的主题，最后回到评论原文核对。

[示例分析报告](example-report.md) · [检索评估](docs/retrieval.md) · [两分钟演示与技术问答](docs/walkthrough.md) · [运行与复现](docs/guide.md) · [容器部署](docs/deployment.md)

## 连续追问

在[公开演示](https://the-order-sol.github.io/ReviewMind/#chat)里输入问题，浏览器会沿用上一轮的主题、年份、星级、商品和购买状态。每轮只更新明确提到的条件。试试下面四步。

| 问题 | 命中数 / 当前范围内的有效评论 | 提及率 |
| --- | ---: | ---: |
| 低星里多少条提到退款？ | 85 / 4,067 | 2.09% |
| 只看 2022 年呢？ | 14 / 544 | 2.57% |
| 只看已验证购买 | 8 / 414 | 1.93% |
| 换成配送呢？ | 35 / 414 | 8.45% |

“退款”匹配 refund、refunds、refunded 中的任一词。提及量只统计包含关键词的评论条数，无法据此认定实际退款数量或投诉成立。页面支持 15 个主题、143 个汇总分组。小于 30 条的组不显示数字。运行 `python -m scripts.audit_counts` 可从校验过的品类文件逐一复算 2,145 组分母与命中数。

「连续追问」在浏览器按规则解析输入并查询汇总表。「证据问答」展示 Qwen 的历史输出。要看真实评论原文或使用模型实时生成，请运行[本地工作台](docs/deployment.md)。

## 快速体验

| 场景 | 操作 | 能看到什么 |
| --- | --- | --- |
| 离线看项目 | 下载源码并解压，双击 [docs/demo.html](docs/demo.html) | 商品对比、情感预测、两种划分下的混淆矩阵、六种检索方法和问答回放 |
| 自定义指令 | 使用下方轻量环境或 Docker Compose | 基于模拟评论的中文分析、关键词检索和报告导出 |
| 真实数据与推理 | 按[运行指南](docs/guide.md)准备原始数据、模型和索引 | 单品分析、混合检索、批量预测、账号历史 |

### Python 3.11

在独立虚拟环境中，从仓库根目录运行以下命令。

```sh
python -m pip install -r requirements-demo.txt
python server.py --open
```

### Docker Compose

```sh
docker compose up --build --wait
```

打开 [分析助手](http://127.0.0.1:8765/agent)，输入「对比两款商品的配送问题」。在结果页点击引用编号查看原文。轻量版包含 14 条模拟评论，不含真实原文、微调权重或向量库。使用 CPU 推理或配置模型服务请参阅[部署说明](docs/deployment.md)。

## 从检索到回答

在「评论问答」里选择英文搜索，用 `refund month reply` 检索，再用中文问「退款等了多久？」。在 14 条手写样例中，BM25 找出 4 条候选。排第一的 R6 明确提到了一个月。本机 Qwen 只读取第一条的开头片段，程序将回答与输入片段绑定。没有命中时，系统直接返回提示。

同一条证据可以用不同问法测试。在演示中切换「漏液原问」和「漏液追问」，检查返回的 R10 以及模型是否给出了回答。问题和英文检索词事先配对，不包含自动翻译。静态网页回放已保存的结果，启动本机服务后才能提交新问题。

在[直接回答测试](https://github.com/THE-ORDER-SOL/ReviewMind/actions/runs/52479066747)中，五个有证据的问题有三个返回了带引用的回答。加入一个无关的中英文问答示例后，[复测](https://github.com/THE-ORDER-SOL/ReviewMind/actions/runs/52479809195)中五题都给出了正确来源，未触发翻译重试。无证据的第六题没有调用模型。

**来源正确仍可能解读错误。** 复核时发现，R4 只提到罐子破了，模型增加了“摔坏”这一原因。R14 只有一条评论，模型却说“大家都觉得”。演示保留原始输出并标注这两处问题。这六个手写案例用于开发和流程验收，不能据此估算真实评论问答准确率。

[检索与生成脚本](ml/rag_check.py) · [样例输出](docs/rag.json) · [模型运行记录](https://github.com/THE-ORDER-SOL/ReviewMind/actions/workflows/rag.yml)

## 一条指令的执行过程

```mermaid
flowchart TD
    A["中文分析指令"] --> B["任务与主题解析"]
    B --> C["参数校验"]
    C --> D["按商品、年份和购买状态筛选"]
    D --> E["星级与主题统计"]
    D --> F["TF-IDF 检索"]
    D --> G["可选 DistilBERT 向量检索"]
    F --> H["排名融合与证据选择"]
    G --> H
    E --> I["核对低星数与主题命中数"]
    H --> I
    I --> J["可追溯报告"]
```

- **分析助手**默认使用本地规则，可选兼容 Chat Completions 的模型解析任务和主题。模型无权改变商品编号、年份或购买状态。执行过程使用固定的只读工具。
- **商品对比**以有正文的评论为分母，用 1–2 星定义低星。七类主题通过关键词匹配，可以重叠。建议用于安排复核顺序，不能据此认定投诉原因。
- **评论问答**按商品、星级和年份过滤，支持可选的带引用摘要。引用编号必须来自检索结果，语义是否准确仍需核对。
- **实时情感分析**使用单独微调的 DistilBERT 处理英文文本。商品低星率来自星级，文本预测不参与该指标计算。

## 实验结果

使用 [Amazon Reviews 2023](https://amazon-reviews-2023.github.io/) 的 Subscription Boxes 品类。16,216 条原始记录涉及 641 款父商品，其中 16,205 条有正文。文本规范化、去重后保留 15,713 条样本。训练、验证、测试分别为 10,998、1,572 和 3,143 条。

| 模型 | 准确率 | Macro-F1 | 中性 F1 |
| --- | ---: | ---: | ---: |
| TF-IDF + 逻辑回归 | 78.81% | 0.6415 | 0.2997 |
| 微调 DistilBERT | **81.26%** | **0.6900** | **0.3956** |

两个模型共用测试集。DistilBERT 净多命中 77 条，准确率提高 2.45 个百分点。中性样本仍有 183/344 条被判为负面或正面。星级是弱标签。随机划分允许同款商品同时出现在训练和测试中。[汇总指标与混淆矩阵](comparison.js)

### 新商品上的情感分类

对同一批去重文本按父商品重新划分，训练、验证、测试分别使用 447、64、128 款商品，三个集合互不重叠。两种模型都重新训练。下表使用这次划分的 3,079 条测试评论。

| 模型 | 准确率 | Macro-F1 | 中性 F1 |
| --- | ---: | ---: | ---: |
| TF-IDF + 逻辑回归 | 77.49% | 0.6408 | 0.2849 |
| 微调 DistilBERT | **79.80%** | **0.6877** | **0.3850** |

DistilBERT 净多判对 71 条。它识别出 344 条中性评论中的 164 条，基线识别出 101 条。但在负面评论中，它只识别出 687/962 条，少于基线的 722 条。若主要目标是发现潜在投诉，需要单独检查负面召回率。两次划分的测试样本不同，不能将分数差异完全归因于商品是否见过。[按商品划分的结果](docs/product.json)

### 英文检索

在「评论问答」选择「英文搜索 · BM25」，输入 `damaged package`，即可按商品、年份和星级筛选原文。仅需轻量环境。中文主题问答继续使用原有流程。

用 6,459 条真实英文标题从 16,205 篇正文中找回原文，按商品划分开发集和测试集。在 5,215 条测试查询上，BM25 的 Hit@5 为 **16.57%**，TF-IDF 为 **9.95%**。这项实验只评价标题与原文的配对检索。[六种方法、置信区间及局限](docs/retrieval.md)

## 工程验证

```sh
python -m unittest discover -s tests -v
node --test
```

使用 Python 3.11 与 Node.js 22。缺少本机数据或权重时，对应的集成测试会跳过。GitHub Actions 还配置了轻量容器构建与健康检查。模型规划接口的自动化测试使用模拟响应，真实服务需单独验证。

公开演示只包含汇总和手写例句。真实数据、账号库、模型和本机离线报告保存在 Git 忽略的 `private/` 中。模型生成默认关闭，启用前请查看[发送范围](docs/deployment.md)。

## 数据与引用

[数据作者仓库](https://github.com/hyp1231/AmazonReviews2023) · [基础模型](https://huggingface.co/distilbert/distilbert-base-uncased/tree/12040accade4e8a0f71eabdb258fecc2e7e948be)

Hou et al. (2024). [Bridging Language and Items for Retrieval and Recommendation](https://arxiv.org/abs/2403.03952).

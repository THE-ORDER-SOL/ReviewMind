# ReviewMind | 电商评论分析与决策工作台

A local-first dashboard for Amazon Reviews 2023. Fine-tune DistilBERT, compare it with TF-IDF + logistic regression on a shared holdout, and inspect the reviews where each model succeeds or fails. The public demo includes aggregate results only.

运营人员可以从低星率出发，按商品、年份、已验证购买进行筛选，查看评论主题和对应原文。模型评估页单独展示留出集上的三分类结果。无需云端接口或 API Key。

## V2 · DistilBERT 与逻辑回归对比

直接打开 `index.html`，点击“模型对比”查看真实的汇总指标。概览使用合成数据，评论导入使用浏览器里的轻量模型。需要查看真实原文时，按下文在本地构建完整页面。

| 模型 | 准确率 | Macro-F1 | 负面 F1 | 中性 F1 | 正面 F1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| TF-IDF + 逻辑回归 | 78.81% | 0.6415 | 0.7207 | 0.2997 | 0.9039 |
| DistilBERT | **81.26%** | **0.6900** | **0.7506** | **0.3956** | **0.9239** |

测试集共有 3,143 条评论。其中 2,286 条两者都命中星级标签，268 条只有 DistilBERT 命中，191 条只有逻辑回归命中，398 条都未命中。深度模型净多命中 77 条。中性类别的召回率从 31.10% 提升到 46.80%，精确率仍只有 34.26%。实际使用时应优先复核此类评论。

两个模型共享规范化正文和样本编号。固定原有测试集，从剩余样本中分层划出 1,572 条验证数据，实际训练 10,998 条。逻辑回归沿用原参数重训。DistilBERT 用类别频次平方根的倒数加权交叉熵，最长 128 个 token，每批 24 条，AdamW 学习率 2e-5，预热 8% 后线性衰减。三轮验证 Macro-F1 依次为 0.6774、0.6930、0.6833，选择第二轮评估测试集。训练环境使用 RTX 4060 Laptop GPU，开启 BF16。不同设备或软件版本可能导致结果小幅浮动。

所有结果限于 Subscription Boxes 的一次随机划分。星级标签可能和正文真实情绪不同。V1 开发时已查看该测试集，正式论文可再保留未参与开发的其他时间段或商品组做最终验证。

## 快速体验

直接用 Edge 或 Chrome 打开 `index.html`。公开演示版使用合成评论与 79 条手写训练样例，只用于体验交互。可导入 `sample.csv` 测试。点击“导出报告”后在打印面板选择保存为 PDF，评论页仅打印当前页。

## 复现真实数据实验

使用 Python 3.11，在项目根目录运行以下 PowerShell 命令。

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe build.py
Start-Process .\private\ReviewMind.html
```

macOS / Linux 可使用 `python3 -m venv .venv`，将后续解释器路径换成 `.venv/bin/python`。本地运行后生成 `private/ReviewMind.html` 和 `private/metrics.json`。

脚本先检查 `private/Subscription_Boxes.jsonl.gz` 和用户 Downloads 目录，再尝试从 McAuley Lab 下载。网络不可用时，可将[原始评论压缩包](https://mcauleylab.ucsd.edu/public_datasets/data/amazon_2023/raw/review_categories/Subscription_Boxes.jsonl.gz) 放入 `private/` 后重新运行。脚本按 [Hugging Face 文件页](https://huggingface.co/datasets/McAuley-Lab/Amazon-Reviews-2023/blob/main/raw/review_categories/Subscription_Boxes.jsonl) 的 SHA-256 校验解压后的文件。

**数据边界**　请保持 `private/` 在 Git 之外。生成的离线页面内嵌商品编号和评论正文，尽管已剔除用户 ID、图片和其他无关字段，仍可能包含个人信息。分享时使用公开演示版。导入数据只保存在当前标签页内存中。

## 复现 V2 和预测新评论

先按上文创建运行 V1 的环境。下面的第二个环境对应本次 GPU 训练的软件版本，避免修改已有依赖。

```powershell
py -3.11 -m venv .venv-v2
$python = ".\.venv-v2\Scripts\python.exe"
& $python -m pip install torch==2.5.1 --index-url https://download.pytorch.org/whl/cu121
& $python -m pip install -r requirements-v2.txt
& $python -m ml.experiment
& $python -m ml.predict "The box arrived broken and I want a refund."
.\.venv\Scripts\python.exe build.py
Start-Process .\private\ReviewMind.html
```

模型使用 [DistilBERT base uncased](https://huggingface.co/distilbert/distilbert-base-uncased/tree/12040accade4e8a0f71eabdb258fecc2e7e948be)。首次运行会下载并校验权重和词表，也可将该版本的 `model.safetensors` 和 `vocab.txt` 放在 `private/base/`。显存有限时可用 `--batch 8` 降低占用。命令行预测使用已保存的微调模型，在 CPU 上离线执行。

训练脚本将验证集最佳模型写入 `private/v2/checkpoint/`，每轮指标和逐条测试预测分别写入 `history.json` 和 `comparison.json`。构建本地页面时会核对测试编号，再将两个模型的预测与原文关联。打开“模型对比”即可分组复核错误。命令 `python -m ml.publish_metrics` 会更新静态演示的汇总指标，重新训练后也应同步更新说明中的数值。运行 `python -m unittest discover -s tests -v` 核验划分和指标。

## V1 · 浏览器基线实验

本次使用 Amazon Reviews 2023 的 Subscription Boxes 单一品类。共 16,216 条星级记录、641 个父商品。其中 4,067 条为 1–2 星，1,602 条低星评论命中价格与价值词表。这个数字反映主题提及量，不能直接推断差评原因。

| 评估项 | 结果 |
| --- | ---: |
| 清洗去重后的样本 | 15,713 |
| 训练 / 测试 | 12,570 / 3,143 |
| 预测多数类的准确率 | 63.70% |
| 模型准确率 | 78.46% |
| Macro-F1 | 0.6343 |
| 负面 / 中性 / 正面 F1 | 0.722 / 0.279 / 0.902 |

1. 将 1–2 星、3 星、4–5 星分为负面、中性、正面。星级提供弱监督标签，模型只接收正文。保留全量星级做描述性统计。
2. 正文小写化后提取英文数字词与单个汉字，移除无有效词的样本，按规范化文本去重并保留第一次出现的标签。固定随机种子 42，按标签分层切分 80% / 20%。
3. 只在训练集拟合 TF-IDF 一元词和二元词，最多 25,000 个特征。分类器为类别权重平衡的逻辑回归，C=6。浏览器复现相同的向量化和线性打分。测试集中 1 条无词表匹配的样本按错误计入。
4. 在“基线评估”点击“查看测试集分歧样本”，可检查 677 条预测与星级标签有分歧的评论。测试集可能与训练集共享商品和用户。随机切分结果不代表未来月份、未见商品或新类目的效果。
5. 低星主题通过可重叠关键词规则提取，改进建议采用规则模板。文本情感和低星主题各自独立统计。3 星评论中常见混合态度，后续可人工标注边界案例，按商品或时间做独立验证，再与深度学习模型比较。

## 数据导入与开发

- 支持 UTF-8 CSV、JSONL 和 JSONL.GZ。必需字段为 `text`、`rating`。商品按 `parent_asin`、`asin`、`product` 依次取值。支持 `timestamp`、`sort_timestamp`、`date` 和 `verified_purchase`。
- 单次导入最多 20,000 条。JSONL 逐块解压读取，CSV 建议控制在 20 MB 内。切换文件后继续使用当前模型，固定的测试报告不会随导入内容变化。真实模型针对英文订阅盒评论训练。
- `ml/train.py` 负责清洗、训练和导出。单独运行 `python ml/train.py` 可由 `ml/seed.csv` 重建演示模型。使用自有数据时指定 `--out private/custom.js` 并预先创建 private 目录，避免覆盖公开演示模型。
- `core.js` 提供推理、主题和统计逻辑。`app.js` 管理视图和交互。`build.py` 构建带数据的本地单文件版本。
- 使用 Node.js 22 运行 `node --test tests/core.test.js tests/views.test.js`。生成真实页面后会额外核对全部测试样本的混淆矩阵及分歧数。未下载数据时自动跳过这两项。

## 数据来源

[Amazon Reviews 2023](https://amazon-reviews-2023.github.io/) · [作者代码仓库](https://github.com/hyp1231/AmazonReviews2023) · [论文](https://arxiv.org/abs/2403.03952)

Hou et al. (2024). *Bridging Language and Items for Retrieval and Recommendation*. arXiv:2403.03952.

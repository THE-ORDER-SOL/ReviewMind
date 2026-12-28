# ReviewMind | 电商评论分析与决策工作台

A local-first dashboard for Amazon Reviews 2023. Train a text classifier in Python, inspect low-star reviews by topic, and trace test errors back to the original evidence in a portable HTML file.

运营人员可以从低星率出发，按商品、年份、已验证购买进行筛选，查看评论主题和对应原文。模型评估页单独展示留出集上的三分类结果。无需云端接口或 API Key。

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

## 实验结果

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
4. 在“模型评估”点击“查看测试集分歧样本”，可检查 677 条预测与星级标签有分歧的评论。测试集可能与训练集共享商品和用户。随机切分结果不代表未来月份、未见商品或新类目的效果。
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

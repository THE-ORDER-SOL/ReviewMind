# 运行与实验复现指南

## V9 · 检索增强问答

[实时运行 Qwen](deployment.md) · [模型输出和证据](rag.json) · [在线演示](https://the-order-sol.github.io/ReviewMind/)

## V8 · 新商品测试与英文检索

轻量环境启动后打开评论问答，切换到「英文搜索 · BM25」，输入 `missing items`，也可以直接点击示例。这个模式在「不限星级」时不根据问题猜测星级。检索词去掉停用词后，至少一个词命中才展示评论。

### 复现实验

按下文准备 V3 环境、校验过的 Subscription Boxes 数据和基础模型。在仓库根目录执行以下命令。基础模型和数据若已存在，将直接复用。

```sh
python -m ml.experiment --split product
python -m ml.publish_metrics --product
python -m ml.index_reviews
python -m ml.retrieval_eval
```

第一条命令会针对按商品划分的数据重新拟合 TF-IDF 和逻辑回归，并从原始基础权重微调 DistilBERT 三轮。数据清洗后剩下 639 款父商品。种子固定为 42，随机排列商品 100 次，每次按商品数量约 70/10/20 分组，只依据样本条数与目标比例的绝对偏差之和选择分组。未使用星级或预测结果挑选划分。训练 11,047 条、验证 1,587 条、测试 3,079 条。按验证集 Macro-F1 选择第 2 轮。不同集合可能包含同一买家，也可能有相似文案。该实验无法代表跨品类泛化。

新权重和逐条结果保存在 `private/v8-product/`。默认推理服务仍使用 `private/v2/checkpoint/`。公开结果只含汇总，见[分类](product.json)和[检索](retrieval.md)。如要更新离线演示，先确保本机还保有原 V2 随机划分的权重与结果，然后运行 `python -m ml.showcase`。原始数据、逐条预测和权重请保留在本地。


[返回项目首页](../README.md) · [容器部署](deployment.md)

以下命令均从仓库根目录执行。历史版本离线演示可用各节提供的构建命令生成。

## V6 · 中文分析助手

**用一句指令从排行查到原文。** 在 V6 压缩包中打开 `ReviewMind-v6-demo.html`，可以切换四个真实汇总案例和一个模拟原文案例，导出 Markdown 报告。离线案例是预计算的。输入自定义指令需启动本机服务。

### 两分钟演示

双击 `Start-ReviewMind.cmd`，打开 [分析助手](http://127.0.0.1:8765/agent)。首次执行会加载索引和本地编码器。使用真实品类数据时可按下列顺序操作。

1. 输入「2022年只看已验证购买，找出低星率前三的商品」。候选商品至少有 30 条符合筛选条件的有效评论。结果按低星率从高到低排列，三款商品分别为 14/46、15/51 和 20/74。低星条数最多的商品在这里排名第三。
2. 点击「对比前两款」。助手将两款商品编号、年份和已验证购买条件写进新指令，再比较七个主题的低星提及率。也可点单个商品查看该商品最常被低星评论提及的主题。每次任务独立执行，页面不会保存对话历史。
3. 点击 R 编号查看对应的评论，再导出 Markdown。报告包含计数、筛选条件、执行记录与引用编号，不含评论正文。换一个问题试试「分析 B07N1572VL 的价格问题」或「对比评论最多的两款商品」。

### 任务范围与模型

- `POST /api/agent` 接受 `{"question":"分析配送差评","use_model":false}`。支持评论概览（全库或单品）、双商品对比和低星率排行。每次可选一个年份、一个主题和已验证购买筛选。没有指定商品时，对比按评论量选择两款。排行只看整体低星率，主题用于进一步分析。询问退款等细分关键词可用 V4 评论问答。
- `ml/agent.py` 使用受限的只读流程。指令解析默认采用规则。可通过下文 V4 的环境变量配置兼容 Chat Completions 的模型。仅当用户勾选并提交时，V6 会把当前指令（包括其中的商品编号）发给模型。每次提交后勾选自动清除。模型只返回任务和主题两个字段。商品、年份、购买状态、计算和检索均由本地代码控制。返回格式错误、与明确条件冲突或服务失败时尝试本地解析，无法识别时提示改写。模型可能误解表达，请检查执行记录。
- V5 汇总和 V4 检索分别计算低星数与主题命中数，检索时核对两个计数。低星提及率的分母为有正文的全部评论。每个结果最多展示两条去重原文。建议来自主题模板，结论需要人工复核。默认使用关键词排序，有本地索引及基础权重时启用混合检索。网页仅访问固定评论库。
- 只体验模拟数据可在 Python 3.11 环境执行 `python -m pip install -r requirements.txt "Flask>=3.1,<4" "SQLAlchemy>=2,<3" requests`，再运行 `python server.py --open`。缺少原始数据时使用 `sample.csv`，模拟商品数量不足以演示排行榜。要重建公开案例，运行 `python -m ml.agent_snapshot`，缺少品类文件时会尝试下载并校验。V6 模型规划接口使用模拟响应测试，未在本仓库中配置密钥。

## V5 · 商品对比与决策报告

**先看 [真实数据示例报告](../example-report.md)**。在默认两款订阅盒中，A 有 431 条低星评论，B 有 356 条。用有效评论总数作分母后，A 的低星率反而更低（24.3% 对 30.3%）。但 2019 至 2021 年的单年结果均为 A 更高。继续检查「规格与数量」，A、B 的低星主题提及率分别为 10.6% 和 6.3%。运营人员可核对相关原文，判断是否需要补充包装规格说明。

### 一分钟演示

1. 在 V5 压缩包中双击 `ReviewMind-v5-demo.html`，或启动本机服务后进入 [商品对比](http://127.0.0.1:8765/compare)。默认展示有效评论最多的两款商品。按年份或已验证购买筛选，留意两个商品编号是否仍在当前范围。原选择不可用时，页面会提示并按样本量补选。
2. 选择主题对照两边的计数和比例。在全部年份下，检查分年低星率与汇总结果是否一致。切换至「仅已验证购买」后，默认两款的低星率差距从约 5.9 缩小到 2.1 个百分点。
3. 点击「导出 Markdown」生成当前对比报告，包含筛选范围、七个主题、选中主题的复核建议和符合条件的年度对照。Markdown 不含正文。本机打印会包含页面展示的真实原文，请留意分享范围。

### 数据与复现

- 本机 `GET /api/benchmarks` 从固定品类文件按父商品、UTC 年份、验证状态分组。全量覆盖 641 款、16,205 条非空正文，保留重复记录。每款每主题按文件顺序展示至多两条不同正文及原始行号。没有数据文件时使用模拟评论。对比功能不读取账户历史或临时上传内容。
- 公开离线版只保留当前分组至少 30 条的商品汇总，全部年份、全部购买状态下为 92 款。可单独切换至模拟数据体验原文核对。30 条是展示阈值，不能保证差异具有统计意义。两款商品均达到该阈值的年份才进入年度对照，汇总仍计入其他年份。
- 低星率为 1–2 星数除以有效评论数，展示 95% Wilson 区间。主题提及率为低星且命中主题的记录数除以全部有效评论数。主题沿用 V4 的关键词规则，可重叠。默认按提及率差的绝对值排序。各项差值用舍入前的比例计算。文本提及不一定是投诉，建议需要原文复核。比较使用真实星级，独立于情感模型预测。

使用 V3 环境，确保原始品类文件已在 `private/` 中。执行 `python -m ml.benchmarks` 生成本机 `private/ReviewMind-Compare.html`。执行 `python -m ml.benchmarks --public-demo` 生成 `releases/V5/ReviewMind-v5-demo.html`，缺少原始文件时此命令会尝试获取并校验。更新数据后请重启本机服务。

V1–V6 测试使用 `python -m unittest discover -s tests -v` 和 `node --test tests/core.test.js tests/views.test.js tests/live.test.js tests/ask.test.js tests/compare.test.js tests/agent.test.js`。缺少本机构建产物时，相关集成测试自动跳过。

## V4 · 有原文依据的评论问答

双击 `Start-ReviewMind.cmd`，点击「评论问答」。试问「差评主要在抱怨什么？」或「退款有哪些问题？」。点击 R 编号定位出处，按父商品、年份和星级筛选后再次查询。JSON 导出包含证据正文，请勿将真实评论导出文件提交到 Git。

| 使用场景 | 入口 |
| --- | --- |
| 本机实时问答 | [评论问答](http://127.0.0.1:8765/ask) |
| 本机离线预览 | 双击 `private/ReviewMind-QA.html` 看四个预计算结果 |
| 公开演示 | `releases/V4/ReviewMind-v4-demo.html` 仅使用模拟数据 |
| 源码与版本 | 项目根目录是当前源码，`releases/` 存放本地归档，`private/` 存放数据、模型、索引和数据库，两者均由 Git 忽略 |

### 检索和校验

1. 使用同一份 Subscription Boxes 数据，16,216 条星级记录中有 16,205 条含正文。没有数据文件时只使用 `sample.csv` 模拟评论。问答不会读取用户历史或临时上传文件。
2. 根据常用中文主题词映射英文关键词，按商品、年份和星级筛选并统计全部匹配记录。主题可以重叠。退款等细分关键词会进一步缩小范围。无匹配时直接提示。该功能适用于已覆盖的主题和英文关键词，不能回答任意中文问题或独立判断投诉原因。
3. 在候选集内使用 TF-IDF 和 DistilBERT 两路排序。通用预训练编码器对前 128 个 token 的非特殊词向量取平均，中心化后计算余弦相似度。使用加权倒数排名融合（k=60，权重 0.55 和 0.45），降低极短样例权重，并对展示的证据做文本去重。向量保存在本机 NumPy 文件中。未生成索引时使用关键词检索。
4. 主题统计与模型生成分离。4,067 条低星记录中，1,602 条提及价格与价值，1,185 条提及续订与售后，869 条提及规格与数量。这些是关键词命中数，不能解释为因果关系。编号为原始文件的行号，评论展示时清理 HTML 和空白。

### 构建与可选生成

使用下文 V3 的 Python 环境。运行以下命令前先关闭旧服务。首次构建向量会检查原始品类文件及 DistilBERT 基础权重，缺少时尝试下载。不需要重新微调分类模型。

```powershell
$python = ".\.venv-v3\Scripts\python.exe"
& $python -m ml.index_reviews
& $python -m ml.qa_snapshot
& $python -m ml.qa_snapshot --public-demo
& $python server.py --open
```

接口 `GET /api/corpus` 返回商品和年份列表，`POST /api/ask` 接受请求体 `{"question":"退款有哪些问题？","scope":"auto","generate":false}`。可选 product 与 year 使用字符串。scope 支持 auto、low、middle、high、all。

默认返回本地统计、规则建议与引用。若要增加模型摘要，可在启动前通过环境变量设置 `REVIEWMIND_CHAT_URL`（完整的 Chat Completions HTTPS 地址或本机回环 HTTP 地址）、`REVIEWMIND_MODEL`，以及服务需要的 `REVIEWMIND_API_KEY`。不要把密钥写入代码。配置后仍需主动勾选并提交，才会向指定服务发送问题、引用编号、星级和最多六条评论片段，每条最多 900 个字符。引用编号不在本次检索结果中、格式异常或服务不可用时，页面保留本地结果。每条摘要需要提供一段至少三个词、至多 220 个字符的连续原文，程序会按编号逐字匹配。引用存在不能保证中文解读正确。

## V3 · 实时分析

**已有微调权重的 Windows 电脑**　双击 `Start-ReviewMind.cmd`。启动脚本优先选择项目虚拟环境，随后尝试用户目录下的 Anaconda。保持命令窗口打开，在浏览器使用 [本地工作台](http://127.0.0.1:8765/)。退出时在命令窗口按 Ctrl+C。端口占用时可以在同一 Python 环境执行 `python server.py --port 8766 --open`。

**面试演示**　选择「否定句对照」，点击「开始分析」。比较 “Not a great starter box” 和 “A great starter box” 的三类分数，再点击「查看模型对比」解释测试集上的表现。得分来自 softmax，未经概率校准。模型只使用正文，页面的 60% 复核提示是展示规则。

- 实时页支持每行一条英文评论或带 `text` 字段的 UTF-8 CSV、JSONL、JSONL.GZ 文件。文件先在浏览器解析，每次从最多 20,000 条记录中选前 200 条合格评论，每条不超过 4,000 字符。按每组 16 条顺序送入本机服务，支持导出 JSON。模型每条只读前 128 个 token。导入文件后仍需点击开始分析。
- 服务首次预测时加载模型，后续复用同一份 CPU 权重。仅开放本机回环地址，定位为个人项目演示。游客可以直接分析。登录后自愿勾选保存，逐批写入本地数据库 `private/history.db`，记录包括评论原文、得分和时间。批次中途失败时已写入的批次保留。退出登录不会删除记录，可在历史页逐条删除。服务重启后需要重新登录。请勿上传数据库或使用个人常用密码。
- 「数据看板」保留 V1 的浏览器逻辑回归分析与 V2 的固定实验结果。若已构建本地完整版，会使用其中的真实评论。公开演示的看板使用合成数据。实时预测结果与看板统计分开。

### 首次从源码安装

公开源码包不含原始评论、账号、数据库或模型文件。可直接打开 `index.html` 查看离线演示。要运行新评论预测，请使用 Python 3.11，在项目根目录执行下列 PowerShell 命令。已有 `private/v2/checkpoint/` 的用户可跳过训练。

```powershell
py -3.11 -m venv .venv-v3
$python = ".\.venv-v3\Scripts\python.exe"
& $python -m pip install torch==2.5.1 --index-url https://download.pytorch.org/whl/cu121
& $python -m pip install -r requirements-v3.txt
& $python -m ml.experiment
& $python server.py --open
```

如需本地完整版看板，再按下文使用 V1 环境运行 `build.py`。SQLAlchemy 默认连接 SQLite，可选环境变量 `REVIEWMIND_DATABASE_URL`，使用其他数据库时需要匹配的驱动。当前已验证的是 SQLite。本机既有环境运行于 Flask 2.2.2 和 SQLAlchemy 1.4.39，新安装的依赖清单选用 Flask 3.1 与 SQLAlchemy 2 系列。

### 接口和测试

| 方法与路径 | 功能 |
| --- | --- |
| GET /api/status | 返回当前用户名、检查点是否存在和输入限制 |
| POST /api/predict | JSON 请求体 `{"texts":["Not a great starter box"],"save":false}`，返回原文、标签和三类得分 |
| POST /api/register、/api/login | JSON 请求体包含 name 与 password，成功后使用会话 Cookie |
| POST /api/logout | 以空 JSON 对象退出当前会话 |
| GET /api/history | 仅返回当前账号的记录，每页 20 条，下一页使用 before 参数 |
| DELETE /api/history/编号 | 以空 JSON 对象删除当前账号的一条记录 |

使用 Node.js 22 运行 `node --test tests/core.test.js tests/views.test.js tests/live.test.js tests/ask.test.js`，在 V3 环境运行 `python -m unittest discover -s tests -v`。接口测试使用 Flask 测试客户端和独立内存数据库，前端测试模拟 DOM。依赖真实数据或权重的测试在缺少相应文件时自动跳过。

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

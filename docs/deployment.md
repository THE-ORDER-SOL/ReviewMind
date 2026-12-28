# ReviewMind 部署与自检

[返回首页](../README.md) · [数据、模型与索引](guide.md)

从仓库根目录执行命令。服务面向本机演示，浏览器请使用 `127.0.0.1` 或 `localhost`。宿主机的 Python 服务和容器默认都占用 8765 端口，请一次只启动一个。

## 不安装 Docker 也能体验

双击 `docs/demo.html` 即可离线使用，页面包含已计算的模型输出与商品汇总。若要输入自定义分析指令，用 Python 3.11 创建轻量环境。

```powershell
py -3.11 -m venv .venv-demo
$py = ".\.venv-demo\Scripts\python.exe"
& $py -m pip install -r requirements-demo.txt
& $py server.py --open
```

首次安装后打开 [分析助手](http://127.0.0.1:8765/agent)，输入「对比两款商品的配送问题」。没有原始数据时，结果来自 14 条模拟记录。轻量环境用于干净的源码目录。已有训练权重和向量索引的本机用户请用[完整环境](guide.md)或下方 CPU 容器。

## Docker Compose

使用支持 Compose v2 和 BuildKit 的 Linux 容器环境。首次构建需下载基础镜像和 Python 依赖。两个服务模式共享容器内的历史数据库，与直接运行 Python 时的本机数据库分开。

### 轻量演示

```sh
docker compose up --build --wait
docker compose ps
python scripts/smoke.py
```

打开 [演示页](http://127.0.0.1:8765/demo) 和 [分析助手](http://127.0.0.1:8765/agent)。第三条命令使用宿主机 Python 标准库，依次检查服务状态、演示入口、模拟商品对比及证据来源。只对轻量容器使用此脚本。实时预测需要额外权重，轻量版对应接口会返回 503。

```sh
docker compose logs --tail 80
docker compose down
```

### 使用本机资产的 CPU 推理

先在宿主机完成[训练和索引构建](guide.md)。通过以下命令叠加配置，容器只读挂载已有的 `private/` 文件夹，启动时不训练也不下载模型。确保容器内用户 UID 10001 可以读取所需文件。

```sh
docker compose -f compose.yaml -f compose.cpu.yaml up --build --wait
```

| 本机文件 | 用途 |
| --- | --- |
| `private/Subscription_Boxes.jsonl.gz` | 真实商品汇总与检索 |
| `private/v2/checkpoint/` | 英文评论三分类 |
| `private/base/` 和 `private/v4/` | 混合检索需要的基础权重、词表和对应向量文件 |
| `private/ReviewMind.html` | 可选的本机完整看板 |

访问 [健康检查](http://127.0.0.1:8765/healthz)。HTTP 200 表示应用能查询账户表。`corpus` 与 `checkpoint` 只检查本地文件是否存在。要验证模型能运行，在[实时分析](http://127.0.0.1:8765/)选择「否定句对照」并开始分析。在[评论问答](http://127.0.0.1:8765/ask)查询「差评主要在抱怨什么？」并检查检索方法。

```sh
docker compose -f compose.yaml -f compose.cpu.yaml down
```

### 可选的模型服务

本地分析无需密钥。若已有兼容 Chat Completions 的服务，在当前终端通过环境变量配置完整的 `REVIEWMIND_CHAT_URL`、模型标识 `REVIEWMIND_MODEL` 和所需的 `REVIEWMIND_API_KEY`。请勿将凭据写入仓库。使用 HTTPS 服务，或在直接运行 Python 时连接同机回环 HTTP 地址。容器中的回环地址指向容器本身。

在配置了依赖的宿主机上运行 `python -m ml.check_chat` 会向配置的服务发送一次固定测试指令「对比两款商品的物流问题」。未配置时退出码为 2，服务或计划校验失败为 1，通过为 0。该检查覆盖任务规划接口。评论问答的摘要生成仍需单独验证。

启用容器的模型环境变量时，在原启动命令的 `up` 前追加 `-f compose.chat.yaml`。轻量版示例如下。

```sh
docker compose -f compose.yaml -f compose.chat.yaml up --build --wait
```

分析助手仅在勾选时发送本次输入。评论问答在勾选后会发送问题、统计和评论片段。使用前请确认数据可发送给对应服务。

## 进程和存储

- Compose 将端口发布到宿主机回环地址，应用保留 Host 和 Origin 检查。容器使用非 root 用户和只读根文件系统，临时文件写入 `/tmp`。
- Gunicorn 使用一个进程、四个线程。单进程使模型缓存和会话密钥保持一致。重启会生成新密钥，需重新登录。
- SQLite 写入 Compose 命名卷 `history`。常规 `down` 保留账户和历史。不要把数据库、原文、令牌或权重添加到镜像。
- GitHub Actions 配置在推送或提交 PR 时运行测试、构建轻量镜像并执行接口检查。CPU 配置只进行 Compose 配置检查，需要在具备真实资产的环境中额外验证。

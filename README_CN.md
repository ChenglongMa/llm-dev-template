# LLM 开发模板（uv + Docker + 多提供商）

这个仓库提供了一个可复用的 LLM 开发模板，默认使用 Python 3.11 和 [uv](https://github.com/astral-sh/uv) 做依赖管理，并集成了 Docker Compose、LangChain / LlamaIndex 可选生态、Prometheus token 监控以及多家大模型提供商（OpenAI、Azure OpenAI、Grok、Gemini、开放兼容 API）。

## 功能速览
- 🧱 **环境管理**：`.env` 保存敏感配置，`.env.example` 提供示例；开发环境自动 `load_env`，生产环境通过 Pydantic Settings 读取真实环境变量。
- 🔌 **多提供商**：开箱即用的 `openai`，同时支持 `azure-openai`、`grok`、`gemini` 以及任意 OpenAI-compatible 自定义端点。
- 📦 **可选生态**：默认安装 `openai`；`uv add .[langchain]` 或 `uv add .[llamaindex]` 一键拉起对应生态，Gemini 也有 `.[gemini]` 额外依赖。
- 📊 **Token 监控**：针对 OpenAI、LangChain、LlamaIndex 提供独立的监控钩子，内置 Console/Prometheus sink，可在 README 和 Docker Compose 中直接启用。
- 🐳 **容器友好**：提供 Dockerfile、Compose 服务（应用 + 指标 + Prometheus）以及热重载 watch 配置。
- 🧩 **可扩展性**：CLI（Typer）支持 info、chat、serve-metrics，方便后续扩展 RAG、Multi-Agent、Simulation Framework。

---

## 快速上手

1. **安装 uv（一次性操作）**
   ```bash
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```

2. **准备环境变量**
   ```bash
   cp .env.example .env
   # 编辑 .env，填入 OPENAI_API_KEY / AZURE_OPENAI_API_KEY / GROK_API_KEY 等
   ```

3. **安装依赖**
   ```bash
   uv sync  # 创建 .venv 并安装基础依赖
   # 可选生态：uv sync --extra langchain --extra llamaindex --extra gemini
   ```

4. **运行 CLI**
   ```bash
   uv run llm-template info            # 查看环境与默认提供商
   uv run llm-template chat "Hello"    # 发起一次对话
   uv run llm-template serve-metrics   # 暴露 Prometheus 指标（默认 8000）
   ```

5. **本地开发建议**
   - 代码放在 `src/llm_dev_template`，核心模块：`config/`、`providers/`、`monitoring/`、`cli.py`。
   - 新增 provider 时，实现 `LLMProvider` 抽象并注册到 `ProviderRegistry`。
   - 在开发环境中 `get_settings()` 会先调用 `load_env()`，生产容器只需要导出真实环境变量。

6. **编写 / 运行测试**
   - 推荐使用 `pytest`（已在 `project.optional-dependencies.dev` 中预置）。
   - 安装测试依赖：`uv sync --extra dev` 或 `uv pip install --system '.[dev]'`。
   - 运行：`uv run pytest`。

7. **Docker Compose 工作流**
   ```bash
   docker compose up --build app          # 运行 CLI info（可改 command）
   docker compose up metrics              # 启动 Prometheus 指标 HTTP server
   docker compose --profile observability up metrics observability
   ```
   - `app`：加载 `.env` 并运行 `llm-template info`，可在 `docker-compose.yml` 中改为开发/测试命令。
   - `metrics`：运行 `llm-template serve-metrics --port 8000`，默认暴露在 `localhost:8000`。
   - `observability`（profile）：Prometheus，配置位于 `ops/prometheus/prometheus.yml`，默认抓取 `metrics:8000`。

---

## 监控 & 仪表化

| 场景 | 配置方式 |
|------|----------|
| **OpenAI** | `llm_dev_template.providers.openai_provider` 会在调用后调用 `record_openai_usage`，自动注入 Console/Prometheus sink。 |
| **Azure OpenAI** | 同 OpenAI，通过 `record_openai_usage` 收集 usage。 |
| **Grok/Gemini/Custom** | 使用 `record_custom_usage`。支持 Prometheus sink，metadata 会包含额外上下文。 |
| **LangChain** | `monitoring.langchain.build_langchain_token_handler()` 返回一个 `CallbackHandler`，把它传给 `LLMChain`/`Runnable` 的 `callbacks` 即可。 |
| **LlamaIndex** | `monitoring.llamaindex.build_llamaindex_token_handler()` 基于 `TokenCountingHandler`，可直接注入到 `CallbackManager`。 |

- `monitoring/token_usage.py` 定义了 `ConsoleSink` 与 `PrometheusSink`。若 `.env` 中设置 `MONITORING_BACKEND=prometheus`，CLI 会自动创建 Prometheus sink。
- `serve-metrics` 命令调用 `prometheus_client.start_http_server`，结合 Compose 的 `metrics`+`observability` 服务即可在 `http://localhost:9090` 中查看 token 指标。

---

## 多提供商配置说明

| Provider | 关键环境变量 | 备注 |
|----------|--------------|------|
| `openai` | `OPENAI_API_KEY`, `OPENAI_MODEL` | 默认 provider，responses API。 |
| `azure-openai` | `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_KEY`, `AZURE_OPENAI_DEPLOYMENT` | 使用 Azure 兼容 responses API。 |
| `grok` | `GROK_API_KEY` | 走 xAI `/v1/chat/completions`。 |
| `gemini` | `GEMINI_API_KEY`（需 `uv add .[gemini]`） | 使用 `google-generativeai` SDK。 |
| `custom` | `CUSTOM_API_BASE`, `CUSTOM_API_KEY`, `CUSTOM_MODEL` | 兼容 OpenAI-style `/v1/chat/completions` 的任意平台（OpenRouter、Groq、社群 API 等）。 |

通过 `.env` 切换 `DEFAULT_PROVIDER=openai|azure-openai|grok|gemini|custom`，CLI 会自动选取对应实现。

---

## LangChain / LlamaIndex / OpenAI API 的安装策略

- 默认仅安装 `openai` / 基础依赖，启动更快。
- 需要 LangChain 生态：`uv add .[langchain]` 或 `uv sync --extra langchain`。
- 需要 LlamaIndex 生态：`uv add .[llamaindex]`。
- 若需要同时支持，可以一次性：`uv sync --extra langchain --extra llamaindex --extra gemini`。

这样可以在模板中根据项目需求选择性开启 RAG、Agent、工具调用等模块，避免初期安装臃肿。

---

## 推荐的后续扩展（Simulation / Multi-Agent / RAG）

1. **Simulation Framework**：
   - 预留 `src/llm_dev_template/simulations/` 目录，用于放置自动化对话或 stress test 场景。
   - 可集成 `magentic-one`、`swarm`、`autogen` 等框架作为 `uv` 可选 extra，保持模块化安装。
2. **Multi-Agent 编排**：
   - 在 `.env` 中预设队列 / 向量库连接（Redis, Kafka, Qdrant, Milvus）。
   - 使用 Docker Compose profiles 添加 `redis`, `qdrant`, `postgres` 等组件，便于随时启用。
3. **RAG Ready**：
   - 约定 `data/`（原始文档）与 `storage/`（向量缓存）；
   - 在 README 中记录如何通过 `uv run scripts/index_documents.py` 等脚本重建索引；
   - 结合 LangChain/LlamaIndex extra，提前放置 `callbacks` / `instrumentation`，确保 token 监控贯穿全文检索与生成链路。
4. **CI/CD & 质量保障**：
   - 可以加入 `ruff`（已在 dev extra）和 `pytest` 的 pre-commit hook；
   - 引入 `invoke`/`justfile` 管理脚本，或在 CLI 内增加 `llm-template doctor`、`llm-template test` 命令。

---

## 目录结构

```
.
├── Dockerfile
├── docker-compose.yml
├── main.py                     # CLI 入口（调用 Typer app）
├── pyproject.toml
├── .env.example
├── src/
│   └── llm_dev_template/
│       ├── cli.py              # Typer CLI（info/chat/serve-metrics）
│       ├── config/
│       │   └── settings.py     # load_env + Pydantic Settings
│       ├── monitoring/
│       │   ├── __init__.py
│       │   ├── langchain.py    # LangChain callback handler
│       │   ├── llamaindex.py   # LlamaIndex token handler
│       │   └── token_usage.py  # Console/Prometheus sink, OpenAI/custom hooks
│       └── providers/
│           ├── base.py         # LLMProvider 抽象
│           ├── factory.py      # ProviderRegistry
│           ├── openai_provider.py / azure_openai_provider.py
│           ├── grok_provider.py / gemini_provider.py / custom_provider.py
└── ops/
    └── prometheus/
        └── prometheus.yml
```

---

## 提示
- 模板默认走 src-layout，`pyproject.toml` 已配置 `tool.setuptools.packages.find`。
- `uv.lock` 被 `.gitignore` 忽略，如需锁定依赖可 `uv lock` 后自行提交。
- `DEFAULT_PROVIDER`、`MONITORING_BACKEND`、`MONITORING_ENABLED` 等可在 CI/CD 或容器编排中覆盖。
- 如果你需要在生产中禁用 `.env`，只需确保 `APP_ENV` 不是 `development`（例如 `production`），`get_settings()` 就不会尝试自动读取 `.env`。

祝开发顺利 🚀

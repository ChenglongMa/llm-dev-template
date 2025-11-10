# LLM Development Template (uv + Docker + Multi-provider)

This repository is a reusable LLM development template that defaults to Python 3.11 and [uv](https://github.com/astral-sh/uv) for dependency management. It bundles Docker Compose, optional LangChain / LlamaIndex stacks, Prometheus token monitoring, and multiple model providers (OpenAI, Azure OpenAI, Grok, Gemini, and any OpenAI-compatible API).

## Feature Overview
- **Environment Management**: `.env` stores secrets, `.env.example` provides a reference; development automatically calls `load_env`, while production reads real env vars via Pydantic Settings.
- **Multi-provider**: Ships with `openai` and supports `azure-openai`, `grok`, `gemini`, plus any OpenAI-compatible custom endpoint.
- **Optional Ecosystems**: Only `openai` installs by default; run `uv add .[langchain]` or `uv add .[llamaindex]` to enable each stack, and use `.[gemini]` for the Gemini SDK extras.
- **Token Monitoring**: Dedicated hooks for OpenAI, LangChain, and LlamaIndex with built-in Console/Prometheus sinks that can be toggled from the README or Docker Compose.
- **Container Friendly**: Includes a Dockerfile, Compose services (app + metrics + Prometheus), and a watch-based hot reload setup.
- **Extensibility**: The Typer CLI exposes `info`, `chat`, and `serve-metrics`, making it easy to extend into RAG, multi-agent, or simulation workflows.

---

## Quick Start

1. **Install uv (one-time)**
   ```bash
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```

2. **Prepare environment variables**
   ```bash
   cp .env.example .env
   # Edit .env and fill in OPENAI_API_KEY / AZURE_OPENAI_API_KEY / GROK_API_KEY, etc.
   ```

3. **Install dependencies**
   ```bash
   uv sync  # Creates .venv and installs the base dependencies
   # Optional stacks: uv sync --extra langchain --extra llamaindex --extra gemini
   ```

4. **Run the CLI**
   ```bash
   uv run llm-template info            # Show environment info and the default provider
   uv run llm-template chat "Hello"    # Send a single chat request
   uv run llm-template serve-metrics   # Expose Prometheus metrics (defaults to 8000)
   ```

5. **Local development tips**
   - Keep code in `src/llm_dev_template`; key modules are `config/`, `providers/`, `monitoring/`, and `cli.py`.
   - When adding a provider, implement the `LLMProvider` abstraction and register it with the `ProviderRegistry`.
   - In development `get_settings()` calls `load_env()` first; production containers only need real environment variables.

6. **Write / run tests**
   - Use `pytest` (already listed under `project.optional-dependencies.dev`).
   - Install test deps with `uv sync --extra dev` or `uv pip install --system '.[dev]'`.
   - Run tests via `uv run pytest`.

7. **Docker Compose workflow**
   ```bash
   docker compose up --build app          # Runs the CLI info command (customize in docker-compose.yml)
   docker compose up metrics              # Starts the Prometheus metrics HTTP server
   docker compose --profile observability up metrics observability
   ```
   - `app`: Loads `.env` and executes `llm-template info`; adjust the command for dev/test as needed.
   - `metrics`: Runs `llm-template serve-metrics --port 8000`, exposed on `localhost:8000`.
   - `observability` profile: Prometheus configured via `ops/prometheus/prometheus.yml`, scraping `metrics:8000` by default.

---

## Monitoring & Instrumentation

| Scenario | Configuration |
|----------|---------------|
| **OpenAI** | `llm_dev_template.providers.openai_provider` calls `record_openai_usage` after each request, automatically wiring Console/Prometheus sinks. |
| **Azure OpenAI** | Same as OpenAI, collecting usage through `record_openai_usage`. |
| **Grok/Gemini/Custom** | Use `record_custom_usage`, which supports the Prometheus sink and includes extra metadata. |
| **LangChain** | `monitoring.langchain.build_langchain_token_handler()` returns a `CallbackHandler`; pass it to `LLMChain`/`Runnable` via `callbacks`. |
| **LlamaIndex** | `monitoring.llamaindex.build_llamaindex_token_handler()` extends `TokenCountingHandler` and can be injected into the `CallbackManager`. |

- `monitoring/token_usage.py` defines both `ConsoleSink` and `PrometheusSink`. Set `MONITORING_BACKEND=prometheus` in `.env` to have the CLI instantiate the Prometheus sink automatically.
- The `serve-metrics` command uses `prometheus_client.start_http_server`, so combining the Compose `metrics` + `observability` services lets you inspect token stats at `http://localhost:9090`.

---

## Multi-provider Configuration

| Provider | Required environment variables | Notes |
|----------|--------------------------------|-------|
| `openai` | `OPENAI_API_KEY`, `OPENAI_MODEL` | Default provider using the responses API. |
| `azure-openai` | `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_KEY`, `AZURE_OPENAI_DEPLOYMENT` | Uses the Azure-compatible responses API. |
| `grok` | `GROK_API_KEY` | Calls the xAI `/v1/chat/completions` endpoint. |
| `gemini` | `GEMINI_API_KEY` (requires `uv add .[gemini]`) | Relies on the `google-generativeai` SDK. |
| `custom` | `CUSTOM_API_BASE`, `CUSTOM_API_KEY`, `CUSTOM_MODEL` | Targets any OpenAI-style `/v1/chat/completions` platform (OpenRouter, Groq, community APIs, etc.). |

Set `DEFAULT_PROVIDER=openai|azure-openai|grok|gemini|custom` in `.env` and the CLI will automatically select the right implementation.

---

## LangChain / LlamaIndex / OpenAI API Installation Strategy

- Only the base `openai` dependencies install by default for faster startup.
- Need LangChain? Run `uv add .[langchain]` or `uv sync --extra langchain`.
- Need LlamaIndex? Run `uv add .[llamaindex]`.
- Need everything? `uv sync --extra langchain --extra llamaindex --extra gemini`.

This keeps the template lean while letting you enable RAG, agents, or tool calling on demand.

---

## Recommended Extensions (Simulation / Multi-agent / RAG)

1. **Simulation framework**
   - Reserve `src/llm_dev_template/simulations/` for automated dialogue or stress-test scenarios.
   - Add frameworks like `magentic-one`, `swarm`, or `autogen` as uv extras to keep installs modular.
2. **Multi-agent orchestration**
   - Preconfigure queue/vector store connections (Redis, Kafka, Qdrant, Milvus) in `.env`.
   - Use Docker Compose profiles to add `redis`, `qdrant`, `postgres`, etc., and enable them when needed.
3. **RAG ready**
   - Standardize on `data/` for raw docs and `storage/` for vector caches.
   - Document how to rebuild indexes via scripts such as `uv run scripts/index_documents.py`.
   - Combine LangChain/LlamaIndex extras with shared callbacks/instrumentation so token monitoring covers retrieval + generation.
4. **CI/CD & quality**
   - Add `ruff` (already in the dev extra) plus `pytest` to pre-commit hooks.
   - Introduce `invoke`/`just` tasks or add CLI commands like `llm-template doctor` and `llm-template test`.

---

## Directory Structure

```
.
├── Dockerfile
├── docker-compose.yml
├── main.py                     # CLI entry point (Typer app)
├── pyproject.toml
├── .env.example
├── src/
│   └── llm_dev_template/
│       ├── cli.py              # Typer CLI (info/chat/serve-metrics)
│       ├── config/
│       │   └── settings.py     # load_env + Pydantic Settings
│       ├── monitoring/
│       │   ├── __init__.py
│       │   ├── langchain.py    # LangChain callback handler
│       │   ├── llamaindex.py   # LlamaIndex token handler
│       │   └── token_usage.py  # Console/Prometheus sink, OpenAI/custom hooks
│       └── providers/
│           ├── base.py         # LLMProvider abstraction
│           ├── factory.py      # ProviderRegistry
│           ├── openai_provider.py / azure_openai_provider.py
│           ├── grok_provider.py / gemini_provider.py / custom_provider.py
└── ops/
    └── prometheus/
        └── prometheus.yml
```

---

## Tips
- The template uses an src-layout; `pyproject.toml` already configures `tool.setuptools.packages.find`.
- `uv.lock` is ignored by `.gitignore`. Run `uv lock` and commit it if you want pinned versions.
- Override `DEFAULT_PROVIDER`, `MONITORING_BACKEND`, `MONITORING_ENABLED`, etc., via CI/CD or orchestration.
- To disable `.env` in production, ensure `APP_ENV` is not `development` (for example `production`) so `get_settings()` skips `load_env()`.

Happy hacking!

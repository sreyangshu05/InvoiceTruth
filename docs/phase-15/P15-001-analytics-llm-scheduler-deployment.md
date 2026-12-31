# P15-001 — BusinessPulse Forecasting, LLM & Scheduler Deployment Configuration

## Optional Dependencies (All Free / Open-Source)

Declared under `[project.optional-dependencies].analytics` in [`backend/pyproject.toml`](../../backend/pyproject.toml):

```powershell
backend\.venv\Scripts\pip.exe install -e "backend[analytics]"
```

Includes: `statsmodels`, `prophet`, `celery`, and `apscheduler`.

## Environment Variables (Configure via Secrets Manager / `.env`)

| Variable | Purpose | Default |
| :--- | :--- | :--- |
| `INVOICETRUTH_FORECAST_BACKEND` | `holt` (built-in) \| `statsmodels` \| `prophet` | `holt` |
| `INVOICETRUTH_NL_QUERY_PROVIDER` | `rules` (built-in) \| `gemini_free` \| `groq_free` \| `ollama` | `rules` |
| `INVOICETRUTH_LLM_API_KEY` | Free-tier API key (optional; not needed for `rules` or local `ollama`) | *(unset)* |
| `INVOICETRUTH_SCHEDULER_BROKER_URL` | Optional broker URL (not needed for in-process `apscheduler`) | *(unset)* |

## Zero-Cost / Free-Tier Stack

- **Forecasting (\$0):** Built-in Holt smoothing (`forecast_series`) needs zero extra packages; `statsmodels` and `prophet` are free open-source libraries that run locally.
- **Scheduler (\$0):** `apscheduler` runs in-process with no broker. If you later scale out, pair `celery` with a free-tier Redis instance (e.g., Upstash free tier).
- **NL Query LLM (\$0):** Default `rules` mode (`parse_nl_query`) is completely free and offline. Optional upgrades: **Google AI Studio (Gemini free tier)**, **Groq free tier**, or **Ollama** running locally for \$0.
- No credentials or API keys are hardcoded in the repository.

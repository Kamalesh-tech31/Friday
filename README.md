# Friday

Python personal assistant prototype (formerly Jarvis) built on LangGraph and Pydantic.

## What Works Today

- **LangGraph workflow shell**: `friday.workflows.mother_workflow.build_mother_graph()` compiles a 2-node graph (`mother` -> `execution`).
- **Read-only Gmail integration**: `OAuthFlowHelper` and `GmailService` authenticate using strictly `https://www.googleapis.com/auth/gmail.readonly` and fetch/normalize inbox emails (`ReadEmailsTool`, `scripts/test_gmail_real.py`). Write operations (`mark_as_read`) are disabled in read-only mode, and `ResolutionSyncService` logs and skips syncs.
- **Deterministic email priority**: Legacy `EmailPriorityService` is wired into `ReadEmailsTool`; standalone Phase 5 modules (`noise_filter`, `sender_baseline`, `content_override`, `deadline_detector`, `status_escalation`, `email_ranking`) exist in `src/friday/services/`.
- **Planned / Not yet built**: LLM model wrapper, calendar agent, achievements DB agent, coding-practice tracker agent, and persistent SQLite status storage.

## Setup

1. Create/activate a Python 3.13 virtual environment and install in editable mode:
   ```powershell
   .venv\Scripts\python.exe -m pip install -e ".[dev]" --no-deps
   ```
2. Copy `.env.example` to `.env` and configure `FRIDAY_ENV=development` (and `GMAIL_ENABLED=true` if testing Gmail locally).
3. For Gmail read-only access, place your Google OAuth Desktop client JSON at `~/.friday/oauth_client_config.json` (user credentials are cached at `~/.friday/gmail_credentials.json`).

## Running Tests

Tests are isolated from `.env`, home credential directories, and network calls via `tests/conftest.py`:

```powershell
.venv\Scripts\python.exe -m pytest -q
```

## Security

**Never commit secrets.** Keep `.env`, `credentials.json`, `token.json`, `gmail_credentials.json`, `oauth_client_config.json`, `*.db`, `*.log`, and `~/.friday/` out of git.

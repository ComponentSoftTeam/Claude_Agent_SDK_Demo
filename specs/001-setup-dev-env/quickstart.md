# Developer Setup Guide — Customer Deep Research Agent

**Target platforms**: Linux, macOS, WSL2 on Windows
**Python version**: 3.12 (enforced)
**Package manager**: uv

---

## Prerequisites

Install the following tools before starting. These are **not** installed by the
setup sequence below.

| Tool | Install command | Required for |
|------|----------------|--------------|
| `uv` | `curl -LsSf https://astral.sh/uv/install.sh \| sh` | All Python deps |
| `node` / `npx` | [nodejs.org](https://nodejs.org) (v18+) | MS365 MCP server |
| `git` | OS package manager | Version control |

Verify:
```bash
uv --version        # must print a version number
node --version      # must be v18+
python3 --version   # optional; uv manages its own Python
```

---

## Step 1 — Clone the Repository

```bash
git clone <repo-url>
cd <repo-directory>
```

---

## Step 2 — Install Python Dependencies

```bash
uv sync --extra dev
```

This command:
- Creates a `.venv/` virtual environment with **Python 3.12** (downloaded automatically
  by uv if not present on the system)
- Installs all runtime and development dependencies from `uv.lock`
- Fails with a clear error if your system Python is incompatible with `requires-python`

> **Troubleshooting**: If uv reports a Python version error, run `uv python install 3.12`
> then retry `uv sync --extra dev`.

---

## Step 3 — Install Pre-commit Hooks

```bash
uv run pre-commit install
```

This installs Git hooks that automatically run `ruff` (lint) and `black` (format) on
every commit. The hooks **block the commit** if any check fails.

---

## Step 4 — Configure Credentials

Copy the example file and fill in your values:

```bash
cp .env.example .env
```

Edit `.env` with your credentials:

| Variable | Where to find it |
|----------|-----------------|
| `ANTHROPIC_API_KEY` | [console.anthropic.com](https://console.anthropic.com) → API Keys |
| `MS365_MCP_TENANT_ID` | Azure Portal → Azure Active Directory → Overview → Tenant ID |
| `MS365_MCP_CLIENT_ID` | Azure Portal → App Registrations → \<app\> → Application (client) ID |
| `MS365_MCP_CLIENT_SECRET` | Azure Portal → App Registrations → \<app\> → Certificates & secrets |
| `MS365_MCP_TARGET_USER` | The UPN (email) of the mailbox the agent reads, e.g. `user@company.com` |

> **Security**: `.env` is excluded from version control via `.gitignore`. Never
> commit credentials.

---

## Step 5 — Verify the Environment

Run the Python entry point to confirm everything is importable:

```bash
uv run python -c "import anthropic; import claude_agent_sdk; print('Environment OK')"
```

Expected output: `Environment OK`

Check the Python version:

```bash
uv run python --version   # must print Python 3.12.x
```

---

## Canonical Commands

These commands serve as the contract for the CI/CD pipeline. Run them locally
before opening a pull request.

### Unit Tests (no credentials required)

```bash
uv run pytest tests/unit/ -v
```

- Must complete in **under 30 seconds**
- Must pass with **no** `ANTHROPIC_API_KEY` or MS365 credentials set
- Exit code 0 = all pass; non-zero = failure

### Integration Tests — LLM (requires `ANTHROPIC_API_KEY`)

```bash
uv run pytest tests/integration/ -m llm -v
```

- Skips gracefully if `ANTHROPIC_API_KEY` is absent

### Integration Tests — MS365 (requires all `MS365_MCP_*` vars)

```bash
uv run pytest tests/integration/ -m ms365 -v
```

- Skips gracefully if any MS365 credential is absent

### All Integration Tests

```bash
uv run pytest tests/integration/ -v
```

### Linting

```bash
uv run ruff check .
```

- Exit code 0 = no issues; non-zero = lint errors

### Formatting Check

```bash
uv run black --check .
```

- Reports files that need reformatting; exit code 0 = all formatted

### Auto-fix Formatting

```bash
uv run black .
```

### Full Quality Gate (mirrors CI)

```bash
uv run ruff check . && uv run black --check . && uv run pytest tests/unit/
```

---

## Troubleshooting

| Symptom | Cause | Fix |
|---------|-------|-----|
| `uv: command not found` | uv not installed | Follow Step 1 prerequisites |
| `requires-python` error from uv | Wrong Python version | `uv python install 3.12` |
| `ModuleNotFoundError: anthropic` | Deps not installed | Run `uv sync --extra dev` |
| Pre-commit hook blocks commit | Lint/format failure | Run `uv run ruff check . --fix && uv run black .` then re-commit |
| Integration test `SKIP` messages | Missing credentials | Check `.env` is present and has correct values |
| `npx: command not found` | Node.js not installed | Install Node.js v18+ |

---

## Environment Variable Reference

| Variable | Required for | Format |
|----------|-------------|--------|
| `ANTHROPIC_API_KEY` | LLM tests + all agent features | `sk-ant-...` |
| `MS365_MCP_TENANT_ID` | MS365 tests + email fetch | UUID `xxxxxxxx-xxxx-...` |
| `MS365_MCP_CLIENT_ID` | MS365 tests + email fetch | UUID `xxxxxxxx-xxxx-...` |
| `MS365_MCP_CLIENT_SECRET` | MS365 tests + email fetch | Alphanumeric secret value |
| `MS365_MCP_TARGET_USER` | MS365 tests + email fetch | Email address UPN |

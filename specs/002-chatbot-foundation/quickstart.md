# Quickstart: Basic Chatbot Foundation (002)

**Goal**: Run the chatbot locally and have a working conversation.
**Time**: ~10 minutes from fresh clone.

---

## Prerequisites

- Python 3.12 installed (`python --version`)
- `uv` installed (`pip install uv` or follow [uv install guide](https://docs.astral.sh/uv/getting-started/installation/))
- An `ANTHROPIC_API_KEY` — available from your Anthropic account

---

## 1. Install dependencies

```bash
uv sync
```

This installs all dependencies defined in `pyproject.toml`, including `chainlit`, `anthropic`, and `pydantic`.

---

## 2. Configure environment

Create a `.env` file in the project root (or export variables in your shell):

```bash
ANTHROPIC_API_KEY=sk-ant-...
```

---

## 3. Run the app

```bash
uv run chainlit run src/app.py --host 0.0.0.0 --port 8000
```

Open [http://localhost:8000](http://localhost:8000) in your browser. You should see the chat interface load within 5 seconds.

---

## 4. Verify it works

1. Type `Hello!` and press Enter (or Shift+Enter).
2. Observe tokens streaming progressively into the response area.
3. Type a follow-up: `What did I just say?` — the assistant should reference your first message.
4. Refresh the browser tab — the conversation should clear (new session).

---

## 5. Run unit tests

```bash
cd src && uv run pytest ../tests/unit/test_002_chatbot_foundation.py -v
```

All tests should pass before any code is merged.

---

## 6. Run linting and formatting checks

```bash
cd src && uv run ruff check . && uv run black --check .
```

---

## Troubleshooting

| Symptom | Fix |
|---|---|
| `ANTHROPIC_API_KEY not set` error | Check your `.env` file and ensure `uv run` loads it, or export the variable in your shell |
| Port 8000 already in use | Change `--port 8000` to an available port (e.g., `--port 8001`) |
| No streaming (response appears all at once) | Ensure you are using the `anthropic` SDK's streaming method, not a non-streaming call |
| Chainlit not found | Run `uv sync` again; check `pyproject.toml` includes `chainlit` |

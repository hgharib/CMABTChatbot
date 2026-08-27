# CLAUDE.md

Guidance for Claude Code when working in this repository.

## What this is

A Flask backend powering the **CMA BT Virtual Assistant**, a WhatsApp chatbot for CMA Beirut Terminal. It answers customer questions about container tracking, vessel schedules, and company information in English, Arabic, and French.

Entry point is `run.py`, which serves on **port 8008**.

## Architecture

`create_app()` in `app/__init__.py` registers two blueprints:

| Route | Auth | Purpose |
|---|---|---|
| `GET/POST /webhook` | HMAC SHA-256 via `signature_required` | Meta WhatsApp Cloud API webhook |
| `POST /api/chat` | `X-API-Key` header vs `API_CHAT_KEY` | Internal testing without WhatsApp |

**Request flow:** `whatsapp_utils.process_whatsapp_message()` → `openai_service.generate_response()`, which detects language, runs three intent classifiers **in parallel**, and routes to the first match:

1. `container_service` — container tracking (regex-extracts container IDs, calls the tracking API)
2. `vessel_service` — vessel schedules
3. `company_service` — company knowledge, backed by a FAISS vector store over a PDF
4. Falls through to a general chat response if none match

Conversation state lives in **in-memory dicts** in `memory_service.py`, cleared after 10 minutes of inactivity. Nothing is persisted to a database.

## Conventions that matter

**All LLM calls go through `llm_provider.chat_complete()`.** Do not instantiate `OpenAI()` or `Mistral()` clients directly in service modules, and do not hardcode model names — that pattern was deliberately refactored out.

```python
from app.services.llm_provider import chat_complete, get_provider

result = chat_complete(
    messages=[...],
    size="small",          # "small" for classifiers, "main" for user-facing answers
    provider=get_provider(),
    max_tokens=5,
)
```

`size` maps to a model name via env vars (`OPENAI_MODEL_MAIN`, `MISTRAL_MODEL_SMALL`, etc.), so switching models is configuration, not code.

**Provider override is request-scoped via `contextvars`.** `/api/chat` accepts a `provider` field and wraps the call in `set_request_provider()`. Any work handed to a `ThreadPoolExecutor` must propagate that context:

```python
executor.submit(contextvars.copy_context().run, some_function, arg)
```

Submitting the function directly loses the override and silently falls back to the default provider.

**`openai_service.py` is misleadingly named.** It is the main orchestrator for all providers, not OpenAI-specific. Renaming it would touch many imports — leave it unless asked.

## Gotchas

**Three things are gitignored and must exist on disk anyway:**

| Path | Consequence if missing |
|---|---|
| `.env` | Docker build fails at `COPY .env .env` |
| `faiss_index/` | App crash-loops on startup |
| `data/company_info.pdf` | Only needed to rebuild `faiss_index/` |

`git pull` will never create these. See `DEPLOYMENT.md` for how to recover `faiss_index/` from a previous Docker image.

**Mistral runs against a dedicated deployment, not the public API.** `MISTRAL_BASE_URL` must be set or the SDK defaults to `api.mistral.ai` and returns 401. Model availability differs from the public API — verify against `GET {MISTRAL_BASE_URL}/v1/models` before setting model names.

**There is no `docker-compose.yml`.** Deployment uses plain `docker build` / `docker run` on Windows containers. Older notes referencing `docker-compose` are obsolete.

**External APIs sit behind Cloudflare Access.** `container_knowledge.py` and `vessel_knowledge.py` authenticate with `CF-Access-Client-Id` / `CF-Access-Client-Secret` headers. These are outbound service tokens and are unrelated to the inbound Cloudflare Tunnel.

## Commands

Run locally (from an activated venv):

```bash
python run.py
```

Compile-check after edits:

```bash
python -m py_compile app/services/*.py app/utils/*.py
```

Deployment to the VM is documented step by step in `DEPLOYMENT.md`. Do not improvise Docker commands — the ordering there exists to keep downtime to seconds and preserve a rollback image.

## Don't

- Commit `.env` or `ModelsAPI.txt` — both hold live API keys and are gitignored.
- Put real credentials in documentation files; use placeholders.
- Add authentication-free public endpoints. Both existing routes are authenticated, and new ones should be too.

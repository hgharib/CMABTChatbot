# CMA BT Virtual Assistant

A WhatsApp chatbot for **CMA Beirut Terminal** that answers customer questions about container tracking, vessel schedules, and terminal information — in English, Arabic, and French.

Built with Flask and the Meta WhatsApp Cloud API, running on either OpenAI or Mistral AI models.

## Features

- **Container tracking** — customers send a container number and receive its current status, location, and clearance details, pulled live from the terminal's tracking API.
- **Vessel schedules** — arrival and departure times, voyage numbers, berth assignments, and vessel status.
- **Company knowledge** — answers about terminal services, procedures, contacts, and hours, retrieved from official company documents using a FAISS vector store.
- **Trilingual** — automatically detects and replies in English, Arabic, or French, and remembers the customer's language for the rest of the conversation.
- **Follow-up awareness** — understands questions like *"when was it discharged?"* that refer back to a container mentioned earlier.
- **Dual AI provider** — runs on OpenAI or Mistral, switchable through configuration without code changes.

## How it works

```
WhatsApp user
     │
     ▼
Meta Cloud API ──► POST /webhook  (HMAC signature verified)
                        │
                        ▼
               generate_response()
                        │
         ┌──────────────┼──────────────┬──────────────┐
         ▼              ▼              ▼              ▼
    Container       Vessel         Company      General chat
     tracking      schedules      knowledge      (fallback)
         │              │              │              │
         └──────────────┴──────┬───────┴──────────────┘
                               ▼
                    llm_provider.chat_complete()
                       (OpenAI or Mistral)
```

Incoming messages are classified by intent — three classifiers run in parallel for speed — then routed to the matching handler. Container and vessel data come from the terminal's internal APIs; company answers come from a vector search over official PDFs. Anything unmatched falls through to a general assistant response.

Conversation context is held in memory and cleared after 10 minutes of inactivity. No customer data is written to disk or to a database.

## Project structure

```
app/
├── __init__.py              # App factory, blueprint registration
├── views.py                 # /webhook routes (Meta verification + messages)
├── api_chat.py              # /api/chat route for internal testing
├── config.py                # Environment loading, logging setup
├── decorators/
│   └── security.py          # HMAC SHA-256 webhook signature validation
├── services/
│   ├── llm_provider.py      # Unified OpenAI / Mistral interface
│   ├── openai_service.py    # Main orchestrator: routing and response generation
│   ├── container_service.py # Container query handling
│   ├── vessel_service.py    # Vessel schedule handling
│   ├── company_service.py   # Company knowledge handling
│   ├── language_service.py  # Language detection and persistence
│   └── memory_service.py    # In-memory conversation state
└── utils/
    ├── whatsapp_utils.py    # WhatsApp payload parsing and sending
    ├── container_knowledge.py
    ├── vessel_knowledge.py
    ├── company_knowledge.py # FAISS vector store over company PDFs
    └── classification_utils.py
run.py                       # Entry point, serves on port 8008
Dockerfile                   # Windows container image
```

## Setup

### Requirements

- Python 3.12
- A Meta developer account with a WhatsApp Business app
- An OpenAI API key and/or Mistral API key

### Install

```bash
python -m venv venv
```

```bash
venv\Scripts\activate
```

```bash
pip install -r requirements.txt
```

### Configure

Create a `.env` file in the project root. It is gitignored and must never be committed.

```bash
# WhatsApp / Meta
ACCESS_TOKEN="..."           # System user token
APP_ID="..."
APP_SECRET="..."             # Used to verify webhook signatures
PHONE_NUMBER_ID="..."
VERSION="v25.0"
VERIFY_TOKEN="..."           # Your chosen webhook verification string

# AI providers
PRODUCTION_MODEL_PROVIDER="openai"   # "openai" or "mistral"
OPENAI_API_KEY="..."
OPENAI_MODEL_MAIN="gpt-4o"
OPENAI_MODEL_SMALL="gpt-4o-mini"
MISTRAL_API_KEY="..."
MISTRAL_BASE_URL="..."       # Required for dedicated Mistral deployments
MISTRAL_MODEL_MAIN="..."
MISTRAL_MODEL_SMALL="..."

# Internal APIs (behind Cloudflare Access)
TRACKING_API_URL="..."
VESSEL_API_URL="..."
CF_CLIENT_ID="..."
CF_CLIENT_SECRET="..."

# Company knowledge
COMPANY_PDF_PATH="data/company_info.pdf"

# Internal test endpoint
API_CHAT_KEY="..."           # Shared secret for POST /api/chat

# Optional tracing
LANGSMITH_TRACING=true
LANGSMITH_API_KEY="..."
LANGSMITH_PROJECT="CMA-ChatBot"
```

> **Note on `MISTRAL_BASE_URL`:** if you use a dedicated Mistral deployment rather than the public API, this must be set. Without it the SDK targets `api.mistral.ai` and your key will be rejected with a 401.

### Run

```bash
python run.py
```

The app listens on `http://0.0.0.0:8008`.

To receive WhatsApp messages during local development, expose the port with a tunnel (ngrok or Cloudflare Tunnel) and register `https://<your-domain>/webhook` as the callback URL in the Meta App Dashboard under **WhatsApp → Configuration**, using the same `VERIFY_TOKEN` from your `.env`.

## Testing

`POST /api/chat` lets you talk to the assistant directly, bypassing WhatsApp — useful for evaluating responses and comparing the two AI providers side by side.

```bash
curl -X POST http://localhost:8008/api/chat -H "Content-Type: application/json" -H "X-API-Key: YOUR_KEY" -d "{\"message\":\"When does the next vessel arrive?\",\"provider\":\"mistral\"}"
```

See **[POSTMAN_TESTING_GUIDE.md](POSTMAN_TESTING_GUIDE.md)** for a step-by-step guide aimed at non-developers.

## Deployment

The app runs as a Windows Docker container on an internal VM, exposed publicly through a Cloudflare Tunnel which serves as the Meta webhook endpoint.

Full instructions — including the build/swap sequence, rollback procedure, and troubleshooting for known failure modes — are in **[DEPLOYMENT.md](DEPLOYMENT.md)**.

Note that `.env`, `faiss_index/`, and `data/company_info.pdf` are gitignored and will not arrive via `git pull`. They must be present on the deployment machine independently.

## Security

Both endpoints are authenticated: `/webhook` validates Meta's `X-Hub-Signature-256` HMAC, and `/api/chat` requires a shared `X-API-Key`. Secrets live only in `.env`. Internal APIs are reached through Cloudflare Access service tokens, and the bot is prompted to refuse questions about infrastructure, credentials, or internal systems.

See **[Documentation.md](Documentation.md)** for the full security overview.

## Related documentation

| File | Audience |
|---|---|
| [DEPLOYMENT.md](DEPLOYMENT.md) | IT — deploying updates to the VM |
| [POSTMAN_TESTING_GUIDE.md](POSTMAN_TESTING_GUIDE.md) | Testers — trying the assistant via Postman |
| [Documentation.md](Documentation.md) | Security team — architecture and controls |
| [CLAUDE.md](CLAUDE.md) | Claude Code — repository conventions |

---

Originally scaffolded from [daveebbelaar/python-whatsapp-bot](https://github.com/daveebbelaar/python-whatsapp-bot).

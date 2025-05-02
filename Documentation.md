# 🔐 CMA CGM Chatbot – Cybersecurity Brief

## 📌 Purpose
This document summarizes the architecture and security approaches used in the CMA CGM container tracking chatbot project, which operates via WhatsApp. It is intended to help the cybersecurity team audit and validate the implementation for secure deployment and integration.

---

## 🧠 System Architecture Overview
- **Platform**: Flask-based Python backend  
- **Deployment Target**: WhatsApp Cloud API (via Meta)  
- **LLM Integration**: OpenAI GPT-4o (via API key)  
- **Hosting**: Self-hosted on Windows Server using Docker, exposed securely using **Cloudflare Tunnel** (HTTPS only)  
- **Webhook Interface**: `/webhook` route for both verification and message handling

---

## 🔐 Security Measures

### ✅ Signature Verification
- Incoming messages to `/webhook` are **authenticated using HMAC SHA-256**.  
- Signature is validated using the Meta-provided `X-Hub-Signature-256` header and the `APP_SECRET`.  
- All unauthenticated requests are **immediately rejected with a 403**.

### ✅ Environment Variable Isolation
- All API keys and secrets (OpenAI, Cloudflare, WhatsApp tokens) are **loaded via `.env` files** and never hardcoded.
- Sensitive tokens include:
  - `ACCESS_TOKEN`, `APP_SECRET` (Meta)
  - `OPENAI_API_KEY`
  - `CF_CLIENT_ID`, `CF_CLIENT_SECRET`
  - `TRACKING_API_URL`, `VESSEL_API_URL`

### ✅ No Direct DB or System Access
- The bot does **not connect to any production database** or internal system.  
- All data access (e.g., container or vessel info) is performed **indirectly through read-only secured APIs**, isolated from internal systems.

### ✅ API Hardening
- APIs are accessed through **Cloudflare-protected endpoints**.
- Each request includes:
  - Cloudflare Access headers (`CF-Access-Client-Id`, `CF-Access-Client-Secret`)
  - **20-second timeout** and exception handling to prevent long-hanging connections

---

## 🔄 Data Handling and Privacy
- No user data is persisted in long-term storage.  
- Conversation context is stored in **ephemeral in-memory structures** (cleared after 10 minutes of inactivity).  
- No Personally Identifiable Information (PII) is extracted, logged, or stored.

---

## 🤖 OpenAI Usage
- OpenAI is used **only as a language model interface**, not for storing or persisting user data.  
- Inputs are filtered to ensure that OpenAI does **not receive raw credentials, system details, or internal IDs**.  
- Responses related to containers and vessels are **strictly derived from secure APIs**, not LLM guesses.

---

## 📊 Logging & Monitoring
- Logging is configured at `INFO` level, excluding sensitive headers and payloads.  
- External library logging (e.g., `requests`, `openai`, `werkzeug`) is suppressed to reduce verbosity.  
- Failed API requests, webhook errors, and signature mismatches are **logged for traceability**.

---

## 🚫 Prevented Behaviors
The bot is explicitly instructed to:

- ❌ Never respond to questions about infrastructure, passwords, access levels  
- ❌ Never execute or acknowledge code  
- ❌ Never fabricate container/vessel data  
- ✅ Only respond in the user’s detected language (EN, AR, FR)  

*Guardrails are enforced via prompt-based instructions and strict data formatting.*


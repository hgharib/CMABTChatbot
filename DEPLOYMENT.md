# Deployment Runbook — Rebuilding the Chatbot on the VM

How to deploy a code update to the production container. Follow the steps in order.

## Key facts

| Thing | Value |
|---|---|
| Project folder on VM | `C:\Users\adm.hgharib\Documents\CMABTChatbot` |
| Image name | `cma-chatbot` |
| Container name | `cma-chatbot-container` |
| Port | `8008` (Flask binds `0.0.0.0:8008` in `run.py`) |
| GitHub repo | `hgharib/CMABTChatbot`, branch `main` |
| Public access | Cloudflare Tunnel → Meta webhook at `<cloudflare-host>/webhook` |

There is **no `docker-compose.yml`** in this project. Ignore any older notes that reference `docker-compose` — use the plain `docker build` / `docker run` commands below.

---

## Before you start

**Open PowerShell as Administrator.** On Windows, the Docker client needs elevation or every command fails with:

```
open //./pipe/docker_engine: Access is denied.
```

Then move into the project folder:

```powershell
cd C:\Users\adm.hgharib\Documents\CMABTChatbot
```

---

## ⚠️ Three files that git does NOT deliver

These are gitignored (deliberately — they hold secrets or large binaries). `git pull` will **never** create or update them. If any is missing, the build or the container will fail.

| File / folder | Why it matters | If missing |
|---|---|---|
| `.env` | API keys and configuration, supplied at container startup, never copied into the image | Container starts without required configuration, or `--env-file .env` fails if missing |
| `faiss_index/` | Prebuilt company-knowledge vector store; its SHA-256 must be configured as `COMPANY_INDEX_SHA256` after Patch 0003 | Container startup fails if the index is missing or its hash does not match |
| `data/company_info.pdf` | Source PDF, used only to rebuild `faiss_index` | Only needed if `faiss_index/` is absent |

**Whenever `.env` changes on the developer machine, it must be updated on the VM by hand.** This is the single most common cause of a "successful" deploy that then fails at runtime.

---

## Deployment steps

### 1. Pull the code

```powershell
git status
```

```powershell
git pull origin main
```

### 2. Update `.env` if the developer changed it

Compare against the developer's `.env` and add any new variables. Current variables the app expects include: `OPENAI_API_KEY`, `MISTRAL_API_KEY`, `MISTRAL_BASE_URL`, `MISTRAL_MODEL_MAIN`, `MISTRAL_MODEL_SMALL`, `OPENAI_MODEL_MAIN`, `OPENAI_MODEL_SMALL`, `PRODUCTION_MODEL_PROVIDER`, `API_CHAT_KEY`, `COMPANY_PDF_PATH`, `VERIFY_TOKEN`, `ACCESS_TOKEN`, `APP_SECRET`, `PHONE_NUMBER_ID`, plus the tracking/vessel API URLs and Cloudflare service-token values.

> **`--env-file` format:** See `.env.example` for the required variables and format. The `.env` file must be available on the server when starting the container. Never commit it or copy it into the Docker image.

Create the `.env` file on the server using:

```powershell
New-Item -ItemType File -Path .env -Force; notepad .env
```

### 3. Tag a rollback copy of the current image

Do this **before** building. The build reassigns the `cma-chatbot:latest` tag, and without a backup tag the old image is only reachable by ID.

```powershell
docker tag cma-chatbot:latest cma-chatbot:backup
```

### 4. Build the new image

The old container keeps running and serving traffic during this step, so there is no downtime yet. Only proceed past this point if the build succeeds.

```powershell
docker build -t cma-chatbot:latest .
```

Expect several minutes if `requirements.txt` changed (pip reinstalls everything); seconds otherwise, thanks to layer caching.

### 5. Swap the container

This is the only downtime — a few seconds.

```powershell
docker stop cma-chatbot-container; docker rm cma-chatbot-container
```

```powershell
docker run -d --name cma-chatbot-container --restart unless-stopped --env-file .env -p 8008:8008 cma-chatbot:latest
```

`--restart unless-stopped` makes the container come back automatically after a VM reboot.

### 6. Verify

```powershell
docker ps
```

```powershell
docker logs cma-chatbot-container
```

A healthy startup shows `Company knowledge setup complete.` and `Flask app started`, with **no** tracebacks and no `401 Unauthorized` / `Invalid model` lines.

Then test the webhook endpoint the same way Meta does (substitute `VERIFY_TOKEN` from `.env`):

```powershell
Invoke-WebRequest -Uri "http://localhost:8008/webhook?hub.mode=subscribe&hub.verify_token=<VERIFY_TOKEN>&hub.challenge=test123" -UseBasicParsing
```

Expect **200** with body `test123`.

---

## Rollback

If the new version misbehaves, this restores the previous image immediately:

```powershell
docker stop cma-chatbot-container; docker rm cma-chatbot-container; docker run -d --name cma-chatbot-container --restart unless-stopped --env-file .env -p 8008:8008 cma-chatbot:backup
```

---

## Cloudflare and Meta

**As long as the container still publishes port 8008, nothing needs to change.** The Cloudflare Tunnel forwards to the same local port, the public hostname is unchanged, and the Meta webhook stays pointed at the same URL.

Check the tunnel is alive:

```powershell
Get-Service cloudflared
```

```powershell
cloudflared tunnel list
```

Only if the port ever changes do you need to update the tunnel config and re-verify the webhook in the Meta App Dashboard (WhatsApp → Configuration), using `VERIFY_TOKEN` from `.env`.

---

## Troubleshooting

Problems actually hit during past deployments, with their causes.

**`open //./pipe/docker_engine: Access is denied`**
PowerShell is not elevated. Reopen it as Administrator.

**`docker-compose : The term 'docker-compose' is not recognized`**
This project has no compose file. Use `docker build` / `docker run` as documented above.

**`--env-file .env` fails with "file not found"**

`.env` is missing from the project folder, or Notepad saved it as `.env.txt`. Check with:

```powershell
Get-ChildItem -Force | Where-Object { $_.Name -like "*env*" }
```

**Container crash-loops with `ValueError: File path ...company_info.pdf is not a valid file or url`**
`faiss_index/` is missing, so the app falls back to loading the source PDF, which also isn't present. Recover both from the last working image:

```powershell
docker create --name temp-extract cma-chatbot:backup
```
```powershell
docker cp temp-extract:C:/app/faiss_index ./faiss_index
```
```powershell
docker cp temp-extract:C:/app/data ./data
```
```powershell
docker rm temp-extract
```

Then rebuild. With `faiss_index/` present the app loads the prebuilt store and never touches the PDF path.

**`401 Unauthorized` from Mistral in the logs**
The key in `.env` is wrong, or `MISTRAL_BASE_URL` is missing. This deployment uses a dedicated Mistral endpoint, not the public API — `MISTRAL_BASE_URL` must be set or the SDK defaults to `api.mistral.ai` and rejects the key.

**`Invalid model: <name>` (400) from Mistral**
That model isn't available on the dedicated deployment. List what actually exists:

```powershell
curl.exe -H "Authorization: Bearer <MISTRAL_API_KEY>" <MISTRAL_BASE_URL>/v1/models
```

Then set `MISTRAL_MODEL_MAIN` / `MISTRAL_MODEL_SMALL` in `.env` to names from that list.

**Can't reach `localhost:8008` from the VM itself**
A known Windows-container NAT quirk. Use the container's own IP instead:

```powershell
docker inspect -f "{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}" cma-chatbot-container
```

---

## Related docs

- `POSTMAN_TESTING_GUIDE.md` — how testers call the `/api/chat` endpoint directly, bypassing WhatsApp.
- `Documentation.md` — security overview of the system.

# Testing the Chatbot via Postman

This guide is for anyone testing the CMA BT chatbot directly through its API, without going through WhatsApp. It lets you send a message and get a reply from either the OpenAI or Mistral model.

## 1. What you need from the project owner

Before you start, ask for these two things (do not put them in any shared document or repo — get them directly, e.g. over Slack/chat):

- **Base URL** — the Cloudflare URL for the deployed service (`https://cma-virtual-assistant.cma-beirut.com/api/chat`)
- **API Key** — a secret value sent in the `X-API-Key` header. Requests without it are rejected.

## 2. Set up the request in Postman

1. Create a new request.
2. Method: `POST`
3. URL:'https://cma-virtual-assistant.cma-beirut.com/api/chat'
4. Go to the **Headers** tab and add:

   | Key | Value |
   |---|---|
   | `Content-Type` | `application/json` |
   | `X-API-Key` | 'FUsRHurDz-r5QLlLAC-mG4eJ2Q08iomboFSx9ybpVwE' |

5. Go to the **Body** tab, select **raw**, and choose **JSON** as the format. Paste:

```json
{
  "message": "What's the ETA for vessel XYZ?",
  "provider": "mistral",
  "user_id": "yourname_test",
  "name": "Your Name"
}
```

## 3. Field reference

| Field | Required | Description |
|---|---|---|
| `message` | Yes | The question you want to ask the bot. |
| `provider` | No | `"openai"` or `"mistral"` — picks which model answers this request. Leave it out (or `""`) to use the server's default. |
| `user_id` | No | Any label you want (e.g. your name). Used to keep conversation memory separate per person/provider. Defaults to `"test_user"` if omitted. |
| `name` | No | Display name the bot uses to greet you. Defaults to `"Tester"`. |

## 4. Sending a request

Click **Send**. A successful reply looks like:

```json
{
  "provider": "openai",
  "reply": "Hi Your Name! ..."
}
```

## 5. Testing both models

Send the same `message` twice — once with `"provider": "openai"` and once with `"provider": "mistral"` — to compare how each model answers. Conversation memory is kept separately per `user_id` + `provider` combination, so switching `provider` for the same `user_id` starts a fresh conversation rather than mixing the two.

## 6. Troubleshooting

| Response | Meaning |
|---|---|
| `401 Unauthorized` | The `X-API-Key` header is missing or wrong. Double-check you copied it exactly, with no extra spaces. |
| `400 { "error": "message is required" }` | The `message` field was empty or missing from the request body. |
| `500` / unexpected error in `reply` | Something went wrong server-side — send the exact request and response back to the project owner. |

## 7. A few things to keep in mind

- This endpoint is for internal testing only. Don't share the URL or API key outside the people who need to test.
- Conversation memory resets automatically after about 10 minutes of inactivity for a given `user_id`.
- This is a request/response API (not real-time chat) — each request is independent; there's no streaming or typing indicator.

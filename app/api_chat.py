import hmac
import os

from flask import Blueprint, request, jsonify
from app.services.openai_service import generate_response
from app.services.llm_provider import set_request_provider

api_chat_blueprint = Blueprint("api_chat", __name__)

API_CHAT_KEY = os.getenv("API_CHAT_KEY")


def _is_authorized(req) -> bool:
    """Require X-API-Key to match API_CHAT_KEY. Fails closed if the key isn't configured."""
    if not API_CHAT_KEY:
        return False
    provided = req.headers.get("X-API-Key", "")
    return hmac.compare_digest(provided, API_CHAT_KEY)


@api_chat_blueprint.route("/api/chat", methods=["POST"])
def api_chat():
    if not _is_authorized(request):
        return jsonify({"error": "Unauthorized"}), 401

    data = request.get_json(silent=True) or {}

    user_id = data.get("user_id", "test_user")
    name = data.get("name", "Tester")
    message = (data.get("message") or "").strip()

    # optional: "openai" or "mistral"
    provider = (data.get("provider") or "").strip().lower()

    if not message:
        return jsonify({"error": "message is required"}), 400

    # ✅ keep memory separate per provider automatically
    session_id = f"{user_id}:{provider}" if provider else user_id

    # ✅ set provider for this request (thread-safe)
    with set_request_provider(provider):
        reply = generate_response(
            message_body=message,
            whatsapp_id=session_id,
            user_name=name
        )

    return jsonify({
        "provider": provider or "default",
        "reply": reply
    }), 200
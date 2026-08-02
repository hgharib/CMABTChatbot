import logging
from datetime import datetime, timedelta
from typing import Tuple

from dotenv import load_dotenv
from langchain_core.chat_history import InMemoryChatMessageHistory

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Load environment variables
load_dotenv()

# In-memory storage for chat histories, memory buffers, and user contexts
chat_histories = {}
conversation_memories = {}
last_activity = {}
INACTIVE_THRESHOLD_MINUTES = 10  # Reset chat history after 10 minutes of inactivity


class SimpleConversationMemory:
    """
    Provider-agnostic memory (works for OpenAI + Mistral).
    Supports the same calls used in openai_service.py:
      - save_context({"input": ...}, {"output": ...})
      - load_memory_variables({}) -> {"chat_history": "..."}
    """

    def __init__(self, max_turns: int = 12):
        self.max_turns = max_turns
        self.turns = []  # list of (user, assistant)

    def save_context(self, inputs, outputs):
        user = (inputs or {}).get("input", "") or ""
        assistant = (outputs or {}).get("output", "") or ""
        # only store if something exists
        if user or assistant:
            self.turns.append((user, assistant))
            self.turns = self.turns[-self.max_turns :]

    def load_memory_variables(self, _):
        lines = []
        for u, a in self.turns:
            if u:
                lines.append(f"User: {u}")
            if a:
                lines.append(f"Assistant: {a}")
        return {"chat_history": "\n".join(lines)}


def cleanup_inactive_chats() -> None:
    """Remove chat histories for users inactive for more than the threshold."""
    current_time = datetime.now()
    inactive_users = []

    for user_id, timestamp in list(last_activity.items()):
        if current_time - timestamp > timedelta(minutes=INACTIVE_THRESHOLD_MINUTES):
            inactive_users.append(user_id)

    for user_id in inactive_users:
        if user_id in chat_histories:
            del chat_histories[user_id]
        if user_id in conversation_memories:
            del conversation_memories[user_id]

        # Clear language
        from app.services.language_service import user_languages

        if user_id in user_languages:
            del user_languages[user_id]

        # Clear container context
        from app.services.container_service import container_contexts

        container_key = f"container_{user_id}"
        if container_key in container_contexts:
            del container_contexts[container_key]

        if user_id in last_activity:
            del last_activity[user_id]


def get_or_create_chat_history(
    whatsapp_id: str,
) -> Tuple[InMemoryChatMessageHistory, bool]:
    """Get existing chat history or create a new one, returns (history, is_new)."""
    cleanup_inactive_chats()

    # Update the last activity timestamp
    last_activity[whatsapp_id] = datetime.now()

    is_new = False
    if whatsapp_id not in chat_histories:
        chat_histories[whatsapp_id] = InMemoryChatMessageHistory()
        is_new = True

    return chat_histories[whatsapp_id], is_new


def get_or_create_memory(whatsapp_id: str) -> SimpleConversationMemory:
    """Get existing conversation memory or create a new one (provider-agnostic)."""
    cleanup_inactive_chats()

    # Update the last activity timestamp
    last_activity[whatsapp_id] = datetime.now()

    if whatsapp_id not in conversation_memories:
        conversation_memories[whatsapp_id] = SimpleConversationMemory(max_turns=12)

    return conversation_memories[whatsapp_id]
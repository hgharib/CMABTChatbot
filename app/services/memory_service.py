import logging
import os
import sys
from datetime import datetime, timedelta
from typing import Optional, Tuple

from dotenv import load_dotenv
from langchain.memory import ConversationSummaryBufferMemory
from langchain_core.chat_history import InMemoryChatMessageHistory
from langchain_core.messages import AIMessage, HumanMessage
from langchain_openai import ChatOpenAI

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


def cleanup_inactive_chats() -> None:
    """Remove chat histories for users inactive for more than the threshold."""
    current_time = datetime.now()
    inactive_users = []

    for user_id, timestamp in last_activity.items():
        if current_time - timestamp > timedelta(minutes=INACTIVE_THRESHOLD_MINUTES):
            inactive_users.append(user_id)

    for user_id in inactive_users:
        if user_id in chat_histories:
            logger.info(f"Removing chat history for inactive user: {user_id}")
            del chat_histories[user_id]
        if user_id in conversation_memories:
            del conversation_memories[user_id]
        from app.services.language_service import user_languages

        if user_id in user_languages:
            del user_languages[user_id]
        # Also remove from container contexts if present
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


def get_or_create_memory(whatsapp_id: str) -> ConversationSummaryBufferMemory:
    """Get existing conversation memory or create a new one."""
    cleanup_inactive_chats()

    # Update the last activity timestamp
    last_activity[whatsapp_id] = datetime.now()

    if whatsapp_id not in conversation_memories:
        llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)
        conversation_memories[whatsapp_id] = ConversationSummaryBufferMemory(
            llm=llm,
            max_token_limit=2000,
            memory_key="chat_history",
            return_messages=True,
        )

    return conversation_memories[whatsapp_id]

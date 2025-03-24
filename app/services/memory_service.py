import logging
from datetime import datetime, timedelta
from typing import Optional, Tuple

from langchain.memory import ConversationSummaryBufferMemory
from langchain_core.chat_history import InMemoryChatMessageHistory
from langchain_openai import ChatOpenAI

# Configure logging
logger = logging.getLogger(__name__)

# In-memory storage for chat histories, memory buffers, and user contexts
chat_histories = {}
conversation_memories = {}
last_activity = {}
container_contexts = {}  # Store container IDs for context
user_languages = {}  # Store user's preferred language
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
        if user_id in user_languages:
            del user_languages[user_id]
        # Also remove from container contexts if present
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


def get_user_language(whatsapp_id: str) -> Optional[str]:
    """Get stored user language preference."""
    return user_languages.get(whatsapp_id, None)


def set_user_language(whatsapp_id: str, language: str) -> None:
    """Set user language preference."""
    user_languages[whatsapp_id] = language
    # Update activity timestamp
    last_activity[whatsapp_id] = datetime.now()


def store_container_context(whatsapp_id: str, container_id: str) -> None:
    """Store the container ID in context for follow-up questions."""
    # Store in in-memory dictionary (always uppercase)
    key = f"container_{whatsapp_id}"
    container_contexts[key] = container_id.upper()
    # Update activity timestamp
    last_activity[whatsapp_id] = datetime.now()


def get_container_context(whatsapp_id: str) -> Optional[str]:
    """Get the container ID from context for the user."""
    # Get from in-memory dictionary
    key = f"container_{whatsapp_id}"
    return container_contexts.get(key, None)


def get_or_create_thread(whatsapp_id: str) -> str:
    """Get an existing thread ID or create a new one."""
    # Since we're using in-memory storage, if there's no thread ID stored yet,
    # create a new one and store it
    thread_key = f"thread_{whatsapp_id}"

    if thread_key in chat_histories:
        return chat_histories[thread_key]

    # Create a thread_id and store it
    from openai import OpenAI
    import os
    
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    thread = client.beta.threads.create()
    thread_id = thread.id
    chat_histories[thread_key] = thread_id
    return thread_id

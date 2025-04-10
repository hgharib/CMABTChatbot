import logging
import os
from datetime import datetime
from typing import Optional

from dotenv import load_dotenv
from langchain_core.chat_history import InMemoryChatMessageHistory
from openai import OpenAI

from app.utils.container_knowledge import (
    extract_container_id,
    fetch_dynamic_tracking_info,
    validate_container_id,
)

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# OpenAI Client
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# Container ID regex pattern - this will be used for validation
CONTAINER_ID_PATTERN = r"^[A-Z]{4}\d{7}$"

# Store container IDs for context
container_contexts = {}  # Store container IDs for context


def is_container_query(message: str) -> bool:
    """Determine if the message is asking about container information."""
    # First, check if there's a container ID pattern in the message
    container_id = extract_container_id(message)
    if container_id:
        logger.info(f"Message contains container ID: {container_id}")
        return True

    # If no container ID, use AI to classify the intent
    try:
        client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        response = client.chat.completions.create(
            model="gpt-4o-mini",  # Using mini for faster classification
            messages=[
                {
                    "role": "system",
                    "content": "You're a classifier. Return only 'yes' or 'no'. Determine if the message is asking about container tracking, shipping container status, cargo status, container information, container arrival, container delivery, or any question that refers to a specific container using terms like 'it', 'the container', etc. in a follow-up question.",
                },
                {"role": "user", "content": message},
            ],
            max_tokens=5,
        )
        result = response.choices[0].message.content.strip().lower()
        logger.info(f"AI classification of container query: {result}")
        return result == "yes"
    except Exception as e:
        logger.error(f"Error classifying query: {e}")
        return False


def store_container_context(whatsapp_id: str, container_id: str) -> None:
    """Store the container ID in context for follow-up questions."""
    # Store in in-memory dictionary (always uppercase)
    key = f"container_{whatsapp_id}"
    container_contexts[key] = container_id.upper()
    # Update activity timestamp
    from app.services.memory_service import last_activity

    last_activity[whatsapp_id] = datetime.now()


def get_container_context(whatsapp_id: str) -> Optional[str]:
    """Get the container ID from context for the user."""
    # Get from in-memory dictionary
    key = f"container_{whatsapp_id}"
    return container_contexts.get(key, None)


def process_container_query(
    message: str,
    whatsapp_id: str,
    language: str,
    chat_history: InMemoryChatMessageHistory,
) -> Optional[str]:
    """Process a container-related query and generate a response."""
    # Extract container ID from the message if present (this will be uppercase)
    container_id = extract_container_id(message)
    logger.info(f"Extracted container ID: {container_id}")

    # If no container ID in message, check if we have one in context
    if not container_id:
        container_id = get_container_context(whatsapp_id)
        logger.info(f"Container ID from context: {container_id}")

    # If we have a valid container ID, fetch the information
    if container_id and validate_container_id(container_id):
        logger.info(f"Processing container query for ID: {container_id}")

        # Store this container ID in context for follow-up questions
        store_container_context(whatsapp_id, container_id)

        # Fetch container data from API
        container_data = fetch_dynamic_tracking_info(container_id)

        if "error" in container_data:
            # Return error message in appropriate language
            if language == "ar":
                return f"خطأ في استرجاع معلومات الحاوية: {container_data['error']}"
            elif language == "fr":
                return f"Erreur lors de la récupération des informations du conteneur: {container_data['error']}"
            else:
                return (
                    f"Error retrieving container information: {container_data['error']}"
                )

        # Get previous messages for context
        from langchain_core.messages import AIMessage, HumanMessage

        previous_messages = []
        for msg in chat_history.messages:
            if isinstance(msg, HumanMessage):
                previous_messages.append({"role": "user", "content": msg.content})
            elif isinstance(msg, AIMessage):
                previous_messages.append({"role": "assistant", "content": msg.content})

        # Append current system prompt and user message
        messages = [
            {
                "role": "system",
                "content": f"""
                You are Wizzard, a helpful assistant for CMA Beirut Terminal.
                You're providing information about container {container_id}.
                CRITICAL INSTRUCTION: You MUST respond ONLY in {language} language.
                Be concise and professional, focusing on the key information.
                You have container data and must use it to answer the query.
                """,
            }
        ]

        # Add previous conversation context (limited to last 4 messages)
        if previous_messages:
            messages.extend(previous_messages[-4:])

        # Add the container data and current query
        messages.append(
            {
                "role": "user",
                "content": f"Here is the container data: {container_data}\n\nThe user asked: {message}\n\nProvide a helpful response about this container's status, location, and relevant details, answering the specific question.",
            }
        )

        # Generate response about the container using OpenAI
        client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        response = client.chat.completions.create(model="gpt-4o", messages=messages)
        return response.choices[0].message.content

    # If we don't have a container ID, ask for one in the appropriate language
    # Make sure to specify the exact format required
    if language == "ar":
        return "يرجى تزويدي برقم الحاوية بالتنسيق الصحيح (ABCD1234567) حتى أتمكن من مساعدتك."
    elif language == "fr":
        return "Veuillez fournir votre numéro de conteneur au format correct (ABCD1234567) pour que je puisse vous aider."
    else:
        return "Please provide your container number in the correct format (ABCD1234567) so I can assist you."

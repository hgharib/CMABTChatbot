import logging
import os
from typing import Optional

from langchain_core.chat_history import InMemoryChatMessageHistory
from langchain_core.messages import HumanMessage, AIMessage
from openai import OpenAI
from dotenv import load_dotenv

# Import from local modules
from app.utils.container_knowledge import extract_container_id, validate_container_id, fetch_dynamic_tracking_info

# Load environment variables
load_dotenv()

# Configure logging
logger = logging.getLogger(__name__)

# OpenAI Client
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

def process_container_query(
    message: str,
    whatsapp_id: str,
    language: str,
    chat_history: InMemoryChatMessageHistory,
) -> Optional[str]:
    """Process a container-related query and generate a response."""
    # Import here to avoid circular imports
    from app.services.memory_service import get_container_context, store_container_context
    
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
                
                Pay special attention to follow-up questions about:
                - Container status (full/empty)
                - Load/discharge timestamps
                - FCL/LCL status
                - Position information
                - Current location
                - Container size/type
                
                Even if the user's question seems vague (like "was it full?"), 
                understand from context that they are asking about the container.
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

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
                    "content": "You're a classifier. Return only 'yes' or 'no'. Determine if the message is asking about container tracking, shipping container status, cargo status, container information, container arrival, container delivery, or any question that refers to a specific container using terms like 'it', 'the container', etc. in a follow-up question. IMPORTANT: How can I track my container?' and similar tracking questions should ALWAYS be classified as 'yes'.",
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


def is_container_followup_query(message: str) -> bool:
    """Determine if the message is a follow-up question about a container."""
    # For follow-up questions, look for words that indicate a container reference
    followup_indicators = [
        "this container", "it", "the container", "when was", "where is", 
        "status", "current", "discharged", "delivered", "location", 
        "now", "update", "latest", "tracking", "position", "his", "her", 
        "this", "that", "these", "those", "arrived", "arrival", "departure",
        "vessel", "ship", "on board", "loaded", "unloaded", "inspection",
        "full", "empty", "details", "history", "record", "move", "movement",
        "next step", "next", "previous", "when did", "when will", "what time"
    ]
    
    message_lower = message.lower()
    
    for indicator in followup_indicators:
        if indicator in message_lower:
            logger.info(f"Follow-up container query detected with indicator: {indicator}")
            return True
    
    # If basic keyword matching fails, use AI to classify if it's a follow-up
    try:
        client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {
                    "role": "system",
                    "content": "You're a classifier. Return only 'yes' or 'no'. Determine if the message is a follow-up question about a container that was previously mentioned. Look for implicit references to a container without explicitly stating a container ID. Messages like 'when was it discharged?' or 'what's the status now?' are follow-up questions.",
                },
                {"role": "user", "content": message},
            ],
            max_tokens=5,
        )
        result = response.choices[0].message.content.strip().lower()
        logger.info(f"AI classification of container follow-up query: {result}")
        return result == "yes"
    except Exception as e:
        logger.error(f"Error classifying follow-up query: {e}")
        return False


def store_container_context(whatsapp_id: str, container_id: str) -> None:
    """Store the container ID in context for follow-up questions."""
    # Store in in-memory dictionary (always uppercase)
    if whatsapp_id and container_id:
        key = f"container_{whatsapp_id}"
        container_contexts[key] = container_id.upper()
        logger.info(f"Stored container context for {whatsapp_id}: {container_id}")
        
        # Update activity timestamp
        from app.services.memory_service import last_activity
        last_activity[whatsapp_id] = datetime.now()


def get_container_context(whatsapp_id: str) -> Optional[str]:
    """Get the container ID from context for the user."""
    # Get from in-memory dictionary
    if not whatsapp_id:
        return None
        
    key = f"container_{whatsapp_id}"
    container_id = container_contexts.get(key, None)
    logger.info(f"Retrieved container context for {whatsapp_id}: {container_id}")
    return container_id


def process_container_query(
    message: str,
    whatsapp_id: str,
    language: str,
    chat_history: InMemoryChatMessageHistory,
) -> Optional[str]:
    """Process a container-related query and generate a response."""
    logger.info(f"Processing container query: {message}")
    
    # Extract container ID from the message if present (this will be uppercase)
    container_id = extract_container_id(message)
    logger.info(f"Extracted container ID from message: {container_id}")

    # If no container ID in message, check if this is a follow-up question
    if not container_id and whatsapp_id:
        # Check if this is a follow-up question
        is_followup = is_container_followup_query(message)
        
        if is_followup:
            # Get the container ID from context for follow-up questions
            container_id = get_container_context(whatsapp_id)
            logger.info(f"Follow-up question detected. Using container ID from context: {container_id}")
        
        # If it's not a follow-up or we couldn't find a container ID in context
        if not is_followup and not is_container_query(message):
            logger.info("Not a container query or follow-up question")
            return None

    # If we have a valid container ID, fetch the information
    if container_id and validate_container_id(container_id):
        logger.info(f"Processing container query for ID: {container_id}")

        # Store this container ID in context for follow-up questions
        if whatsapp_id:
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

        # Check if this is a follow-up query
        is_followup = is_container_followup_query(message) and container_id not in message

        # Build system prompt
        system_prompt = f"""
        You are Wizzard, a helpful assistant for CMA Beirut Terminal.
        You're providing information about container {container_id}.
        CRITICAL INSTRUCTION: You MUST respond ONLY in {language} language.
        Be concise and professional, focusing on the key information.
        You have container data and must use it to answer the query.
        """
        
        if is_followup:
            system_prompt += """
            This is a follow-up question about the container. 
            Focus on directly answering the specific question asked.
            Make sure to use ONLY the container data provided and not make up any information.
            If the information asked about is not in the container data, say so clearly.
            """

        # Append current system prompt and user message
        messages = [{"role": "system", "content": system_prompt}]

        # Add previous conversation context (limited to last 4 messages)
        if previous_messages:
            messages.extend(previous_messages[-4:])

        # Add the container data and current query
        prompt_content = f"Here is the container data: {container_data}\n\n"
        
        if is_followup:
            prompt_content += f"The user asked a follow-up question: {message}\n\n"
            prompt_content += f"Answer their specific question about container {container_id}, focusing precisely on what they asked. Use ONLY the data provided."
        else:
            prompt_content += f"The user asked: {message}\n\n"
            prompt_content += "Provide a helpful response about this container's status, location, and relevant details, answering the specific question in bullet point format that is nice to read."
        
        messages.append({"role": "user", "content": prompt_content})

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

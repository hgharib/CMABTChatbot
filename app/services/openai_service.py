import logging
import os
import sys
from datetime import datetime, timedelta
from typing import Any, Optional, Tuple

from dotenv import load_dotenv
from langchain_core.chat_history import InMemoryChatMessageHistory
from langchain_core.messages import AIMessage, HumanMessage
from openai import OpenAI

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

# Import container utilities
from app.utils.company_knowledge import company_knowledge
from app.utils.conversation_chain import (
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

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

# Container ID regex pattern - this will be used for validation
CONTAINER_ID_PATTERN = r"^[A-Z]{4}\d{7}$"

# In-memory storage for chat histories and timestamps
chat_histories = {}
last_activity = {}
container_contexts = {}  # Store container IDs for context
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


def detect_language(text: str) -> str:
    """Detect the language of the input text using OpenAI."""
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {
                    "role": "system",
                    "content": "Return only the ISO language code (en, ar, fr) without explanation. Only respond with one of these three languages. Default to en if you're not sure.",
                },
                {"role": "user", "content": text},
            ],
            max_tokens=5,
        )
        detected_language = response.choices[0].message.content.strip().lower()
        return detected_language
    except Exception as e:
        logger.error(f"Error detecting language: {e}")
        return "en"  # Default to English if detection fails


def is_container_query(message: str) -> bool:
    """Determine if the message is asking about container information."""
    # First, check if there's a container ID pattern in the message
    container_id = extract_container_id(message)
    if container_id:
        logger.info(f"Message contains container ID: {container_id}")
        return True

    # If no container ID, use AI to classify the intent
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",  # Using mini for faster classification
            messages=[
                {
                    "role": "system",
                    "content": "You're a classifier. Return only 'yes' or 'no'. Determine if the message is asking about container tracking, shipping container status, cargo status, or container information.",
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
    last_activity[whatsapp_id] = datetime.now()


def get_container_context(whatsapp_id: str) -> Optional[str]:
    """Get the container ID from context for the user."""
    # Get from in-memory dictionary
    key = f"container_{whatsapp_id}"
    return container_contexts.get(key, None)


def is_company_knowledge_query(message: str) -> bool:
    """Determine if the message is asking about company information."""
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",  # Using mini for faster classification
            messages=[
                {
                    "role": "system",
                    "content": "You're a classifier. Return only 'yes' or 'no'. Determine if the message is asking about company information, policies, procedures, contacts, or general information that might be found in a company knowledge base.",
                },
                {"role": "user", "content": message},
            ],
            max_tokens=5,
        )
        result = response.choices[0].message.content.strip().lower()
        logger.info(f"AI classification of company knowledge query: {result}")
        return result == "yes"
    except Exception as e:
        logger.error(f"Error classifying company query: {e}")
        return False


def process_company_knowledge_query(message: str, language: str) -> str:
    """Process a company knowledge query and generate a response in the correct language."""
    try:
        logger.info(f"Processing company knowledge query: {message}")

        # Generate the raw answer from company knowledge
        raw_answer = company_knowledge.generate_answer(message)

        # If the answer is too general or not found, return empty to let the assistant handle it
        if (
            "I don't have" in raw_answer
            or "I don't know" in raw_answer
            or "I'm sorry" in raw_answer
        ):
            logger.info(
                "Company knowledge didn't have specific answer, deferring to assistant"
            )
            return ""

        # Ensure the answer is in the correct language
        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {
                    "role": "system",
                    "content": f"""
                    You are translating company information to the user's language.
                    IMPORTANT: You MUST respond ONLY in this language: {language}.
                    Translate the following response to {language} if it's not already in that language,
                    and maintain all the factual information.
                    """,
                },
                {"role": "user", "content": raw_answer},
            ],
        )

        formatted_answer = response.choices[0].message.content
        logger.info(f"Company knowledge answer: {formatted_answer}")
        return formatted_answer

    except Exception as e:
        logger.error(f"Error processing company knowledge query: {e}")
        return ""  # Return empty string to let the assistant handle it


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
                You are C-Bot, a helpful assistant for CMA Beirut Terminal.
                You're providing information about container {container_id}.
                Respond ONLY in {language} language.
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


def generate_response(
    message_body: str, whatsapp_id: str, user_name: str, memory: Any = None
) -> str:
    """Generate a response using OpenAI Assistant with improved context management."""
    try:
        # Always convert message to uppercase for container ID extraction, but keep original for other processing
        message_body_upper = message_body.upper()

        # Update in-memory chat history
        chat_history, is_new_user = get_or_create_chat_history(whatsapp_id)

        # Detect language of the message
        language = detect_language(message_body_upper)
        logger.info(f"Detected language: {language}")

        # Add user message to history
        chat_history.add_message(HumanMessage(content=message_body_upper))

        # Check if it's a container-related query
        is_container = is_container_query(message_body_upper)
        logger.info(f"Is container query: {is_container}")

        # If it's a container query, try to process it
        if is_container:
            container_response = process_container_query(
                message_body_upper, whatsapp_id, language, chat_history
            )

            # If we have a container response, add to history and return
            if container_response:
                chat_history.add_message(AIMessage(content=container_response))
                return container_response

            # If no container ID found, we'll ask for one via the assistant
            logger.info("No container ID found, asking via assistant")

        # Check if it's a company knowledge query
        is_company_info = is_company_knowledge_query(message_body_upper)
        if is_company_info:
            company_response = process_company_knowledge_query(
                message_body_upper, language
            )
            if company_response:
                chat_history.add_message(AIMessage(content=company_response))
                return company_response

        # Get or create thread for the user
        thread_id = get_or_create_thread(whatsapp_id)
        logger.info(f"Using thread ID: {thread_id}")

        # Add message to the thread
        client.beta.threads.messages.create(
            thread_id=thread_id, role="user", content=message_body_upper
        )

        # Define system instructions for the assistant with stronger language enforcement
        system_prompt = f"""
        You are a helpful WhatsApp assistant for CMA Beirut Terminal.
        Your name is C-Bot.
        CRITICAL INSTRUCTION: You MUST respond ONLY in the user's language which is: {language}. 
        Never switch languages or mix languages in your response.
        User's name: {user_name}.

        Maintain conversation context and refer back to previous messages when appropriate.
        
        IMPORTANT: If the user asks about a container or tracking, ALWAYS request a valid container ID in the format ABCD1234567 (4 letters followed by 7 digits).
        DO NOT provide container information without a valid container ID.
        DO NOT use the knowledge base for container questions - this requires API access.

        For general company information and policies, use the knowledge base.

        Always be polite and concise.
        """

        # Start assistant run
        run = client.beta.threads.runs.create(
            thread_id=thread_id,
            assistant_id=os.getenv("OPENAI_ASSISTANT_ID"),
            instructions=system_prompt,
        )

        # Wait for the run to complete
        while True:
            run_status = client.beta.threads.runs.retrieve(
                thread_id=thread_id, run_id=run.id
            )
            if run_status.status == "completed":
                break

        # Get the latest assistant message
        messages = client.beta.threads.messages.list(thread_id=thread_id)
        for message in messages.data:
            if message.role == "assistant":
                response = message.content[0].text.value
                # Add to chat history
                chat_history.add_message(AIMessage(content=response))
                return response

        return "I'm sorry, I couldn't generate a response. Please try again."

    except Exception as e:
        logger.error(f"Error generating response: {e}")
        return "Sorry, an error occurred."


def get_or_create_thread(whatsapp_id: str) -> str:
    """Get an existing thread ID or create a new one."""
    # Since we're using in-memory storage, if there's no thread ID stored yet,
    # create a new one and store it
    thread_key = f"thread_{whatsapp_id}"

    if thread_key in chat_histories:
        return chat_histories[thread_key]

    # Create a new thread
    thread = client.beta.threads.create()
    thread_id = thread.id
    chat_histories[thread_key] = thread_id
    return thread_id

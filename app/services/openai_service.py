import logging

from dotenv import load_dotenv
from langchain_core.messages import AIMessage, HumanMessage

from app.services.assistant_service import get_assistant_response, get_or_create_thread
from app.services.company_service import (
    is_company_knowledge_query,
    process_company_knowledge_query,
)
from app.services.container_service import (
    get_container_context,
    is_container_query,
    process_container_query,
)
from app.services.guardrails_service import _process_with_guardrails
from app.services.language_service import (
    detect_language,
    get_user_language,
    set_user_language,
)

# Load our refactored services
from app.services.memory_service import get_or_create_chat_history, get_or_create_memory

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def generate_response(message_body: str, whatsapp_id: str, user_name: str) -> str:
    """Generate a response using OpenAI Assistant with improved context management."""
    try:
        # Store original message for processing
        original_message = message_body

        # Convert to uppercase for container ID extraction
        message_body_upper = message_body.upper()

        # Get or create chat history and memory
        chat_history, is_new_user = get_or_create_chat_history(whatsapp_id)
        conversation_memory = get_or_create_memory(whatsapp_id)

        # Handle language detection and persistence
        stored_language = get_user_language(whatsapp_id)
        current_message_language = detect_language(original_message)

        # If this is a new user or we don't have a language preference stored,
        # set the language based on the current message
        if is_new_user or not stored_language:
            logger.info(
                f"Setting initial language for user {whatsapp_id} to {current_message_language}"
            )
            set_user_language(whatsapp_id, current_message_language)
            language = current_message_language
        else:
            # Use the stored language preference
            language = stored_language

        logger.info(
            f"Using language: {language})"
        )

        # Add user message to history and memory
        chat_history.add_message(HumanMessage(content=original_message))
        conversation_memory.save_context(
            {"input": original_message},
            {"output": ""},  # Will be updated with assistant's response
        )

        # guardrail_context = {
        #     "user_name": user_name,
        #     "chat_history": chat_history.messages,
        #     "language": language,
        # }
        # logger.info(f"This is the guardrail context{guardrail_context}")

        # Try to get a response using guardrails first
        # logger.info(f"Calling guardrails._process_with_guardrails() with input: {original_message}")
        guardrail_response = _process_with_guardrails(original_message, user_name, whatsapp_id, language)

        if guardrail_response:
            logger.info(f"✅ Guardrails matched and returned: {guardrail_response}")

            chat_history.add_message(AIMessage(content=guardrail_response))
            conversation_memory.save_context(
                {"input": original_message}, {"output": guardrail_response}
            )
            return guardrail_response
        else:
            logger.info("🚫 Guardrails found no matching flow, falling back to core logic...")

        # If guardrails didn't provide a response, fall back to the Assistant API
        logger.info("No response from guardrails, checking container query")

        # Check if it's a container-related query
        is_container = is_container_query(message_body_upper)
        logger.info(f"Is container query: {is_container}")

        # If it's a container query, try to process it
        if is_container:
            container_response = process_container_query(
                message_body_upper, whatsapp_id, language, chat_history
            )

            # If we have a container response, add to history and memory
            if container_response:
                chat_history.add_message(AIMessage(content=container_response))
                conversation_memory.save_context(
                    {"input": original_message}, {"output": container_response}
                )
                return container_response

        # Check if it's a company knowledge query
        is_company_info = is_company_knowledge_query(original_message)
        logger.info(f"Is company knowledge query: {is_company_info}")

        if is_company_info:
            company_response = process_company_knowledge_query(
                original_message, language
            )
            if company_response:
                chat_history.add_message(AIMessage(content=company_response))
                conversation_memory.save_context(
                    {"input": original_message}, {"output": company_response}
                )
                return company_response

        # Get conversation context from memory
        memory_variables = conversation_memory.load_memory_variables({})
        chat_context = memory_variables.get("chat_history", "")

        # Log container ID for debugging
        container_id = get_container_context(whatsapp_id)
        logger.info(f"This is the container ID{container_id}")

        # Log guardrail context for debugging
        

        # Get or create thread for the user
        thread_id = get_or_create_thread(whatsapp_id)
        logger.info(f"Using thread ID: {thread_id}")

        # Get response from OpenAI Assistant
        response = get_assistant_response(
            thread_id=thread_id,
            original_message=original_message,
            user_name=user_name,
            language=language,
            chat_context=chat_context,
        )

        # Add to chat history and memory
        chat_history.add_message(AIMessage(content=response))
        conversation_memory.save_context(
            {"input": original_message}, {"output": response}
        )

        return response

    except Exception as e:
        logger.error(f"Error generating response: {e}")
        return "Sorry, an error occurred."

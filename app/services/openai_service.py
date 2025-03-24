import logging
import os
import sys

from dotenv import load_dotenv
from langchain_core.messages import AIMessage, HumanMessage
from openai import OpenAI

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

# Import local services and utilities
from app.services.memory_service import (
    get_or_create_chat_history,
    get_or_create_memory,
    get_user_language,
    set_user_language,
    get_container_context,
)
from app.services.language_service import (
    detect_language,
    is_container_query,
    is_company_knowledge_query,
)
from app.services.container_service import process_container_query
from app.services.company_service import process_company_knowledge_query
from app.services.guardrails_service import GuardrailsService

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# OpenAI Client
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# Initialize guardrails service
guardrails = GuardrailsService()


# Register custom actions for guardrails
def register_guardrail_actions():
    from app.utils.container_knowledge import fetch_dynamic_tracking_info
    from app.utils.company_knowledge import company_knowledge

    actions = {
        "get_container_info": lambda container_id: fetch_dynamic_tracking_info(
            container_id
        ),
        "get_company_info": lambda query: company_knowledge.generate_answer(query),
    }
    guardrails.register_actions(actions)


def generate_response(message_body: str, whatsapp_id: str, user_name: str) -> str:
    """Generate a response using Guardrails with improved context management."""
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
            f"Using language: {language} for response (detected: {current_message_language})"
        )

        # Add user message to history and memory
        chat_history.add_message(HumanMessage(content=original_message))
        conversation_memory.save_context(
            {"input": original_message},
            {"output": ""},  # Will be updated with assistant's response
        )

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

        # Prepare additional context for guardrails
        container_id = get_container_context(whatsapp_id)
        guardrail_context = {
            "user_name": user_name,
            "chat_history": chat_context,
            "language": language,
        }
        logger.info(f"This is the container ID{container_id}")
        logger.info(f"This is the guardrail context{guardrail_context}")
        if container_id:
            guardrail_context["container_id"] = container_id

        # Process the message through guardrails
        logger.info(
            f"Calling guardrails.process_message() with input: {original_message}"
        )
        response = guardrails.process_message(
            message=original_message,
            user_id=whatsapp_id,
            language=language,
            context=guardrail_context,
        )

        logger.info(f"Response from guardrails.process_message(): {response}")

        # If guardrails returned an empty response, use fallback
        if not response or response.strip() == "":
            if language == "ar":
                response = "أنا ويزارد، مساعدك لمحطة سي إم إيه بيروت. كيف يمكنني مساعدتك اليوم؟"
            elif language == "fr":
                response = "Je suis Wizzard, votre assistant pour le terminal CMA Beyrouth. Comment puis-je vous aider aujourd'hui?"
            else:
                response = "I'm Wizzard, your assistant for CMA Beirut Terminal. How can I help you today?"

        # Add assistant response to chat history and memory
        try:
            chat_history.add_message(AIMessage(content=response))
            conversation_memory.save_context(
                {"input": original_message}, {"output": response}
            )
        except Exception as e:
            logger.error(f"Error adding to chat history: {e}")

        return response

    except Exception as e:
        logger.error(f"Error generating response: {e}")
        return "Sorry, an error occurred. Please try again later."


# print(generate_response("Hello", "96170484713", "96170484713"))

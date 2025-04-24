import logging
import os
import sys
from typing import Dict

from langchain_core.chat_history import InMemoryChatMessageHistory
from nemoguardrails.actions.actions import action

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app.services.company_service import process_company_knowledge_query
from app.services.container_service import (
    extract_container_id,
    get_container_context,
    is_container_followup_query,
    process_container_query,
    store_container_context,
)
from app.services.language_service import get_user_language
from app.services.memory_service import get_or_create_chat_history
from app.services.vessel_service import is_vessel_query, process_vessel_query
from app.utils.container_knowledge import validate_container_id


# Configure logging - reduce verbosity
logger = logging.getLogger(__name__)


@action(name="get_container_info")
def get_container_info(
    query: str, whatsapp_id: str = None, language: str = None
) -> Dict[str, str]:
    """
    Guardrails action to process container-related queries.
    Uses the same flow and output as the core chatbot logic.
    """
    query_upper = query.upper()
    chat_history, is_new_user = get_or_create_chat_history(whatsapp_id)
    response = process_container_query(query_upper, whatsapp_id, language, chat_history)
    return response


@action(name="get_vessel_info")
async def get_vessel_info(
    query: str, whatsapp_id: str = None, language: str = None
) -> Dict[str, str]:
    """
    Guardrails action to process vessel schedule queries.
    """
    try:
        # Validate inputs and set defaults if needed
        if not whatsapp_id or whatsapp_id == "$whatsapp_id":
            whatsapp_id = None

        # Ensure we have a language
        if not language or language == "$language":
            if whatsapp_id:
                stored_language = get_user_language(whatsapp_id)
                language = stored_language if stored_language else "en"
            else:
                language = "en"  # Default to English if no language is provided

        # Get chat history if we have a valid whatsapp_id
        chat_history = None
        if whatsapp_id:
            chat_history, _ = get_or_create_chat_history(whatsapp_id)
        else:
            # Create an empty chat history if we don't have a valid whatsapp_id
            chat_history = InMemoryChatMessageHistory()

        # Process the vessel query
        success, response = process_vessel_query(
            message=query,
            whatsapp_id=whatsapp_id,
            language=language,
            chat_history=chat_history,
        )

        if success:
            return {"success": True, "data": response}
        else:
            return {"success": False, "data": response}

    except Exception as e:
        logger.error(f"Error in get_vessel_info: {e}")
        return {
            "success": False,
            "data": "Sorry, I encountered an error while retrieving vessel schedule information. Please try again later.",
        }


@action(name="get_company_info")
async def get_company_info(
    query: str, whatsapp_id: str = None, language: str = None
) -> Dict[str, str]:
    """
    Guardrails action to process company-related queries via the knowledge base.
    """

    try:
        # Ensure we have a language
        if not language or language == "$language":
            if whatsapp_id and whatsapp_id != "$whatsapp_id":
                stored_language = get_user_language(whatsapp_id)
                language = stored_language if stored_language else "en"
            else:
                language = "en"

        # Process the company knowledge query using the same function as in generate_response
        response = process_company_knowledge_query(message=query, language=language)

        if response:
            return {"success": True, "data": response}
        else:
            return {
                "success": False,
                "data": "I couldn't find specific information about your query. Is there something else I can help you with?",
            }

    except Exception as e:
        logger.error(f"Error in get_company_info: {e}")
        return {
            "success": False,
            "data": "Sorry, I encountered an error while retrieving company information. Please try again later.",
        }

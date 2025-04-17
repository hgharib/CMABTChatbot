import logging
from typing import Dict

from langchain_core.chat_history import InMemoryChatMessageHistory
from nemoguardrails.actions.actions import action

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
from app.utils.container_knowledge import validate_container_id

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


@action(name="get_container_info")
async def get_container_info(
    query: str, whatsapp_id: str = None, language: str = None
) -> Dict[str, str]:
    """
    Guardrails action to process container-related queries.
    Uses the same flow and output as the core chatbot logic.
    """
    logger.info(f"[Guardrails] get_container_info triggered with query: {query}")

    try:
        # Validate inputs and set defaults if needed
        if not whatsapp_id or whatsapp_id == "$whatsapp_id":
            logger.warning(
                "[Guardrails] whatsapp_id not provided or is $whatsapp_id placeholder"
            )
            whatsapp_id = None

        # Ensure we have a language
        if not language or language == "$language":
            logger.warning(
                f"[Guardrails] language not provided or is placeholder: {language}"
            )
            if whatsapp_id:
                stored_language = get_user_language(whatsapp_id)
                language = stored_language if stored_language else "en"
            else:
                language = "en"  # Default to English if no language is provided

        logger.info(f"[Guardrails] Using language: {language}")

        # Extract container ID from the current query
        container_id = extract_container_id(query)

        # Check if this is a follow-up question
        is_followup = is_container_followup_query(query)

        # If no container ID in query but it's a follow-up, try to retrieve from context
        if not container_id and is_followup and whatsapp_id:
            container_id = get_container_context(whatsapp_id)
            logger.info(
                f"[Guardrails] Retrieved container ID from context for follow-up: {container_id}"
            )

            # For follow-up questions with a container ID from context
            if container_id:
                logger.info(
                    f"[Guardrails] Handling follow-up question for container: {container_id}"
                )
                # Augment query with container context for better processing
                augmented_query = f"{query} (for container ID: {container_id})"
            else:
                # No container ID available for follow-up
                logger.warning(
                    "[Guardrails] Follow-up question without container context"
                )
                augmented_query = query
        else:
            # Regular query with or without container ID
            augmented_query = query

            # Store container ID for context if present and valid
            if container_id and whatsapp_id and validate_container_id(container_id):
                store_container_context(whatsapp_id, container_id)
                logger.info(
                    f"[Guardrails] Stored container ID: {container_id} for user: {whatsapp_id}"
                )

        # Get chat history if we have a valid whatsapp_id
        chat_history = None
        if whatsapp_id:
            chat_history, _ = get_or_create_chat_history(whatsapp_id)
        else:
            # Create an empty chat history if we don't have a valid whatsapp_id
            chat_history = InMemoryChatMessageHistory()

        # Process the container query
        response = process_container_query(
            message=augmented_query,
            whatsapp_id=whatsapp_id,
            language=language,
            chat_history=chat_history,
        )

        if response:
            logger.info(
                f"[Guardrails] Container query processed successfully: {response[:50]}..."
            )
            return {"success": True, "data": response}
        else:
            logger.warning("[Guardrails] Container query returned empty response")
            return {
                "success": False,
                "data": "I couldn't retrieve information for this container. Please verify the container ID and try again.",
            }

    except Exception as e:
        logger.error(f"[Guardrails] Error in get_container_info: {e}")
        return {
            "success": False,
            "data": "Sorry, I encountered an error while retrieving container information. Please try again later.",
        }


@action(name="get_company_info")
async def get_company_info(
    query: str, whatsapp_id: str = None, language: str = None
) -> Dict[str, str]:
    """
    Guardrails action to process company-related queries via the knowledge base.
    """
    logger.info(f"[Guardrails] get_company_info triggered with query: {query}")

    try:
        # Ensure we have a language
        if not language or language == "$language":
            if whatsapp_id and whatsapp_id != "$whatsapp_id":
                stored_language = get_user_language(whatsapp_id)
                language = stored_language if stored_language else "en"
            else:
                language = "en"

        logger.info(f"[Guardrails] Using language: {language}")

        # Process the company knowledge query using the same function as in generate_response
        response = process_company_knowledge_query(message=query, language=language)

        if response:
            logger.info(
                f"[Guardrails] Company knowledge query processed successfully: {response[:50]}..."
            )
            return {"success": True, "data": response}
        else:
            logger.warning(
                "[Guardrails] Company knowledge query returned empty response"
            )
            return {
                "success": False,
                "data": "I couldn't find specific information about your query. Is there something else I can help you with?",
            }

    except Exception as e:
        logger.error(f"[Guardrails] Error in get_company_info: {e}")
        return {
            "success": False,
            "data": "Sorry, I encountered an error while retrieving company information. Please try again later.",
        }

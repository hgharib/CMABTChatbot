import logging
from typing import Any, Dict

from app.services.company_service import process_company_knowledge_query
from app.services.container_service import process_container_query

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def get_container_info(container_id: str) -> Dict[str, Any]:
    """
    Action to retrieve container information.
    This will be registered with the guardrails system.
    """
    logger.info(f"Guardrails action: get_container_info called with ID: {container_id}")

    try:
        container_info = process_container_query(container_id)
        return {"success": True, "data": container_info}
    except Exception as e:
        logger.error(f"Error fetching container info: {e}")
        return {"success": False, "error": str(e)}


def get_company_info(query: str) -> Dict[str, Any]:
    """
    Action to retrieve company information.
    This will be registered with the guardrails system.
    """
    logger.info(f"Guardrails action: get_company_info called with query: {query}")

    try:
        company_info = process_company_knowledge_query(query)
        return {"success": True, "data": company_info}
    except Exception as e:
        logger.error(f"Error fetching company info: {e}")
        return {"success": False, "error": str(e)}

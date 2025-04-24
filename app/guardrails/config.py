import logging


logger = logging.getLogger(__name__)


def init(config=None):
    """
    Initialize the guardrails configuration.
    This function is automatically called by NeMo Guardrails.
    """

    # Import the custom actions - don't register them here as they use the @action decorator
    # which automatically registers them with the ActionRegistry
    # This is done in run.py when the app starts
    from app.guardrails.actions import (
        get_container_info,
        get_company_info,
        get_vessel_info,
    )

    # Log initialization
    logger.info("Guardrails initialization completed")

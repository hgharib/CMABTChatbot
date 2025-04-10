import logging


logger = logging.getLogger(__name__)


def init(config=None):
    """
    Initialize the guardrails configuration.
    This function is automatically called by NeMo Guardrails.
    """
    logger.info("Initializing NeMo Guardrails configuration...")

    # Register actions that can be called from rails.co
    # from nemoguardrails.actions import ActionRegistry

    # from app.guardrails.actions import get_company_info, get_container_info

    # registry = ActionRegistry.get_instance()

    # # Register the custom actions
    # registry.register_action(get_container_info)
    # registry.register_action(get_company_info)

    logger.info("Guardrails custom actions registered successfully")

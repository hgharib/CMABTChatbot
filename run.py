import logging
import os

from dotenv import load_dotenv

from app import create_app
from app.services.guardrails_service import initialize_guardrails

# Load environment variables
load_dotenv()

# Create the application instance
app = create_app()

if __name__ == "__main__":
    # Set up logging
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )
    logger = logging.getLogger(__name__)
    logger.info("Flask app started")

    # Initialize NeMo Guardrails
    guardrails_initialized = initialize_guardrails()
    if guardrails_initialized:
        logger.info("NeMo Guardrails initialized")

        # Register custom actions
        from app.guardrails.actions import get_company_info, get_container_info
        from app.services.guardrails_service import rails

        logger.info("Registered action: get_container_info")
        logger.info("Registered action: get_company_info")
        logger.info("Guardrail actions registered")
    else:
        logger.warning(
            "NeMo Guardrails initialization failed - falling back to Assistant API only"
        )

    # Log the usage of improved memory and context management
    # logger.info(
    #     "Using ConversationSummaryBufferMemory for improved conversation handling"
    # )
    # logger.info("Language persistence and container context tracking enabled")

    # Run the app
    port = int(os.getenv("PORT", 8000))
    app.run(host="0.0.0.0", port=port)

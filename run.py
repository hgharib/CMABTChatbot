# Main application entry point
import logging
import os
import sys
from dotenv import load_dotenv

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app import create_app
from app.services.guardrails_service import GuardrailsService
from app.services.openai_service import register_guardrail_actions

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

    # Initialize guardrails
    guardrails = GuardrailsService()
    logger.info("NeMo Guardrails initialized")

    # Register custom actions for guardrails
    register_guardrail_actions()
    logger.info("Guardrail actions registered")

    # Log the usage of improved memory and context management
    logger.info(
        "Using ConversationSummaryBufferMemory for improved conversation handling"
    )
    logger.info("Language persistence and container context tracking enabled")

    # Run the app
    port = int(os.getenv("PORT", 8000))
    app.run(host="0.0.0.0", port=port)

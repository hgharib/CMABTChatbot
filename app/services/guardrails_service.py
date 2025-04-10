import asyncio
import logging
import os

from dotenv import load_dotenv
from nemoguardrails import LLMRails, RailsConfig

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Guardrails configuration
GUARDRAILS_CONFIG_DIR = os.path.join(
    os.path.dirname(os.path.dirname(__file__)), "guardrails"
)
rails_config = None
rails = None


def initialize_guardrails():
    """Initialize the NeMo Guardrails configuration and rails."""
    global rails_config, rails

    try:
        # Check if guardrails directory exists
        if not os.path.exists(GUARDRAILS_CONFIG_DIR):
            logger.error(
                f"Guardrails configuration directory not found: {GUARDRAILS_CONFIG_DIR}"
            )
            return False

        logger.info(f"Loading guardrails configuration from: {GUARDRAILS_CONFIG_DIR}")

        # Load configuration
        rails_config = RailsConfig.from_path(GUARDRAILS_CONFIG_DIR)

        # Initialize rails
        rails = LLMRails(rails_config)

        # logger.info(f"rails log{rails}")
        logger.info("✅ NeMo Guardrails initialized.")
        return True
    except Exception as e:
        logger.error(f"❌ Failed to initialize Guardrails: {e}")
        return False


def _process_with_guardrails(message: str):
    """Process a message using NeMo Guardrails synchronously."""
    global rails

    if not rails:
        success = initialize_guardrails()
        if not success:
            logger.error("❌ Failed to initialize Guardrails")
            return None

    logger.info(f"🛠 Running Guardrails for: '{message}' (sync mode)")

    try:
        response = rails.generate(messages=[{"role": "user", "content": message}])

        if isinstance(response, dict):
            content = response.get("content", "").strip()
            logger.info(f"🧠 Guardrails returned: '{content}'")
            return content if content else None

        logger.warning(f"⚠ Unexpected Guardrails response format: {type(response)}")
        return None

    except Exception as e:
        logger.error(f"⚠ Error in Guardrails (sync) generate: {e}")
        return None


def process_message(message: str, language: str = "en") -> str:
    """
    Process a message using NeMo Guardrails.
    Falls back to direct pattern matching if guardrails fails.
    """
    try:
        logger.info(f"📨 Processing user message: {message}")

        # Create an event loop if we're not in one already
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            # If there is no current event loop, create a new one
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)

        # Run the async method in the event loop
        guardrails_response = _process_with_guardrails(message)

        if guardrails_response:
            return guardrails_response

        # Default fallback response
        logger.info("🚫 Guardrails did not produce a response, using default response")
        return "I'm sorry, i don't have an answer for that!"

    except Exception as e:
        logger.error(f"❌ Unexpected error in process_message: {e}")
        return "I'm sorry, I'm having trouble processing your request right now."

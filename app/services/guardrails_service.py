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

        logger.info("✅ NeMo Guardrails initialized.")
        return True
    except Exception as e:
        logger.error(f"❌ Failed to initialize Guardrails: {e}")
        return False


def clean_guardrail_response(raw_response: str) -> str:
    """
    Remove any debug/meta lines like 'User intent:', 'Bot intent:', or 'Bot message:'.
    Only keep the final assistant reply.
    """
    if not raw_response:
        return ""

    lines = raw_response.strip().splitlines()
    # Filter out any lines that start with intent markers
    filtered_lines = [
        line
        for line in lines
        if not line.lower().startswith(("user intent", "bot intent", "bot message"))
    ]

    # If Bot message is included, extract from there
    for line in lines:
        if "bot message" in line.lower():
            return line.split(":", 1)[-1].strip()

    return "\n".join(filtered_lines).strip()


def _process_with_guardrails(
    message: str, name: str = "", whatsapp_id: str = "", language: str = ""
):
    global rails

    if not rails:
        success = initialize_guardrails()
        if not success:
            logger.error("❌ Failed to initialize Guardrails")
            return None

    try:
        # Normalize name to avoid None values
        if name is None:
            name = ""

        # Set context variables explicitly
        context_vars = {
            "name": name,
            "whatsapp_id": whatsapp_id,
            "language": language,
            "last_user_message": message,
        }

        # Remove empty values
        context_vars = {k: v for k, v in context_vars.items() if v}

        logger.info(f"🛠️ Running Guardrails with context vars: {context_vars}")

        # Include context variables in a system message for the guardrails
        messages = [
            {"role": "context", "content": context_vars},
            {"role": "user", "content": message},
        ]

        # Use the synchronous generate method as requested
        response = rails.generate(messages=messages)
        logger.info(f"This is the response from the rails: {response}")

        # Process the response based on its type
        if isinstance(response, dict):
            content = response.get("content", "").strip()
            logger.info(f"🧠 Guardrails returned: '{content}'")
            return clean_guardrail_response(content) if content else None
        elif isinstance(response, str):
            logger.info(f"🧠 Guardrails returned string: '{response}'")
            return response.strip() if response else None

        logger.warning(f"⚠️ Unexpected Guardrails response format: {type(response)}")
        return None

    except Exception as e:
        logger.error(f"⚠️ Error in Guardrails generate: {e}")
        return None


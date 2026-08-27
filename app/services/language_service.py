import logging
import re
from datetime import datetime
from typing import Optional

from dotenv import load_dotenv

from app.services.llm_provider import chat_complete, get_provider

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


# Store user's preferred language
user_languages = {}  # Store user's preferred language

SUPPORTED_LANGUAGES = ("en", "ar", "fr")

# Arabic script is unambiguous, so detect it locally instead of asking a model.
# This also avoids a real misclassification: smaller models answer "fr" for
# Arabic text that happens to mention France, because they read the topic
# rather than the script.
ARABIC_PATTERN = re.compile(
    r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]"
)


def get_user_language(whatsapp_id: str) -> Optional[str]:
    """Get stored user language preference."""
    return user_languages.get(whatsapp_id, None)


def set_user_language(whatsapp_id: str, language: str) -> None:
    """Set user language preference."""
    user_languages[whatsapp_id] = language
    # Update activity timestamp
    from app.services.memory_service import last_activity

    last_activity[whatsapp_id] = datetime.now()


def detect_language(text: str) -> str:
    """Detect whether the message is written in English, Arabic, or French."""
    if text and ARABIC_PATTERN.search(text):
        return "ar"

    try:
        detected_language = chat_complete(
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You identify the language a message is WRITTEN IN. "
                        "Reply with exactly one code and nothing else: en, fr, or ar. "
                        "Judge only the language of the words themselves, never the "
                        "subject matter. A message written in English that mentions "
                        "France or Paris is still en. If unsure, reply en."
                    ),
                },
                {"role": "user", "content": text},
            ],
            size="small",
            provider=get_provider(),
            max_tokens=5,
            temperature=0,
        ).strip().lower()

        if detected_language not in SUPPORTED_LANGUAGES:
            return "en"
        return detected_language

    except Exception as e:
        logger.error(f"Error detecting language: {e}")
        return "en"  # Default to English if detection fails

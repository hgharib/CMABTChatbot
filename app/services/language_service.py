import logging
import os
from typing import Optional
from datetime import datetime
from dotenv import load_dotenv
from openai import OpenAI

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# OpenAI Client
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# Store user's preferred language
user_languages = {}  # Store user's preferred language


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
    """Detect the language of the input text using OpenAI."""
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {
                    "role": "system",
                    "content": "Return only the ISO language code (en, ar, fr) without explanation. Only respond with one of these three languages. Default to en if you're not sure.",
                },
                {"role": "user", "content": text},
            ],
            max_tokens=5,
        )
        detected_language = response.choices[0].message.content.strip().lower()
        return detected_language
    except Exception as e:
        logger.error(f"Error detecting language: {e}")
        return "en"  # Default to English if detection fails

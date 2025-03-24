import logging
import os

from openai import OpenAI
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logger = logging.getLogger(__name__)

# OpenAI Client
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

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

def is_container_query(message: str) -> bool:
    """Determine if the message is asking about container information."""
    # Import here to avoid circular imports
    from app.utils.container_knowledge import extract_container_id
    
    # First, check if there's a container ID pattern in the message
    container_id = extract_container_id(message)
    if container_id:
        logger.info(f"Message contains container ID: {container_id}")
        return True

    # If no container ID, use AI to classify the intent
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",  # Using mini for faster classification
            messages=[
                {
                    "role": "system",
                    "content": """
                    You're a classifier. Return only 'yes' or 'no'.
                    
                    Determine if the message is asking about:
                    1. Container tracking, status, or location
                    2. Any follow-up questions about a container previously mentioned
                    3. Any query containing "it" that in context is referring to a shipping container
                    4. Questions about container discharge, loading, position, status, fullness, or emptiness
                    5. Questions about FCL or LCL (full/less container load)
                    
                    Return 'yes' for any message that seems to be about a specific container, even if the container ID isn't mentioned directly.
                    """,
                },
                {"role": "user", "content": message},
            ],
            max_tokens=5,
        )
        result = response.choices[0].message.content.strip().lower()
        logger.info(f"AI classification of container query: {result}")
        return result == "yes"
    except Exception as e:
        logger.error(f"Error classifying query: {e}")
        return False

def is_company_knowledge_query(message: str) -> bool:
    """Determine if the message is asking about company information."""
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",  # Using mini for faster classification
            messages=[
                {
                    "role": "system",
                    "content": "You're a classifier. Return only 'yes' or 'no'. Determine if the message is asking about company information, policies, procedures, services, documents, facilities, terminal area, contacts, location, hours of operation, or general information that might be found in a company knowledge base.",
                },
                {"role": "user", "content": message},
            ],
            max_tokens=5,
        )
        result = response.choices[0].message.content.strip().lower()
        logger.info(f"AI classification of company knowledge query: {result}")
        return result == "yes"
    except Exception as e:
        logger.error(f"Error classifying company query: {e}")
        return False

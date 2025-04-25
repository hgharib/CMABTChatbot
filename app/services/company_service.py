import logging
import os
import sys

from dotenv import load_dotenv

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app.utils.classification_utils import normalize_yes
from app.utils.company_knowledge import company_knowledge

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def is_company_knowledge_query(message: str) -> bool:
    """Determine if the message is asking about company information."""
    from app.services.openai_service import client

    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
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
        # logger.info(f"AI classification of company knowledge query: {result}")
        return normalize_yes(result)
    except Exception as e:
        logger.error(f"Error classifying company query: {e}")
        return False


def process_company_knowledge_query(message: str, language: str) -> str:
    """Process a company knowledge query and generate a response in the correct language."""
    try:
        # Generate the raw answer from company knowledge
        raw_answer = company_knowledge.generate_answer(message)

        # If the answer is too general or not found, return empty to let the LLM handle it
        if (
            "I don't have" in raw_answer
            or "I don't know" in raw_answer
            or "I'm sorry" in raw_answer
        ):
            return ""

        # Ensure the answer is in the correct language
        from app.services.openai_service import client

        response = client.chat.completions.create(
            model="gpt-4o",  # Using full model for better translation quality
            messages=[
                {
                    "role": "system",
                    "content": f"""
                    You are translating company information to the user's language.
                    IMPORTANT: You MUST respond ONLY in this language: {language}.
                    Translate the following response to {language} if it's not already in that language,
                    and maintain all the factual information.
                    """,
                },
                {"role": "user", "content": raw_answer},
            ],
        )

        formatted_answer = response.choices[0].message.content
        return formatted_answer

    except Exception as e:
        logger.error(f"Error processing company knowledge query: {e}")
        return ""

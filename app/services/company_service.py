import logging
import os

from openai import OpenAI
from dotenv import load_dotenv

# Import the company knowledge utilities
from app.utils.company_knowledge import company_knowledge

# Load environment variables
load_dotenv()

# Configure logging
logger = logging.getLogger(__name__)

# OpenAI Client
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

def process_company_knowledge_query(message: str, language: str) -> str:
    """Process a company knowledge query and generate a response in the correct language."""
    try:
        logger.info(f"Processing company knowledge query: {message}")

        # Generate the raw answer from company knowledge
        raw_answer = company_knowledge.generate_answer(message)

        # If the answer is too general or not found, return empty to let the assistant handle it
        if (
            "I don't have" in raw_answer
            or "I don't know" in raw_answer
            or "I'm sorry" in raw_answer
        ):
            logger.info(
                "Company knowledge didn't have specific answer, deferring to assistant"
            )
            return ""

        # Ensure the answer is in the correct language
        response = client.chat.completions.create(
            model="gpt-4o",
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
        logger.info(f"Company knowledge answer: {formatted_answer}")
        return formatted_answer

    except Exception as e:
        logger.error(f"Error processing company knowledge query: {e}")
        return ""  # Return empty string to let the assistant handle it

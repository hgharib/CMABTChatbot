import json
import logging
import os
import re
import sys
from typing import Any, Dict, Optional
import xmltodict
import requests
from dotenv import load_dotenv
from langchain.output_parsers import ResponseSchema, StructuredOutputParser
from langchain.prompts import PromptTemplate

from langchain_openai import ChatOpenAI


sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


# Regular expression for container ID validation
CONTAINER_ID_PATTERN = r"[A-Za-z]{4}\d{7}"


def validate_container_id(container_id: str) -> bool:
    """Validate container ID format."""
    # Always convert to uppercase before validation
    container_id = container_id.upper()
    return bool(
        re.match(r"^[A-Z]{4}\d{7}$", container_id)
    )  # Full string match for validation


def fetch_dynamic_tracking_info(container_id: str) -> Dict[str, Any]:
    """
    Fetches container tracking data from the API and returns it in a structured format.

    Parameters:
      container_id (str): The unique identifier of the container.

    Returns:
      dict: A dictionary containing tracking details or an error message.
    """
    # Always ensure container ID is uppercase
    container_id = container_id.upper()

    API_BASE_URL = os.getenv("TRACKING_API_URL")
    if not API_BASE_URL:
        return {"error": "Tracking API URL is not configured properly."}

    client_id = os.getenv("CF_CLIENT_ID")
    client_secret = os.getenv("CF_CLIENT_SECRET")
    db_user = os.getenv("DB_USERNAME")
    db_pass = os.getenv("DB_PASSWORD")

    if not all([client_id, client_secret, db_user, db_pass]):
        return {"error": "Tracking API credentials are not configured properly."}

    try:
        if not validate_container_id(container_id):
            return {"error": "Invalid container ID format. Must be ABCD1234567."}

        full_url = f"{API_BASE_URL}&PARM_Container={container_id}"

        headers = {
            "CF-Access-Client-Id": client_id,
            "CF-Access-Client-Secret": client_secret,
        }

        response = requests.get(
            full_url, headers=headers, auth=(db_user, db_pass), timeout=20
        )
        response.raise_for_status()
        json_data = xmltodict.parse(response.text)

        if response.status_code == 200:
            logging.info(json_data)
            return json_data

        elif response.status_code == 404:
            return {"error": "Container not found. Please check the ID and try again."}
        else:
            logger.error(f"API error: {response.status_code} - {response.text}")
            return {
                "error": f"Error retrieving container data. Status code: {response.status_code}"
            }

    except Exception as e:
        logger.error(f"Error fetching container data: {e}")
        return {
            "error": "Error connecting to the container database. Please try again later."
        }


def get_container_response(container_id: str, language: str = "en") -> str:
    """Get formatted container information."""
    # Always ensure container ID is uppercase
    container_id = container_id.upper()

    try:
        # Define the expected output format
        response_schemas = [
            ResponseSchema(name="container_id", description="The ID of the container"),
            ResponseSchema(
                name="status", description="Current status of the container"
            ),
            ResponseSchema(
                name="location", description="Current location of the container"
            ),
            ResponseSchema(name="arrival_date", description="Expected arrival date"),
            ResponseSchema(name="departure_date", description="Departure date"),
            ResponseSchema(
                name="contents", description="Brief description of container contents"
            ),
            ResponseSchema(
                name="human_readable_summary",
                description="A concise, user-friendly summary of the container information",
            ),
        ]

        # Create the parser
        output_parser = StructuredOutputParser.from_response_schemas(response_schemas)
        format_instructions = output_parser.get_format_instructions()

        # Fetch raw container data
        container_data = fetch_dynamic_tracking_info(container_id)

        if "error" in container_data:
            return container_data["error"]

        # Define template based on language with explicit language instruction
        if language.lower() in ["ar", "arabic"]:
            template = """
            أنت مساعد لشركة شحن. تم تزويدك ببيانات حول حاوية الشحن.
            
            بيانات الحاوية:
            {container_data}
            
            قم بإنشاء رد منظم مع معلومات مفيدة للعميل.
            
            IMPORTANT: You MUST respond in Arabic only.
            
            {format_instructions}
            """
        elif language.lower() in ["fr", "french"]:
            template = """
            Vous êtes un assistant pour une compagnie d'expédition. Des données relatives à un conteneur d'expédition vous ont été fournies.
            
            Données du conteneur:
            {container_data}
            
            Créez une réponse structurée avec des informations utiles pour le client.
            
            IMPORTANT: You MUST respond in French only.
            
            {format_instructions}
            """
        else:
            template = """
            You are a shipping company assistant. You have been provided with data about a shipping container.
            
            Container data:
            {container_data}
            
            Create a structured response with useful information for the customer.
            
            IMPORTANT: You MUST respond in English only.
            
            {format_instructions}
            """

        # Create the prompt
        prompt = PromptTemplate(
            template=template,
            input_variables=["container_data"],
            partial_variables={"format_instructions": format_instructions},
        )

        # Format the prompt
        formatted_prompt = prompt.format(
            container_data=json.dumps(container_data, ensure_ascii=False)
        )

        # Send to LLM
        llm = ChatOpenAI(model_name="gpt-4o", temperature=0)
        response = llm.invoke(formatted_prompt)

        # Parse the output
        structured_output = output_parser.parse(response.content)

        # Return the human-readable summary
        return structured_output.get(
            "human_readable_summary", "Container information processed successfully."
        )

    except Exception as e:
        logger.error(f"Error generating container response: {e}")
        return "I'm sorry, I couldn't process the container information at this time."


def extract_container_id(message: str) -> Optional[str]:
    """Extract container ID from message if present."""
    # Always convert message to uppercase for consistent matching
    message_upper = message.upper()
    # Use search instead of match to find the pattern anywhere in the message
    match = re.search(CONTAINER_ID_PATTERN, message_upper)
    logger.info(f"Attempting to extract container ID from: {message}")
    if match:
        container_id = match.group(0)  # Already in uppercase from message_upper
        logger.info(f"Container ID extracted: {container_id}")
        return container_id
    logger.info("No container ID found in message")
    return None

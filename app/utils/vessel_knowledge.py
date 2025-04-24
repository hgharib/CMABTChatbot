import logging
import os
from typing import Any, Dict

import requests
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logger = logging.getLogger(__name__)


def fetch_vessel_schedule_info() -> Dict[str, Any]:
    """
    Fetches the full vessel schedule data from the Vessel API and returns it in a structured format.

    Returns:
      dict: A dictionary containing the vessel schedule details or an error message.
    """
    API_BASE_URL = os.getenv("VESSEL_API_URL")
    if not API_BASE_URL:
        return {"error": "Vessel API URL is not configured properly."}

    client_id = os.getenv("CF_CLIENT_ID")
    client_secret = os.getenv("CF_CLIENT_SECRET")

    if not all([client_id, client_secret]):
        return {"error": "Vessel API credentials are not configured properly."}

    try:
        headers = {
            "CF-Access-Client-Id": client_id,
            "CF-Access-Client-Secret": client_secret,
        }

        response = requests.get(API_BASE_URL, headers=headers, timeout=20)
        response.raise_for_status()

        json_data = response.json()

        if response.status_code == 200:
            return json_data
        elif response.status_code == 404:
            return {
                "error": "Vessel schedule not found. Please check the API response."
            }
        else:
            logger.error(f"API error: {response.status_code} - {response.text}")
            return {
                "error": f"Error retrieving vessel schedule data. Status code: {response.status_code}"
            }

    except Exception as e:
        logger.error(f"Error fetching vessel schedule data: {e}")
        return {
            "error": "Error connecting to the vessel schedule database. Please try again later."
        }

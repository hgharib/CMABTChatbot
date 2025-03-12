import logging
import os
import re
import shelve
import sys

import requests
import xmltodict
from dotenv import load_dotenv

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app.utils.company_knowledge import get_general_answer
from app.utils.conversation_chain import TrackingInfo, get_container_response

load_dotenv()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")


def check_if_thread_exists(wa_id):
    with shelve.open("threads_db") as threads_shelf:
        return threads_shelf.get(wa_id, None)


def store_thread(wa_id, thread_id):
    with shelve.open("threads_db", writeback=True) as threads_shelf:
        threads_shelf[wa_id] = thread_id


def fetch_dynamic_tracking_info(container_id: str) -> dict:
    """
    Retrieves container tracking data from the external API using authentication.
    Converts the XML response into a Python dictionary and maps it to TrackingInfo schema.

    Parameters:
      container_id (str): The unique identifier of the container.

    Returns:
      dict: A dictionary containing tracking details or an error message.
    """
    base_url = os.getenv("TRACKING_API_URL")
    if not base_url:
        return {"error": "Tracking API URL is not configured properly."}

    client_id = os.getenv("CF_CLIENT_ID")
    client_secret = os.getenv("CF_CLIENT_SECRET")
    db_user = os.getenv("DB_USERNAME")
    db_pass = os.getenv("DB_PASSWORD")

    if not all([client_id, client_secret, db_user, db_pass]):
        return {"error": "Tracking API credentials are not configured properly."}

    full_url = f"{base_url}&PARM_Container={container_id}"

    headers = {
        "CF-Access-Client-Id": client_id,
        "CF-Access-Client-Secret": client_secret,
    }

    try:
        response = requests.get(
            full_url, headers=headers, auth=(db_user, db_pass), timeout=20
        )
        response.raise_for_status()
        json_data = xmltodict.parse(response.text)

        # Extract necessary fields
        if (
            "query-response" not in json_data
            or "data-table" not in json_data["query-response"]
        ):
            return {"error": "Invalid API response format"}

        data_table = json_data["query-response"]["data-table"]
        rows = data_table.get("rows", {}).get("row", [])

        if isinstance(rows, dict):  # Convert single entry to list
            rows = [rows]

        movements = []
        container_size = None  # ✅ Extract container size

        for row in rows:
            if "field" in row and len(row["field"]) >= 7:
                movements.append(
                    {
                        "time_completed": row["field"][0],
                        "unit_category": row["field"][1],
                        "move_kind": row["field"][2],
                        "unit_status": row["field"][3],
                        "from_position": row["field"][5],
                        "to_position": row["field"][6],
                    }
                )
            if "field" in row and len(row["field"]) >= 12:
                container_size = row["field"][11]  # ✅ Extract "Unit Type Length"

        # Organize into TrackingInfo schema
        structured_data = TrackingInfo(
            container_id=container_id,
            movements=movements,
            latest_movement=movements[-1] if movements else {},
            earliest_movement=movements[0] if movements else {},
            current_status=movements[-1]["unit_status"] if movements else "Unknown",
            container_size=container_size  # ✅ Now included
        )

        return structured_data.model_dump()  # ✅ Keep Pydantic model for consistency

    except requests.exceptions.Timeout:
        return {"error": "The request to the tracking API timed out."}

    except requests.exceptions.HTTPError as http_err:
        return {"error": f"HTTP error: {http_err}"}

    except requests.exceptions.RequestException as req_err:
        return {"error": f"Request failed: {req_err}"}



def generate_response(message_body, wa_id, name, memory):
    """
    Generates a response based on the user's query, checking stored tracking info first.

    Parameters:
      user_query (str): The user's message.
      wa_id (str): WhatsApp ID of the user.
      name (str): Name of the user.
      memory (InMemoryChatMessageHistory): Chat history storage.

    Returns:
      str: AI-generated response.
    """
    
    logging.info(
        f"Generating response for {name} (wa_id: {wa_id}) with message: {message_body}"
    )

    pattern = r"([A-Z]{4}\d{7})"
    match = re.search(pattern, message_body.upper())

    if match:
        container_id = match.group(1)
        logging.info(f"Extracted container id: {container_id}")
        tracking_info = fetch_dynamic_tracking_info(container_id)
        response = get_container_response(message_body, tracking_info, memory)
    else:
        # ✅ Check memory for container info
        stored_data = {"chat_history": memory.messages}
        if "container_info" in stored_data:
            response = get_container_response(
                message_body, stored_data["container_info"], memory
            )
        else:
            response = get_general_answer(message_body)

    return response


# def generate_response(message_body, wa_id, name):
#     logging.info(
#         f"Generating response for {name} (wa_id: {wa_id}) with message: {message_body}"
#     )

#     # # Pre-process the message (e.g., remove polite tokens)
#     # processed_message = pre_process(message_body)

#     pattern = r"([A-Z]{4}\d{7})"
#     match = re.search(pattern, message_body.upper())

#     if match:
#         container_id = match.group(1)
#         logging.info(f"Extracted container id: {container_id}")
#         tracking_info = fetch_dynamic_tracking_info(container_id)
#         logging.info(f"Tracking info: {tracking_info}")
#         # Use the container-specific chain.
#         response = get_container_response(message_body, tracking_info)
#     else:
#         logging.info("No valid container id found. Using general chain for response.")
#         # Use the merged general response that integrates PDF context and persona.
#         response = get_general_answer(message_body)

#     logging.info(f"Generated response: {response}")
#     return response

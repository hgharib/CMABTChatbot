import json
import logging
import os
import re
import shelve
import sys
from datetime import datetime

import requests
import xmltodict
from dotenv import load_dotenv

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app.utils.casual_helpers import check_casual, pre_process
from app.utils.company_knowledge import get_general_answer
from app.utils.conversation_chain import get_container_response

load_dotenv()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_ASSISTANT_ID = os.getenv("OPENAI_ASSISTANT_ID")


def check_if_thread_exists(wa_id):
    with shelve.open("threads_db") as threads_shelf:
        return threads_shelf.get(wa_id, None)


def store_thread(wa_id, thread_id):
    with shelve.open("threads_db", writeback=True) as threads_shelf:
        threads_shelf[wa_id] = thread_id


def fetch_dynamic_tracking_info(container_id: str) -> str:
    """
    Retrieves container tracking data from the external API using authentication.
    Converts the XML response into a Python dictionary, extracts the latest tracking record,
    and returns a formatted message with key details.

    Parameters:
      container_id (str): The unique identifier of the container.

    Returns:
      str: A formatted response with tracking details or a message indicating no info is available.
    """
    base_url = os.getenv("TRACKING_API_URL")
    if not base_url:
        return "Tracking API URL is not configured properly."

    client_id = os.getenv("CF_CLIENT_ID")
    client_secret = os.getenv("CF_CLIENT_SECRET")
    db_user = os.getenv("DB_USERNAME")
    db_pass = os.getenv("DB_PASSWORD")

    if not all([client_id, client_secret, db_user, db_pass]):
        return "Tracking API credentials are not configured properly."

    full_url = f"{base_url}&PARM_Container={container_id}"

    headers = {
        "CF-Access-Client-Id": client_id,
        "CF-Access-Client-Secret": client_secret,
    }

    try:
        # Make the request with timeout
        response = requests.get(
            full_url, headers=headers, auth=(db_user, db_pass), timeout=20
        )

        # Check for HTTP success
        response.raise_for_status()

        try:
            # Convert XML response to a Python dictionary
            json_data = xmltodict.parse(response.text)

            # Debugging: Print API Response
            print("API Response:", json.dumps(json_data, indent=4))

            # Extract relevant data
            try:
                rows = json_data["query-response"]["data-table"]["rows"]["row"]
                if not isinstance(rows, list):
                    rows = [rows]  # Ensure it's a list even if one entry exists
            except KeyError:
                return f"No tracking information found for container {container_id}."

            # Helper function to parse time
            def parse_time(time_str):
                try:
                    return datetime.strptime(time_str, "%d-%m-%Y %H:%M")
                except ValueError:
                    return None

            # Find the latest tracking record
            latest_record = None
            latest_time = None
            for row in rows:
                fields = row["field"]
                time_str = fields[0]  # Assuming first field is the timestamp
                current_time = parse_time(time_str)
                if current_time and (latest_time is None or current_time > latest_time):
                    latest_time = current_time
                    latest_record = fields

            if not latest_record:
                return f"No recent tracking updates found for container {container_id}."

            # Extract relevant details
            time_completed = latest_record[0] if len(latest_record) > 0 else "N/A"
            move_kind = latest_record[2] if len(latest_record) > 2 else "Unknown"
            unit_status = latest_record[3] if len(latest_record) > 3 else "Unknown"
            from_position = latest_record[5] if len(latest_record) > 5 else "Unknown"
            to_position = latest_record[6] if len(latest_record) > 6 else "Unknown"
            unit_type_length = (
                latest_record[11] if len(latest_record) > 11 else "Unknown"
            )

            # Form the response message
            response_message = (
                f"The container {container_id} was last moved on {time_completed} from position {from_position} "
                f"to position {to_position}. The move type was '{move_kind}' and its current status is '{unit_status}'."
            )
            details_message = (
                f" Additionally, the container's length is {unit_type_length}."
            )

            return response_message + details_message

        except json.JSONDecodeError:
            print("Error: Response is not in JSON format.")
            print("Raw Response:", response.text)
            return "Error: Failed to parse the response."

    except requests.exceptions.Timeout:
        print("Error: Request timed out.")
        return "Error: The request to the tracking API timed out."

    except requests.exceptions.HTTPError as http_err:
        print(f"HTTP error occurred: {http_err}")
        return f"HTTP error: {http_err}"

    except requests.exceptions.RequestException as req_err:
        print(f"Request Failed: {req_err}")
        return "Request failed. Please check the tracking API."


def generate_response(message_body, wa_id, name):
    logging.info(
        f"Generating response for {name} (wa_id: {wa_id}) with message: {message_body}"
    )

    # Pre-process the message (e.g., remove polite tokens)
    processed_message = pre_process(message_body)

    # # Check if the processed message is casual
    # is_casual, category, casual_resp = check_casual(processed_message)
    # if is_casual:
    #     logging.info(
    #         f"Detected casual query in category '{category}'. Responding with a casual response."
    #     )
    #     return casual_resp

    # Define a regex pattern for container IDs (4 letters followed by 7 digits)
    pattern = r"([A-Z]{4}\d{7})"
    match = re.search(pattern, processed_message.upper())

    if match:
        container_id = match.group(1)
        logging.info(f"Extracted container id: {container_id}")
        tracking_info = fetch_dynamic_tracking_info(container_id)
        logging.info(f"Tracking info: {tracking_info}")
        # Use the container-specific chain.
        response = get_container_response(message_body, tracking_info)
    else:
        logging.info("No valid container id found. Using general chain for response.")
        # Use the merged general response that integrates PDF context and persona.
        response = get_general_answer(message_body)

    logging.info(f"Generated response: {response}")
    return response

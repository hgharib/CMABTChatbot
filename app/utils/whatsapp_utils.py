
import json
import logging
import re
import sys
import os
import requests
from flask import current_app
from concurrent.futures import ThreadPoolExecutor

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app.services.openai_service import generate_response

# Thread pool for parallel operations
executor = ThreadPoolExecutor(max_workers=4)

def log_http_response(response):
    """Log HTTP response details only for non-200 status codes"""
    if response.status_code != 200:
        logging.info(f"Status: {response.status_code}")
        logging.info(f"Content-type: {response.headers.get('content-type')}")
        logging.info(f"Body: {response.text}")


def get_text_message_input(recipient, text):
    """Create message payload for WhatsApp text message"""
    return json.dumps(
        {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": recipient,
            "type": "text",
            "text": {"preview_url": False, "body": text},
        }
    )


def send_typing_indicator(wa_id):
    """Send typing indicator to WhatsApp"""
    headers = {
        "Content-type": "application/json",
        "Authorization": f"Bearer {current_app.config['ACCESS_TOKEN']}",
    }

    url = f"https://graph.facebook.com/{current_app.config['VERSION']}/{current_app.config['PHONE_NUMBER_ID']}/messages"
    
    data = json.dumps({
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": wa_id,
        "type": "reaction",
        "reaction": {
            "message_id": wa_id,
            "emoji": "⌛"  # Using emoji as a simple typing indicator
        }
    })

    try:
        requests.post(url, data=data, headers=headers, timeout=5)
    except Exception as e:
        logging.debug(f"Non-critical error sending typing indicator: {e}")


def send_message(data):
    """Send message to WhatsApp with improved error handling"""
    headers = {
        "Content-type": "application/json",
        "Authorization": f"Bearer {current_app.config['ACCESS_TOKEN']}",
    }

    url = f"https://graph.facebook.com/{current_app.config['VERSION']}/{current_app.config['PHONE_NUMBER_ID']}/messages"

    try:
        # Reduced timeout to 8 seconds for faster response
        response = requests.post(url, data=data, headers=headers, timeout=8)
        
        # Only raise for critical errors
        if response.status_code >= 500:
            response.raise_for_status()
            
        # Log non-200 responses for debugging
        if response.status_code != 200:
            log_http_response(response)
            
        return response
            
    except requests.Timeout:
        logging.error("Timeout occurred while sending message")
        return None
    except requests.RequestException as e:
        logging.error(f"Request failed due to: {e}")
        return None
    except Exception as e:
        logging.error(f"Unexpected error sending message: {e}")
        return None


def process_text_for_whatsapp(text):
    """Format text for WhatsApp with proper styling"""
    # Remove brackets
    pattern = r"\【.*?\】"
    # Substitute the pattern with an empty string
    text = re.sub(pattern, "", text).strip()

    # Pattern to find double asterisks including the word(s) in between
    pattern = r"\*\*(.*?)\*\*"

    # Replacement pattern with single asterisks
    replacement = r"*\1*"

    # Substitute occurrences of the pattern with the replacement
    whatsapp_style_text = re.sub(pattern, replacement, text)

    return whatsapp_style_text


def process_whatsapp_message(body):
    """Process incoming WhatsApp messages with typing indicator"""
    wa_id = body["entry"][0]["changes"][0]["value"]["contacts"][0]["wa_id"]
    name = body["entry"][0]["changes"][0]["value"]["contacts"][0]["profile"]["name"]
    message = body["entry"][0]["changes"][0]["value"]["messages"][0]
    message_body = message["text"]["body"]

    # Send typing indicator in a separate thread to not block the main flow
    executor.submit(send_typing_indicator, wa_id)
    
    # Generate response using OpenAI
    response = generate_response(message_body, wa_id, name)
    response = process_text_for_whatsapp(response)

    data = get_text_message_input(wa_id, response)
    send_message(data)


def is_valid_whatsapp_message(body):
    """Check if the incoming webhook event has a valid WhatsApp message structure."""
    return (
        body.get("object")
        and body.get("entry")
        and body["entry"][0].get("changes")
        and body["entry"][0]["changes"][0].get("value")
        and body["entry"][0]["changes"][0]["value"].get("messages")
        and body["entry"][0]["changes"][0]["value"]["messages"][0]
    )

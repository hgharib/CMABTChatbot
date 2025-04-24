import logging
import os
import sys
from typing import Tuple

from dotenv import load_dotenv
from langchain_core.chat_history import InMemoryChatMessageHistory
from openai import OpenAI

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app.utils.vessel_knowledge import fetch_vessel_schedule_info


# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# OpenAI Client
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))


def is_vessel_query(message: str) -> bool:
    """Determine if the message is asking about vessel schedules or information."""
    try:
        client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {
                    "role": "system",
                    "content": "You're a classifier. Return only 'yes' or 'no'. Determine if the message is asking about vessel schedules, ship arrivals, departures, berth assignments, or any question related to vessels and their movements at a port or terminal.",
                },
                {"role": "user", "content": message},
            ],
            max_tokens=5,
        )
        result = response.choices[0].message.content.strip().lower()
        logger.info(f"AI classification of Vessel query: {result}")
        return result == "yes"
    except Exception as e:
        logger.error(f"Error classifying vessel query: {e}")
        return False


def is_vessel_followup_query(message: str) -> bool:
    """Determine if the message is a follow-up question about a vessel."""
    try:
        client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {
                    "role": "system",
                    "content": "You're a classifier. Return only 'yes' or 'no'. Determine if the message is a follow-up question about a vessel or vessel schedule that was previously mentioned. Look for implicit references like 'when will it arrive?', 'what's its status now?', 'Is there any vessels working now?', or references to 'the ship', 'the vessel', etc.",
                },
                {"role": "user", "content": message},
            ],
            max_tokens=5,
        )
        result = response.choices[0].message.content.strip().lower()
        return result == "yes"
    except Exception as e:
        logger.error(f"Error classifying vessel followup query: {e}")
        return False


def process_vessel_query(
    message: str,
    whatsapp_id: str = None,
    language: str = "en",
    chat_history: InMemoryChatMessageHistory = None,
) -> Tuple[bool, str]:
    """
    Process a vessel schedule query and generate a response.
    Returns (success, response_message) tuple.
    """
    try:
        # Fetch all vessel schedule data
        vessel_data = fetch_vessel_schedule_info()

        if "error" in vessel_data:
            # Return error message in appropriate language
            if language == "ar":
                return False, f"خطأ في استرجاع معلومات السفن: {vessel_data['error']}"
            elif language == "fr":
                return (
                    False,
                    f"Erreur lors de la récupération des informations de navire: {vessel_data['error']}",
                )
            else:
                return (
                    False,
                    f"Error retrieving vessel information: {vessel_data['error']}",
                )

        # Get previous messages for context
        from langchain_core.messages import AIMessage, HumanMessage

        previous_messages = []
        if chat_history:
            for msg in chat_history.messages:
                if isinstance(msg, HumanMessage):
                    previous_messages.append({"role": "user", "content": msg.content})
                elif isinstance(msg, AIMessage):
                    previous_messages.append(
                        {"role": "assistant", "content": msg.content}
                    )

        # Check if this is a follow-up query
        is_followup = is_vessel_followup_query(message)

        # Build system prompt
        system_prompt = f"""
        You are Wizzard, a helpful assistant for CMA Beirut Terminal.
        You're providing information about vessel schedules.
        CRITICAL INSTRUCTION: You MUST respond ONLY in {language} language.
        Be concise and professional, focusing on the key information.

        You have vessel schedule data and must use it to answer the query.
        
        When formatting your response:
        1. If the user is asking about a specific vessel (by name or voyage number), find and provide details only about that vessel.
        2. If the user is asking about the general schedule (or if no specific vessel is mentioned), provide details about the 5 most recent upcoming vessels sorted by ETA.
        3. Present the information in a readable format with clear headers and bullet points.
        4. Include relevant details like vessel name, ETA/ETD, voyage number, berth/quay, and status...
        5. Do not make up any information. Only use the data provided.
        """

        if is_followup:
            system_prompt += """
            This is a follow-up question about vessels or the schedule. 
            Focus on directly answering the specific question asked, using the context from previous messages.
            Make sure to use ONLY the vessel data provided and not make up any information.
            If the information asked about is not in the vessel data, say so clearly.
            """

        # Append current system prompt and user message
        messages = [{"role": "system", "content": system_prompt}]

        # Add previous conversation context (limited to last 4 messages)
        if previous_messages:
            messages.extend(previous_messages[-4:])

        # Add the vessel data and current query
        prompt_content = f"Here is the vessel schedule data: {vessel_data}\n\n"
        prompt_content += f"The user asked: {message}\n\n"

        if is_followup:
            prompt_content += "Answer their specific follow-up question about vessels, focusing precisely on what they asked. Use ONLY the data provided."
        else:
            prompt_content += "Provide a helpful response about the vessel schedule, answering the specific question. If they're asking about a specific vessel, return only information about that vessel. If they're asking about the general schedule, return the 5 most recent upcoming vessels."

        messages.append({"role": "user", "content": prompt_content})

        # Generate response about the vessels using OpenAI (use gpt-4o-mini for better speed)
        client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        response = client.chat.completions.create(
            model="gpt-4o",  # Using mini for better speed
            messages=messages, 
        )

        return True, response.choices[0].message.content

    except Exception as e:
        logger.error(f"Error generating vessel schedule response: {e}")
        if language == "ar":
            return False, "عذرًا، لا يمكنني معالجة معلومات جدول السفن في هذا الوقت."
        elif language == "fr":
            return (
                False,
                "Je suis désolé, je ne peux pas traiter les informations d'horaire du navire pour le moment.",
            )
        else:
            return (
                False,
                "I'm sorry, I couldn't process the vessel schedule information at this time.",
            )

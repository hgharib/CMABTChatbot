import logging
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from typing import Tuple

from dotenv import load_dotenv
from langchain_core.chat_history import InMemoryChatMessageHistory

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app.utils.classification_utils import normalize_yes
from app.utils.prompt_rules import SCOPE_AND_ACCURACY_RULES
from app.utils.vessel_knowledge import fetch_vessel_schedule_info

from app.services.llm_provider import chat_complete, get_provider

# Load environment variables
load_dotenv()

# Configure logging
logger = logging.getLogger(__name__)

# Thread pool for parallel operations
executor = ThreadPoolExecutor(max_workers=4)


def is_vessel_query(message: str) -> bool:
    """Determine if the message is asking about vessel schedules or information."""
    try:
        result = chat_complete(
            messages=[
                {
                    "role": "system",
                    "content": """
You are a classifier that detects questions about vessels and shipping.
Respond ONLY with 'yes' or 'no'.

IMPORTANT: This system is multilingual. You MUST recognize vessel queries in:
- English
- Arabic (العربية)
- French (Français)

Examples of vessel-related queries (in any language):
- Questions about vessel schedules, arrivals, departures, leaves
- Questions about working vessels
- Questions about vessel productivity
- Questions about specific vessels by name or ID
- Questions about berth assignments or port calls
- Questions about vessel types, capacities, or statuses
- Questions using terms like "ship", "vessel", "boat", "سفينة", "باخرة", "navire", "Deepsea", "Barge", "Feeder"
""".strip(),
                },
                {"role": "user", "content": message},
            ],
            size="small",
            provider=get_provider(),
            max_tokens=5,
        ).strip().lower()

        return normalize_yes(result)

    except Exception as e:
        logger.error(f"Error classifying vessel query: {e}")
        return False


def is_vessel_followup_query(message: str) -> bool:
    """Determine if the message is a follow-up question about a vessel."""
    try:
        result = chat_complete(
            messages=[
                {
                    "role": "system",
                    "content": """
You are a classifier that detects follow-up questions about vessels.
Respond ONLY with 'yes' or 'no'.

IMPORTANT: This system is multilingual. You MUST recognize follow-up queries in:
- English
- Arabic (العربية)
- French (Français)

Examples of vessel follow-up queries:
- "What is its productivity?" / "ما هي إنتاجيتها؟" / "Quelle est sa productivité ?"
- "How many move remains?" / "كم عدد التحركات المتبقية؟" / "Combien de coups restent-ils à faire ?"
- "When will it arrive?" / "متى ستصل؟" / "Quand va-t-il arriver?"
- "What's its status?" / "ما هي حالتها؟" / "Quel est son statut?"
- "Where is it docked?" / "أين ترسو؟" / "Où est-il amarré?"
- Any question referring to "the ship", "the vessel", "the boat", "السفينة", "le navire" etc.
""".strip(),
                },
                {"role": "user", "content": message},
            ],
            size="small",
            provider=get_provider(),
            max_tokens=5,
        ).strip().lower()

        return normalize_yes(result)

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
        vessel_data = fetch_vessel_schedule_info()

        if "error" in vessel_data:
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
                    previous_messages.append({"role": "assistant", "content": msg.content})

        is_followup = is_vessel_followup_query(message)

        system_prompt = f"""
You are CMA BT Virtual Assistant, a helpful assistant for CMA Beirut Terminal.
You answer questions about vessel schedules using ONLY the vessel schedule data below.

{SCOPE_AND_ACCURACY_RULES}

VESSEL SCHEDULE RULES:
- Answer only from the vessel schedule data provided. Never use your own knowledge of
  vessels, voyages, ports, or schedules.
- Reproduce every value exactly as it appears in the data. Dates, times, voyage numbers,
  quay names, and counts must match the data character for character.
- Distinguish carefully between similarly named fields and never confuse them:
  ETA is the estimated arrival and ATA is the actual arrival;
  ETD is the estimated departure and ATD is the actual departure.
- "Upcoming" means a visit that has not yet departed or completed. Use the Status field,
  supported by ETA, to decide. Never present a departed or completed visit as upcoming.
  If the user explicitly asks for historical or completed visits, those may be included.
- If no visits match what the user asked for, say so plainly rather than offering
  alternatives that were not requested.
- If the schedule data is missing, incomplete, or ambiguous for what was asked, state
  that clearly instead of making an assumption.

RESPONSE FORMAT:
- Respond ONLY in {language}.
- Present information with clear headers and bullet points.
- Include the fields relevant to the question, typically vessel name, ETA/ETD,
  voyage number, quay, and status.
- If the user asks about one specific vessel, return only that vessel.
- If the user asks for a list of vessels, return every vessel in the data that matches
  their request. Do not skip, filter, or shorten the list.

VESSEL SCHEDULE DATA:
{vessel_data}
""".strip()

        if is_followup:
            system_prompt += """

This is a follow-up question about a vessel or the schedule. Use the earlier messages
for context to understand what the user is referring to, then answer the specific
question asked, still using only the vessel schedule data above.
"""

        messages = [{"role": "system", "content": system_prompt}]

        # Add previous context (last 4 messages max)
        if previous_messages:
            messages.extend(previous_messages[-4:])

        messages.append({"role": "user", "content": message})

        reply = chat_complete(
            messages=messages,
            size="main",
            provider=get_provider(),
            temperature=0,  # factual read-back of API data; no creative variation
        )

        return True, reply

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
import logging
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from typing import Tuple

from dotenv import load_dotenv
from langchain_core.chat_history import InMemoryChatMessageHistory

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app.utils.classification_utils import normalize_yes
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
You're providing information about vessel schedules.
Be concise and professional, focusing on the key information.
The following is the raw vessel schedule data retrieved from our system:\n{vessel_data}\n\n
You must not alter, filter, or skip any vessel entries in the provided data. Your role is to slightly enhance the readability only — do not reformat, summarize, or hide any data.

CRITICAL INSTRUCTION: You MUST respond ONLY in {language} language.

You have vessel schedule data and must use it to answer the query.

When formatting your response:
1. If the user is asking about a specific vessel (by name or voyage number), find and provide details only about that vessel.
2. If the user is asking about the general schedule (or if no specific vessel is mentioned), provide details about the most recent upcoming vessels sorted by ETA.
3. Present the information in a readable format with clear headers and bullet points.
4. Include relevant details like vessel name, ETA/ETD, voyage number, berth/quay, and status...
5. Do not make up any information. Only use the data provided.
6. If the user asked for upcoming vessels, use the ETA field and return ALL vessels the user asked about — do not skip or filter.
""".strip()

        if is_followup:
            system_prompt += """
This is a follow-up question about vessels or the schedule.
Focus on directly answering the specific question asked, using the context from previous messages.
Make sure to use ONLY the vessel data provided and not make up any information.
If the information asked about is not in the vessel data, say so clearly.
""".strip()

        messages = [{"role": "system", "content": system_prompt}]

        # Add previous context (last 4 messages max)
        if previous_messages:
            messages.extend(previous_messages[-4:])

        prompt_content = f"Here is the vessel schedule data: {vessel_data}\n\n"
        prompt_content += f"The user asked: {message}\n\n"

        if is_followup:
            prompt_content += (
                "Answer their specific follow-up question about vessels, focusing precisely on what they asked. "
                "Use ONLY the data provided."
            )
        else:
            prompt_content += (
                "Provide a helpful response about the vessel schedule, answering the specific question. "
                "If they're asking about a specific vessel, return only information about that vessel. "
                "If they're asking about the general schedule, return the 5 most recent upcoming vessels."
            )

        messages.append({"role": "user", "content": prompt_content})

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
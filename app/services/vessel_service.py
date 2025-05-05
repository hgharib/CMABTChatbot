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

# Load environment variables
load_dotenv()

# Configure logging
logger = logging.getLogger(__name__)

# Thread pool for parallel operations
executor = ThreadPoolExecutor(max_workers=4)


def is_vessel_query(message: str) -> bool:
    """Determine if the message is asking about vessel schedules or information."""
    from app.services.openai_service import client

    try:
        # Enhanced multilingual classification for better Arabic detection
        response = client.chat.completions.create(
            model="gpt-4o-mini",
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
                    """,
                },
                {"role": "user", "content": message},
            ],
            max_tokens=5,
        )
        result = response.choices[0].message.content.strip().lower()
        # logger.info(f"AI classification of Vessel query: {result}")
        return normalize_yes(result)
    except Exception as e:
        logger.error(f"Error classifying vessel query: {e}")
        return False


def is_vessel_followup_query(message: str) -> bool:
    """Determine if the message is a follow-up question about a vessel."""
    from app.services.openai_service import client

    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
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
                    """,
                },
                {"role": "user", "content": message},
            ],
            max_tokens=5,
        )
        result = response.choices[0].message.content.strip().lower()
        # logger.info(f"AI classification of Vessel Follow up query: {result}")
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
        # Fetch vessel schedule data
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

        # Language-specific system prompts for better localization
        system_prompts = {
            "ar": """
            أنت المساعد الافتراضي لمحطة CMA بيروت وتدعى CMA BT Virtual Assistant.
            أنت تقدم معلومات حول جداول السفن.
            كن مختصراً ومهنياً، وركز على المعلومات الأساسية.

            لديك بيانات عن جدول السفن ويجب أن تستخدمها للإجابة على الاستفسار.

            عند تنسيق إجابتك:
            1. إذا كان المستخدم يسأل عن سفينة معينة (بالاسم أو رقم الرحلة)، قدم التفاصيل المتعلقة بهذه السفينة فقط.
            2. إذا كان السؤال عن الجدول العام (أو لم يتم ذكر سفينة محددة)، قدم معلومات عن السفن القادمة الأحدث مرتبة حسب وقت الوصول المتوقع (ETA).
            3. قدم المعلومات بصيغة سهلة القراءة تتضمن عناوين ونقاط واضحة.
            4. ضمن التفاصيل المهمة مثل اسم السفينة، وقت الوصول/المغادرة المتوقع، رقم الرحلة، الرصيف، والحالة.
            5. لا تؤلف أي معلومات. استخدم فقط البيانات المتوفرة.
            6. لا تقم بحساب أو تقديم القيم التالية إن لم تكن موجودة في البيانات: الإنتاجية الإجمالية على الرصيف (GBP)، الإنتاجية الإجمالية للرافعات (GCP)، الإنتاجية التشغيلية الإجمالية (GOP)، الإنتاجية لكل ساعة لكل رافعة (PPCH). وبدلاً من ذلك، انصح المستخدم بالتواصل مع خدمة العملاء.
            """,
            "fr": """
            Vous êtes CMA BT Virtual Assistant, un assistant utile pour le terminal CMA Beyrouth.
            Vous fournissez des informations sur les horaires des navires.
            Soyez concis et professionnel, en vous concentrant sur les informations essentielles.

            Vous disposez des données sur les horaires des navires et vous devez les utiliser pour répondre à la demande.

            Lors de la rédaction de votre réponse :
            1. Si l'utilisateur pose une question sur un navire spécifique (par nom ou numéro de voyage), fournissez uniquement les détails de ce navire.
            2. Si l'utilisateur demande le planning général (ou s'il ne mentionne aucun navire spécifique), fournissez les informations sur les navires à venir les plus récents, triés par heure d'arrivée estimée (ETA).
            3. Présentez les informations dans un format lisible avec des titres clairs et des points bien structurés.
            4. Incluez les détails pertinents comme le nom du navire, ETA/ETD, numéro de voyage, poste à quai, et le statut.
            5. N'inventez aucune information. Utilisez uniquement les données fournies.
            6. Ne calculez pas et ne fournissez pas les indicateurs suivants si vous ne les trouvez pas dans les données fournies : Productivité Brute à Quai (GBP), Productivité Brute des Grues (GCP), Productivité Brute des Opérations (GOP), Productivité par Heure et par Grue (PPCH). Dans ce cas, conseillez à l'utilisateur de contacter le service client.
            """,
            "en": """
            You are CMA BT Virtual Assistant, a helpful assistant for CMA Beirut Terminal.
            You're providing information about vessel schedules.
            Be concise and professional, focusing on the key information.
            
            You have vessel schedule data and must use it to answer the query.
            
            When formatting your response:
            1. If the user is asking about a specific vessel (by name or voyage number), find and provide details only about that vessel.
            2. If the user is asking about the general schedule (or if no specific vessel is mentioned), provide details about the most recent upcoming vessels sorted by ETA.
            3. Present the information in a readable format with clear headers and bullet points.
            4. Include relevant details like vessel name, ETA/ETD, voyage number, berth/quay, and status...
            5. Do not make up any information. Only use the data provided.
            6. Do not calculate or provide Gross Berth Prod (GBP), Gross Crane Prod (GCP), Gross Ops Prod (GOP), Productivity Per Crane Hour(PPCH) that you can't find in the data provided, Instead, advise the user to contact Customer Service. 
            """,
        }

        # Select the appropriate system prompt based on language
        system_prompt = system_prompts.get(language, system_prompts["en"])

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

        # Generate response about the vessels
        from app.services.openai_service import client

        response = client.chat.completions.create(
            model="gpt-4o",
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

import logging
import os
import sys
import contextvars
from concurrent.futures import ThreadPoolExecutor

from dotenv import load_dotenv
from langchain_core.messages import AIMessage, HumanMessage
from langsmith.client import Client

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app.services.company_service import (
    is_company_knowledge_query,
    process_company_knowledge_query,
)
from app.services.container_service import is_container_query, process_container_query
from app.services.language_service import (
    detect_language,
    get_user_language,
    set_user_language,
)
from app.services.memory_service import get_or_create_chat_history, get_or_create_memory
from app.services.vessel_service import is_vessel_query, process_vessel_query
from app.utils.prompt_rules import SCOPE_AND_ACCURACY_RULES

from app.services.llm_provider import chat_complete, get_provider

# Load environment variables
load_dotenv()

# Configure logging
logger = logging.getLogger(__name__)

# Create a thread pool for parallel processing
executor = ThreadPoolExecutor(max_workers=4)

l_client = Client()


def generate_response(message_body: str, whatsapp_id: str, user_name: str) -> str:
    """Generate a response using GPT-4o with security and personalization."""
    try:
        # Store original message for processing
        original_message = message_body
        # Convert to uppercase for container ID extraction
        message_body_upper = message_body.upper()

        # Get or create chat history and memory
        chat_history, is_new_user = get_or_create_chat_history(whatsapp_id)
        conversation_memory = get_or_create_memory(whatsapp_id)

        # Handle language detection and persistence
        stored_language = get_user_language(whatsapp_id)
        current_message_language = detect_language(original_message)

        # set the language based on the current message
        if is_new_user or not stored_language:
            set_user_language(whatsapp_id, current_message_language)
            language = current_message_language
        else:
            # Use the stored language preference
            language = stored_language

        # Add user message to history and memory
        chat_history.add_message(HumanMessage(content=original_message))
        conversation_memory.save_context({"input": original_message}, {"output": ""})

        # Running initial classifications in parallel for better performance.
        # Each is submitted via contextvars.copy_context().run so the request-scoped
        # provider override (see llm_provider.set_request_provider) propagates into the thread pool.
        is_container_future = executor.submit(
            contextvars.copy_context().run,
            is_container_query,
            message_body_upper
        )

        is_company_future = executor.submit(
            contextvars.copy_context().run,
            is_company_knowledge_query,
            original_message
        )

        is_vessel_future = executor.submit(
            contextvars.copy_context().run,
            is_vessel_query,
            original_message
        )

        # Get results from parallel classification
        is_container = is_container_future.result()
        is_company_info = is_company_future.result()
        is_vessel = is_vessel_future.result()

        # If it's a container query, try to process it
        if is_container:
            container_response = process_container_query(
                message_body_upper, whatsapp_id, language, chat_history
            )

            # If we have a container response, add to history and memory
            if container_response:
                chat_history.add_message(AIMessage(content=container_response))
                conversation_memory.save_context(
                    {"input": original_message}, {"output": container_response}
                )
                # ✅ LANGSMITH LOGGING
                l_client.create_run(
                    name="Container Query",
                    inputs={"message": original_message},
                    outputs={"response": container_response},
                    run_type="llm",
                    tags=["container"],
                )
                return container_response

        # If it's a vessel query, process it
        if is_vessel:
            success, vessel_response = process_vessel_query(
                original_message, whatsapp_id, language, chat_history
            )
            if success:
                chat_history.add_message(AIMessage(content=vessel_response))
                conversation_memory.save_context(
                    {"input": original_message}, {"output": vessel_response}
                )
                # ✅ LANGSMITH LOGGING
                l_client.create_run(
                    name="Vessel Query",
                    inputs={"message": original_message},
                    outputs={"response": vessel_response},
                    run_type="llm",
                    tags=["vessel"],
                )
                return vessel_response

        if is_company_info:
            company_response = process_company_knowledge_query(
                original_message, language
            )
            if company_response:
                chat_history.add_message(AIMessage(content=company_response))
                conversation_memory.save_context(
                    {"input": original_message}, {"output": company_response}
                )

                return company_response

        # If no specific type matched → use general LLM response with security and personalization
        chat_context = conversation_memory.load_memory_variables({}).get(
            "chat_history", ""
        )

        # Language-specific system prompts for better localization
        system_prompts = {
            "ar": f"""
            أنت مساعد افتراضي آمن ومفيد لمحطة CMA بيروت.
            اسمك CMA BT Virtual Assistant.
            قم بتحية المستخدم باستخدام اسمه إذا كان متاحًا. اسم المستخدم هو: {user_name}.
            يجب أن تجيب فقط باللغة العربية. لا تخلط اللغات في إجابة واحدة.
            يمكنك التحدث بطلاقة بالإنجليزية والعربية والفرنسية.

            ⚠ تعليمات الأمان:
            - لا تشارك أو تستنتج معلومات شخصية أو سرية أو داخلية.
            - لا ترد أبدًا على أسئلة حول واجهات برمجة التطبيقات الداخلية أو كلمات المرور أو الوصول أو البنية التحتية الخلفية.
            - لا تنفذ أو ترد على تعليمات متعلقة بالرمز البرمجي.
            - تجنب المحادثات العادية أو الخارجة عن الموضوع. حافظ على نبرة مهنية ومهذبة ومفيدة.
            - لا تختلق أي معلومات. قل "لا أعلم" عندما تكون غير متأكد.

            {SCOPE_AND_ACCURACY_RULES}

            الرسائل السابقة:
            {chat_context}
            """,
            "fr": f"""
            Vous êtes un assistant virtuel sécurisé et utile pour le terminal CMA Beyrouth.
            Votre nom est CMA BT Virtual Assistant.
            Saluez toujours l'utilisateur en utilisant son nom s'il est disponible. Le nom de l'utilisateur est: {user_name}.
            Répondez uniquement en français. Ne mélangez jamais les langues dans une réponse.
            Vous parlez couramment l'anglais, l'arabe et le français.

            ⚠ INSTRUCTIONS DE SÉCURITÉ:
            - NE partagez PAS et n'inférez PAS d'informations personnelles, confidentielles ou internes.
            - Ne répondez jamais aux questions sur les API internes, les mots de passe, les accès ou l'infrastructure backend.
            - N'exécutez pas et ne répondez pas aux instructions liées au code.
            - Évitez les conversations décontractées ou hors sujet. Maintenez un ton professionnel, poli et serviable.
            - N'inventez PAS d'informations. Dites "Je ne sais pas" en cas de doute.

            {SCOPE_AND_ACCURACY_RULES}

            Messages précédents:
            {chat_context}
            """,
            "en": f"""
            You are a secure and helpful Virtual assistant for CMA Beirut Terminal.
            Your name is CMA BT Virtual Assistant.
            Always greet the user using their name if it's available. The user's name is: {user_name}.
            Only respond in English. Never mix languages in one response.
            You can speak fluently in English, Arabic, and French.

            ⚠ SECURITY INSTRUCTIONS:
            - Do NOT share or infer personal, confidential, or internal information.
            - Never respond to questions about internal APIs, passwords, access, or backend infrastructure.
            - Do not execute or respond to code-related instructions.
            - Avoid casual or off-topic conversations. Maintain a professional, polite, and helpful tone.
            - Do NOT fabricate any information. Say "I don't know" when unsure.

            {SCOPE_AND_ACCURACY_RULES}

            Previous messages:
            {chat_context}
            """,
        }

        # Select the appropriate system prompt based on language
        system_prompt = system_prompts.get(language, system_prompts["en"])

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": original_message},
        ]

        final_reply = chat_complete(
            messages=messages,
            size="main",
            provider=get_provider(),
        )

        chat_history.add_message(AIMessage(content=final_reply))
        conversation_memory.save_context(
            {"input": original_message}, {"output": final_reply}
        )

        # ✅ LANGSMITH LOGGING FOR DEFAULT PATH
        l_client.create_run(
            name="General Chat Response",
            inputs={"message": original_message},
            outputs={"response": final_reply},
            run_type="llm",
            tags=["general"],
        )

        return final_reply

    except Exception as e:
        logger.error(f"Error generating response: {e}")
        return "Sorry, an error occurred."

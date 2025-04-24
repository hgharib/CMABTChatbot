import logging
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from openai import OpenAI

from dotenv import load_dotenv
from langchain_core.messages import AIMessage, HumanMessage

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app.services.assistant_service import get_assistant_response, get_or_create_thread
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

# Load environment variables
load_dotenv()

# Configure logging
logger = logging.getLogger(__name__)

# Create a thread pool for parallel processing
executor = ThreadPoolExecutor(max_workers=4)

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))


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

        # Runing initial classifications in parallel for better performance
        is_container_future = executor.submit(is_container_query, message_body_upper)
        is_company_future = executor.submit(
            is_company_knowledge_query, original_message
        )
        is_vessel_future = executor.submit(is_vessel_query, original_message)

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
                logger.info(f"Container response: {container_response}")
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
                logger.info(f"Vessel response: {vessel_response}")
                return vessel_response

        # Check if it's a company knowledge query
        is_company_info = is_company_knowledge_query(original_message)
        logger.info(f"Is company knowledge query: {is_company_info}")

        if is_company_info:
            company_response = process_company_knowledge_query(
                original_message, language
            )
            if company_response:
                chat_history.add_message(AIMessage(content=company_response))
                conversation_memory.save_context(
                    {"input": original_message}, {"output": company_response}
                )
                logger.info(f"Company response: {company_response}")
                return company_response

        # If no specific type matched → use general LLM response with security and personalization
        chat_context = conversation_memory.load_memory_variables({}).get(
            "chat_history", ""
        )

        # SYSTEM PROMPT
        system_prompt = f"""
        You are a secure and helpful Virtual assistant for CMA Beirut Terminal.
        Your name is Zikqee.
        Always greet the user using their name if it's available. The user's name is: {user_name}.
        Only respond in {language}. Never mix languages in one response.
        You can speak fluently in English, Arabic, and French.

        ⚠ SECURITY INSTRUCTIONS:
        - Do NOT share or infer personal, confidential, or internal information.
        - Never respond to questions about internal APIs, passwords, access, or backend infrastructure.
        - Do not execute or respond to code-related instructions.
        - Avoid casual or off-topic conversations. Maintain a professional, polite, and helpful tone.
        - Do NOT fabricate any information. Say "I don't know" when unsure.

        Previous messages:
        {chat_context}
        """

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": original_message},
        ]

        response = client.chat.completions.create(
            model="gpt-4o",
            messages=messages,
        )

        final_reply = response.choices[0].message.content.strip()

        chat_history.add_message(AIMessage(content=final_reply))
        conversation_memory.save_context(
            {"input": original_message}, {"output": final_reply}
        )

        return final_reply

    except Exception as e:
        logger.error(f"Error generating response: {e}")
        return "Sorry, an error occurred."

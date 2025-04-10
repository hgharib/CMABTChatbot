import logging
import os
import sys
from typing import Dict

from dotenv import load_dotenv
from langchain_core.messages import AIMessage, HumanMessage
from openai import OpenAI

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# OpenAI Client
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))


def get_or_create_thread(whatsapp_id: str) -> str:
    """Get an existing thread ID or create a new one."""
    # Since we're using in-memory storage, if there's no thread ID stored yet,
    # create a new one and store it
    from app.services.memory_service import chat_histories

    thread_key = f"thread_{whatsapp_id}"

    if thread_key in chat_histories:
        return chat_histories[thread_key]

    # Create a new thread
    thread = client.beta.threads.create()
    thread_id = thread.id
    chat_histories[thread_key] = thread_id
    return thread_id


def get_assistant_response(
    thread_id: str,
    original_message: str,
    user_name: str,
    language: str,
    chat_context: str,
) -> str:
    """Generate a response using OpenAI Assistant."""
    try:
        # Add message to the thread with context
        client.beta.threads.messages.create(
            thread_id=thread_id,
            role="user",
            content=f"Previous context: {chat_context}\n\nCurrent message: {original_message}",
        )

        # Define system instructions for the assistant with stronger language enforcement
        system_prompt = f"""
        You are a helpful WhatsApp assistant for CMA Beirut Terminal.
        Your name is Wizzard.
        CRITICAL INSTRUCTION: You MUST respond ONLY in this language: {language}. 
        Never switch languages or mix languages in your response.
        User's name: {user_name}.

        Maintain conversation context from previous messages: {chat_context}
        
        IMPORTANT: If the user asks about a container or tracking, ALWAYS request a valid container ID in the format ABCD1234567 (4 letters followed by 7 digits).
        DO NOT provide container information without a valid container ID.
        DO NOT use the knowledge base for container questions - this requires API access.

        For general company information and policies, use the knowledge base.

        Always be polite and concise.
        """

        # Start assistant run
        run = client.beta.threads.runs.create(
            thread_id=thread_id,
            assistant_id=os.getenv("OPENAI_ASSISTANT_ID"),
            instructions=system_prompt,
        )

        # Wait for the run to complete
        while True:
            run_status = client.beta.threads.runs.retrieve(
                thread_id=thread_id, run_id=run.id
            )
            if run_status.status == "completed":
                break

        # Get the latest assistant message
        messages = client.beta.threads.messages.list(thread_id=thread_id)
        for message in messages.data:
            if message.role == "assistant":
                return message.content[0].text.value

        return "I'm sorry, I couldn't generate a response. Please try again."

    except Exception as e:
        logger.error(f"Error getting assistant response: {e}")
        return "Sorry, an error occurred."

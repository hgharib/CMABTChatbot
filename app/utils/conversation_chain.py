import os
import sys
import json
from langchain_core.chat_history import InMemoryChatMessageHistory
from langchain_core.output_parsers import PydanticOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables.history import RunnableWithMessageHistory
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

# Dictionary to store chat histories
chat_histories = {}


def get_session_history(session_id: str) -> InMemoryChatMessageHistory:
    if session_id not in chat_histories:
        chat_histories[session_id] = InMemoryChatMessageHistory()
    return chat_histories[session_id]


# Initialize the language model
llm = ChatOpenAI(model_name="gpt-4o", temperature=0)

# Create the Runnable with Message History
conversation_chain = RunnableWithMessageHistory(llm, get_session_history)


# Define the response schema using Pydantic
class TrackingInfo(BaseModel):
    container_id: str = Field(
        ..., description="The unique identifier of the container."
    )
    movements: list = Field(..., description="List of movements for the container.")
    latest_movement: dict = Field(..., description="Details of the latest movement.")
    earliest_movement: dict = Field(
        ..., description="Details of the earliest movement."
    )
    current_status: str = Field(..., description="Current status of the container.")
    container_size: str = Field(..., description="Size of the container.")


# Initialize the output parser with the defined schema
output_parser = PydanticOutputParser(pydantic_object=TrackingInfo)

# Define the prompt template
prompt_template = ChatPromptTemplate.from_template(
    "Given the following tracking data, provide a structured response:\n\n"
    "{tracking_data}\n\n"
    "Format the response as follows:\n\n"
    "{format_instructions}"
)


def get_container_response(
    user_query: str, tracking_info: dict, memory: RunnableWithMessageHistory
) -> str:
    """
    Fetch tracking data, generate a structured response, and store it in memory.

    Parameters:
      user_query (str): The user's query.
      tracking_info (dict): The formatted tracking data.
      memory (RunnableWithMessageHistory): The chatbot memory.

    Returns:
      str: An AI-generated, human-readable response.
    """
    if "error" in tracking_info:
        return tracking_info["error"]

    # ✅ Store container details in memory for future questions
    memory.add_user_message(user_query)
    memory.add_ai_message(json.dumps(tracking_info))

    # Prepare tracking data for the AI
    latest_move = tracking_info["latest_movement"]
    movements_summary = "\n".join(
        [
            f"- {m['time_completed']}: {m['move_kind']} from {m['from_position']} to {m['to_position']}"
            for m in tracking_info["movements"][-5:]
        ]  # Show last 5 movements
    )

    prompt = ChatPromptTemplate.from_template(
        "You are a helpful AI assistant for CMA CGM Beirut Terminal. Your name is C-Bot. Based on the following tracking information, "
        "rephrase it into a natural, user-friendly response:\n\n"
        "Container ID: {container_id}\n"
        "Current Status: {current_status}\n"
        "Latest Movement: {latest_time}: {latest_kind} from {latest_from} to {latest_to}\n"
        "Recent Movements:\n{movements_summary}\n\n"
        "User Query: {user_query}\n\n"
        "Generate a friendly and informative response."
    )

    formatted_prompt = prompt.format_prompt(
        container_id=tracking_info["container_id"],
        current_status=tracking_info["current_status"],
        latest_time=latest_move["time_completed"],
        latest_kind=latest_move["move_kind"],
        latest_from=latest_move["from_position"],
        latest_to=latest_move["to_position"],
        movements_summary=movements_summary,
        user_query=user_query,
    )

    # ✅ Use AI Model to Generate a Natural Response
    ai_response = llm.invoke(formatted_prompt.to_messages())

    return ai_response.content  # Return the AI-generated response


# def get_container_response(user_query: str, tracking_info: str) -> str:
#     """
#     Directly return tracking information if available.
#     If no tracking info is found, return an appropriate fallback message.
#     """
#     if tracking_info.strip():
#         return tracking_info

#     return "I'm sorry, but I couldn't find tracking information for your container. Please double-check the container ID or contact support."


# def get_container_response(user_query: str, tracking_info: str) -> str:
#     """
#     Generate a response using the unified bot prompt for container tracking queries.
#     If tracking information exists, it is passed as context to the prompt.
#     """
#     context = (
#         f"Tracking Information: {tracking_info}"
#         if tracking_info.strip()
#         else "No tracking information available."
#     )
#     prompt = BOT_PROMPT.format(context=context, question=user_query)
#     response = llm.invoke(prompt)
#     return response.content


# def get_normal_response(user_query: str) -> str:
#     """
#     Generate a response using the unified bot prompt for general inquiries.
#     """
#     context = "General Inquiry - Provide assistance based on company knowledge."
#     prompt = BOT_PROMPT.format(context=context, question=user_query)
#     response = llm.invoke(prompt)
#     return response.content


# def get_response(user_query: str, tracking_info: str) -> str:
#     """
#     Generate a response using the unified bot prompt.
#     If tracking_info exists, provide it in the context.
#     """
#     context = tracking_info if tracking_info.strip() else "General Inquiry"
#     prompt = BOT_PROMPT.format(context=context, question=user_query)
#     response = llm.invoke(prompt)
#     return response.content

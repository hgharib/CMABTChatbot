from langchain_openai import ChatOpenAI


llm = ChatOpenAI(model_name="gpt-4o", temperature=0)


def get_container_response(user_query: str, tracking_info: str) -> str:
    """
    Directly return tracking information if available.
    If no tracking info is found, return an appropriate fallback message.
    """
    if tracking_info.strip():
        return tracking_info

    return "I'm sorry, but I couldn't find tracking information for your container. Please double-check the container ID or contact support."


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

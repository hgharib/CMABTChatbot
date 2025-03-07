import random

casuals = {
    "greetings": [
        "hello",
        "hi",
        "hey",
        "wassup",
        "hi there",
        "hola",
        "السلام عليكم",
        "أهلاً",
        "مرحبا",
    ],
    "thanking": ["thanks", "thx", "thank you", "شكراً", "متشكر", "ممنون"],
    "agreement": ["ok", "okay", "fine", "تمام", "موافق", "حسنًا"],
}

casual_response = {
    "greetings": [
        "Hi there, how can I help you?",
        "Hello! What can I do for you today?",
        "Hi, I'm here to assist you. How can I help?",
    ],
    "thanking": ["You're welcome!", "No problem at all!", "Anytime, happy to help!"],
    "agreement": [
        "Great! Let me know if you need anything else.",
        "Alright, I'm here whenever you need me.",
        "Got it. Feel free to ask if you have more questions.",
    ],
}


def check_casual(question: str):
    """
    Check if the question is a casual inquiry.
    Returns a tuple (is_casual: bool, category: str, response: str).
    If a casual phrase is found, it returns True along with a randomly selected response.
    Otherwise, it returns (False, None, None).
    """
    question_lower = question.lower().strip()
    for category, phrases in casuals.items():
        for phrase in phrases:
            # If the phrase is found anywhere in the question, consider it casual.
            if phrase in question_lower:
                return True, category, random.choice(casual_response[category])
    return False, None, None


def pre_process(question: str) -> str:
    """
    Remove certain polite words from the question to standardize the input.
    """
    polite_words = ["please", "sorry", "may"]
    words = question.split()
    filtered_words = [w for w in words if w.lower() not in polite_words]
    return " ".join(filtered_words)

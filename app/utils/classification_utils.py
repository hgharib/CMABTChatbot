import logging

YES_RESPONSES = {"yes", "oui", "نعم"}
NO_RESPONSES = {"no", "non", "لا"}

def normalize_yes(response: str) -> bool:
    """
    Normalize classification results to True/False for affirmative intent.
    Accepts 'yes', 'oui', 'نعم' and ignores case/whitespace.
    """
    return response.strip().lower() in YES_RESPONSES

def normalize_no(response: str) -> bool:
    """
    Normalize classification results to True/False for negative intent.
    Accepts 'no', 'non', 'لا' and ignores case/whitespace.
    """
    return response.strip().lower() in NO_RESPONSES
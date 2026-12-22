import os
from dotenv import load_dotenv
from contextlib import contextmanager
import contextvars

load_dotenv()

# Lazy imports so you don't break if one SDK isn't installed yet.
_openai_client = None
_mistral_client = None
_request_provider = contextvars.ContextVar("request_provider", default="")


def _get_openai_client():
    global _openai_client
    if _openai_client is None:
        from openai import OpenAI
        _openai_client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    return _openai_client


def _get_mistral_client():
    global _mistral_client
    if _mistral_client is None:
        from mistralai import Mistral
        _mistral_client = Mistral(
            api_key=os.getenv("MISTRAL_API_KEY"),
            server_url=os.getenv("MISTRAL_BASE_URL") or None,
        )
    return _mistral_client


def get_provider() -> str:
    override = (_request_provider.get() or "").strip().lower()
    if override:
        return override
    return os.getenv("PRODUCTION_MODEL_PROVIDER", "openai").lower().strip()


def get_model_name(size: str, provider: str) -> str:
    """
    size: "main" or "small"
    provider: "openai" or "mistral"
    """
    if provider == "mistral":
        if size == "small":
            return os.getenv("MISTRAL_MODEL_SMALL", "mistral-medium-2505")
        return os.getenv("MISTRAL_MODEL_MAIN", "mistral-large-2411")

    # openai default
    if size == "small":
        return os.getenv("OPENAI_MODEL_SMALL", "gpt-4o-mini")
    return os.getenv("OPENAI_MODEL_MAIN", "gpt-4o")


def chat_complete(*, messages, size="main", provider=None, max_tokens=None, temperature=None) -> str:
    """
    messages: list of {"role": "...", "content": "..."} dicts
    returns: assistant text
    """
    provider = (provider or get_provider()).lower().strip()
    model = get_model_name(size=size, provider=provider)
    print(f"[LLM] provider={provider} model={model} size={size}", flush=True)

    # Only forward optional tuning params that were actually supplied, so each
    # provider applies its own default when we don't care.
    options = {}
    if max_tokens is not None:
        options["max_tokens"] = max_tokens
    if temperature is not None:
        options["temperature"] = temperature

    if provider == "mistral":
        client = _get_mistral_client()
        resp = client.chat.complete(
            model=model,
            messages=messages,
            **options,
        )
        return resp.choices[0].message.content.strip()

    # openai
    client = _get_openai_client()
    resp = client.chat.completions.create(
        model=model,
        messages=messages,
        **options,
    )
    return resp.choices[0].message.content.strip()

@contextmanager
def set_request_provider(provider: str):
    provider = (provider or "").strip().lower()
    token = _request_provider.set(provider)
    try:
        yield
    finally:
        _request_provider.reset(token)
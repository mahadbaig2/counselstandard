"""Provider-aware request options shared by specialist drafting and RAG replies."""
from urllib.parse import urlsplit


def chat_options(settings, output_tokens: int) -> dict:
    model = settings.ai_model_name or ""
    if urlsplit(settings.ai_model_api_url or "").hostname == "api.openai.com" and model.startswith("gpt-5"):
        return {"model": model, "max_completion_tokens": settings.ai_model_completion_tokens,
                "reasoning_effort": settings.ai_model_reasoning_effort}
    return {"model": model, "temperature": 0, "max_tokens": output_tokens}

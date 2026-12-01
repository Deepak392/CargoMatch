from app.core.config import settings
from app.llm.base import LLMUnavailable


def get_llm():
    """Configured client, or raises LLMUnavailable (the explanation service then uses its fallback)."""
    from app.llm.gemini import GeminiClient
    model = settings.gemini_model
    if not settings.gemini_api_key or not model:
        raise LLMUnavailable('Gemini not configured (set GEMINI_API_KEY and GEMINI_MODEL in .env)')
    return GeminiClient(settings.gemini_api_key, model)

"""Google Gemini adapter (google-genai SDK). The only module that imports the vendor SDK."""
import time
from random import uniform

import httpx

from app.llm.base import LLMResult, LLMUnavailable

RETRYABLE_STATUS = {408, 500, 502, 503, 504}


class GeminiClient:
    def __init__(self, api_key: str, model: str):
        if not api_key or not model:
            raise LLMUnavailable('GEMINI_API_KEY and GEMINI_MODEL must both be set')
        from google import genai
        self._genai = genai
        self._client = genai.Client(api_key=api_key)
        self.model = model

    def generate_json(self, *, system, prompt, schema, timeout_s=20.0, retries=2) -> LLMResult:
        from google.genai import errors, types
        config = types.GenerateContentConfig(
            system_instruction=system, temperature=0.0, candidate_count=1, max_output_tokens=2048,
            response_mime_type='application/json', response_schema=schema)
        started = time.perf_counter()
        deadline = started + timeout_s
        last = None
        for attempt in range(retries + 1):
            remaining = deadline - time.perf_counter()
            if remaining <= 0:
                break
            # Count attempts here so SDK retries cannot multiply the request or time budget.
            config.http_options = types.HttpOptions(timeout=max(1, int(remaining * 1000)),
                                                    retry_options=types.HttpRetryOptions(attempts=1))
            try:
                resp = self._client.models.generate_content(model=self.model, contents=prompt, config=config)
                text = resp.text
                if not text:
                    raise LLMUnavailable('empty or blocked response')
                return LLMResult(text=text, model=self.model, latency_ms=round((time.perf_counter() - started) * 1000, 1))
            except errors.APIError as exc:
                last = exc
                if getattr(exc, 'code', None) not in RETRYABLE_STATUS:
                    break
            except httpx.TransportError as exc:
                last = exc
            except LLMUnavailable:
                raise
            except Exception as exc:  # noqa: BLE001 - surface unexpected SDK failures as unavailable
                last = exc
                break
            delay = 1.5 * 2 ** attempt + uniform(0, 0.5)
            if attempt == retries or time.perf_counter() + delay >= deadline:
                break
            time.sleep(delay)
        if last is None:
            raise LLMUnavailable('Gemini request deadline exceeded')
        raise LLMUnavailable(f'Gemini call failed: {type(last).__name__} {getattr(last, "code", "")}'.strip())

"""Google Gemini adapter (google-genai SDK). The only module that imports the vendor SDK."""
import time

from app.llm.base import LLMResult, LLMUnavailable

RETRYABLE_STATUS = {429, 500, 502, 503, 504}


class GeminiClient:
    def __init__(self, api_key: str, model: str):
        if not api_key or not model:
            raise LLMUnavailable('GEMINI_API_KEY and GEMINI_MODEL must both be set')
        from google import genai
        self._genai = genai
        self._client = genai.Client(api_key=api_key)
        self.model = model

    def generate_json(self, *, system, prompt, schema, timeout_s=20.0, retries=1) -> LLMResult:
        from google.genai import errors, types
        config = types.GenerateContentConfig(
            system_instruction=system, temperature=0.0, candidate_count=1, max_output_tokens=2048,
            response_mime_type='application/json', response_schema=schema,
            http_options=types.HttpOptions(timeout=int(timeout_s * 1000)))
        last = None
        for attempt in range(retries + 1):
            start = time.perf_counter()
            try:
                resp = self._client.models.generate_content(model=self.model, contents=prompt, config=config)
                text = resp.text
                if not text:
                    raise LLMUnavailable('empty or blocked response')
                return LLMResult(text=text, model=self.model, latency_ms=round((time.perf_counter() - start) * 1000, 1))
            except errors.APIError as exc:
                last = exc
                if getattr(exc, 'code', None) not in RETRYABLE_STATUS or attempt == retries:
                    break
                time.sleep(1.5 * (attempt + 1))
            except LLMUnavailable:
                raise
            except Exception as exc:  # noqa: BLE001 - network/timeout errors from the HTTP layer
                last = exc
                if attempt == retries:
                    break
        raise LLMUnavailable(f'Gemini call failed: {type(last).__name__} {getattr(last, "code", "")}'.strip())

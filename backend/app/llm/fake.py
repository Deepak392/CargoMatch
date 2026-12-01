"""Scripted LLM for tests and offline demos. `responder(system, prompt)` returns text or raises."""
from app.llm.base import LLMResult


class FakeLLM:
    def __init__(self, responder, model='fake-llm'):
        self.responder, self.model, self.calls = responder, model, []

    def generate_json(self, *, system, prompt, schema, timeout_s=20.0) -> LLMResult:
        self.calls.append({'system': system, 'prompt': prompt})
        return LLMResult(text=self.responder(system, prompt), model=self.model, latency_ms=0.0)

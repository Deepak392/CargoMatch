"""Provider-neutral LLM interface (FR-RAG-02, NFR-MNT-03). Application code depends only on this module."""
from dataclasses import dataclass
from typing import Protocol


class LLMUnavailable(RuntimeError):
    """Not configured, unreachable, rate-limited after retry, timed out, or blocked. Callers fall back."""


@dataclass(frozen=True)
class LLMResult:
    text: str
    model: str
    latency_ms: float


class LLMClient(Protocol):
    model: str

    def generate_json(self, *, system: str, prompt: str, schema: type, timeout_s: float) -> LLMResult: ...

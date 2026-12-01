"""LLM output contract (FR-RAG-05)."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Claim(BaseModel):
    model_config = ConfigDict(extra='forbid')
    provider_id: str
    text: str = Field(max_length=400)
    evidence_ids: list[str] = Field(default_factory=list, max_length=8)
    kind: Literal['supported', 'missing', 'stale', 'conflict']


class ExplanationOut(BaseModel):
    model_config = ConfigDict(extra='forbid')
    summary: str = Field(max_length=800)
    claims: list[Claim] = Field(max_length=24)
    missing_information: list[str] = Field(default_factory=list, max_length=12)


# Sent to the model as the response schema: same shape without `extra='forbid'`, because Gemini's schema support
# for additionalProperties is not verified here. The strict ExplanationOut above still validates every response.
class LLMClaim(BaseModel):
    provider_id: str
    text: str
    evidence_ids: list[str]
    kind: Literal['supported', 'missing', 'stale', 'conflict']


class LLMExplanation(BaseModel):
    summary: str
    claims: list[LLMClaim]
    missing_information: list[str]

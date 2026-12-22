"""Strict models for the text-only gateway."""

from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, field_validator

from ..models import Finding
from ..policy import Action, Destination


def _unicode_text(value: str) -> str:
    # Python can decode lone surrogate escapes from JSON, but they cannot be UTF-8 encoded.
    try:
        value.encode("utf-8")
    except UnicodeError:
        raise ValueError("Invalid Unicode text") from None
    return value


Text = Annotated[str, Field(max_length=8192, repr=False), AfterValidator(_unicode_text)]
Role = Literal["system", "developer", "user", "assistant"]
MOCK_MODEL = "pdp-shield-mock"


class StrictRequest(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", hide_input_in_errors=True)


class TextRequest(StrictRequest):
    text: Text


class Message(StrictRequest):
    role: Role
    content: Text


class ChatRequest(StrictRequest):
    model: Literal["pdp-shield-mock"]
    messages: Annotated[list[Message], Field(min_length=1, max_length=32, repr=False)]
    stream: Annotated[bool, Field(strict=True)] = False

    @field_validator("stream")
    @classmethod
    def _only_non_streaming(cls, value: bool) -> bool:
        if value:
            raise ValueError("Streaming is unsupported")
        return value


class ServiceStatus(BaseModel):
    status: Literal["ok", "ready"]


class PolicySummary(BaseModel):
    policy_id: str
    version: str
    destination: Destination
    active: bool


class AnalysisResponse(BaseModel):
    request_id: str
    findings: tuple[Finding, ...]


class SanitizeResponse(BaseModel):
    request_id: str
    action: Action
    reason_codes: tuple[str, ...]
    text: str = Field(repr=False)


class CompletionMessage(BaseModel):
    role: Literal["assistant"] = "assistant"
    content: str = Field(repr=False)


class Choice(BaseModel):
    index: int = 0
    message: CompletionMessage
    finish_reason: Literal["stop"] = "stop"


class ChatResponse(BaseModel):
    id: str
    object: Literal["chat.completion"] = "chat.completion"
    created: int
    model: Literal["pdp-shield-mock"] = MOCK_MODEL
    choices: list[Choice]


class ErrorResponse(BaseModel):
    request_id: str
    reason_codes: tuple[str, ...]

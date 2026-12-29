from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field

ProviderName = Literal["groq", "ollama"]


class TextModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True,
                              hide_input_in_errors=True)


class Message(TextModel):
    role: Literal["system", "user", "assistant"]
    content: str = Field(min_length=1, max_length=16000, repr=False)


class ChatRequest(TextModel):
    messages: tuple[Message, ...] = Field(min_length=1, max_length=32)
    max_tokens: int = Field(default=256, ge=1, le=4096, strict=True)
    temperature: float = Field(default=0.2, ge=0, le=1, strict=True)


class ChatResponse(TextModel):
    provider: ProviderName
    model: str = Field(min_length=1)
    content: str = Field(min_length=1, repr=False)
    finish_reason: Literal["stop", "length"]


class ProviderError(Exception):
    """Safe error categories. Never include prompts, HTTP bodies or credentials."""

    def __init__(self, code: Literal["configuration", "authentication", "rate_limit",
                                    "unavailable", "timeout", "rejected", "invalid_response"]):
        self.code = code
        super().__init__(code)


class ChatProvider(Protocol):
    async def chat(self, request: ChatRequest) -> ChatResponse: ...

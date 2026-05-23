from dataclasses import dataclass
from typing import Protocol


class AIProviderError(Exception):
    def __init__(self, message: str, *, code: str = "ai_provider_error") -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class AIMessage:
    role: str
    content: str


@dataclass(frozen=True)
class AICompletionRequest:
    model: str
    messages: list[AIMessage]
    temperature: float
    max_tokens: int
    response_format: str = "json_object"


@dataclass(frozen=True)
class AICompletionResponse:
    content: str
    model: str
    provider: str
    raw_metadata: dict


class AIProvider(Protocol):
    name: str

    def complete(self, request: AICompletionRequest) -> AICompletionResponse:
        """Return a single model completion."""

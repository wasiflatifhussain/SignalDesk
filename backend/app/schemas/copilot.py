from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


CopilotMessageRole = Literal["user", "assistant"]
CopilotConfidence = Literal["low", "medium", "high"]
CopilotMode = Literal["instant", "thinking"]


class CopilotCitationRead(BaseModel):
    type: str
    label: str
    section_id: str | None = None
    url: str | None = None


class CopilotMessageCreate(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    mode: CopilotMode = "thinking"


class CopilotMessageRead(BaseModel):
    id: int
    report_id: int
    conversation_id: int
    role: CopilotMessageRole
    content: str
    citations_json: list[dict[str, Any]] | None = None
    confidence: CopilotConfidence | None = None
    needs_more_data: bool | None = None
    model: str | None = None
    error_message: str | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CopilotConversationRead(BaseModel):
    id: int
    report_id: int
    summary: str | None = None
    last_summarized_message_id: int | None = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CopilotMessagesRead(BaseModel):
    conversation: CopilotConversationRead
    messages: list[CopilotMessageRead]


class CopilotSendMessageRead(BaseModel):
    conversation: CopilotConversationRead
    user_message: CopilotMessageRead
    assistant_message: CopilotMessageRead

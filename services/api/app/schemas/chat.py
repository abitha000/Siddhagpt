from typing import Literal
from pydantic import BaseModel, Field


MessageRole = Literal["user", "assistant"]


class HistoryMessage(BaseModel):
    role: MessageRole
    content: str = Field(min_length=1, max_length=12000)


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=12000)
    # Perspective is inferred from the question and conversation, never selected in the UI.
    mode: Literal["auto"] = "auto"
    language: Literal["ta", "en", "ta-en"] = "ta"
    answer_format: Literal["auto", "short", "5-mark", "10-mark", "research"] = "auto"
    history: list[HistoryMessage] = Field(default_factory=list, max_length=20)


class ChatResponse(BaseModel):
    answer: str
    mode: Literal["siddha", "modern", "integrated"] = "siddha"
    grounded: bool = False
    sources: list[dict[str, str | int]] = Field(default_factory=list)

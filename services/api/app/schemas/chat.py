from typing import Literal
from pydantic import BaseModel, Field


ChatMode = Literal["siddha", "dual", "modern"]
MessageRole = Literal["user", "assistant"]


class HistoryMessage(BaseModel):
    role: MessageRole
    content: str = Field(min_length=1, max_length=12000)


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=12000)
    mode: ChatMode = "siddha"
    language: Literal["ta", "en", "ta-en"] = "ta"
    answer_format: Literal["auto", "short", "5-mark", "10-mark", "research"] = "auto"
    history: list[HistoryMessage] = Field(default_factory=list, max_length=20)


class ChatResponse(BaseModel):
    answer: str
    mode: ChatMode
    grounded: bool = False
    sources: list[dict[str, str]] = Field(default_factory=list)

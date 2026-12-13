from typing import Literal

from pydantic import BaseModel, Field


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=1200)


class DocumentChatRequest(BaseModel):
    question: str = Field(min_length=2, max_length=1200)
    document_ids: list[str] = Field(min_length=1, max_length=5)
    history: list[ChatTurn] = Field(default_factory=list, max_length=12)


class DocumentChannelResponse(BaseModel):
    answer: str
    sources: list[dict[str, str]]

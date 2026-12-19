from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ChatTurn(BaseModel):
    role: Literal["user", "model"]
    text: str = Field(..., min_length=1, max_length=4000)


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    history: list[ChatTurn] = Field(default_factory=list, max_length=12)
    victim: str | None = Field(default=None, max_length=32)


class ChatResponse(BaseModel):
    reply: str
    model: str
    provider: str = "gemini"
    victim_context: str | None = None

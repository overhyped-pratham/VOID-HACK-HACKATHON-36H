"""Gemini Forensic Copilot chat endpoint."""
from __future__ import annotations

import duckdb
from fastapi import APIRouter, Depends

from api.deps import Profile, get_con, get_profile
from api.schemas.assistant import ChatRequest, ChatResponse
from api.services import assistant as service

router = APIRouter(tags=["assistant"])


@router.post("/assistant/chat", response_model=ChatResponse)
def chat(
    body: ChatRequest,
    con: duckdb.DuckDBPyConnection = Depends(get_con),
    profile: Profile = Depends(get_profile),
):
    return service.chat(con, profile, body)

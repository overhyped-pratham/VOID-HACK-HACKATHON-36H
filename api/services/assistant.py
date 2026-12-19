"""Gemini Forensic Copilot service.

Builds a read-only, prompt-injection-safe forensic context from DuckDB
(dataset counts, top flagged mules, and optional victim trace) without
forwarding untrusted transaction narration strings to the LLM.
"""
from __future__ import annotations

import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

import duckdb
from fastapi import HTTPException

from api.deps import ROOT, Profile
from api.schemas.assistant import ChatRequest, ChatResponse
from api.services import trace as trace_service

LEGAL_DIR = ROOT / "legal"
if str(LEGAL_DIR) not in sys.path:
    sys.path.insert(0, str(LEGAL_DIR))

from evidence import load_legal_config  # noqa: E402

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"
DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
ACCT_RE = re.compile(r"\b[A-Z]{4}\d{8}\b")

SYSTEM_INSTRUCTION = (
    "You are the Abhedya-Chakra Forensic Copilot, an AI assistant for cybercrime "
    "investigators analyzing multi-hop money mule networks and BNSS/CrPC freeze actions.\n"
    "Rules:\n"
    "- Base all dataset, account, role, and rupee-amount statements strictly on the "
    "VERIFIED_CONTEXT JSON provided in the system prompt.\n"
    "- Never invent account numbers, IFSC codes, transaction IDs, or rupee figures.\n"
    "- If the user asks about a specific account not present in VERIFIED_CONTEXT, say "
    "what you have and suggest selecting that victim or checking Mule Dossier / Entity Directory.\n"
    "- Keep answers concise, structured, and actionable for police investigators."
)


def _paise_to_inr(paise: int | None) -> str:
    val = (paise or 0) / 100.0
    return f"INR {val:,.2f}"


def _build_context(con: duckdb.DuckDBPyConnection, profile: Profile, req: ChatRequest) -> tuple[dict, str | None]:
    counts = con.execute("""
        SELECT
            (SELECT count(*) FROM tx),
            (SELECT count(*) FROM accounts),
            (SELECT count(*) FROM scores WHERE is_flagged),
            (SELECT count(*) FROM scores WHERE role = 'L1'),
            (SELECT count(*) FROM scores WHERE role = 'L2'),
            (SELECT count(*) FROM scores WHERE role = 'L3'),
            (SELECT count(*) FROM scores WHERE role = 'VICTIM'),
            (SELECT count(*) FROM layer_links),
            (SELECT count(*) FROM rings),
            (SELECT count(*) FROM cells)
    """).fetchone()

    top_mules = con.execute("""
        SELECT a.acct_no, a.bank, s.role, round(s.final_index, 1), s.holding_paise, s.freeze_recommended
        FROM scores s
        JOIN accounts a USING (acct_id)
        WHERE s.is_flagged
        ORDER BY s.final_index DESC, s.holding_paise DESC
        LIMIT 8
    """).fetchall()

    ctx: dict = {
        "profile_id": profile.profile_id,
        "dataset": {
            "transactions": counts[0],
            "accounts": counts[1],
            "flagged_mules": counts[2],
            "roles": {"L1": counts[3], "L2": counts[4], "L3": counts[5], "VICTIM": counts[6]},
            "layer_links": counts[7],
            "rings": counts[8],
            "cells": counts[9],
        },
        "top_flagged_mules": [
            {
                "account": r[0],
                "bank": r[1],
                "role": r[2],
                "final_index": r[3],
                "holding": _paise_to_inr(r[4]),
                "freeze_recommended": bool(r[5]),
            }
            for r in top_mules
        ],
    }

    target_victim = (req.victim or "").strip().upper() or None
    if not target_victim:
        m = ACCT_RE.search(req.message.upper())
        if m:
            target_victim = m.group(0)

    resolved_victim: str | None = None
    if target_victim:
        tr_obj = trace_service.trace(
            con, target_victim, max_hops=None, min_amount=0,
            bank_filter=None, keyword=None, ignored=[],
        )
        if getattr(tr_obj, "found", False):
            tr = tr_obj.model_dump()
            resolved_victim = target_victim
            ctx["active_trace"] = {
                "victim": target_victim,
                "total_siphoned_inr": tr.get("total_siphoned_inr"),
                "recoverable_holding_inr": tr.get("recoverable_holding_inr"),
                "summary": tr.get("summary"),
                "nodes": [
                    {
                        "account": n.get("id"),
                        "role": n.get("role"),
                        "bank": n.get("bank"),
                        "final_index": n.get("final_index"),
                        "holding_amount": n.get("holding_amount"),
                        "freeze_recommended": n.get("freeze_recommended"),
                    }
                    for n in (tr.get("nodes") or [])[:25]
                ],
                "freeze_candidates": [
                    {
                        "account": c.get("account"),
                        "bank": c.get("bank"),
                        "role": c.get("role"),
                        "holding_inr": c.get("holding_inr"),
                    }
                    for c in (tr.get("freeze_candidates") or [])[:15]
                ],
            }

    return ctx, resolved_victim


def chat(con: duckdb.DuckDBPyConnection, profile: Profile, req: ChatRequest) -> ChatResponse:
    llm_cfg = load_legal_config().get("llm", {})
    env_name = llm_cfg.get("gemini_api_key_env") or "GEMINI_API_KEY"
    api_key = os.environ.get(env_name, "").strip()
    if not api_key:
        raise HTTPException(503, f"Gemini API key not configured ({env_name} is unset)")

    model = llm_cfg.get("gemini_model") or DEFAULT_GEMINI_MODEL
    ctx, resolved_victim = _build_context(con, profile, req)

    contents = [
        {"role": turn.role, "parts": [{"text": turn.text}]}
        for turn in req.history[-10:]
    ]
    contents.append({"role": "user", "parts": [{"text": req.message.strip()}]})

    body = {
        "systemInstruction": {
            "parts": [{
                "text": f"{SYSTEM_INSTRUCTION}\n\nVERIFIED_CONTEXT:\n{json.dumps(ctx, ensure_ascii=False)}"
            }]
        },
        "contents": contents,
        "generationConfig": {
            "temperature": 0.2,
            "maxOutputTokens": 600,
        },
    }

    url = f"{GEMINI_API_BASE}/{urllib.parse.quote(model, safe='')}:generateContent"
    request = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
    )

    try:
        with urllib.request.urlopen(request, timeout=float(llm_cfg.get("timeout_seconds", 60))) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="replace")[:300]
        raise HTTPException(502, f"Gemini API error (HTTP {e.code}): {detail}") from e
    except (TimeoutError, urllib.error.URLError, OSError) as e:
        raise HTTPException(504, f"Gemini API unreachable: {getattr(e, 'reason', e)}") from e

    try:
        parts = payload["candidates"][0]["content"]["parts"]
        reply = "".join(p.get("text", "") for p in parts).strip()
    except (KeyError, IndexError, TypeError) as e:
        raise HTTPException(502, "Unexpected Gemini API response shape") from e

    if not reply:
        raise HTTPException(502, "Gemini returned an empty response")

    return ChatResponse(reply=reply, model=model, provider="gemini", victim_context=resolved_victim)

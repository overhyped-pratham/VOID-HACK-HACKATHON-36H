from __future__ import annotations

from fastapi import APIRouter, File, HTTPException, UploadFile
from starlette.concurrency import run_in_threadpool

from api.services import upload as service

router = APIRouter(tags=["upload"])
MAX_UPLOAD_BYTES = 1024 * 1024 * 1024


@router.post("/upload")
async def upload_file(file: UploadFile = File(...)):
    """Upload a new transaction CSV ledger. Ingests into DuckDB, computes behavioral
    features, scores mules across forensic parameters, traces layer links,
    and returns comprehensive timing and parameter execution metrics.
    """
    if not (file.filename or "").lower().endswith(".csv"):
        raise HTTPException(415, "Only CSV transaction ledgers are supported")
    try:
        return await run_in_threadpool(service.process_dataset_upload, file, MAX_UPLOAD_BYTES)
    finally:
        await file.close()

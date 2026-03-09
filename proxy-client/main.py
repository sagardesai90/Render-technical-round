"""Proxy Client: maintains in-memory state, exposes /lookup/{service_id}."""

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from typing import Optional

from sync_client import SyncClient

sync_client: Optional[SyncClient] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global sync_client
    cache_url = os.environ.get("CACHE_SERVICE_URL", "http://localhost:8080")
    poll_interval = float(os.environ.get("POLL_INTERVAL", "3"))
    sync_client = SyncClient(cache_url, poll_interval)
    sync_client.start()
    yield
    if sync_client:
        sync_client.stop()
    sync_client = None


app = FastAPI(
    title="Proxy Client",
    description="Maintains service state in memory, exposes lookup endpoint",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    """Health check - returns 200 when proxy client is ready."""
    return {"status": "ok"}


@app.get("/lookup/{service_id}")
def lookup(service_id: str):
    """Return latest state for the given Render web service."""
    if sync_client is None:
        raise HTTPException(status_code=503, detail="Sync client not initialized")

    record = sync_client.get(service_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Service not found")

    return record

"""Cache Service: receives events from mock datastore, serves to proxy clients."""

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware

from event_store import EventStore

store = EventStore()


@asynccontextmanager
async def lifespan(app: FastAPI):
    store.load_from_log()
    yield


app = FastAPI(
    title="Cache Service",
    description="Receives events from mock datastore, fans out to proxy clients",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    """Health check - returns 200 when cache service is ready."""
    return {"status": "ok"}


@app.post("/event")
async def receive_event(request: Request):
    """Receive event from mock datastore. Validate and store."""
    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON body")

    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="Event must be a JSON object")

    action = payload.get("action")
    service_id = payload.get("service-id")

    if not action:
        raise HTTPException(status_code=400, detail="Missing required field: action")
    if action not in ("added", "updated"):
        raise HTTPException(status_code=400, detail="action must be 'added' or 'updated'")
    if not service_id:
        raise HTTPException(status_code=400, detail="Missing required field: service-id")

    try:
        version = store.add_event(dict(payload))
        return {"version": version}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/updates")
def get_updates(since: int = Query(0, description="Last seen version; 0 = full snapshot")):
    """Return events since version. Full snapshot if since=0."""
    if since <= 0:
        events = store.get_snapshot()
    else:
        versioned = store.get_events_since(since)
        events = [e for _, e in versioned]

    return {"version": store.version, "events": events}

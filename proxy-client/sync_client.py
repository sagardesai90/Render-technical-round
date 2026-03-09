"""Background sync: poll cache service for updates, apply to local map."""

import logging
import threading
import time
from typing import Any, Dict, List, Optional

import httpx

logger = logging.getLogger(__name__)


class SyncClient:
    """Polls cache service and maintains in-memory map of service_id -> service_info."""

    def __init__(self, cache_service_url: str, poll_interval: float = 3.0):
        self.cache_service_url = cache_service_url.rstrip("/")
        self.poll_interval = poll_interval
        self._cache: Dict[str, Dict[str, Any]] = {}
        self._last_version = 0
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._backoff = 1.0
        self._max_backoff = 15.0

    def _apply_events(self, events: List[Dict[str, Any]]) -> None:
        """Apply events to local cache."""
        for event in events:
            action = event.get("action")
            service_id = event.get("service-id")
            if not service_id:
                continue

            if action == "added":
                self._cache[service_id] = {
                    "service-id": service_id,
                    "region": event.get("region", ""),
                    "status": event.get("status", ""),
                    "url": event.get("url", ""),
                }
            elif action == "updated":
                if service_id not in self._cache:
                    continue
                record = self._cache[service_id]
                if "region" in event:
                    record["region"] = event["region"]
                if "status" in event:
                    if event["status"] == "deleted":
                        del self._cache[service_id]
                        continue
                    record["status"] = event["status"]
                if "url" in event:
                    record["url"] = event["url"]

    def _fetch_updates(self) -> bool:
        """Fetch updates from cache service. Returns True on success."""
        try:
            with httpx.Client(timeout=30.0) as client:
                resp = client.get(
                    f"{self.cache_service_url}/updates",
                    params={"since": self._last_version},
                )
                resp.raise_for_status()
                data = resp.json()
                version = data.get("version", 0)
                events = data.get("events", [])

                with self._lock:
                    self._apply_events(events)
                    self._last_version = version

                self._backoff = 1.0
                return True
        except Exception as e:
            logger.warning("Failed to fetch updates: %s", e)
            return False

    def _poll_loop(self) -> None:
        """Background polling with exponential backoff on failure."""
        while not self._stop.is_set():
            if self._fetch_updates():
                self._stop.wait(self.poll_interval)
            else:
                wait = min(self._backoff, self._max_backoff)
                self._stop.wait(wait)
                self._backoff = min(self._backoff * 2, self._max_backoff)

    def start(self) -> None:
        """Fetch initial snapshot, then start background polling."""
        self._fetch_updates()
        self._thread = threading.Thread(target=self._poll_loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        """Stop background polling."""
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=5.0)

    def get(self, service_id: str) -> Optional[Dict[str, Any]]:
        """Get service info by id. Thread-safe."""
        with self._lock:
            return self._cache.get(service_id)

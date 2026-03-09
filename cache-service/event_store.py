"""In-memory cache with append-only log for event persistence and replay."""

import json
from pathlib import Path
from typing import Any, Dict, List, Tuple


class EventStore:
    """Stores events in memory and on disk. Replays log on startup."""

    def __init__(self, log_path: str = "events.jsonl"):
        self.log_path = Path(log_path)
        self._cache: Dict[str, Dict[str, Any]] = {}
        self._versioned_events: List[Tuple[int, Dict[str, Any]]] = []
        self._version = 0

    def _apply_event(self, event: Dict[str, Any]) -> None:
        """Apply event to in-memory cache. Does not persist."""
        action = event.get("action")
        service_id = event.get("service-id")
        if not service_id:
            return

        if action == "added":
            self._cache[service_id] = {
                "service-id": service_id,
                "region": event.get("region", ""),
                "status": event.get("status", ""),
                "url": event.get("url", ""),
            }
        elif action == "updated":
            if service_id not in self._cache:
                return  # No-op for unknown service
            record = self._cache[service_id]
            if "region" in event:
                record["region"] = event["region"]
            if "status" in event:
                if event["status"] == "deleted":
                    del self._cache[service_id]
                    return
                record["status"] = event["status"]
            if "url" in event:
                record["url"] = event["url"]

    def add_event(self, event: Dict[str, Any]) -> int:
        """Append event to log, apply to cache, return version."""
        action = event.get("action")
        service_id = event.get("service-id")
        if not service_id or action not in ("added", "updated"):
            raise ValueError("Invalid event: missing service-id or action")

        self._version += 1
        versioned = {"version": self._version, **event}

        # Write to disk first (resilience)
        with open(self.log_path, "a") as f:
            f.write(json.dumps(versioned) + "\n")

        self._apply_event(event)
        self._versioned_events.append((self._version, event))

        return self._version

    def load_from_log(self) -> None:
        """Replay append-only log to rebuild cache."""
        if not self.log_path.exists():
            return

        self._cache.clear()
        self._versioned_events.clear()
        self._version = 0

        with open(self.log_path) as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    versioned = json.loads(line)
                    version = versioned.pop("version", 0)
                    self._version = max(self._version, version)
                    self._apply_event(versioned)
                    self._versioned_events.append((version, versioned))
                except json.JSONDecodeError:
                    continue

    def get_snapshot(self) -> List[Dict[str, Any]]:
        """Return full cache as added-style events."""
        return [
            {
                "action": "added",
                "service-id": sid,
                "region": rec["region"],
                "status": rec["status"],
                "url": rec["url"],
            }
            for sid, rec in self._cache.items()
        ]

    def get_events_since(self, since: int) -> List[Tuple[int, Dict[str, Any]]]:
        """Return events with version > since."""
        return [(v, e) for v, e in self._versioned_events if v > since]

    @property
    def version(self) -> int:
        return self._version

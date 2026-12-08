"""Thread-safe in-memory request journal with optional JSONL persistence."""
from __future__ import annotations
import json, threading
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

@dataclass
class Entry:
    method: str
    path: str
    status: int
    query: dict = field(default_factory=dict)
    headers: dict = field(default_factory=dict)
    body: str = ""
    at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

class Journal:
    def __init__(self, max_entries: int = 1000, file: str | Path | None = None):
        self._entries: list[Entry] = []
        self._lock = threading.Lock()
        self.max_entries = max_entries
        self.file = Path(file) if file else None

    def record(self, entry: Entry) -> Entry:
        with self._lock:
            self._entries.append(entry)
            del self._entries[:-self.max_entries]
            if self.file:
                with self.file.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(asdict(entry), ensure_ascii=False) + "\n")
        return entry

    def all(self) -> list[Entry]:
        with self._lock:
            return list(self._entries)

    def filter(self, method: str | None = None, path_prefix: str | None = None) -> list[Entry]:
        return [e for e in self.all()
                if (method is None or e.method == method.upper())
                and (path_prefix is None or e.path.startswith(path_prefix))]

    def clear(self):
        with self._lock:
            self._entries.clear()

    def __len__(self):
        with self._lock:
            return len(self._entries)

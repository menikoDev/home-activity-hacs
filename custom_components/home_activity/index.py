"""The list of events in memory: what there is, what is too old, what is too much."""
from __future__ import annotations

from .store import Record


class Index:
    def __init__(self, records: list[Record] | None = None) -> None:
        self.records = list(records or [])

    @property
    def size(self) -> int:
        return sum(record.size for record in self.records)

    def add(self, record: Record) -> None:
        self.records.append(record)

    def remove(self, record: Record) -> None:
        self.records.remove(record)

    def between(self, start: float, end: float, now: float) -> list[dict]:
        """Events that touch this time, oldest first. An event without an end is still running."""
        return [r.as_dict() for r in self.records if r.start < end and (now if r.end is None else r.end) >= start]

    def expired(self, now: float, days: int, max_mb: int, keep: Record | None = None) -> list[Record]:
        """What has to go: older than the limit, then the oldest until the size fits. Never the running event."""
        old = [r for r in self.records if r is not keep and (r.end or r.start) < now - days * 86400]
        size = self.size - sum(r.size for r in old)
        for record in self.records:
            if size <= max_mb * 1e6:
                break
            if record is keep or record in old:
                continue
            old.append(record)
            size -= record.size
        return old
